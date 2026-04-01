# JuCut 任务状态机与系统协同流程设计

> 版本：v1.0  
> 关联文档：[architecture-v2.md](architecture-v2.md)  
> 目的：详细梳理“一个任务进来后，系统组件如何协同工作，状态机如何流转，以及数据库是如何配合写入的”。

---

## 1. 任务生命周期总览

一个用户上传的视频任务（Job），在其生命周期内严格遵循有向无环图（DAG）流转。  
在 v2 架构中，这个流转由 **Celery 任务链（Chain）** 驱动，由 **PostgreSQL（`jobs` 表）** 记录持久化状态，由 **Redis** 负责状态快照与实时事件推送。

### 1.1 状态枚举 (`job_status`)

1. **`CREATED`**（已创建）：API 接收请求，初始记录落库。
2. **`AUDIO_EXTRACTING`**（提取音频中）：调用 FFmpeg 从视频剥离音频流。
3. **`ASR_PROCESSING`**（语音识别中）：调用 360 智脑转写音频，并清洗入库。
4. **`ANALYZING`**（剧情分析中）：LLM 根据字幕和视频信息分析场景。
5. **`SCRIPT_GENERATING`**（脚本生成中）：LLM 生成可执行的剪辑脚本（JSON）。
6. **`RENDERING`**（视频渲染中）：MoviePy 消费脚本，截取拼接原视频。
7. **`SUCCEEDED`**（成功）：全流程结束，产出最终成片。
8. **`FAILED`**（失败）：任意非终态阶段发生异常且重试耗尽时，流转至此。

---

## 2. 全系统协同过程剖析

以下按照时间线，拆解一个完整的任务是如何穿过整个系统架构的。

### 阶段 0：任务提交 (API 层)
**触发条件**：用户通过前端上传视频并点击“开始剪辑”。
1. **API 层 (`jobs.py`)** 接收 `multipart/form-data`。
2. **校验与存储**：将视频文件存入本地磁盘（或上传 OSS）。
3. **数据库写入**：
   - `jobs` 表插入一条记录，`status = 'CREATED'`，生成全局唯一的 `job_id`。
   - `job_files` 表插入一条记录，`file_type = 'SOURCE_VIDEO'`，关联 `job_id`。
4. **触发 Celery**：构造 Celery Chain：`extract_audio.s() | run_asr.s() | analyze.s() | generate_script.s() | render.s()`，调用 `.apply_async()` 送入 Redis Broker。
5. **API 返回**：立即响应 `202 Accepted`，返回 `job_id` 给前端。前端拿此 ID 建立 SSE 订阅连接。

---

### 阶段 1：AUDIO_EXTRACTING (音频提取层)
**进入条件**：Celery Worker 从 `audio_queue` 中取到 `extract_audio` 任务。
1. **状态更新**：
   - 库：更新 `jobs.status = 'AUDIO_EXTRACTING'`, `progress_pct = 10`
   - Redis：更新快照 `job:snapshot:{job_id}`，并通过 Pub/Sub 广播 `progress` 事件。
2. **执行业务 (`ffmpeg_service.py`)**：调用 FFmpeg 抽取 16kHz 单声道 WAV。
3. **产出入库**：
   - 成功后，将生成的音频路径记录到 `job_files` (类型 `EXTRACTED_AUDIO`)。
4. **流转**：当前 Celery task 返回结果，自动触发下一个 chain task。

---

### 阶段 2：ASR_PROCESSING (ASR 识别与入库)
**进入条件**：上一任务成功，Celery Worker 从 `asr_queue` 取出 `run_asr` 任务。
1. **状态更新**：
   - `jobs.status = 'ASR_PROCESSING'`, `progress_pct = 30`
   - 广播事件。
2. **执行业务 (`qihoo_asr_service.py`)**：
   - 读取音频文件，上传并调用 `volcengine/asr-turbo`。
   - 拿到语级/词级带时间戳的 JSON。
