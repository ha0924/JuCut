# JuCut SSE 任务执行情况与前端流式响应设计文档

> 版本：v1.0  
> 状态：Draft for Review  
> 关联文档：[JuCut架构与技术选型文档.md](../plans/JuCut架构与技术选型文档.md), [state-machine-and-workflow.md](state-machine-and-workflow.md)  
> 目的：详细阐述 JuCut 在核心工作流执行过程中的状态同步机制，以及前后端如何基于 Server-Sent Events (SSE) 实现高可靠、低延迟的流式响应。

---

## 1. 核心工作流执行与状态同步机制

在 JuCut 的架构中，视频处理是一个典型的长耗时、多阶段异步任务（Audio -> ASR -> LLM Analyze -> Script -> Render）。为了让前端能够实时感知后端 Celery Worker 的执行进度，系统采用了**“数据库真相源 + Redis 快照/PubSub + SSE 推送”**的三位一体状态同步机制。

### 1.1 职责边界划分

| 组件 | 职责定义 | 可靠性保证 |
|---|---|---|
| **Celery Worker** | 执行实际任务，推进状态机。在每个阶段开始/进度更新/结束/失败时，触发状态同步。 | 失败重试（`max_retries=3`），保证任务必达终态。 |
| **PostgreSQL** | `jobs` 表作为全局状态机的唯一真相源（Truth Source），记录精确的 `status` 和 `progress_pct`。 | ACID 事务保证状态流转一致性。 |
| **Redis (Hash)** | 存储任务的实时状态快照 `job:snapshot:{job_id}`。 | 用于前端调用 `/api/jobs/{id}` 初始化查询，抵挡大量轮询查询。 |
| **Redis (Pub/Sub)** | 实时事件总线。频道 `job:events:{job_id}`，Worker 将增量更新发布于此。 | Fire-and-forget，主要用于降低 SSE 的投递延迟。 |
| **FastAPI (API 层)** | SSE 连接管理器。接收前端长连接，订阅 Redis Pub/Sub，并转换为 SSE 文本流推送。 | 异步协程维持万级并发连接；自动处理连接断开清理。 |

### 1.2 状态更新时序图

一个 Celery Task 执行期间的典型状态更新时序如下：

```mermaid
sequenceDiagram
    participant Worker as Celery Worker
    participant DB as PostgreSQL
    participant Redis as Redis (Hash + PubSub)
    participant API as FastAPI (SSE Endpoint)
    participant Client as Frontend (Vue3)

    Client->>API: 1. GET /api/jobs/{id} 获取快照
    API->>Redis: HGETALL job:snapshot:{id} (Miss 则查库)
    API-->>Client: 返回当前快照 (初始化 UI)
    
    Client->>API: 2. GET /api/jobs/{id}/events 建立 SSE
    API->>Redis: SUBSCRIBE job:events:{id}
    API-->>Client: 保持 HTTP 连接不断开

    Note over Worker: Worker 开始执行某阶段任务 (如 ASR)
    Worker->>DB: UPDATE jobs SET status='ASR_PROCESSING', progress_pct=30
    Worker->>Redis: HSET job:snapshot:{id} 同步快照
    Worker->>Redis: PUBLISH job:events:{id} {event: 'progress', status: '...'}
    
    Redis-->>API: 触发回调 (Receive Message)
    API-->>Client: 3. 发送 SSE: event: progress\ndata: {...}\n\n
    
    Note over Client: 页面根据 data.progress_pct 更新进度条
```

---

## 2. SSE 协议与事件模型设计

SSE (Server-Sent Events) 是一种基于 HTTP 的单向服务器推送技术。相比 WebSocket，SSE 协议更简单、原生支持断线重连，非常适合 JuCut 这种“客户端仅订阅状态，无需频繁上行发消息”的场景。

### 2.1 SSE 接口契约

- **Endpoint**: `GET /api/jobs/{job_id}/events`
- **Headers**:
  - `Content-Type: text/event-stream`
  - `Cache-Control: no-cache`
  - `Connection: keep-alive`
  - `X-Accel-Buffering: no` （重要：防止 Nginx 缓冲导致事件堆积）

### 2.2 事件类型 (Event Types)

我们将推送流拆分为 3 种语义明确的事件类型，前端分别监听不同的 event name。

#### 2.2.1 `progress` 事件（阶段与进度推进）
用于常规的状态机流转，以及某个长时间阶段（如渲染）内部的百分比更新。

```text
event: progress
data: {
  "job_id": "uuid",
  "status": "ASR_PROCESSING",
  "progress_pct": 30,
  "stage_label": "正在调用 360 智脑进行语音识别...",
  "timestamp": 1711234567
}
```

#### 2.2.2 `log` 事件（执行细节日志/非阻塞异常）
用于推送更细粒度的执行信息（如“正在下载字体”、“LLM重试第1次”），不影响主进度条，前端可展示在终端样式的折叠面板中。

```text
event: log
data: {
  "level": "INFO",  // 或 WARNING / ERROR
  "message": "FFmpeg 提取音频完成，耗时 2.3s",
  "timestamp": 1711234568
}
```

#### 2.2.3 `done` 事件（终态通知）
任务彻底结束（成功 `SUCCEEDED` 或彻底失败降级 `FAILED`）。前端收到此事件后应主动断开 SSE，并触发后续拉取操作。

