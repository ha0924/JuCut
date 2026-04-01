# Celery 如何协调 Worker 集群执行 JuCut 工作流

> 基于 [`docs/architecture-v2.md`](docs/architecture-v2.md) 的解释文档  
> 目标：说明 Celery chain 在 JuCut 架构中的运行时协调机制、分层职责、可靠性策略与落地要点

---

## 1. 先说结论

在 JuCut v2 架构中，Celery 对 Worker 集群的协调方式不是中心化的主控调度器，而是：

- API 层创建任务并提交 `chain`
- Redis Broker 承载阶段任务消息
- Worker 按队列能力竞争消费
- 当前阶段成功后由当前 Worker 触发下一阶段入队
- 状态由 PostgreSQL 作为真相源，Redis 作为快照与事件总线

因此，协调本质是：**Broker 间接协作 + 状态机约束 + 分队列能力池接力执行**。

---

## 2. 与架构文档的映射关系

该机制在 [`docs/architecture-v2.md`](docs/architecture-v2.md) 中的对应点如下：

- 技术栈：Celery + Redis + PostgreSQL（见 2.1）
- 分层：Layer2 Worker 层负责消费队列和执行任务，Layer3 编排层负责状态机（见 3.1）
- API 契约：`POST /api/jobs` 触发 Celery pipeline（见 7）
- 状态流转：`CREATED -> AUDIO_EXTRACTING -> ... -> SUCCEEDED/FAILED`（见 6.1）
- Celery chain：`extract_audio -> run_asr -> analyze_scenes -> generate_script -> render_video`（见 10）
- 队列路由：`audio_queue/asr_queue/llm_queue/render_queue`（见 10.2）
- Redis 职责：Broker、快照、事件总线、防重锁（见 11）

---

## 3. 运行时机制：一次任务从提交到完成如何跨 Worker 接力

下面按时间顺序说明一条任务链如何执行。

### 3.1 API 层点火

`POST /api/jobs` 到达后：

1. 在 `jobs` 表创建 `CREATED` 任务记录
2. 保存原始视频文件
3. 组装 Celery chain
4. 调用 `apply_async` 提交首阶段任务

API 层随即返回，不等待渲染完成。

### 3.2 Chain 提交时的关键动作

当代码提交：

```text
chain(
  extract_audio.s(job_id)
  | run_asr.s()
  | analyze_scenes.s()
  | generate_script.s()
  | render_video.s()
)
```

Celery 会：

1. 冻结每个阶段的签名信息（任务名、参数、路由、重试策略）
2. 只先投递第一跳任务到目标队列
3. 将后续阶段作为链式回调元数据挂在任务上下文中

这意味着：不是一次性把所有阶段都塞进队列，而是“执行一跳、触发下一跳”。

### 3.3 Worker 消费与下一跳触发

以第一跳 `extract_audio` 为例：

1. `audio_queue` 中某个 Worker 拉取任务
2. Worker 更新任务状态到 `AUDIO_EXTRACTING`
3. Worker 执行 FFmpeg 音频提取
4. Worker 将结果持久化
5. Worker 发布下一跳 `run_asr` 到 `asr_queue`

然后 `run_asr` 由监听 `asr_queue` 的 Worker 消费，重复同样模式，直到 `render_video`。

**重点**：Worker 之间不直接 RPC 调用，而是通过 Redis Broker 间接接力。

---

## 4. 队列路由如何实现集群协同

JuCut 架构将不同阶段映射到不同队列：

- `audio_queue`：`extract_audio`
- `asr_queue`：`run_asr`
- `llm_queue`：`analyze_scenes`、`generate_script`
- `render_queue`：`render_video`

这种设计的意义：

1. 资源隔离：重 CPU 的渲染与高延迟 I/O 的 ASR 不互相挤占
2. 独立扩缩容：哪个瓶颈明显就扩哪个队列的 Worker
3. 稳定性提升：长任务不阻塞短任务
4. 成本优化：按任务类型配置不同机器规格