3. **数据清洗与入库 (`subtitle_service.py`)**：
   - 将不稳定时间戳修复、过滤空文本。
   - **数据库写入**：将清洗后的每一句话**批量插入** `subtitles` 表，包含 `start_ms`, `end_ms`, `text_original` 等。
4. **产出文件**：
   - 生成标准的 `subtitle.srt`，记录入 `job_files` (`SUBTITLE_SRT`)。

---

### 阶段 3：ANALYZING (LLM 剧情分析)
**进入条件**：上一任务成功，Worker 取出 `analyze_scenes` 任务 (`llm_queue`)。
1. **状态更新**：`jobs.status = 'ANALYZING'`, `progress_pct = 50`。
2. **执行业务 (`video_analyzer.py`)**：
   - 拼接 Prompt，喂入完整的 SRT 文本。
   - 调用 LLM，要求返回结构化的场景段落信息。
3. **产出与审计入库**：
   - 成功解析出 JSON 后，**批量插入** `scene_clips` 表（记录起始时间、情感、张力评分等）。
   - 同时将本次调用的 Token 消耗、耗费金额、Model 信息插入 `llm_call_logs` 表（用于对账）。

---

### 阶段 4：SCRIPT_GENERATING (LLM 剪辑编排)
**进入条件**：上一任务成功，Worker 取出 `generate_script` 任务 (`llm_queue`)。
1. **状态更新**：`jobs.status = 'SCRIPT_GENERATING'`, `progress_pct = 70`。
2. **执行业务 (`script_generator.py`)**：
   - 基于前一步的 `scene_clips` 分析结果以及用户要求的 `ad_tone`。
   - 再次调用 LLM，生成符合我们 MoviePy 渲染规范的强约束 JSON（即 `EditScript`）。
3. **产出与审计入库**：
   - 强制将生成的 JSON 结构存入 `ad_scripts` 表（字段 `script_json` JSONB）。
   - 将 Token 消耗记入 `llm_call_logs`。

---

### 阶段 5：RENDERING (MoviePy 视频渲染)
**进入条件**：上一任务成功，独立高配 Worker 从 `render_queue` 取出 `render_video` 任务。
1. **状态更新**：`jobs.status = 'RENDERING'`, `progress_pct = 85`。
2. **执行业务 (`moviepy_renderer.py`)**：
   - 读取数据库里的 `ad_scripts.script_json`，反序列化。
   - 结合原始视频（`SOURCE_VIDEO`），执行精确到毫秒的 `subclip`。
   - 叠加字幕、转场、拼接。
   - 输出最终的 `.mp4` 文件。
3. **产出入库**：
   - 渲染任务记录入 `render_tasks` 表。
   - 最终成片记录入 `job_files` (`OUTPUT_VIDEO`)。

---

### 阶段 6：SUCCEEDED (终态流转)
**进入条件**：Render 成功返回。
1. **终态更新**：
   - 库：`jobs.status = 'SUCCEEDED'`, `progress_pct = 100`。
   - 库：汇总计算 `total_llm_cost_usd` 等字段（也可交由触发器）。
   - Redis：发布 `done` 事件（携带 success 标识）。
2. **后续动作**：前端收到事件，关闭 SSE 连接，主动发请求到 `/api/jobs/{id}/result` 拉取展示结果。

---

## 3. 失败与重试机制 (Failed & Retry)

在 Pipeline 执行途中，任何依赖外部的阶段（如 ASR 网络超时、LLM 幻觉生成脏 JSON、MoviePy OOM 崩溃）都可能抛出 Exception。

### 3.1 异常捕获策略
1. Celery Task 使用 `bind=True, max_retries=3` 装饰器。
2. 当任务抛出异常时，触发 `self.retry(exc=e, countdown=2 ** self.request.retries)` 指数退避重试。
3. 在重试期间，Redis 会发一条含 `error_message` 的 `log` 级 SSE 给前端，但不改变 `jobs.status`，前端显示为“处理中 (重试第x次)”。

