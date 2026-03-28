# 短剧广告剪辑 Agent — 项目架构总览文档

> **版本**: v1.2 | **日期**: 2026-03-25 | **状态**: 待 Review
>
> 本文档整合自 `/Users/hean/plans` 目录下所有设计文档，作为项目开发的统一参考基准。
> 读完后请直接在文档上批注或告知需要调整的地方。

---

## 目录

1. [项目概述](#1-项目概述)
2. [技术栈](#2-技术栈)
3. [系统架构：6层分层设计](#3-系统架构6层分层设计)
4. [后端目录结构](#4-后端目录结构)
5. [前端目录结构](#5-前端目录结构)
6. [核心流程：任务状态机](#6-核心流程任务状态机)
7. [API 接口契约](#7-api-接口契约)
8. [核心数据契约](#8-核心数据契约)
9. [数据库设计](#9-数据库设计)
10. [关键设计决策说明](#10-关键设计决策说明)
11. [MVP 边界与扩展路径](#11-mvp-边界与扩展路径)

---

## 1. 项目概述

### 1.1 是什么

**爆款短剧剪辑广告 Agent**：输入一段原始短剧视频，自动输出可投放的广告成片。

### 1.2 业务链路

```
原始短剧视频
    ↓
① 音频提取（FFmpeg）
   → 输出：audio.wav / audio.mp3
    ↓
② 音频转带时间码字幕（ASR via LLM API）
   → 调用 OpenAI Whisper API（或兼容接口）
   → 输出：subtitle.srt（带精确时间戳）
   → 同步入库：subtitles 表
    ↓
③ 字幕交给 LLM 进行剧情分析 + 生成剪辑脚本
   → 输入：SRT 字幕全文（含时间码）
   → LLM 分析：语义分段、情感、钩子位识别
   → LLM 输出：结构化剪辑脚本 JSON（格式与 MoviePy 2.x API 完全对齐）
   → 同步入库：scene_clips、ad_scripts、ad_script_segments
    ↓
④ 基于剪辑脚本 + 源视频，MoviePy 2.x 执行剪辑
   → MoviePyRenderer 解析 EditScript JSON，驱动 MoviePy 截取/拼接/叠字幕/转场/混音
   → 输出：广告成片 output.mp4
    ↓
输出：成片视频 + 剪辑脚本 JSON + 字幕文件
```

### 1.3 核心竞争力定位

| 模块 | 竞争力 | 可替换性 |
|---|---|---|
| **LLM 剧情分析 + 脚本生成** | ⭐ 核心竞争力 | 独立边界，持续迭代 Prompt |
| FFmpeg 音频提取 | 工程基础设施 | 高 |
| ASR（Whisper API） | 工程基础设施 | 高（可换本地 faster-whisper 或其他云 ASR） |
| MoviePy 2.x 剪辑渲染 | 工程基础设施 | 中（`IVideoRenderer` 接口隔离，可替换为纯 FFmpeg 实现） |
| 存储/数据库 | 工程基础设施 | 高 |

---

## 2. 技术栈

### 2.1 后端

| 类别 | 选型 | 版本 | 说明 |
|---|---|---|---|
| 编程语言 | **Python** | 3.10+ | 与 AI/ML 生态同栈 |
| Web 框架 | **FastAPI** | 0.111+ | 异步高性能，自动生成 Swagger |
| 数据库 | **PostgreSQL** | 15+ | MVP 直接使用，无内存字典过渡 |
| ORM | **SQLAlchemy 2.x** | 2.0+ | 异步 ORM，配合 asyncpg |
| DB 驱动 | **asyncpg** | - | 异步 PostgreSQL 驱动 |
| 数据库迁移 | **Alembic** | - | 版本化管理 Schema 变更 |
| LLM 路由 | **LiteLLM** | 1.38+ | 统一路由，一行切换模型 |
| 音频提取 | **FFmpeg** + ffmpeg-python | - | 仅用于视频→音频提取（步骤①） |
| ASR | **OpenAI Whisper API** | - | 调用 `/v1/audio/transcriptions`，返回带时间戳 SRT（步骤②）；接口抽象，可替换 |
| 剪辑渲染 | **MoviePy 2.x** | 2.0+ | 步骤④；`MoviePyRenderer` 实现 `IVideoRenderer` 接口；LLM 输出的 EditScript JSON 格式与 MoviePy 2.x API 完全对齐 |
| 数据校验 | **Pydantic v2** | 2.7+ | 请求/响应/LLM 输出结构化 |
| 配置管理 | **pydantic-settings** | - | .env 文件管理 |
| 任务执行 | **BackgroundTasks** | 内置 | MVP 阶段；后续可升级 Celery |
| 日志 | **Python logging** | 标准库 | 结构化日志 |

### 2.2 前端

| 类别 | 选型 | 版本 | 说明 |
|---|---|---|---|
| 框架 | **Vue 3** | 3.4+ | 中文社区友好，学习曲线平缓 |
| 构建工具 | **Vite** | 5+ | 快速热更新 |
| UI 组件库 | **Element Plus** | 最新 | 上传/进度/表格开箱即用 |
| 状态管理 | **Pinia** | 2+ | Vue 3 官方推荐 |
| 路由 | **Vue Router** | 4+ | - |
| HTTP 客户端 | **Axios** | 1.7+ | 拦截器、上传进度支持 |
| 进度推送 | **SSE**（Server-Sent Events） | - | `GET /api/jobs/{id}/events`，后端 `StreamingResponse` 推送；无需第三方库 |

### 2.3 基础设施

| 类别 | 选型 | 说明 |
|---|---|---|
| 数据库 | PostgreSQL 15 | 本地 Docker 或托管服务 |
| 文件存储 | 本地文件系统 | MVP；后续接 OSS/S3 |
| 容器化 | Docker + docker-compose | 本地开发环境 |
| 环境管理 | .env 文件 | 敏感配置不入代码库 |

---

## 3. 系统架构：6层分层设计

```
┌─────────────────────────────────────────────────────────┐
│  Layer 1 · 接入层 Access Layer                           │
│  api/routers/  ← HTTP 接入、参数校验、文件上传            │
└────────────────────────┬────────────────────────────────┘
                         │ CreateJobCommand
┌────────────────────────▼────────────────────────────────┐
│  Layer 2 · 应用编排层 Orchestration Layer                │
│  orchestration/  ← 状态机驱动、异步流水线、重试策略        │
└──────┬────────────────────────────┬──────────────────────┘
       │                            │
┌──────▼──────────────┐   ┌─────────▼──────────────────────┐
│  Layer 3 · 领域服务  │   │  Layer 4 · 核心算法层           │
│  Domain Services    │   │  Core AI Brain ⭐               │
│  domain/            │   │  ai/                           │
│  ├ job_service      │   │  ├ llm_client (LiteLLM)        │
│  └ result_service   │   │  ├ video_analyzer              │
└──────┬──────────────┘   │  └ script_generator            │
       │                  └─────────┬──────────────────────┘
┌──────▼──────────────────────────▼─┐
│  Layer 5 · 基础能力层 Infrastructure│
│  services/                        │
│  ├ media/ffmpeg_service           │  ← 步骤①：视频→音频
│  ├ asr/asr_service                │  ← 步骤②：音频→字幕（Whisper API）
│  ├ subtitle/subtitle_service      │  ← 字幕解析/入库
│  ├ renderer/video_renderer        │  ← 步骤④：脚本→成片（MoviePy 2.x 实现）
│  └ storage/local_storage          │
└─────────────────────┬─────────────┘
                      │
┌─────────────────────▼─────────────┐
│  Layer 6 · 数据层 Data Layer       │
│  db/ (SQLAlchemy + PostgreSQL)    │
│  models/ (Pydantic Schemas)       │
└───────────────────────────────────┘
```

### 3.1 各层职责

| 层 | 目录 | 职责 | 关键边界 |
|---|---|---|---|
| **接入层** | `api/routers/` | HTTP 接入，参数校验，文件上传 | 不含业务逻辑 |
| **编排层** | `orchestration/` | 状态机推进，异步流水线，重试 | 只关心流程，不关心算法 |
| **领域层** | `domain/` | Job/Result 业务操作，状态机规则 | 不直接调 FFmpeg/LLM |
| **AI Brain** | `ai/` | LLM 调用（字幕分析+脚本生成） | 不依赖具体 ASR/存储/剪辑库实现 |
| **基础设施** | `services/` | FFmpeg提音、ASR转写、字幕解析、视频渲染（接口层） | 外部依赖可替换封装 |
| **数据层** | `db/` + `schemas/` | PostgreSQL 读写，Schema 定义 | 仓库模式，业务层不直接写 SQL |

---

## 4. 后端目录结构

```
backend/
├── requirements.txt
├── alembic.ini                      # 数据库迁移配置
├── config.py                        # pydantic-settings，读取 .env
├── main.py                          # FastAPI app，注册路由，lifespan
│
├── api/                             # ── Layer 1: 接入层 ──────────────
│   ├── __init__.py
│   ├── deps.py                      # 依赖注入（DB session, 当前用户等）
│   └── routers/
│       ├── __init__.py
│       ├── jobs.py                  # POST/GET /api/jobs, GET /api/jobs/{id}/result
│       └── files.py                 # GET /api/files/{job_id}/{filename}
│
├── orchestration/                   # ── Layer 2: 编排层 ──────────────
│   ├── __init__.py
│   └── job_orchestrator.py          # 异步流水线驱动器，逐阶段推进状态机
│
├── domain/                          # ── Layer 3: 领域层 ──────────────
│   ├── __init__.py
│   ├── job_service.py               # Job CRUD + 状态机推进
│   └── result_service.py            # 结果组装 + Schema 转换
│
├── ai/                              # ── Layer 4: Core AI Brain ───────
│   ├── __init__.py
│   ├── llm_client.py                # LiteLLM 统一封装（provider 无关）
│   ├── video_analyzer.py            # 场景/情感/钩子分析 Prompt
│   └── script_generator.py         # 广告脚本生成 Prompt
│
├── services/                        # ── Layer 5: 基础设施层 ──────────
│   ├── media/
│   │   ├── __init__.py
│   │   └── ffmpeg_service.py        # 步骤①：视频→音频（wav/mp3）
│   ├── asr/
│   │   ├── __init__.py
│   │   ├── asr_interface.py         # 抽象接口 IAsrService（可替换）
│   │   └── whisper_asr_service.py   # 步骤②：调用 OpenAI Whisper API → 带时间戳 SRT
│   ├── subtitle/
│   │   ├── __init__.py
│   │   └── subtitle_service.py      # SRT 解析 → Subtitle 对象 → 入库
│   ├── renderer/
│   │   ├── __init__.py
│   │   ├── renderer_interface.py    # 抽象接口 IVideoRenderer（MoviePy 2.x 实现）
│   │   └── moviepy_renderer.py      # MoviePy 2.x 实现，解析 EditScript JSON 驱动渲染
│   └── storage/
│       ├── __init__.py
│       └── local_storage.py         # 本地文件系统存储
│
├── db/                              # ── Layer 6: 数据层 ──────────────
│   ├── __init__.py
│   ├── base.py                      # SQLAlchemy Base，engine，session
│   ├── models/                      # ORM 模型（对应 9 张 PG 表）
│   │   ├── __init__.py
│   │   ├── job.py                   # Job ORM + JobStatus Enum
│   │   ├── job_file.py              # JobFile ORM
│   │   ├── scene_clip.py            # SceneClip ORM
│   │   ├── subtitle.py              # Subtitle ORM
│   │   ├── ad_script.py             # AdScript + AdScriptSegment ORM
│   │   ├── llm_call_log.py          # LlmCallLog ORM
│   │   ├── render_task.py           # RenderTask ORM
│   │   └── user.py                  # User ORM（预留）
│   └── repositories/                # 仓库模式（隔离 SQL 与业务）
│       ├── __init__.py
│       ├── job_repo.py
│       ├── scene_clip_repo.py
│       ├── subtitle_repo.py
│       ├── ad_script_repo.py
│       ├── llm_log_repo.py
│       └── render_task_repo.py
│
├── migrations/                      # Alembic 迁移文件
│   ├── env.py
│   └── versions/
│       └── 001_initial_schema.py
│
├── schemas/                         # Pydantic 请求/响应 Schema
│   ├── __init__.py
│   ├── job.py                       # JobCreate, JobOut, JobListOut
│   ├── result.py                    # JobResultOut, SceneClipOut
│   └── common.py                    # 分页、通用响应
│
└── utils/
    ├── __init__.py
    ├── logger.py
    └── file_utils.py
```

---

## 5. 前端目录结构

```
frontend/
├── package.json
├── vite.config.js                   # Vite 配置 + /api 代理到后端 8000
├── index.html
├── .env                             # VITE_API_BASE_URL=http://localhost:8000
├── .env.production
│
└── src/
    ├── main.js                      # 引导：Vue + Pinia + Element Plus（中文）
    ├── App.vue                      # Header 导航 + router-view
    │
    ├── api/
    │   ├── client.js                # Axios 实例，统一错误处理
    │   ├── jobs.js                  # uploadJob / fetchJob / fetchResult / fetchJobs
    │   └── files.js                 # fileUrl(jobId, filename) 工具函数
    │
    ├── stores/
    │   ├── jobs.js                  # Pinia：任务列表状态管理
    │   └── ui.js                    # Pinia：全局 loading / 通知状态
    │
    ├── router/
    │   └── index.js                 # 路由：/ | /jobs | /jobs/:id
    │
    ├── composables/
    │   └── useJobSSE.js             # SSE 连接管理：建立/关闭/重连，解析 progress/log/done 事件
    │
    ├── views/
    │   ├── UploadView.vue           # 上传视频 → POST /api/jobs → 跳转详情
    │   ├── JobListView.vue          # 任务列表（状态徽章 + 创建时间）
    │   └── JobDetailView.vue        # 任务详情（SSE 实时进度 + 结果展示）
    │
    ├── components/
    │   ├── JobStatusBadge.vue       # el-tag 颜色映射状态
    │   ├── VideoUploader.vue        # el-upload 拖拽上传 + 进度条
    │   ├── ProgressStepper.vue      # el-steps 流水线阶段进度
    │   ├── ScriptPanel.vue          # 广告脚本文本 + 一键复制
    │   └── ClipList.vue             # 精选片段网格卡片（含视频播放）
    │
    └── assets/styles/
        └── main.css
```

### 5.1 前端页面流程

```
打开页面
  └─→ UploadView（上传视频 + 可选参数）
        └─→ POST /api/jobs → 创建成功，返回 job_id
              └─→ 跳转 JobDetailView
                    └─→ useJobSSE(job_id) 建立 SSE 连接
                         GET /api/jobs/{id}/events（长连接）
                              │
                              ├─→ event: progress → 更新 ProgressStepper + progress_pct
                              ├─→ event: log      → 追加实时日志行（可选展示）
                              └─→ event: done
                                    ├─→ [SUCCEEDED] 关闭 SSE → 加载结果
                                    │     └─→ 展示 ScriptPanel + ClipList
                                    └─→ [FAILED]   关闭 SSE → 展示错误信息
```

---

## 6. 核心流程：任务状态机

### 6.1 状态转换图

```
                    ┌──────────────────────────────────────────┐
                    │              任意阶段可转 FAILED           │
                    └──────────────────────────────────────────┘
                                        ↓
CREATED ──→ AUDIO_EXTRACTING ──→ ASR_PROCESSING ──→ ANALYZING ──→ SCRIPT_GENERATING ──→ RENDERING ──→ SUCCEEDED
```

> 说明：ASR_PROCESSING 阶段同时完成「音频转文字」和「字幕时间线入库」两件事，无需单独的 SUBTITLE_GENERATING 状态。

### 6.2 各阶段说明

| 状态 | 阶段描述 | 执行服务 | 数据库写入 |
|---|---|---|---|
| `CREATED` | 任务已创建，等待启动 | - | INSERT jobs |
| `AUDIO_EXTRACTING` | FFmpeg 提取音频 | ffmpeg_service | INSERT job_files(SOURCE_VIDEO, EXTRACTED_AUDIO) |
| `ASR_PROCESSING` | 调用 Whisper API 生成带时间码 SRT，解析入库 | whisper_asr_service + subtitle_service | INSERT job_files(SUBTITLE_SRT) + BULK INSERT subtitles |
| `ANALYZING` | LLM 读取完整 SRT 做剧情分析（场景/情感/钩子识别） | video_analyzer (ai/) | BULK INSERT scene_clips + INSERT llm_call_logs |
| `SCRIPT_GENERATING` | LLM 基于分析结果生成结构化剪辑脚本 JSON | script_generator (ai/) | INSERT ad_scripts + ad_script_segments + llm_call_logs |
| `RENDERING` | MoviePy 2.x 渲染引擎读取 EditScript JSON + 源视频执行剪辑 | moviepy_renderer | INSERT render_tasks → UPDATE progress |
| `SUCCEEDED` | 全链路完成 | - | INSERT job_files(OUTPUT_VIDEO) |
| `FAILED` | 任意阶段失败 | - | UPDATE jobs.failure_reason / failure_step |

---

## 7. API 接口契约

### 7.1 端点总览

| 方法 | 路径 | 描述 |
|---|---|---|
| `POST` | `/api/jobs` | 上传视频，创建并启动任务 |
| `GET` | `/api/jobs` | 获取任务列表 |
| `GET` | `/api/jobs/{job_id}` | 查询任务当前状态快照（任务列表页使用） |
| `GET` | `/api/jobs/{job_id}/events` | **SSE 进度流**，任务详情页长连接订阅 |
| `GET` | `/api/jobs/{job_id}/result` | 获取任务结果（SUCCEEDED 后调用） |
| `GET` | `/api/files/{job_id}/{filename}` | 下载任务相关文件 |
| `GET` | `/health` | 健康检查 |

### 7.2 创建任务

```
POST /api/jobs
Content-Type: multipart/form-data

Body:
  file                File      必填，视频文件（mp4/mov/avi）
  target_duration     int       可选，目标时长（秒），默认 30，范围 5-300
  ad_tone             string    可选，广告风格（emotional/humor/epic），默认 emotional

Response 202:
{
  "id": "550e8400-e29b-41d4-a716-446655440000",
  "original_filename": "drama.mp4",
  "status": "CREATED",
  "progress_pct": 0,
  "created_at": "2026-03-25T10:00:00Z",
  "updated_at": "2026-03-25T10:00:00Z"
}
```

### 7.3 查询任务状态快照

```
GET /api/jobs/{job_id}
用途：任务列表页展示状态，或页面首次加载时初始化状态。
     进度订阅请使用 /events SSE 接口。

Response 200:
{
  "id": "550e8400...",
  "original_filename": "drama.mp4",
  "status": "ANALYZING",          // 当前状态
  "progress_pct": 55,             // 0-100
  "failure_reason": null,
  "created_at": "...",
  "updated_at": "..."
}
```

### 7.4 SSE 进度流（核心推送接口）

```
GET /api/jobs/{job_id}/events
Accept: text/event-stream
Connection: keep-alive

后端：FastAPI StreamingResponse，async generator 持续 yield 事件
前端：原生 EventSource API，无需第三方库

─── 事件类型 ─────────────────────────────────────────────────

event: progress          ← 阶段/进度更新（每个阶段推送多次）
data: {
  "status": "ANALYZING",
  "progress_pct": 55,
  "stage_label": "AI 剧情分析中..."
}

event: log               ← 实时日志行（可选，前端可展示/忽略）
data: {
  "level": "INFO",
  "message": "已识别场景片段 12/30"
}

event: done              ← 终态通知，前端收到后立即关闭连接
data: {
  "status": "SUCCEEDED"  // 或 "FAILED"
  "failure_reason": null // FAILED 时有值
}

─── 推送频率 ─────────────────────────────────────────────────

阶段              推送间隔
AUDIO_EXTRACTING  1s（FFmpeg 进度变化快）
ASR_PROCESSING    2s（Whisper API 等待中）
ANALYZING         2s（LLM 流式输出期间）
SCRIPT_GENERATING 2s
RENDERING         1s（剪辑进度变化快）
```

### 7.4 获取任务结果

```
GET /api/jobs/{job_id}/result
（仅 status = SUCCEEDED 时返回 200，否则 409）

Response 200:
{
  "job_id": "550e8400...",
  "script": "【开场钩子】他以为自己赢了...",   // 广告脚本文案
  "final_video_url": "/api/files/550e8400.../output.mp4",
  "scenes": [
    {
      "index": 0,
      "start_ms": 75200,
      "end_ms": 78500,
      "emotion": "CONFLICT",
      "description": "男主质问女主",
      "clip_url": "/api/files/550e8400.../clip_000.mp4"
    }
  ],
  "subtitles": [
    { "start_ms": 75200, "end_ms": 76000, "text": "你以为你真的能赢我吗？" }
  ]
}
```

---

## 8. 核心数据契约

系统内部模块间通过以下三个标准化对象通信：

### 8.1 SubtitleTimeline（字幕时间线）

由 Whisper API 返回的 SRT 解析后得到，是步骤②→③的核心传递对象。

```json
{
  "segments": [
    {
      "start_ms": 75200,
      "end_ms": 76000,
      "text": "你以为你真的能赢我吗？",
      "speaker": null,
      "confidence": null
    }
  ],
  "metadata": {
    "language": "zh",
    "asr_provider": "openai_whisper",
    "srt_file_path": "storage/{job_id}/subtitle.srt",
    "created_at": "2026-03-25T10:01:00Z"
  }
}
```

> **注意**：Whisper API 的 `verbose_json` 格式可直接返回 `words` 级别时间戳，精度高于 SRT。实现时优先使用 `response_format=verbose_json`，再转换为内部 SubtitleTimeline 格式。

### 8.2 EditScript（剪辑脚本）

LLM 在步骤③输出、`MoviePyRenderer` 在步骤④消费的核心契约。
**格式与 MoviePy 2.x API 完全对齐**，字段名直接对应 MoviePy 参数，渲染层可零转换解析驱动。

> 时间字段统一使用**毫秒（ms）**，渲染层在调用 MoviePy API 前除以 1000 转为秒。

```json
{
  "meta": {
    "job_id": "550e8400-e29b-41d4-a716-446655440000",
    "ad_theme": "霸总复仇高能混剪",
    "moviepy_version": ">=2.0.0"
  },
  "global": {
    "output_path": "storage/{job_id}/output.mp4",
    "resolution": [1080, 1920],
    "fps": 30,
    "codec": "libx264",
    "bitrate": "5000k",
    "audio_codec": "aac",
    "audio_bitrate": "192k",
    "audio_fps": 44100,
    "preset": "medium",
    "pixel_format": "yuv420p",
    "threads": 4,
    "ffmpeg_params": ["-crf", "23"],
    "logger": null
  },
  "background_music": {
    "src": null,
    "t_start_ms": 0,
    "t_end_ms": null,
    "volume": 0.3,
    "loop": true,
    "effects": [
      { "type": "AudioFadeIn",  "duration": 2.0 },
      { "type": "AudioFadeOut", "duration": 3.0 }
    ]
  },
  "clips": [
    {
      "clip_id": 1,
      "purpose": "HOOK",
      "emotion": "CONFLICT",
      "src": "storage/{job_id}/{original_filename}.mp4",
      "t_start_ms": 75200,
      "t_end_ms": 78500,
      "volume": 1.0,
      "effects": [
        { "type": "FadeIn",  "duration": 0.5 },
        { "type": "FadeOut", "duration": 0.3 }
      ],
      "transition": {
        "type": "crossfade",
        "duration": 0.5
      },
      "subtitles": [
        {
          "text": "你以为你真的能赢我吗？",
          "font": "assets/fonts/NotoSansSC-Bold.ttf",
          "font_size": 48,
          "color": "white",
          "bg_color": null,
          "stroke_color": "black",
          "stroke_width": 2,
          "text_align": "center",
          "method": "caption",
          "size": [900, null],
          "position": ["center", 0.85],
          "position_relative": true,
          "t_start_ms": 0,
          "t_end_ms": 3300,
          "effects": [
            { "type": "FadeIn",  "duration": 0.3 },
            { "type": "FadeOut", "duration": 0.3 }
          ]
        }
      ]
    },
    {
      "clip_id": 2,
      "purpose": "CTA",
      "emotion": "DRAMATIC",
      "src": "storage/{job_id}/{original_filename}.mp4",
      "t_start_ms": 182000,
      "t_end_ms": 187000,
      "volume": 1.0,
      "effects": [
        { "type": "FadeIn",  "duration": 0.5 },
        { "type": "FadeOut", "duration": 1.0 }
      ],
      "transition": {
        "type": "fade",
        "duration": 1.0
      },
      "subtitles": [
        {
          "text": "一切，从这里开始改变",
          "font": "assets/fonts/NotoSansSC-Bold.ttf",
          "font_size": 48,
          "color": "white",
          "bg_color": null,
          "stroke_color": "black",
          "stroke_width": 2,
          "text_align": "center",
          "method": "caption",
          "size": [900, null],
          "position": ["center", 0.85],
          "position_relative": true,
          "t_start_ms": 0,
          "t_end_ms": 5000,
          "effects": [
            { "type": "FadeIn",  "duration": 0.3 },
            { "type": "FadeOut", "duration": 0.5 }
          ]
        }
      ]
    }
  ]
}
```

**字段与 MoviePy 2.x 参数对照表：**

| JSON 字段 | MoviePy 2.x 调用 | 说明 |
|---|---|---|
| `global.resolution` | `Resize((W, H))` effect | 输出分辨率 `[W, H]` |
| `global.fps` | `write_videofile(fps=)` | 帧率 |
| `global.codec` | `write_videofile(codec=)` | 视频编码 |
| `global.preset` | `write_videofile(preset=)` | x264 编码速度预设 |
| `global.pixel_format` | `write_videofile(pixel_format=)` | 推荐 `yuv420p` 保证兼容性 |
| `clips[].src` | `VideoFileClip(src)` | 源视频路径 |
| `clips[].t_start_ms` | `subclipped(t_start_ms/1000)` | 截取起始（毫秒转秒） |
| `clips[].t_end_ms` | `subclipped(t_end=t_end_ms/1000)` | 截取结束（毫秒转秒） |
| `clips[].volume` | `with_effects([MultiplyVolume(v)])` | 原声音量系数 |
| `clips[].effects[].type` | `with_effects([FadeIn/FadeOut/...])` | Effect 类名，对应 moviepy.video.fx |
| `clips[].transition.type=crossfade` | `CrossFadeOut` + `CrossFadeIn` | 前后片段各加交叉淡化 |
| `clips[].transition.type=fade` | `FadeOut` + `FadeIn` | 普通淡出淡入 |
| `subtitles[].text` | `TextClip(text=)` | 字幕文本 |
| `subtitles[].font_size` | `TextClip(font_size=)` | 字号（像素） |
| `subtitles[].text_align` | `TextClip(text_align=)` | ⚠️ 2.x 改名（1.x 为 `align`） |
| `subtitles[].method` | `TextClip(method=)` | `"label"` 自适应 / `"caption"` 固定宽折行 |
| `subtitles[].position` | `with_position(pos, relative=)` | 位置坐标 |
| `subtitles[].t_start_ms` | `with_start(t_start_ms/1000)` | 字幕出现时间（相对 clip） |
| `background_music.volume` | `with_effects([MultiplyVolume(v)])` | BGM 音量 |
| `background_music.loop` | `with_effects([AudioLoop(duration=)])` | 循环到视频结尾 |

### 8.3 JobStatus（任务状态）

```json
{
  "job_id": "550e8400-...",
  "current_stage": "ANALYZING",
  "progress_pct": 55,
  "error_code": null,
  "retry_count": 0
}
```

---

## 9. 数据库设计

### 9.1 表关系总览

```
users ──┐
        │ 1:N
        ▼
      jobs ──────────────────────────────────────────┐
        │ 1:N                                         │
        ├──→ job_files（原视频/音频/字幕/成片）          │
        │                                             │ 1:1
        ├──→ subtitles（字幕时间轴）                   │
        │         │ N:1（回填）                        │
        ├──→ scene_clips（AI 分析场景片段）◄────────────┘
        │         │ 1:N
        │         └──→ subtitles.scene_clip_id
        │
        ├──→ ad_scripts（广告脚本，支持多版本）
        │         │ 1:N
        │         └──→ ad_script_segments（分镜明细）
        │                   │ N:1
        │                   └──→ scene_clips（引用源场景）
        │
        ├──→ llm_call_logs（LLM 调用审计日志）
        │
        └──→ render_tasks（FFmpeg 渲染任务追踪）
```

### 9.2 表清单

| 表名 | 行数量级 | 职责 |
|---|---|---|
| `users` | 百级 | 用户，MVP 预留 |
| `jobs` | 万级 | 任务主表，状态机核心 |
| `job_files` | 十万级 | 每任务 5-10 个文件 |
| `scene_clips` | 百万级 | 每视频 10-50 个场景 |
| `subtitles` | 千万级 | 每视频数百到数千条字幕 |
| `ad_scripts` | 万级 | 每任务 1-3 个版本脚本 |
| `ad_script_segments` | 十万级 | 每脚本 5-15 个分镜 |
| `llm_call_logs` | 千万级（高频写） | 每任务 2-5 次 LLM 调用 |
| `render_tasks` | 万级 | 每任务 1 个渲染任务 |

### 9.3 核心表字段说明

#### jobs（任务主表）

| 字段 | 类型 | 说明 |
|---|---|---|
| `id` | UUID PK | 任务唯一标识 |
| `tenant_id` | UUID | 租户 ID（多租户预留） |
| `original_filename` | VARCHAR(512) | 上传文件名 |
| `status` | job_status ENUM | 当前状态机状态 |
| `progress_pct` | SMALLINT 0-100 | 整体进度 |
| `target_duration_seconds` | INTEGER | 期望成片时长（5-300s） |
| `ad_tone` | VARCHAR(64) | 广告风格 |
| `extra_params` | JSONB | 扩展参数（Prompt 追加等） |
| `failure_reason` | TEXT | 失败原因（人类可读） |
| `failure_step` | VARCHAR(64) | 哪个阶段失败 |
| `total_llm_cost_usd` | NUMERIC | LLM 累计费用（触发器自动累计） |
| `audio_extracted_at` | TIMESTAMPTZ | 各阶段完成时间（用于性能分析） |
| ...其他阶段时间戳 | TIMESTAMPTZ | 同上 |

#### scene_clips（AI 场景片段）

| 字段 | 类型 | 说明 |
|---|---|---|
| `start_ms` / `end_ms` | INTEGER | 时间定位（毫秒） |
| `duration_ms` | INTEGER 计算列 | `end_ms - start_ms` |
| `emotion` | scene_emotion ENUM | 情感标签 |
| `tension_score` | NUMERIC 0-1 | 张力评分 |
| `ad_value_score` | NUMERIC 0-1 | 广告价值评分（脚本生成时排序用） |
| `key_quote` | TEXT | 代表性台词 |
| `characters` | TEXT[] | 出现角色（GIN 索引） |
| `is_ad_candidate` | BOOLEAN | 是否入选广告素材候选池 |
| `llm_raw_output` | JSONB | LLM 原始输出（审计/调试） |

### 9.4 ENUM 类型

| 枚举名 | 值 | 用途 |
|---|---|---|
| `job_status` | CREATED / AUDIO_EXTRACTING / ASR_PROCESSING / ANALYZING / SCRIPT_GENERATING / RENDERING / SUCCEEDED / FAILED | 任务状态机（ASR_PROCESSING 阶段同时完成字幕入库，无独立 SUBTITLE_GENERATING 状态） |
| `file_type` | SOURCE_VIDEO / EXTRACTED_AUDIO / ASR_RAW / SUBTITLE_SRT / SUBTITLE_VTT / SCENE_THUMBNAIL / CLIP_SEGMENT / OUTPUT_VIDEO / OTHER | 文件类型 |
| `storage_backend` | LOCAL / OSS / S3 / COS | 存储后端 |
| `scene_emotion` | SUSPENSE / ROMANCE / CONFLICT / COMEDY / DRAMATIC / EMOTIONAL / ACTION / NEUTRAL / OTHER | 场景情感 |
| `script_status` | DRAFT / READY / ARCHIVED / FAILED | 脚本状态 |
| `segment_type` | HOOK / CONFLICT / RESOLUTION / HIGHLIGHT / CTA / TRANSITION / OTHER | 分镜类型 |
| `llm_call_status` | SUCCESS / FAILED / TIMEOUT / RATE_LIMITED / INVALID_RESPONSE | LLM 调用状态 |
| `llm_call_purpose` | SCENE_ANALYSIS / SCRIPT_GENERATION / SUBTITLE_CORRECTION / SUMMARY / OTHER | LLM 调用用途 |
| `render_status` | PENDING / RUNNING / SUCCEEDED / FAILED | 渲染状态 |
| `user_role` | ADMIN / EDITOR / VIEWER | 用户角色 |

### 9.5 关键触发器

| 触发器 | 触发时机 | 作用 |
|---|---|---|
| `trg_*_updated_at` | BEFORE UPDATE（各表） | 自动维护 `updated_at` 字段 |
| `trg_jobs_state_machine` | BEFORE UPDATE OF status | 终态（SUCCEEDED/FAILED）不可再流转 |
| `trg_ad_scripts_active_mutex` | BEFORE INSERT/UPDATE | 同 job 只能有一个 `is_active=TRUE` 的脚本版本 |
| `trg_llm_logs_accumulate_cost` | AFTER INSERT llm_call_logs | LLM 费用自动累计到 `jobs.total_llm_cost_usd` |

### 9.6 关键视图

| 视图名 | 使用场景 |
|---|---|
| `v_job_overview` | 任务列表页，聚合各阶段耗时 + 文件数/场景数统计 |
| `v_llm_cost_daily` | 成本监控，按供应商/模型/用途分组每日汇总 |
| `v_ad_script_full` | 渲染 Worker 一次 JOIN 读取所有渲染所需数据 |
| `v_ad_candidate_scenes` | 脚本生成 Agent 读取候选场景池（含字幕文本拼接） |

> 完整 SQL 见 `/Users/hean/plans/database-schema.sql`

---

## 10. 关键设计决策说明

### 10.1 LLM 路由：LiteLLM

```python
# ai/llm_client.py — 唯一 LLM 调用入口
response = await litellm.acompletion(
    model=f"{settings.llm_provider}/{settings.llm_model}",
    messages=messages
)
```

切换模型只需修改 `.env`：
```ini
LLM_PROVIDER=openai     # 或 anthropic / ollama / qwen
LLM_MODEL=gpt-4o        # 或 claude-3-5-sonnet / qwen-max
```

### 10.2 ASR：Whisper API 调用方式

```python
# services/asr/whisper_asr_service.py
# 使用 verbose_json 格式获取词级时间戳（比 SRT 更精准）
response = await openai_client.audio.transcriptions.create(
    model="whisper-1",
    file=audio_file,
    response_format="verbose_json",   # 返回带时间戳的 segments
    language="zh",
    timestamp_granularities=["segment"]
)
# response.segments → [{start, end, text}, ...]
# 同时导出 SRT 文件落盘，入库 subtitles 表
```

**接口抽象**（`IAsrService`）：后续替换为本地 faster-whisper 时只需新增实现类，不改编排逻辑。

### 10.3 剪辑渲染：MoviePy 2.x 实现

剪辑库选定为 **MoviePy 2.x**，`MoviePyRenderer` 实现 `IVideoRenderer` 接口，直接解析 EditScript JSON 驱动渲染。

```python
# services/renderer/renderer_interface.py
class IVideoRenderer(ABC):
    @abstractmethod
    async def render(
        self,
        source_video_path: str,
        edit_script: EditScript,
        output_path: str,
    ) -> str:
        """返回输出视频路径"""
        pass
```

```python
# services/renderer/moviepy_renderer.py
from moviepy import (
    VideoFileClip, AudioFileClip, TextClip,
    CompositeVideoClip, CompositeAudioClip,
    concatenate_videoclips,
)
from moviepy.video.fx import FadeIn, FadeOut, CrossFadeIn, CrossFadeOut, Resize
from moviepy.audio.fx import MultiplyVolume, AudioFadeIn, AudioFadeOut, AudioLoop

class MoviePyRenderer(IVideoRenderer):
    """MoviePy 2.x 实现，解析 EditScript JSON 驱动剪辑渲染。"""

    async def render(
        self,
        source_video_path: str,
        edit_script: EditScript,
        output_path: str,
    ) -> str:
        import asyncio
        loop = asyncio.get_event_loop()
        # MoviePy 是同步 CPU 密集型操作，通过 run_in_executor 避免阻塞事件循环
        return await loop.run_in_executor(
            None, self._render_sync, source_video_path, edit_script, output_path
        )

    def _render_sync(self, source_video_path: str, script: dict, output_path: str) -> str:
        cfg = script["global"]
        W, H = cfg["resolution"]

        # ① 按 clips 顺序截取、加特效、叠字幕
        processed = []
        for clip_spec in script["clips"]:
            clip = self._build_clip(clip_spec, source_video_path, W, H)
            processed.append(clip)

        # ② 处理片段间转场（crossfade = CrossFadeOut + CrossFadeIn）
        for i, clip_spec in enumerate(script["clips"]):
            trans = clip_spec.get("transition", {})
            if trans.get("type") == "crossfade" and i > 0:
                d = trans["duration"]
                processed[i - 1] = processed[i - 1].with_effects([CrossFadeOut(d)])
                processed[i]     = processed[i].with_effects([CrossFadeIn(d)])

        # ③ 拼接
        final = concatenate_videoclips(processed, method="compose")

        # ④ 背景音乐混合
        bgm_spec = script.get("background_music")
        if bgm_spec:
            bgm = self._build_bgm(bgm_spec, final.duration)
            original = final.audio
            final = final.with_audio(
                CompositeAudioClip([bgm, original]) if original else bgm
            )

        # ⑤ 导出
        final.write_videofile(
            filename=output_path,
            fps=cfg.get("fps", 30),
            codec=cfg.get("codec", "libx264"),
            bitrate=cfg.get("bitrate"),
            audio_codec=cfg.get("audio_codec", "aac"),
            audio_bitrate=cfg.get("audio_bitrate", "192k"),
            preset=cfg.get("preset", "medium"),
            threads=cfg.get("threads", 4),
            pixel_format=cfg.get("pixel_format", "yuv420p"),
            ffmpeg_params=cfg.get("ffmpeg_params", []),
            logger=cfg.get("logger", None),
        )
        return output_path
```

**注意**：MoviePy 2.x 重命名了若干 API，开发时需使用 2.x 写法：

| 功能 | 1.x（禁止使用） | 2.x（正确写法） |
|---|---|---|
| 截取片段 | `subclip(t1, t2)` | `subclipped(t1, t2)` |
| 设置音频 | `set_audio(a)` | `with_audio(a)` |
| 设置位置 | `set_position(p)` | `with_position(p)` |
| 调整音量 | `volumex(0.5)` | `with_effects([MultiplyVolume(0.5)])` |
| 淡入淡出 | `fadein(d)` / `fadeout(d)` | `with_effects([FadeIn(d)])` / `with_effects([FadeOut(d)])` |
| 文字对齐 | `TextClip(align=)` | `TextClip(text_align=)` |

### 10.4 进度推送：SSE 实现方式

**后端**（`api/routers/jobs.py`）：

```python
from fastapi.responses import StreamingResponse
import asyncio, json

@router.get("/jobs/{job_id}/events")
async def job_events(job_id: str, db: AsyncSession = Depends(get_db)):
    async def event_generator():
        while True:
            job = await job_repo.get(db, job_id)

            # 推送 progress 事件
            payload = json.dumps({
                "status": job.status,
                "progress_pct": job.progress_pct,
                "stage_label": STAGE_LABELS[job.status],
            })
            yield f"event: progress\ndata: {payload}\n\n"

            # 终态：推送 done 事件后关闭
            if job.status in ("SUCCEEDED", "FAILED"):
                done = json.dumps({
                    "status": job.status,
                    "failure_reason": job.failure_reason
                })
                yield f"event: done\ndata: {done}\n\n"
                return

            # 根据阶段动态调整推送间隔
            interval = 1.0 if job.status in ("AUDIO_EXTRACTING", "RENDERING") else 2.0
            await asyncio.sleep(interval)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",   # 禁用 Nginx 缓冲，必须设置
        }
    )
```

**前端**（`composables/useJobSSE.js`）：

```javascript
// 使用原生 EventSource，无需第三方库
export function useJobSSE(jobId) {
  const status = ref(null)
  const progressPct = ref(0)
  const stageLabel = ref('')
  const isDone = ref(false)
  const error = ref(null)

  let es = null

  function connect() {
    es = new EventSource(`/api/jobs/${jobId}/events`)

    es.addEventListener('progress', (e) => {
      const data = JSON.parse(e.data)
      status.value = data.status
      progressPct.value = data.progress_pct
      stageLabel.value = data.stage_label
    })

    es.addEventListener('done', (e) => {
      const data = JSON.parse(e.data)
      status.value = data.status
      if (data.failure_reason) error.value = data.failure_reason
      isDone.value = true
      es.close()
    })

    es.onerror = () => {
      // 浏览器自动重连；若已终态则主动关闭防止重连
      if (isDone.value) es.close()
    }
  }

  onMounted(connect)
  onUnmounted(() => es?.close())

  return { status, progressPct, stageLabel, isDone, error }
}
```

**注意事项**：
- 若后续引入 Bearer Token 鉴权，`EventSource` 不支持自定义 Header，届时需改用 `fetch + ReadableStream` 或 WebSocket
- Nginx 反向代理需配置 `proxy_buffering off; proxy_read_timeout 600s;`
- 后端使用 PostgreSQL 查询进度（非内存），多进程部署天然兼容

### 10.5 数据库仓库模式

```
API Router → Domain Service → Repository → SQLAlchemy ORM → PostgreSQL
```

业务层不直接写 SQL，通过 Repository 接口操作数据，便于单元测试和后续切库。

### 10.6 文件存储设计

MVP 阶段使用本地文件系统，路径规范为：
```
storage/{job_id}/
    ├── drama.mp4           # 原视频（SOURCE_VIDEO）
    ├── audio.wav           # 提取音频（EXTRACTED_AUDIO）
    ├── subtitle.srt        # 字幕（SUBTITLE_SRT）
    ├── clip_000.mp4        # 渲染片段（CLIP_SEGMENT）
    └── output.mp4          # 成片（OUTPUT_VIDEO）
```
所有文件 URL 通过 `GET /api/files/{job_id}/{filename}` 提供访问。`job_files` 表中 `storage_key` 存相对路径，`storage_backend` 记录后端类型，升级 OSS 时只需修改 `local_storage.py` → `oss_storage.py`。

---

## 11. MVP 边界与扩展路径

### 11.1 MVP 实现范围

| 功能 | MVP 状态 | 说明 |
|---|---|---|
| PostgreSQL 数据库 | ✅ **直接实现** | 从第一行代码开始用 PG，无内存字典过渡 |
| 音频提取（FFmpeg） | ✅ **直接实现** | 步骤① |
| ASR 转字幕（Whisper API） | ✅ **直接实现** | 步骤②，调用 OpenAI Whisper API |
| LLM 剧情分析（步骤③前半） | ✅ **直接实现** | 读取 SRT 字幕，LLM 分析场景/情感/钩子 |
| LLM 脚本生成（步骤③后半） | ✅ **直接实现** | LLM 输出结构化剪辑脚本 JSON |
| Python 剪辑库渲染（步骤④） | ✅ **直接实现** | 选定 **MoviePy 2.x**；`MoviePyRenderer` 实现 `IVideoRenderer`；EditScript JSON 与 MoviePy 2.x API 对齐 |
| 用户认证 | ❌ 不实现 | 全部匿名访问；后续加 JWT 中间件 |
| 多租户 | ❌ 不实现 | `tenant_id` 字段存在，填固定 UUID；后续启用 PG RLS |
| 任务队列 | ❌ 不实现 | 用 `BackgroundTasks` 串行；后续升级 Celery |
| SSE 进度推送 | ✅ **直接实现** | `GET /api/jobs/{id}/events`；FastAPI `StreamingResponse`；前端 `EventSource` |
| 云存储 | ❌ 不实现 | 本地文件系统；后续接 OSS/S3 |

### 11.2 演进路线

```
第1阶段（当前 MVP）
  ✅ PostgreSQL + FFmpeg + Whisper API + LLM 分析 + LLM 脚本生成
  ✅ MoviePy 2.x 渲染（MoviePyRenderer），EditScript JSON 格式已与 MoviePy API 对齐
  目标：打通①②③④完整流水线，端到端出片，验证广告效果

第3阶段（算法优化）
  优化剧情分析 Prompt（分剧种策略：霸总/甜宠/悬疑）
  改善钩子位识别和情绪评分
  探索多模态分析（GPT-4V / Gemini Vision 理解画面）

第4阶段（工程化）
  Celery 任务队列 + 并发处理
  SSE 实时进度推送
  云存储（OSS/S3）接入
  替换 ASR 为本地 faster-whisper（降本）

第5阶段（平台化）
  用户体系 + JWT 认证
  多租户隔离（PG RLS）
  Prompt 模板版本管理中心
  人工审核工作流
```

---

## 附录：本地开发启动

```bash
# 启动 PostgreSQL（Docker）
docker run -d \
  --name pg-drama \
  -e POSTGRES_DB=drama_agent \
  -e POSTGRES_USER=drama \
  -e POSTGRES_PASSWORD=drama123 \
  -p 5432:5432 \
  postgres:15

# 后端
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp ../.env.example .env   # 填写 OPENAI_API_KEY 等
alembic upgrade head      # 初始化数据库表
uvicorn main:app --reload --port 8000
# Swagger UI: http://localhost:8000/docs

# 前端
cd frontend
npm install
npm run dev
# http://localhost:5173
```

---

*文档最后更新：2026-03-25 | 如有问题请直接告知需要调整的章节*