所以，Celery 对 Worker 集群的协调核心，不是把任务发给某台机器，而是把任务发给某类能力池。

---

## 5. Redis 在协调中的三种角色

根据架构文档定义，Redis 在 JuCut 中承担三层职责。

### 5.1 Broker 队列平面

- 作用：承载 Celery 任务消息
- 关键对象：`celery` 相关队列结构
- 参与协调：直接参与

### 5.2 快照平面

- 作用：缓存 `job:snapshot:{job_id}`，支持快速状态查询
- 参与协调：不直接调度任务，但支撑可观测和前端体验

### 5.3 事件平面

- 作用：`job:events:{job_id}` 发布进度和终态事件
- 参与协调：不直接调度任务，但支撑 SSE 实时推送

结论：任务调度靠 Broker；快照和事件用于状态可见性与低延迟通知。

---

## 6. 分层职责如何配合 Celery 协调

在 JuCut 七层中，和 chain 协调最相关的是三层。

### 6.1 Layer2 Worker 层

- 拉取并执行 Celery 任务
- 调用基础服务（FFmpeg/ASR/LLM/Renderer）
- 推进阶段状态
- 发布事件

### 6.2 Layer3 编排层

- 定义合法状态迁移
- 约束阶段顺序
- 统一失败策略

### 6.3 Layer4 领域层

- 守护业务规则
- 避免非法状态跳转
- 为重试与补偿提供一致的业务语义

可概括为：

- Celery 负责 transport 和 dispatch
- Orchestration/Domain 负责 workflow correctness

---

## 7. 可靠性机制：为什么这套模式在集群里可用

### 7.1 阶段级重试

文档定义每阶段可 `max_retries=3`，代表失败时重试当前阶段，而非整条链重跑。

### 7.2 ACK 驱动的重投语义

若 Worker 崩溃导致未完成 ACK，消息可被重新投递到队列，由其他 Worker 接力处理。

### 7.3 幂等是刚需

由于至少一次投递语义，必须保证重放安全。可依赖：

- `job:lock:{job_id}` 防重锁
- 数据库唯一约束
- 阶段产物按 `job_id` 与版本号管理

### 7.4 三相一致顺序

文档明确要求 Worker 内保证：

1. PostgreSQL 状态更新
2. Redis 快照更新
3. Pub/Sub 事件发布

若顺序错乱，前端可能看到与数据库不一致的状态。

---

## 8. 与当前代码实现的差异

当前代码路径中，任务执行主要由：

- [`backend/domain/job_service.py`](backend/domain/job_service.py) 内 `asyncio.create_task`
- [`backend/orchestration/job_orchestrator.py`](backend/orchestration/job_orchestrator.py) 内顺序 `await`

这是一种单进程协程流水线，不是 Celery 分布式任务链。差异如下：

1. 无 Broker 消息中枢
2. 无独立 Worker 队列消费
3. 无队列路由能力池
4. 进程故障时任务容易中断
5. 重试与可观测能力较弱

因此，`architecture-v2` 描述的是目标态，而当前代码仍处于过渡态。

---

## 9. 一句话总结

在 JuCut 的 v2 设计里，Celery 通过 chain 将工作流拆成可路由的阶段任务，经 Redis Broker 分发到不同能力池 Worker；每个 Worker 在本阶段完成后持久化状态并触发下一跳，最终形成跨节点接力执行。系统正确性由状态机和领域规则保障，可观测性由 Redis 快照与事件流补齐，可靠性由 ACK 重投、阶段重试和幂等策略共同实现。

---

## 10. 落地时建议补充到架构文档的两条约束

1. 在任务统一模板中显式加入“幂等检查 + 防重锁 + 阶段产物持久化”步骤
2. 明确 chain 参数传递策略：仅传轻量控制信息，重数据统一按 `job_id` 存取

这两条可以显著降低消息膨胀、重复执行脏写和状态漂移风险。