### 3.2 彻底失败降级 (FAILED)
当 3 次重试全部耗尽（或触发不可恢复的业务异常时），进入 `on_failure` 钩子：
1. **更新 DB**：
   - `jobs.status = 'FAILED'`
   - `jobs.failure_reason = "大模型返回数据格式持续错误"`
   - `jobs.failure_step = 'SCRIPT_GENERATING'`
2. **更新 Redis 并通知前端**：
   - 发布 `done` 事件（携带 failure 标识及原因）。
   - 前端中断 SSE，页面变红，显示失败原因。

---

## 4. 表写入时序摘要

从时序上，核心表的写入顺序是严格固定的，这也是数据一致性的保障：

| 时机点 | 写入的表 | 核心内容 |
|---|---|---|
| 用户上传成功 | `jobs`, `job_files` | 初始化任务和源文件记录 |
| 音频提取完毕 | `job_files` | 登记 `EXTRACTED_AUDIO` 文件 |
| ASR 洗写完毕 | `subtitles`, `job_files` | 批量写入时间轴句子，登记 SRT |
| LLM 分析完毕 | `scene_clips`, `llm_call_logs` | 批量写入剧情段落，记录模型花销 |
| LLM 脚本完毕 | `ad_scripts`, `llm_call_logs` | 写入强校验的 JSONB 剪辑数据，记录花销 |
| 渲染完成导出 | `render_tasks`, `job_files` | 登记渲染日志，登记最终广告成片 |
| **贯穿始终** | `jobs` | 每次阶段转换，都会执行 UPDATE 修改 `status` 与 `progress_pct` |

---

## 5. 相关表结构设计

> 以下表结构以 v2 架构精简方案为基准（共 7 张核心表），以"状态机视角"组织，重点说明每张表在哪个阶段被写入、核心字段与状态流转的关系。
> 主键统一使用 PostgreSQL UUID 原生类型。

### 5.0 枚举类型定义

```sql
CREATE TYPE job_status AS ENUM (
  'CREATED','AUDIO_EXTRACTING','ASR_PROCESSING','ANALYZING',
  'SCRIPT_GENERATING','RENDERING','SUCCEEDED','FAILED'
);
```

> 该枚举与第 1 章状态机一一对应，是 `jobs.status` 字段的类型约束。

---

### 5.1 jobs（任务主表 — 状态机真相源）

**职责**：整个状态机的"单一事实源"。每次阶段推进，Worker 先更新此表的 `status` 与 `progress_pct`，再同步 Redis 快照与 Pub/Sub 事件。

**写入时机**：

| 时机 | 操作 |
|---|---|
| 阶段 0 — 任务提交 | INSERT，`status = 'CREATED'` |
| 阶段 1~5 — 每次进入新状态 | UPDATE `status`、`progress_pct` |
| 阶段 6 — 成功 | UPDATE `status = 'SUCCEEDED'`、`progress_pct = 100` |
| 失败降级 | UPDATE `status = 'FAILED'`、`failure_reason`、`failure_step`、`retry_count` |

**字段设计**：

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| `id` | UUID | PK, DEFAULT gen_random_uuid | 任务全局唯一标识 |
| `status` | job_status | NOT NULL, DEFAULT 'CREATED' | **状态机当前状态** |
| `progress_pct` | SMALLINT | NOT NULL, CHECK 0-100 | 全局进度百分比，阶段推进时递增 |
| `original_filename` | VARCHAR 512 | NOT NULL | 原始上传文件名 |
| `failure_reason` | TEXT | — | 人类可读的失败原因 |
| `failure_step` | VARCHAR 64 | — | 失败所在阶段名称，如 'ASR_PROCESSING' |
| `retry_count` | SMALLINT | NOT NULL, DEFAULT 0 | 当前已重试次数 |
| `target_duration_seconds` | INTEGER | NOT NULL, DEFAULT 30 | 期望广告成片时长 |
| `ad_tone` | VARCHAR 64 | — | 广告风格，如 emotional / humor |
| `extra_params` | JSONB | — | 扩展参数，如 prompt_hint |
| `created_at` | TIMESTAMPTZ | NOT NULL, DEFAULT NOW | 创建时间 |
| `updated_at` | TIMESTAMPTZ | NOT NULL, DEFAULT NOW | 最后更新时间 |

