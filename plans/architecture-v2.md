# JuCut 新架构设计文档（融合版）

> 版本：v2.0  
> 状态：Draft for Review  
> 目标：作为 JuCut 全量重写唯一架构基线

---

## 目录

1. 项目概述与业务链路
2. 技术栈总览（融合版）
3. 系统架构：7层分层设计（含 Worker 层）
4. 后端目录结构
5. 前端目录结构
6. 核心流程：任务状态机
7. API 接口契约
8. 核心数据契约（SubtitleTimeline / EditScript / SSE Events）
9. 数据库重新设计（精简 + 优化）
10. Celery 任务链设计
11. Redis 职责划分
12. 关键设计决策
13. 开发规范摘要

---

## 1. 项目概述与业务链路

JuCut 是一个短剧智能剪辑系统：输入原始短剧视频，自动输出可投放广告成片。

### 1.1 端到端主流程

1. 音频提取（FFmpeg）
2. ASR 转写（volcengine/asr-turbo）输出语级/词级 JSON
3. ASR 清洗与标准化，生成标准 SRT/ASR 时间线
4. LLM 剧情分析并生成剪辑脚本
5. 脚本格式化与强校验
6. 基于 MoviePy 对源视频执行剪辑渲染
7. 输出成片 + 脚本 + 字幕

```mermaid
graph LR
    A[源视频上传] --> B[FFmpeg提取音频]
    B --> C[ASR生成语级词级JSON]
    C --> D[ASR清洗与标准SRT]
    D --> E[LLM剧情分析与脚本生成]
    E --> F[脚本格式化与校验]
    F --> G[MoviePy执行剪辑]
    G --> H[输出广告成片]
```

---

## 2. 技术栈总览（融合版）

### 2.1 后端与基础设施

| 类别 | 选型 | 说明 |
|---|---|---|
| 语言 | Python 3.10+ | 与 AI/视频生态一致 |
| Web | FastAPI | 提供 REST + SSE |
| 任务队列 | Celery 5.x | 替代 BackgroundTasks，支持重试与队列路由 |
| Broker / 缓存 / 事件 | Redis 7.x | Celery Broker + 快照缓存 + Pub/Sub |
| 数据库 | PostgreSQL 15+ | 任务真相源，结构化持久化 |
| ORM | SQLAlchemy 2.x + Alembic | 异步读写与迁移管理 |
| 音频处理 | FFmpeg + ffmpeg-python | 音频提取与预处理 |
| ASR | 360 网关 + volcengine/asr-turbo | 输出语级/词级时间戳 |
| LLM | OpenAI 兼容接口 | 剧情分析与脚本生成 |
| 渲染 | MoviePy | 脚本驱动剪辑与导出 |
| 监控 | Flower | Celery 可观测性 |

### 2.2 前端

| 类别 | 选型 | 说明 |
|---|---|---|
| 框架 | Vue 3 | 当前结构可复用 |
| 状态管理 | Pinia | 任务快照与 UI 状态 |
| 推送 | EventSource SSE | 快照 + 事件流模式 |
| 构建 | Vite | 开发效率高 |

---

## 3. 系统架构：7层分层设计（含 Worker 层）

```mermaid
graph TD
    A[Layer1 接入层 API] --> B[Layer2 Worker层 Celery任务执行]
    B --> C[Layer3 编排层 Orchestration]
    C --> D[Layer4 领域层 Domain]
    C --> E[Layer5 AI层]
    D --> F[Layer6 基础设施层 Services]
    E --> F
    F --> G[Layer7 数据层 DB]
    B --> R[Redis]
    G --> P[PostgreSQL]
```

### 3.1 各层职责

- Layer1 接入层：HTTP 协议转换、参数校验、启动任务、SSE 输出
- Layer2 Worker 层：消费 Celery 队列、执行阶段任务、发布事件
- Layer3 编排层：状态机推进、阶段编排、失败策略
- Layer4 领域层：业务规则与状态转换守卫
- Layer5 AI 层：Prompt、LLM 调用、结构化解析
- Layer6 基础设施层：FFmpeg / ASR / Renderer / Storage / Redis 封装
- Layer7 数据层：ORM、Repository、迁移

