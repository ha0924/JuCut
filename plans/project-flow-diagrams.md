# 爆款短剧剪辑广告Agent - 项目流程图

本文基于以下架构文档生成：
- [`plans/short_drama_agent_architecture.md`](plans/short_drama_agent_architecture.md)
- [`plans/extensible_project_architecture.md`](plans/extensible_project_architecture.md)
- [`plans/system-layered-architecture-detailed.md`](plans/system-layered-architecture-detailed.md)

---

## 1. 项目总体流程图

```mermaid
flowchart TD
    U[用户上传短剧视频] --> A1[接入层创建任务]
    A1 --> O1[编排层初始化任务状态]
    O1 --> M1[媒体预处理 提取音频与探测元数据]
    M1 --> S1[语音识别 ASR]
    S1 --> S2[字幕时间线生成 SubtitleTimeline]
    S2 --> B1[核心算法层语义分段]
    B1 --> B2[核心算法层情绪分析]
    B2 --> B3[核心算法层关键词与钩子识别]
    B3 --> B4[脚本生成 EditScript]
    B4 --> R1[渲染层按脚本剪辑]
    R1 --> R2[导出广告成片]
    R2 --> O2[编排层写入任务结果]
    O2 --> A2[接入层返回下载地址]
    A2 --> U2[用户查看成片与分析报告]
```

---

## 2. 分层调用流程图

```mermaid
flowchart LR
    subgraph L1[接入层 Access]
        I1[API WebUI Callback]
    end

    subgraph L2[应用编排层 Orchestration]
        O1[Job Orchestrator]
        O2[State Machine]
    end

    subgraph L3[领域服务层 Domain]
        D1[Media Processing]
        D2[Speech Subtitle]
        D3[Rendering]
    end

    subgraph L4[核心算法层 Core AI Brain]
        B1[Segment Engine]
        B2[Emotion Engine]
        B3[Keyword Hook Engine]
        B4[Script Composer]
    end

    subgraph L5[基础能力层 Infrastructure]
        F1[FFmpeg Adapter]
        F2[ASR Provider Adapter]
        F3[LLM Provider Adapter]
        F4[Storage Queue Config Adapter]
    end

    subgraph L6[数据可观测层 Data Observability]
        X1[Job DB]
        X2[Object Storage]
        X3[Logs Metrics Trace]
    end

    I1 --> O1
    O1 --> O2
    O1 --> D1
    O1 --> D2
    O1 --> B1
    B1 --> B2 --> B3 --> B4
    O1 --> D3

    D1 --> F1
    D2 --> F2
    B1 --> F3
    B2 --> F3
    B3 --> F3
    B4 --> F3
    D3 --> F1

    O1 --> X1
    D1 --> X2
    D2 --> X2
    D3 --> X2
    B4 --> X2

    O1 --> X3
    D1 --> X3
    D2 --> X3
    B1 --> X3
    D3 --> X3
```

---

## 3. 端到端时序流程图

```mermaid
sequenceDiagram
    participant U as 用户
    participant A as 接入层
    participant O as 编排层
    participant M as 媒体预处理域
    participant S as 语音字幕域
    participant B as 核心算法层
    participant R as 渲染域
    participant D as 数据层

    U->>A: 上传视频 创建任务
    A->>O: CreateJobCommand
    O->>D: 写入Job CREATED

    O->>M: extractAudio probeMedia
    M-->>O: AudioAsset MediaProfile
    O->>D: 更新Job MEDIA_PREPROCESSED

    O->>S: transcribe audio
    S-->>O: Transcript
    O->>S: buildSubtitle transcript
    S-->>O: SubtitleTimeline
    O->>D: 更新Job SUBTITLE_GENERATED

    O->>B: analyze SubtitleTimeline MediaProfile
    B-->>O: AnalysisReport EditScript
    O->>D: 更新Job SCRIPT_GENERATED

    O->>R: render video EditScript
    R-->>O: RenderedVideo RenderReport
    O->>D: 更新Job SUCCEEDED

    O-->>A: 返回结果与下载地址
    A-->>U: 展示成片与分析报告
```

---

## 4. 异步ASR回调流程图

```mermaid
flowchart TD
    O1[编排层提交ASR任务] --> P1[ASR Provider]
    P1 --> P2[返回 task_id 立即受理]
    P2 --> O2[编排层记录状态 ASR_PENDING]
    P1 --> C1[识别完成后回调接入层 Callback]
    C1 --> A1[接入层校验签名与任务ID]
    A1 --> O3[编排层接收异步结果]
    O3 --> S1[字幕域生成 SubtitleTimeline]
    S1 --> O4[进入后续剧情分析流程]
```

---

## 5. 核心算法内部流程图

```mermaid
flowchart TD
    I1[输入 SubtitleTimeline MediaProfile 业务目标] --> N1[文本清洗与对齐]
    N1 --> N2[语义分段 Segment]
    N2 --> N3[情绪曲线分析 Emotion]
    N3 --> N4[关键词与冲突点提取]
    N4 --> N5[钩子位识别 Hook Detector]
    N5 --> N6[候选片段打分 Rank]
    N6 --> N7[脚本组装 Script Composer]
    N7 --> O1[输出 EditScript AnalysisReport]
```

---

## 6. 失败恢复流程图

```mermaid
flowchart TD
    J1[任务执行中] --> C1{阶段成功}
    C1 -->|是| J2[推进到下一阶段]
    C1 -->|否| E1[记录错误码与上下文]
    E1 --> R1{可重试错误}
    R1 -->|是| R2[按重试策略重试]
    R2 --> R3{重试成功}
    R3 -->|是| J2
    R3 -->|否| F1[任务置为 FAILED]
    R1 -->|否| F1
    F1 --> N1[支持从最近检查点恢复]
```

---

## 7. 图示使用说明

- 图1用于对外展示产品全链路
- 图2用于工程团队进行分层边界评审
- 图3用于后端实现任务编排和接口编排
- 图4用于接入异步ASR供应商时的联调
- 图5用于核心算法团队拆解内部子模块
- 图6用于稳定性设计与运维预案

以上流程图可作为当前阶段统一架构图集，后续在语言选型阶段只需把实现技术映射到这些既定边界即可。