**与状态机的核心关联**：
- `status` 字段直接映射第 1.1 章的 8 个状态枚举
- `failure_step` 记录的值 = 状态枚举字面量（如 `'ANALYZING'`），用于定点重试
- `progress_pct` 在每个阶段有固定参考值：AUDIO_EXTRACTING=10, ASR_PROCESSING=30, ANALYZING=50, SCRIPT_GENERATING=70, RENDERING=85, SUCCEEDED=100

```sql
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
```

---

### 5.2 job_files（任务关联文件表）

**职责**：记录任务全生命周期中产生的所有文件（源视频、提取音频、SRT 字幕、广告成片等）。每个阶段产出文件时追加一条记录。

**写入时机**：

| 时机 | file_type 值 | 来源阶段 |
|---|---|---|
| 阶段 0 — 上传 | `SOURCE_VIDEO` | API 层 |
| 阶段 1 — 音频提取完毕 | `EXTRACTED_AUDIO` | AUDIO_EXTRACTING |
| 阶段 2 — SRT 生成完毕 | `SUBTITLE_SRT` | ASR_PROCESSING |
| 阶段 2 — ASR 原始 JSON | `ASR_RAW` | ASR_PROCESSING |
| 阶段 5 — 渲染导出 | `OUTPUT_VIDEO` | RENDERING |

**字段设计**：

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| `id` | UUID | PK | 文件记录主键 |
| `job_id` | UUID | FK -> jobs, ON DELETE CASCADE | 所属任务 |
| `file_type` | VARCHAR 32 | NOT NULL | 文件类型标识 |
| `storage_key` | TEXT | NOT NULL | 本地相对路径或对象存储 Key |
| `access_url` | TEXT | — | 可访问 URL |
| `size_bytes` | BIGINT | — | 文件大小 |
| `created_at` | TIMESTAMPTZ | NOT NULL, DEFAULT NOW | 记录创建时间 |

```sql
CREATE TABLE job_files (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  job_id UUID NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
  file_type VARCHAR(32) NOT NULL,
  storage_key TEXT NOT NULL,
  access_url TEXT,
  size_bytes BIGINT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
```

---

### 5.3 subtitles（字幕时间轴表）

**职责**：存储 ASR 识别并清洗后的逐句字幕，包含精确到毫秒的时间戳和置信度。是后续 LLM 剧情分析的核心输入数据。

**写入时机**：仅在 **阶段 2（ASR_PROCESSING）** 中批量插入。清洗逻辑包括：空文本过滤、负时间戳修正、重叠区间合并。

**字段设计**：

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| `id` | UUID | PK | 字幕条目主键 |
| `job_id` | UUID | FK -> jobs, ON DELETE CASCADE | 所属任务 |
| `sequence_index` | INTEGER | NOT NULL, UNIQUE with job_id | 字幕序号（与 SRT 序号对应） |
| `start_ms` | INTEGER | NOT NULL, CHECK >= 0 | 起始时间（毫秒） |
| `end_ms` | INTEGER | NOT NULL, CHECK > start_ms | 结束时间（毫秒） |
| `text_original` | TEXT | NOT NULL | ASR 原始识别文本 |
| `confidence` | NUMERIC 4,3 | — | ASR 置信度 0.000 ~ 1.000 |
| `created_at` | TIMESTAMPTZ | NOT NULL, DEFAULT NOW | 创建时间 |