---

## 4. 后端目录结构

```text
backend/
├── app/
│   ├── main.py
│   ├── config.py
│   ├── api/
│   │   ├── deps.py
│   │   └── routers/
│   │       ├── jobs.py
│   │       └── files.py
│   ├── workers/
│   │   ├── celery_app.py
│   │   ├── pipeline.py
│   │   └── tasks/
│   │       ├── audio.py
│   │       ├── asr.py
│   │       ├── analyze.py
│   │       ├── script.py
│   │       └── render.py
│   ├── orchestration/
│   │   └── job_orchestrator.py
│   ├── domain/
│   │   ├── job_service.py
│   │   └── result_service.py
│   ├── ai/
│   │   ├── llm_client.py
│   │   ├── video_analyzer.py
│   │   └── script_generator.py
│   ├── services/
│   │   ├── redis_client.py
│   │   ├── media/ffmpeg_service.py
│   │   ├── asr/
│   │   │   ├── asr_interface.py
│   │   │   └── qihoo_asr_service.py
│   │   ├── subtitle/subtitle_service.py
│   │   ├── renderer/
│   │   │   ├── renderer_interface.py
│   │   │   └── moviepy_renderer.py
│   │   └── storage/local_storage.py
│   └── db/
│       ├── base.py
│       ├── enums.py
│       ├── models/
│       │   ├── job.py
│       │   ├── job_file.py
│       │   ├── subtitle.py
│       │   ├── scene_clip.py
│       │   ├── ad_script.py
│       │   ├── llm_call_log.py
│       │   └── render_task.py
│       └── repositories/
│           ├── job_repo.py
│           ├── job_file_repo.py
│           ├── subtitle_repo.py
│           ├── scene_clip_repo.py
│           ├── ad_script_repo.py
│           ├── llm_log_repo.py
│           └── render_task_repo.py
├── alembic/
│   └── versions/001_redesign_schema.py
├── docker-compose.yml
├── Dockerfile
├── Dockerfile.worker
└── requirements.txt
```

---

## 5. 前端目录结构

```text
frontend/
├── src/
│   ├── api/
│   │   ├── client.js
│   │   ├── jobs.js
│   │   └── files.js
│   ├── stores/
│   │   ├── jobs.js
│   │   └── ui.js
│   ├── composables/
│   │   └── useJobSSE.js
│   ├── views/
│   │   ├── UploadView.vue
│   │   ├── JobListView.vue
│   │   └── JobDetailView.vue
│   ├── components/
│   │   ├── ProgressStepper.vue
│   │   ├── ScriptPanel.vue
│   │   └── ClipList.vue
│   ├── router/index.js
│   ├── App.vue
│   └── main.js
└── package.json
```

---

## 6. 核心流程：任务状态机

### 6.1 状态流转

```mermaid
stateDiagram-v2
    [*] --> CREATED
    CREATED --> AUDIO_EXTRACTING
    AUDIO_EXTRACTING --> ASR_PROCESSING
    ASR_PROCESSING --> ANALYZING
    ANALYZING --> SCRIPT_GENERATING
    SCRIPT_GENERATING --> RENDERING
    RENDERING --> SUCCEEDED

    CREATED --> FAILED
    AUDIO_EXTRACTING --> FAILED
    ASR_PROCESSING --> FAILED
    ANALYZING --> FAILED
    SCRIPT_GENERATING --> FAILED
    RENDERING --> FAILED
```

### 6.2 说明

- `ASR_PROCESSING` 阶段包含：ASR 调用 + 时间线清洗 + 标准 SRT 生成
- 任意阶段失败进入 `FAILED`
- 状态更新由 Worker 触发，DB 与 Redis 快照同步更新

---

## 7. API 接口契约

