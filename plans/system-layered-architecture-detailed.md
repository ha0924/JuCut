# 爆款短剧剪辑广告Agent - 系统分层与模块边界详细设计

## 1. 设计目标与边界

本设计聚焦于以下目标：
- 明确系统分层
- 明确模块职责
- 明确模块输入输出
- 明确模块间调用关系
- 为后续语言选型预留技术中立边界

本设计暂不做语言定稿，不绑定 Python、Go、Java 任一实现，只定义可落地的架构契约。

---

## 2. 总体分层架构

建议采用 6 层架构：

1. 接入层 Access Layer
2. 应用编排层 Application Orchestration Layer
3. 领域服务层 Domain Service Layer
4. 核心算法层 Core AI Brain Layer
5. 基础能力层 Infrastructure Capability Layer
6. 数据与可观测层 Data and Observability Layer

### 2.1 分层关系图

```mermaid
graph TD
    User[运营人员] --> Access[接入层 API WebUI 回调]
    Access --> App[应用编排层 任务编排与状态流转]
    App --> Domain[领域服务层 预处理 字幕 渲染]
    App --> Brain[核心算法层 剧情分析与脚本生成]
    Domain --> Infra[基础能力层 FFmpeg ASR 存储 消息]
    Brain --> Infra
    App --> Data[数据与可观测层 DB 对象存储 指标 日志]
    Domain --> Data
    Brain --> Data
```

---

## 3. 分层详细定义

## 3.1 接入层 Access Layer

### 职责
- 对外提供统一入口
- 接收视频上传、任务创建、任务查询、结果下载
- 接收第三方回调（如ASR异步结果）

### 模块
- API Gateway
- WebUI Backend Adapter
- Callback Receiver

### 输入
- 用户上传请求
- 用户任务参数（目标时长、广告风格、输出格式）

### 输出
- 标准化任务创建命令 `CreateJobCommand`
- 标准化查询命令 `GetJobStatusQuery`

### 关键边界
- 不包含业务逻辑
- 不直连算法细节
- 只做鉴权、限流、参数校验、协议转换

---

## 3.2 应用编排层 Application Orchestration Layer

### 职责
- 串联完整流程
- 管理任务状态机
- 管理重试、超时、幂等
- 编排同步与异步任务

### 模块
- Job Orchestrator
- Workflow Engine Adapter
- State Machine Manager
- Retry Policy Manager

### 输入
- `CreateJobCommand`
- 子任务执行结果事件

### 输出
- 调用领域服务层任务
- 发布领域事件 `JobStageChanged`
- 统一状态 `JobStatus`

### 调用关系
- 上游接入层
- 下游领域服务层与核心算法层
- 旁路基础能力层消息系统与任务队列

### 状态机建议
- CREATED
- MEDIA_PREPROCESSED
- ASR_COMPLETED
- SUBTITLE_GENERATED
- ANALYSIS_COMPLETED
- SCRIPT_GENERATED
- VIDEO_RENDERING
- SUCCEEDED
- FAILED

---

## 3.3 领域服务层 Domain Service Layer

该层承接“非核心算法”的可替换业务能力，强调可插拔。

### 子域A 媒体预处理域 Media Processing Domain

#### 职责
- 视频元信息探测
- 音频提取
- 可选降噪、响度归一化

#### 输入
- 原始视频URI
- 预处理参数（采样率、声道、音频编码）

#### 输出
- 标准音频URI
- 媒体元信息对象 `MediaProfile`

#### 接口契约
- `extractAudio(inputVideo, audioSpec) -> AudioAsset`
- `probeMedia(inputVideo) -> MediaProfile`

### 子域B 语音与字幕域 Speech and Subtitle Domain

#### 职责
- 调用ASR服务
- 将识别结果转为标准字幕对象
- 输出多种字幕格式

#### 输入
- 音频URI
- ASR策略参数（语言、分段策略、时间戳精度）

#### 输出
- 标准转写对象 `Transcript`
- 标准字幕对象 `SubtitleTimeline`
- 字幕文件URI（srt、vtt）

#### 接口契约
- `transcribe(audio, asrPolicy) -> Transcript`
- `buildSubtitle(transcript, formatPolicy) -> SubtitleTimeline`

### 子域C 渲染与导出域 Rendering Domain

#### 职责
- 接收结构化剪辑脚本
- 按时间线执行切割、拼接、叠字、转场
- 导出目标视频规格

#### 输入
- 原视频URI
- 剪辑脚本 `EditScript`
- 导出参数（分辨率、码率、封面、logo）

#### 输出
- 最终视频URI
- 渲染报告 `RenderReport`

#### 接口契约
- `render(video, editScript, exportSpec) -> RenderedVideo`

---

## 3.4 核心算法层 Core AI Brain Layer

该层是核心竞争力，必须独立边界。

### 职责
- 语义分段
- 情绪曲线建模
- 关键词与冲突点提取
- 广告钩子位识别
- 结构化剪辑脚本生成