**与状态机的关联**：
- 仅在 `ASR_PROCESSING` 阶段写入
- 如果批量 INSERT 失败，任务将在此阶段重试或降级为 `FAILED`（`failure_step = 'ASR_PROCESSING'`）
- 写入成功后，下一阶段（ANALYZING）通过 `job_id` 查询全量字幕，拼接为 SRT 文本喂给 LLM

```sql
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
```

---

### 5.4 scene_clips（场景片段表）

**职责**：存储 LLM 剧情分析的输出结果 —— 每行代表视频中一个语义场景段落，包含时间范围、情感标签和广告价值评分。

**写入时机**：仅在 **阶段 3（ANALYZING）** 中批量插入。

**字段设计**：

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| `id` | UUID | PK | 场景主键 |
| `job_id` | UUID | FK -> jobs, ON DELETE CASCADE | 所属任务 |
| `clip_index` | SMALLINT | NOT NULL, UNIQUE with job_id | 场景序号（0 开始） |
| `start_ms` | INTEGER | NOT NULL | 场景起始时间（毫秒） |
| `end_ms` | INTEGER | NOT NULL | 场景结束时间（毫秒） |
| `emotion` | VARCHAR 32 | — | 情感标签（如 SUSPENSE / ROMANCE / CONFLICT） |
| `ad_value_score` | NUMERIC 3,2 | — | 广告价值评分 0.00 ~ 1.00 |
| `llm_raw_output` | JSONB | — | LLM 返回的原始 JSON，用于审计 |
| `created_at` | TIMESTAMPTZ | NOT NULL, DEFAULT NOW | 创建时间 |

**与状态机的关联**：
- 仅在 `ANALYZING` 阶段写入
- 数据由 LLM 结构化输出经 Pydantic Schema 校验后入库
- 是下一阶段 `SCRIPT_GENERATING` 的核心输入（按 `ad_value_score DESC` 排序选取高价值片段）

```sql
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
```

---

### 5.5 ad_scripts（广告剪辑脚本表）

**职责**：存储 LLM 生成的可执行剪辑脚本（JSONB），支持同一任务的多版本管理。`script_json` 字段即为 MoviePy 渲染器直接消费的 `EditScript` 数据。

**写入时机**：仅在 **阶段 4（SCRIPT_GENERATING）** 中插入。

**字段设计**：

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| `id` | UUID | PK | 脚本主键 |
| `job_id` | UUID | FK -> jobs, ON DELETE CASCADE | 所属任务 |
| `version` | SMALLINT | NOT NULL, DEFAULT 1, UNIQUE with job_id | 脚本版本号 |
| `is_active` | BOOLEAN | NOT NULL, DEFAULT TRUE | 当前生效版本标识 |
| `script_json` | JSONB | NOT NULL | **强约束 EditScript JSON**，MoviePy 直接消费 |
| `llm_raw_output` | TEXT | — | LLM 完整原始输出，用于审计与回溯 |
| `created_at` | TIMESTAMPTZ | NOT NULL, DEFAULT NOW | 创建时间 |
| `updated_at` | TIMESTAMPTZ | NOT NULL, DEFAULT NOW | 最后更新时间 |

**与状态机的关联**：
- 仅在 `SCRIPT_GENERATING` 阶段写入
- `script_json` 必须通过 Pydantic `EditScript` Schema 校验后才允许入库，否则触发重试
- `is_active = TRUE` 的记录被 `RENDERING` 阶段读取并消费
- 如果 LLM 持续生成不合格 JSON 导致 3 次重试全部失败，`jobs.failure_step = 'SCRIPT_GENERATING'`

```sql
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
```

---

### 5.6 llm_call_logs（LLM 调用日志表）

**职责**：不可变的审计日志表，记录每一次 LLM 调用的 Provider、Model、Token 消耗、费用、延迟和状态。用于成本对账和性能分析。