| 方法 | 路径 | 用途 |
|---|---|---|
| POST | `/api/jobs` | 创建任务并触发 Celery pipeline |
| GET | `/api/jobs` | 列表查询 |
| GET | `/api/jobs/{job_id}` | 状态快照 |
| GET | `/api/jobs/{job_id}/events` | SSE 订阅 |
| GET | `/api/jobs/{job_id}/result` | 成功后结果查询 |
| GET | `/api/files/{job_id}/{filename}` | 文件访问 |
| GET | `/health` | 健康检查 |

### 7.1 SSE 事件类型

- `progress`：阶段推进与进度
- `log`：执行日志
- `done`：终态通知（`SUCCEEDED` / `FAILED`）

---

## 8. 核心数据契约（SubtitleTimeline / EditScript / SSE Events）

### 8.1 SubtitleTimeline

```json
{
  "segments": [
    {
      "start_ms": 530,
      "end_ms": 3610,
      "text": "有宝贝打出了鼓励",
      "speaker": null,
      "confidence": 0.92
    }
  ],
  "metadata": {
    "language": "zh",
    "asr_provider": "qihoo360_volcengine_asr_turbo"
  }
}
```

### 8.2 EditScript

```json
{
  "project_title": "短剧广告混剪",
  "timeline": [
    {
      "clip_index": 0,
      "source": "original_video.mp4",
      "start_time": 0.53,
      "end_time": 3.61,
      "text_overlay": "有宝贝打出了鼓励",
      "reason": "高吸引开场"
    }
  ]
}
```

### 8.3 SSE Event Payload

```json
{
  "event": "progress",
  "job_id": "uuid",
  "status": "ANALYZING",
  "progress_pct": 55,
  "stage_label": "剧情分析中"
}
```

---

## 9. 数据库重新设计（精简 + 优化）

### 9.1 最终保留 7 张核心表

1. `jobs`
2. `job_files`
3. `subtitles`
4. `scene_clips`
5. `ad_scripts`
6. `llm_call_logs`
7. `render_tasks`

### 9.2 重构要点

- 移除 `users`（MVP 匿名访问）
- 合并 `ad_script_segments` 入 `ad_scripts.script_json JSONB`
- 主键全部使用 PostgreSQL UUID 原生类型
- 外键关系完整声明
- 补齐 `JobFile` ORM 与 Repository

### 9.3 建表 SQL（精简版，可直接执行）

```sql
CREATE EXTENSION IF NOT EXISTS "pgcrypto";

CREATE TYPE job_status AS ENUM (
  'CREATED','AUDIO_EXTRACTING','ASR_PROCESSING','ANALYZING',
  'SCRIPT_GENERATING','RENDERING','SUCCEEDED','FAILED'
);

CREATE TABLE jobs (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  status job_status NOT NULL DEFAULT 'CREATED',
  progress_pct SMALLINT NOT NULL DEFAULT 0 CHECK (progress_pct BETWEEN 0 AND 100),
  original_filename VARCHAR(512) NOT NULL,
  failure_reason TEXT,
  failure_step VARCHAR(64),
  retry_count SMALLINT NOT NULL DEFAULT 0,
  target_duration_seconds INTEGER NOT NULL DEFAULT 30,
  ad_tone VARCHAR(64),
  extra_params JSONB,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE job_files (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  job_id UUID NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
  file_type VARCHAR(32) NOT NULL,
  storage_key TEXT NOT NULL,
  access_url TEXT,
  size_bytes BIGINT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE subtitles (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  job_id UUID NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
  sequence_index INTEGER NOT NULL,
  start_ms INTEGER NOT NULL CHECK (start_ms >= 0),
  end_ms INTEGER NOT NULL CHECK (end_ms > start_ms),
  text_original TEXT NOT NULL,
  confidence NUMERIC(4,3),
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  UNIQUE (job_id, sequence_index)
);

CREATE TABLE scene_clips (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  job_id UUID NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
  clip_index SMALLINT NOT NULL,
  start_ms INTEGER NOT NULL,
  end_ms INTEGER NOT NULL,
  emotion VARCHAR(32),
  ad_value_score NUMERIC(3,2),
  llm_raw_output JSONB,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  UNIQUE (job_id, clip_index)
);

CREATE TABLE ad_scripts (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  job_id UUID NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
  version SMALLINT NOT NULL DEFAULT 1,
  is_active BOOLEAN NOT NULL DEFAULT TRUE,
  script_json JSONB NOT NULL,
  llm_raw_output TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  UNIQUE (job_id, version)
);

CREATE TABLE llm_call_logs (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  job_id UUID REFERENCES jobs(id) ON DELETE SET NULL,
  provider VARCHAR(64) NOT NULL,
  model_name VARCHAR(128) NOT NULL,
  call_purpose VARCHAR(64) NOT NULL,
  status VARCHAR(32) NOT NULL,
  prompt_tokens INTEGER NOT NULL DEFAULT 0,
  completion_tokens INTEGER NOT NULL DEFAULT 0,
  cost_usd NUMERIC(10,6) NOT NULL DEFAULT 0,
  latency_ms INTEGER,
  error_message TEXT,
  called_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE render_tasks (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  job_id UUID NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
  status VARCHAR(32) NOT NULL DEFAULT 'PENDING',
  progress_pct SMALLINT NOT NULL DEFAULT 0,
  output_file_id UUID,
  error_message TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
```