```text
event: done
data: {
  "status": "SUCCEEDED",  // 或者是 FAILED
  "progress_pct": 100,
  "failure_reason": null, // 失败时为具体错误说明
  "timestamp": 1711234600
}
```

---

## 3. 前端流式响应消费与协同实现

前端需要健壮地处理 SSE 连接、断线重连、数据合并以及 UI 渲染。推荐采用 Vue 3 Composition API 封装专用的 `useJobSSE` hook。

### 3.1 核心挑战与解决策略

1. **错序与漏消息**：SSE 是 Pub/Sub 消费，可能因为瞬间断网错过某个事件。
   - **策略 [快照垫底]**：每次建立 SSE 之前（或重连后），前端必须先调用 `GET /api/jobs/{id}` 获取最新的全量快照，用快照初始化 Store，再接收后续增量。
2. **浏览器限制**：浏览器默认针对同一个域名最多建立 6 个 HTTP 并发连接（包含 SSE）。
   - **策略 [生命周期绑定]**：在 `onUnmounted` 或收到 `done` 事件时，必须显式调用 `eventSource.close()` 释放连接。如果在列表页（可能存在多个任务），建议只对处于视口内（IntersectionObserver）或高亮选中的任务建立 SSE，其余退化为低频长轮询。
3. **僵尸连接**：网络代理/网关默默切断连接但浏览器不知情。
   - **策略 [心跳保活]**：后端 API 层需每隔 15~30 秒发送一个空注释包（`: ping\n\n`）保持连接存活。

### 3.2 推荐前端状态机消费流程 (Vue3 Pinia 配合)

1. **进入任务页**：组件挂载 `onMounted`。
2. **拉取快照**：请求 API 取回当前 `status` 和 `progress_pct` 写入响应式状态。
3. **判断终态**：如果 `status` 已是 `SUCCEEDED` 或 `FAILED`，则跳过步骤 4，直接拉取结果。
4. **建立 SSE**：实例化 `new EventSource(url)`。
   - 监听 `.addEventListener('progress')` -> 更新进度条和阶段文案。
   - 监听 `.addEventListener('log')` -> 追加日志到终端面板（限制最大 100 条）。
   - 监听 `.addEventListener('done')` -> 关闭连接，置为终态，展示成功结果或失败红框。
5. **处理异常**：监听 `onerror`，判断 `eventSource.readyState`，若自动重连触发，重新执行步骤 2 拉取快照以防期间丢消息。
6. **离开任务页**：`onUnmounted` 中调用 `.close()`。

---

## 4. 后端 SSE 服务端实现建议 (FastAPI)

后端抛弃单纯轮询数据库的伪 SSE，应基于 Redis `aioredis` 的异步 Pub/Sub 实现真正的事件驱动：

```python
# 伪代码：FastAPI 中优雅实现 Pub/Sub 到 SSE 的桥接

from fastapi import APIRouter
from sse_starlette.sse import EventSourceResponse
import asyncio

@router.get("/{job_id}/events")
async def job_events(job_id: str):
    async def event_generator():
        # 1. 初始化 Redis 订阅
        redis_conn = await get_redis_connection()
        pubsub = redis_conn.pubsub()
        await pubsub.subscribe(f"job:events:{job_id}")
        
        try:
            while True:
                # 2. 等待事件，带超时避免无限阻塞
                message = await pubsub.get_message(ignore_subscribe_messages=True, timeout=15.0)
                
                if message is None:
                    # 3. 发送心跳注释，防止 Nginx/负载均衡断开空闲连接
                    yield {"event": "ping", "data": ""}
                    continue
                
                # 4. 解析并 yield 给 sse_starlette
                data_str = message["data"].decode('utf-8')
                event_data = json.loads(data_str)
                event_type = event_data.pop("event", "progress")
                
                yield {
                    "event": event_type,
                    "data": json.dumps(event_data, ensure_ascii=False)
                }
                
                # 5. 如果是终态，服务器主动切断
                if event_type == "done":
                    break
                    
        except asyncio.CancelledError:
            # 客户端主动断开连接
            pass
        finally:
            await pubsub.unsubscribe(f"job:events:{job_id}")

    return EventSourceResponse(event_generator())
```

### 4.1 Worker 层的发版封装

为了确保 Worker 层更新状态时的“库-缓存-事件”三者原子性，建议在 Layer4 领域层或独立的 `TaskStateService` 中封装统一方法：

```python
def advance_job_state(job_id: str, new_status: JobStatus, progress: int, label: str):
    # 1. Update PostgreSQL
    db.execute(...)
    db.commit()
    
    # 2. Update Redis Snapshot (Hash)
    redis.hset(snapshot_key, mapping={"status": new_status, "progress": progress})
    
    # 3. Publish to Pub/Sub
    event_payload = json.dumps({
        "event": "progress", "status": new_status, 
        "progress_pct": progress, "stage_label": label
    })
    redis.publish(events_key, event_payload)
```

## 5. 总结

全新的 SSE 架构将系统耦合度降低，提升了前端响应体验。  
- **解耦**：数据库回归低频高价值持久化角色，免去了前端万级轮询的 DB QPS 压力；
- **低延迟**：通过 Redis 事件总线，Worker 状态的任何变动，前端能在几毫秒内流式感知；
- **健壮性**：“快照 + SSE” 的模式保证了即便遭遇网络抖动或容器重启，页面刷新也能立刻恢复正确进度。