**写入时机**：在 **阶段 3（ANALYZING）** 和 **阶段 4（SCRIPT_GENERATING）** 各写入至少一条记录。每次 LLM 调用（含重试）都产生一条日志。

**字段设计**：

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| `id` | UUID | PK | 日志主键 |
| `job_id` | UUID | FK -> jobs, ON DELETE SET NULL | 关联任务（允许 NULL 以保留孤立日志） |
| `provider` | VARCHAR 64 | NOT NULL | 如 'openai' / 'anthropic' / 'qwen' |
| `model_name` | VARCHAR 128 | NOT NULL | 如 'gpt-4o' / 'claude-3-5-sonnet' |
| `call_purpose` | VARCHAR 64 | NOT NULL | 调用用途：'SCENE_ANALYSIS' 或 'SCRIPT_GENERATION' |
| `status` | VARCHAR 32 | NOT NULL | 调用状态：SUCCESS / FAILED / TIMEOUT / RATE_LIMITED |
| `prompt_tokens` | INTEGER | NOT NULL, DEFAULT 0 | Prompt Token 数 |
| `completion_tokens` | INTEGER | NOT NULL, DEFAULT 0 | Completion Token 数 |
| `cost_usd` | NUMERIC 10,6 | NOT NULL, DEFAULT 0 | 本次调用费用（美元） |
| `latency_ms` | INTEGER | — | 端到端延迟（毫秒） |
| `error_message` | TEXT | — | 失败时的错误信息 |
| `called_at` | TIMESTAMPTZ | NOT NULL, DEFAULT NOW | 调用时间（不可变） |

**与状态机的关联**：
- `ANALYZING` 阶段：`call_purpose = 'SCENE_ANALYSIS'`
- `SCRIPT_GENERATING` 阶段：`call_purpose = 'SCRIPT_GENERATION'`
- 每次 Celery 重试也会新增一条日志（`status = 'FAILED'` / `'TIMEOUT'`）
- 任务成功后，可通过 `SUM(cost_usd) WHERE job_id = ?` 计算总费用

```sql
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
```

---

### 5.7 render_tasks（渲染任务表）

**职责**：记录 MoviePy 渲染的执行状态、进度和产出文件。每个 Job 在渲染阶段创建一条 render_task 记录。

**写入时机**：仅在 **阶段 5（RENDERING）** 中。渲染开始时 INSERT，渲染过程中 UPDATE `progress_pct`，渲染结束时 UPDATE `status` 和 `output_file_id`。

**字段设计**：

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| `id` | UUID | PK | 渲染任务主键 |
| `job_id` | UUID | FK -> jobs, ON DELETE CASCADE | 所属任务 |
| `status` | VARCHAR 32 | NOT NULL, DEFAULT 'PENDING' | 渲染状态：PENDING / RUNNING / SUCCEEDED / FAILED |
| `progress_pct` | SMALLINT | NOT NULL, DEFAULT 0 | 渲染进度 0-100 |
| `output_file_id` | UUID | — | 渲染成功后关联 job_files 中的 OUTPUT_VIDEO 记录 |
| `error_message` | TEXT | — | 渲染失败时的错误信息 |
| `created_at` | TIMESTAMPTZ | NOT NULL, DEFAULT NOW | 创建时间 |
| `updated_at` | TIMESTAMPTZ | NOT NULL, DEFAULT NOW | 最后更新时间 |

**与状态机的关联**：
- 渲染开始：INSERT `status = 'PENDING'`，随即更新为 `'RUNNING'`
- 渲染进度：UPDATE `progress_pct`，同时 Redis 广播细粒度进度事件
- 渲染成功：UPDATE `status = 'SUCCEEDED'`，`output_file_id` 指向 `job_files` 中新增的 OUTPUT_VIDEO
- 渲染失败：UPDATE `status = 'FAILED'`，`error_message` 记录 MoviePy 异常堆栈摘要