---

## 10. Celery 任务链设计

```text
create_job API
  -> chain(
      extract_audio.s(job_id)
      | run_asr.s()
      | analyze_scenes.s()
      | generate_script.s()
      | render_video.s()
    )
```

### 10.1 每个任务统一执行模板

1. 更新 DB 状态
2. 更新 Redis 快照
3. 发布 Redis Pub/Sub 事件
4. 执行业务逻辑
5. 失败自动重试（`max_retries=3`）

### 10.2 队列路由

- `audio_queue`：`extract_audio`
- `asr_queue`：`run_asr`
- `llm_queue`：`analyze_scenes` + `generate_script`
- `render_queue`：`render_video`

---

## 11. Redis 职责划分

| Key Pattern | 数据结构 | 用途 | TTL |
|---|---|---|---|
| `celery` | List / ZSet | Broker 队列 | 无 |
| `job:snapshot:{job_id}` | Hash | 任务快照缓存 | 24h |
| `job:events:{job_id}` | Pub/Sub Channel | SSE 事件总线 | 无 |
| `job:lock:{job_id}` | String | 分布式锁防重 | 60s |

---

## 12. 关键设计决策

| 决策点 | 选择 | 理由 |
|---|---|---|
| 任务执行 | Celery + Redis Broker | 进程重启不丢任务链能力更强 |
| SSE 推送 | Redis Pub/Sub 事件驱动 | 替代 DB 轮询，低延迟 |
| 状态读取 | Redis 快照 + PG 真相源 | 快与准兼顾 |
| 数据库 | 7 张核心表精简 | 降低 JOIN 复杂度 |
| 主键 | UUID 原生类型 | 索引与一致性更好 |
| 分层 | 6层升级7层加Worker | 职责更清晰 |
| 前端 | Vue3 + Pinia + SSE | 保留现有可用结构 |

---

## 13. 开发规范摘要

与 [`plans/development-standards.md`](plans/development-standards.md) 保持一致，新增约束如下：

1. 任务状态变更必须通过统一状态服务，禁止直接写 `jobs.status`
2. Worker 内必须保证 DB 状态、Redis 快照、Pub/Sub 事件三者一致顺序
3. 所有 LLM 输出必须先通过 Schema 校验再入库
4. SSE 事件字段必须版本化，避免前端解析漂移
5. 渲染阶段严禁直接消费未格式化脚本

---

## 附：待确认项（明确声明）

1. `celery_task_map` 表是否必须落库：当前方案可由 Celery 任务链 ID + jobs 关联替代，建议评审后决定是否加第 8 张表
2. `ad_scripts.script_json` 的 JSON Schema 版本号策略：建议增加 `schema_version` 字段，待确认
3. 多租户字段是否在 v2 首版保留：当前按单租户 MVP 不保留，待业务确认