### 输入
- `SubtitleTimeline`
- `MediaProfile`
- 广告目标参数（目标人群、目标时长、风格模板）

### 输出
- 标准化脚本 `EditScript`
- 分析解释对象 `AnalysisReport`

### 内部子模块
- Segment Engine
- Emotion Engine
- Keyword Engine
- Hook Detector
- Script Composer
- Score and Rank Engine

### 关键边界
- 不直接操作FFmpeg
- 不依赖具体ASR供应商SDK
- 只消费标准化输入，输出标准化脚本

---

## 3.5 基础能力层 Infrastructure Capability Layer

### 职责
- 封装外部依赖
- 提供可替换基础服务能力

### 组件
- Media Engine Adapter（FFmpeg）
- ASR Provider Adapter
- LLM Provider Adapter
- Object Storage Adapter
- Queue and Event Adapter
- Config and Secret Adapter

### 输入输出特点
- 输入是上层标准请求对象
- 输出是上层可理解的标准响应对象
- 屏蔽第三方SDK差异

---

## 3.6 数据与可观测层 Data and Observability Layer

### 职责
- 保存业务状态
- 管理媒体与中间产物
- 记录可观测数据

### 数据类别
- 业务库：任务、阶段状态、配置快照
- 对象存储：原视频、音频、字幕、脚本、成片
- 日志：结构化日志
- 指标：任务耗时、失败率、重试次数、模型质量评分
- 追踪：跨模块调用链路Trace

---

## 4. 关键模块边界清单

## 4.1 编排层与核心算法层边界

- 编排层只关心流程状态，不关心算法细节
- 核心算法层只关心输入语义与输出脚本，不关心任务队列实现

## 4.2 核心算法层与渲染层边界

- 核心算法层输出 `EditScript`
- 渲染层只解释 `EditScript`，不反向修改算法策略

## 4.3 语音字幕域与核心算法层边界

- 语音字幕域只保证字幕准确与时间对齐
- 核心算法层对字幕进行剧情理解

---

## 5. 端到端调用关系

```mermaid
sequenceDiagram
    participant U as User
    participant A as Access
    participant O as Orchestrator
    participant M as MediaDomain
    participant S as SpeechSubtitleDomain
    participant B as CoreAIBrain
    participant R as RenderingDomain
    participant D as DataLayer

    U->>A: 上传视频并创建任务
    A->>O: CreateJobCommand
    O->>M: 媒体预处理
    M-->>O: AudioAsset MediaProfile
    O->>S: 语音识别与字幕生成
    S-->>O: Transcript SubtitleTimeline
    O->>B: 剧情分析与脚本生成
    B-->>O: EditScript AnalysisReport
    O->>R: 渲染导出
    R-->>O: RenderedVideo RenderReport
    O->>D: 写入任务结果与产物索引
    O-->>A: 任务成功状态
    A-->>U: 返回下载地址与分析摘要
```

---

## 6. 输入输出契约建议

为了保证后续语言可替换，建议提前固化三个核心契约。

### 契约一 `SubtitleTimeline`
- segments: start_time, end_time, text, speaker, confidence
- metadata: language, asr_provider, created_at

### 契约二 `EditScript`
- global: ad_theme, target_duration, pacing_style
- clips: clip_id, src_start, src_end, purpose, emotion, priority
- render_ops: subtitle_style, transition, bgm, logo

### 契约三 `JobStatus`
- job_id, current_stage, progress, error_code, retry_count

---

## 7. 扩展性机制设计

## 7.1 插件式扩展点
- ASR Provider Plugin
- LLM Provider Plugin
- Analyzer Strategy Plugin
- Render Effect Plugin

## 7.2 版本化机制
- Prompt版本化
- 脚本协议版本化 `EditScript v1 v2`
- 分析策略版本化 `AnalyzerStrategy vA vB`

## 7.3 灰度机制
- 按任务ID灰度策略
- 按剧种灰度策略
- 按渠道灰度策略

---

## 8. 非功能设计约束

- 幂等：重复提交任务可安全重放
- 可恢复：任务在任何阶段失败可从最近检查点恢复
- 可观测：每个阶段必须具备日志、指标、追踪
- 可替换：任一外部供应商替换不影响上层业务接口
- 可审计：关键算法输出保留解释依据

---

## 9. 与现有两份文档的关系

- [`plans/short_drama_agent_architecture.md`](plans/short_drama_agent_architecture.md) 负责描述总体业务链路与技术方向
- [`plans/extensible_project_architecture.md`](plans/extensible_project_architecture.md) 负责强调核心算法层扩展性
- 本文档在两者基础上进一步完成了“系统分层、模块职责、输入输出、调用关系”的工程级细化，适合作为下一步语言选型前的主架构蓝图

---

## 10. 下一阶段建议

下一阶段再做语言选型时，只需要在不改变本架构契约的前提下，为每一层分配实现语言与框架，并进行分阶段落地。