```sql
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

### 5.8 状态流转与表写入映射（全景视图）

下表以"状态流转"为主轴，汇总每个阶段涉及的表操作：

| 阶段状态 | INSERT 的表 | UPDATE 的表 | 主要数据 |
|---|---|---|---|
| `CREATED` | `jobs`, `job_files` | — | 任务初始记录 + SOURCE_VIDEO 文件 |
| `AUDIO_EXTRACTING` | `job_files` | `jobs` | EXTRACTED_AUDIO 文件 + status/progress |
| `ASR_PROCESSING` | `subtitles`, `job_files` | `jobs` | 批量字幕 + SUBTITLE_SRT/ASR_RAW 文件 |
| `ANALYZING` | `scene_clips`, `llm_call_logs` | `jobs` | 场景分析结果 + LLM 调用日志 |
| `SCRIPT_GENERATING` | `ad_scripts`, `llm_call_logs` | `jobs` | 剪辑脚本 JSONB + LLM 调用日志 |
| `RENDERING` | `render_tasks`, `job_files` | `jobs`, `render_tasks` | 渲染进度 + OUTPUT_VIDEO 文件 |
| `SUCCEEDED` | — | `jobs` | 终态标记，progress_pct = 100 |
| `FAILED` | — | `jobs` | 终态标记 + failure_reason/failure_step |

### 5.9 表关系 ER 图

```mermaid
erDiagram
    jobs ||--o{ job_files : "产出文件"
    jobs ||--o{ subtitles : "ASR字幕"
    jobs ||--o{ scene_clips : "场景分析"
    jobs ||--o{ ad_scripts : "剪辑脚本"
    jobs ||--o{ llm_call_logs : "调用审计"
    jobs ||--o{ render_tasks : "渲染记录"

    jobs {
        UUID id PK
        job_status status
        SMALLINT progress_pct
        VARCHAR original_filename
        TEXT failure_reason
        VARCHAR failure_step
        SMALLINT retry_count
    }

    job_files {
        UUID id PK
        UUID job_id FK
        VARCHAR file_type
        TEXT storage_key
    }

    subtitles {
        UUID id PK
        UUID job_id FK
        INTEGER sequence_index
        INTEGER start_ms
        INTEGER end_ms
        TEXT text_original
    }

    scene_clips {
        UUID id PK
        UUID job_id FK
        SMALLINT clip_index
        INTEGER start_ms
        INTEGER end_ms
        VARCHAR emotion
        NUMERIC ad_value_score
    }

    ad_scripts {
        UUID id PK
        UUID job_id FK
        SMALLINT version
        BOOLEAN is_active
        JSONB script_json
    }

    llm_call_logs {
        UUID id PK
        UUID job_id FK
        VARCHAR provider
        VARCHAR model_name
        VARCHAR call_purpose
        VARCHAR status
        NUMERIC cost_usd
    }

    render_tasks {
        UUID id PK
        UUID job_id FK
        VARCHAR status
        SMALLINT progress_pct
        UUID output_file_id
    }
```

---

### 5.10 建表完整 SQL（可直接执行）

> 以下 SQL 合并了 5.1 ~ 5.7 各表的精简版定义，可在干净的 PostgreSQL 15+ 实例上直接执行。

```sql
CREATE EXTENSION IF NOT EXISTS "pgcrypto";

CREATE TYPE job_status AS ENUM (
  'CREATED','AUDIO_EXTRACTING','ASR_PROCESSING','ANALYZING',
  'SCRIPT_GENERATING','RENDERING','SUCCEEDED','FAILED'
);

-- 5.1 jobs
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

-- 5.2 job_files
CREATE TABLE job_files (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  job_id UUID NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
  file_type VARCHAR(32) NOT NULL,
  storage_key TEXT NOT NULL,
  access_url TEXT,
  size_bytes BIGINT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 5.3 subtitles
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

-- 5.4 scene_clips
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

-- 5.5 ad_scripts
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

-- 5.6 llm_call_logs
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

-- 5.7 render_tasks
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