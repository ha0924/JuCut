# 短剧广告剪辑 Agent — 项目开发规范

> **版本**: v1.0 | **日期**: 2026-03-25
>
> 本文档是项目所有开发工作的行为准则。新增功能、修改代码、Code Review 均以本文档为基准。
> 规范如有调整，需同步更新本文档并注明版本号。

---

## 目录

1. [总体原则](#1-总体原则)
2. [后端规范 — 分层与职责](#2-后端规范--分层与职责)
3. [后端规范 — 命名约定](#3-后端规范--命名约定)
4. [后端规范 — 数据库操作](#4-后端规范--数据库操作)
5. [后端规范 — 错误处理](#5-后端规范--错误处理)
6. [后端规范 — 日志](#6-后端规范--日志)
7. [后端规范 — LLM 调用](#7-后端规范--llm-调用)
8. [前端规范 — 分层与职责](#8-前端规范--分层与职责)
9. [前端规范 — 命名约定](#9-前端规范--命名约定)
10. [前端规范 — SSE 与 API 调用](#10-前端规范--sse-与-api-调用)
11. [Git 规范](#11-git-规范)
12. [文件与目录规范](#12-文件与目录规范)

---

## 1. 总体原则

### 1.1 核心价值观（按优先级）

1. **正确性优先**：能稳定运行，比代码漂亮更重要
2. **可读性优先**：代码是写给人看的，其次才是机器
3. **简单性优先**：不引入没有必要的抽象，不过度设计
4. **一致性优先**：已有的写法，即使不完美，也要统一遵守，不要各写各的

### 1.2 强制规则与建议规则

本文档中使用以下标记区分规则级别：

- 🔴 **[强制]** — 必须遵守，Code Review 中任何违反均为 Block
- 🟡 **[建议]** — 原则上遵守，有充分理由时可偏离，但需在代码中注释说明
- 🔵 **[参考]** — 示例或最佳实践，供参考

### 1.3 分层调用规则（最重要）

```
接入层(api)
   ↓ 只能调用
编排层(orchestration)
   ↓ 只能调用
领域层(domain) ←→ AI层(ai)
   ↓ 只能调用
基础设施层(services)
   ↓ 只能调用
数据层(db/repositories)
```

🔴 **[强制]** 禁止跨层调用。例如：
- `api/` 不能直接 import `db/repositories/`
- `ai/` 不能直接 import `services/media/`
- `services/` 不能 import `domain/`

---

## 2. 后端规范 — 分层与职责

### 2.1 接入层 `api/routers/`

**职责**：仅做 HTTP 协议转换，无业务逻辑。

**允许做**：
- 接收并校验 HTTP 请求参数（Pydantic Schema）
- 调用 `domain/` 层 Service
- 返回 HTTP 响应

**禁止做**：
- 直接查询数据库
- 直接调用 `services/`、`ai/`
- 包含任何业务判断逻辑（if job.status == ...）

🔵 **[参考]** 标准 Router 写法：

```python
# api/routers/jobs.py

from fastapi import APIRouter, Depends, UploadFile, File
from sqlalchemy.ext.asyncio import AsyncSession
from api.deps import get_db
from domain.job_service import JobService
from schemas.job import JobCreateRequest, JobOut

router = APIRouter(prefix="/api/jobs", tags=["jobs"])


@router.post("", response_model=JobOut, status_code=202)
async def create_job(
    file: UploadFile = File(...),
    target_duration: int = 30,
    ad_tone: str = "emotional",
    db: AsyncSession = Depends(get_db),
):
    """上传视频并创建处理任务。"""
    service = JobService(db)
    job = await service.create_job(
        file=file,
        target_duration=target_duration,
        ad_tone=ad_tone,
    )
    return JobOut.model_validate(job)
```

---

### 2.2 编排层 `orchestration/`

**职责**：驱动任务流水线，推进状态机，不包含业务细节。

**允许做**：
- 按顺序调用各领域服务/AI服务
- 更新任务状态（通过 JobService）
- 处理阶段级别的异常（捕获后 fail job）

**禁止做**：
- 包含任何业务逻辑（不判断剧情内容）
- 直接写数据库
- 直接调用 FFmpeg / LLM

🔵 **[参考]** 标准编排写法：

```python
# orchestration/job_orchestrator.py

class JobOrchestrator:

    async def run(self, job_id: str, db: AsyncSession) -> None:
        job_svc = JobService(db)
        try:
            # 每个阶段：先推进状态，再执行，捕获异常
            await job_svc.advance(job_id, JobStatus.AUDIO_EXTRACTING)
            audio_path = await self._extract_audio(job_id, db)

            await job_svc.advance(job_id, JobStatus.ASR_PROCESSING)
            subtitles = await self._run_asr(job_id, audio_path, db)

            await job_svc.advance(job_id, JobStatus.ANALYZING)
            scenes = await self._analyze(job_id, subtitles, db)

            # ... 后续阶段

            await job_svc.advance(job_id, JobStatus.SUCCEEDED)

        except Exception as e:
            logger.exception("Pipeline failed for job %s", job_id)
            await job_svc.fail(job_id, error=str(e))
```

---

### 2.3 领域层 `domain/`

**职责**：封装 Job/Result 的业务规则，是状态机的守门人。

**允许做**：
- Job 的增删改查（通过 Repository）
- 状态机转换规则校验
- 结果数据组装

**禁止做**：
- 直接调用 FFmpeg、LLM、ASR
- 直接执行 SQL（必须通过 Repository）

🔵 **[参考]** 标准 Service 写法：

```python
# domain/job_service.py

class JobService:
    def __init__(self, db: AsyncSession):
        self.repo = JobRepository(db)

    async def advance(self, job_id: str, new_status: JobStatus) -> Job:
        job = await self.repo.get_or_raise(job_id)
        if new_status not in VALID_TRANSITIONS[job.status]:
            raise InvalidStatusTransitionError(job.status, new_status)
        job.status = new_status
        job.updated_at = datetime.utcnow()
        return await self.repo.save(job)

    async def fail(self, job_id: str, error: str) -> Job:
        job = await self.repo.get_or_raise(job_id)
        job.status = JobStatus.FAILED
        job.failure_reason = error
        job.failed_at = datetime.utcnow()
        return await self.repo.save(job)
```

---

### 2.4 AI 层 `ai/`

**职责**：封装所有 LLM 调用，输出结构化结果。

**允许做**：
- 构造 Prompt
- 调用 `llm_client.py` 发送请求
- 解析 LLM 输出，转为 Pydantic 对象
- 处理 LLM 输出格式异常（降级、重试）

**禁止做**：
- 直接写数据库
- 直接调用 FFmpeg / ASR
- 在 Prompt 中硬编码具体任务 ID 或文件路径

🔵 **[参考]** 标准 AI 模块写法：

```python
# ai/video_analyzer.py

class VideoAnalyzer:

    async def analyze(self, subtitle_text: str) -> list[SceneClipData]:
        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user",   "content": f"字幕内容：\n{subtitle_text}"},
        ]
        raw = await chat(messages, temperature=0.3)
        return self._parse(raw)

    def _parse(self, raw: str) -> list[SceneClipData]:
        # 去除 markdown 代码块
        raw = re.sub(r"```[a-z]*\n?", "", raw).strip()
        try:
            data = json.loads(raw)
            return [SceneClipData(**item) for item in data]
        except (json.JSONDecodeError, ValidationError) as e:
            logger.warning("LLM 输出解析失败，使用降级结果: %s", e)
            return self._fallback_scene()
```

---

### 2.5 基础设施层 `services/`

**职责**：封装外部依赖（FFmpeg、ASR API、存储），对上层暴露干净接口。

**允许做**：
- 调用外部 API / 命令行工具
- 文件读写
- 实现抽象接口（IAsrService、IVideoRenderer）

**禁止做**：
- 包含业务逻辑
- 直接写 Job 状态到数据库
- 跨 services 子模块互相调用

🔵 **[参考]** 标准 Service 写法：

```python
# services/asr/whisper_asr_service.py

class WhisperAsrService(IAsrService):
    """调用 OpenAI Whisper API 进行语音识别。"""

    async def transcribe(self, audio_path: str) -> SubtitleTimeline:
        async with aiofiles.open(audio_path, "rb") as f:
            audio_bytes = await f.read()

        response = await self._client.audio.transcriptions.create(
            model="whisper-1",
            file=("audio.wav", audio_bytes, "audio/wav"),
            response_format="verbose_json",
            language="zh",
            timestamp_granularities=["segment"],
        )
        return self._to_timeline(response)

    def _to_timeline(self, response) -> SubtitleTimeline:
        segments = [
            SubtitleSegment(
                start_ms=int(seg.start * 1000),
                end_ms=int(seg.end * 1000),
                text=seg.text.strip(),
            )
            for seg in response.segments
        ]
        return SubtitleTimeline(segments=segments)
```

---

### 2.6 数据层 `db/repositories/`

**职责**：数据库读写的唯一入口，封装所有 SQL 操作。

**允许做**：
- SELECT / INSERT / UPDATE / DELETE
- 简单查询条件组合
- 批量操作

**禁止做**：
- 包含业务逻辑（不做状态判断）
- 返回 ORM 对象给上层以外的地方（上层拿到后立即转 Pydantic）

🔵 **[参考]** 标准 Repository 写法：

```python
# db/repositories/job_repo.py

class JobRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get(self, job_id: str) -> Job | None:
        result = await self.db.execute(
            select(Job).where(Job.id == job_id)
        )
        return result.scalar_one_or_none()

    async def get_or_raise(self, job_id: str) -> Job:
        job = await self.get(job_id)
        if job is None:
            raise JobNotFoundError(job_id)
        return job

    async def save(self, job: Job) -> Job:
        self.db.add(job)
        await self.db.flush()
        await self.db.refresh(job)
        return job

    async def list_by_tenant(
        self, tenant_id: str, limit: int = 20, offset: int = 0
    ) -> list[Job]:
        result = await self.db.execute(
            select(Job)
            .where(Job.tenant_id == tenant_id, Job.deleted_at.is_(None))
            .order_by(Job.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(result.scalars().all())
```

---

## 3. 后端规范 — 命名约定

### 3.1 文件命名

| 类型 | 规则 | 示例 |
|---|---|---|
| 所有 Python 文件 | `snake_case.py` | `job_service.py` |
| Router 文件 | 资源名复数 | `jobs.py`, `files.py` |
| Service 文件 | `{名词}_service.py` | `job_service.py`, `whisper_asr_service.py` |
| Repository 文件 | `{名词}_repo.py` | `job_repo.py` |
| ORM Model 文件 | 资源名单数 | `job.py`, `subtitle.py` |
| Schema 文件 | 资源名单数 | `job.py`（在 schemas/ 下） |
| 接口文件 | `{名词}_interface.py` | `asr_interface.py`, `renderer_interface.py` |
| Prompt 文件 | `{功能}_prompt.py` | `analyzer_prompt.py` |

### 3.2 类命名

| 类型 | 规则 | 示例 |
|---|---|---|
| Service 类 | `{名词}Service` | `JobService`, `ResultService` |
| Repository 类 | `{名词}Repository` | `JobRepository` |
| ORM Model 类 | `{名词}` PascalCase | `Job`, `SceneClip` |
| Pydantic Schema | `{名词}{用途}` | `JobOut`, `JobCreateRequest`, `SceneClipOut` |
| 抽象接口 | `I{名词}` | `IAsrService`, `IVideoRenderer` |
| 具体实现 | `{实现名}{接口名去掉I}` | `WhisperAsrService`, `MoviePyRenderer` |
| 异常类 | `{名词}Error` | `JobNotFoundError`, `InvalidStatusTransitionError` |

### 3.3 变量与函数命名

| 类型 | 规则 | 示例 |
|---|---|---|
| 普通变量 | `snake_case` | `job_id`, `audio_path` |
| 常量 | `UPPER_SNAKE_CASE` | `MAX_RETRIES`, `STAGE_LABELS` |
| 异步函数 | `async def snake_case` | `async def get_job()` |
| 私有方法 | `_snake_case` | `def _parse_response()` |
| 布尔变量 | `is_/has_/can_` 前缀 | `is_active`, `has_subtitles` |

### 3.4 数据库字段命名

🔴 **[强制]** 所有数据库字段使用 `snake_case`，与 Python 保持一致。

| 类型 | 规则 | 示例 |
|---|---|---|
| 主键 | `id` | `id UUID PRIMARY KEY` |
| 外键 | `{表名单数}_id` | `job_id`, `user_id` |
| 时间戳 | `{动词过去式}_at` | `created_at`, `failed_at` |
| 布尔 | `is_/has_` 前缀 | `is_active`, `is_deleted` |
| 枚举字段 | 与枚举类型同名 | `status job_status` |
| JSON 扩展字段 | `extra_params` / `{名}_meta` | `extra_params JSONB` |

### 3.5 API 路径命名

🔴 **[强制]** API 路径全部使用复数小写短横线分隔（kebab-case）。

```
✅ 正确
GET    /api/jobs
POST   /api/jobs
GET    /api/jobs/{job_id}
GET    /api/jobs/{job_id}/events       ← SSE 端点
GET    /api/jobs/{job_id}/result
GET    /api/files/{job_id}/{filename}

❌ 错误
GET    /api/getJob
GET    /api/Job/{id}
GET    /api/jobs/{job_id}/getResult
```

---

## 4. 后端规范 — 数据库操作

### 4.1 Session 管理

🔴 **[强制]** 数据库 Session 通过 FastAPI 依赖注入，禁止手动创建 Session。

```python
# api/deps.py — 唯一 Session 来源
async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with async_session_factory() as session:
        async with session.begin():
            yield session
```

🔴 **[强制]** Session 不得跨请求持有。BackgroundTask 中需单独创建 Session：

```python
# orchestration/job_orchestrator.py
async def run(self, job_id: str) -> None:
    async with async_session_factory() as db:
        async with db.begin():
            await self._do_pipeline(job_id, db)
```

### 4.2 事务边界

🟡 **[建议]** 一个业务操作（如"推进状态+写文件记录"）放在同一个事务中。

🔴 **[强制]** 不在循环中逐条 INSERT，使用批量操作：

```python
# ✅ 批量插入字幕
await db.execute(insert(Subtitle), subtitle_dicts)

# ❌ 禁止
for item in subtitles:
    db.add(Subtitle(**item))
    await db.flush()
```

### 4.3 ORM 模型规范

🔴 **[强制]** 每张表对应一个 ORM 文件，文件名与表名一致（单数）。

🔴 **[强制]** 所有 ORM Model 继承统一 `Base`，不自己定义 metadata：

```python
# db/base.py
from sqlalchemy.orm import DeclarativeBase

class Base(DeclarativeBase):
    pass
```

🔵 **[参考]** 标准 ORM Model 写法：

```python
# db/models/job.py
from sqlalchemy import String, Integer, Enum as PgEnum, TIMESTAMP
from sqlalchemy.orm import Mapped, mapped_column
from db.base import Base
from db.enums import JobStatus
import uuid

class Job(Base):
    __tablename__ = "jobs"

    id: Mapped[str] = mapped_column(
        String, primary_key=True, default=lambda: str(uuid.uuid4())
    )
    tenant_id: Mapped[str] = mapped_column(String, nullable=False)
    status: Mapped[JobStatus] = mapped_column(
        PgEnum(JobStatus, name="job_status"), nullable=False, default=JobStatus.CREATED
    )
    progress_pct: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    # ... 其他字段

    created_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True), nullable=False, default=datetime.utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True), nullable=False, default=datetime.utcnow
    )
```

### 4.4 迁移规范

🔴 **[强制]** 任何数据库 Schema 变更必须通过 Alembic 迁移文件，禁止手动修改表结构。

🔴 **[强制]** 迁移文件命名格式：`{序号:03d}_{简短描述}.py`，如 `001_initial_schema.py`、`002_add_jobs_priority_column.py`。

🟡 **[建议]** 每个迁移文件只做一件事，不把多个不相关的变更合并到一个文件。

---

## 5. 后端规范 — 错误处理

### 5.1 异常分类

项目中只使用以下两类异常：

| 类型 | 场景 | 处理方式 |
|---|---|---|
| **业务异常**（自定义） | 状态机非法转换、资源不存在、参数不合法 | 抛出自定义 `XxxError`，在 Router 层转为 HTTPException |
| **系统异常**（内置） | 网络超时、数据库连接失败、外部 API 报错 | 在编排层捕获，记录日志，将 Job 置为 FAILED |

🔴 **[强制]** 禁止在 Repository / Service 中 `try: ... except: pass` 吞掉异常。

### 5.2 自定义异常定义

所有自定义异常集中在 `utils/exceptions.py`：

```python
# utils/exceptions.py

class AppError(Exception):
    """项目异常基类。"""
    pass

class JobNotFoundError(AppError):
    def __init__(self, job_id: str):
        super().__init__(f"Job not found: {job_id}")
        self.job_id = job_id

class InvalidStatusTransitionError(AppError):
    def __init__(self, from_status: str, to_status: str):
        super().__init__(f"Invalid transition: {from_status} → {to_status}")

class LLMParseError(AppError):
    """LLM 返回内容无法解析为预期格式。"""
    pass
```

### 5.3 Router 层统一异常处理

```python
# main.py — 全局异常处理器

@app.exception_handler(JobNotFoundError)
async def job_not_found_handler(request, exc: JobNotFoundError):
    return JSONResponse(status_code=404, content={"detail": str(exc)})

@app.exception_handler(InvalidStatusTransitionError)
async def invalid_transition_handler(request, exc):
    return JSONResponse(status_code=409, content={"detail": str(exc)})

@app.exception_handler(AppError)
async def app_error_handler(request, exc: AppError):
    return JSONResponse(status_code=400, content={"detail": str(exc)})
```

### 5.4 编排层异常处理

```python
# orchestration/job_orchestrator.py
try:
    # ... 流水线各阶段
except AppError as e:
    # 业务异常：已知错误，记录 warning
    logger.warning("Job %s business error: %s", job_id, e)
    await job_svc.fail(job_id, str(e))
except Exception as e:
    # 系统异常：未知错误，记录 exception（含完整堆栈）
    logger.exception("Job %s unexpected error", job_id)
    await job_svc.fail(job_id, f"内部错误: {type(e).__name__}")
```

---

## 6. 后端规范 — 日志

### 6.1 日志级别使用规则

| 级别 | 使用场景 |
|---|---|
| `DEBUG` | 开发调试信息，生产环境不展示 |
| `INFO` | 关键业务节点（任务创建、阶段推进、任务完成） |
| `WARNING` | 可恢复的异常（LLM 解析失败降级、ASR 置信度低） |
| `ERROR` | 不可恢复的错误，导致任务失败 |
| `EXCEPTION` | 带完整堆栈的错误（使用 `logger.exception()`） |

### 6.2 日志格式规范

🔴 **[强制]** 每条日志必须包含 `job_id`（如果有的话）：

```python
# ✅ 正确 — 包含 job_id，便于追踪
logger.info("Job %s advanced to %s", job_id, new_status)
logger.warning("Job %s LLM parse failed, using fallback: %s", job_id, error)

# ❌ 错误 — 无法追踪是哪个任务
logger.info("Advanced to ANALYZING")
logger.warning("LLM parse failed")
```

🔴 **[强制]** 使用 `%s` 占位符，不使用 f-string（避免日志级别未触发时仍然格式化字符串）：

```python
# ✅ 正确
logger.debug("Processing segment %s of %s", i, total)

# ❌ 错误
logger.debug(f"Processing segment {i} of {total}")
```

### 6.3 获取 Logger

每个模块顶部统一获取 logger：

```python
# 每个文件顶部
import logging
logger = logging.getLogger(__name__)
```

---

## 7. 后端规范 — LLM 调用

### 7.1 统一调用入口

🔴 **[强制]** 所有 LLM 调用必须通过 `ai/llm_client.py` 中的 `chat()` 函数，禁止在其他地方直接实例化 LLM 客户端。

### 7.2 Prompt 管理

🔴 **[强制]** Prompt 不能散落在业务代码中。每个 AI 模块的 Prompt 定义在本模块文件顶部的常量中：

```python
# ai/video_analyzer.py

SYSTEM_PROMPT = """
你是一位专业的短剧剪辑顾问。
根据提供的字幕文件，识别最具情感冲击力的场景片段，适合制作广告切片。

输出要求：
- 以 JSON 数组返回
- 每个元素包含字段：clip_index, start_ms, end_ms, emotion, tension_score, ad_value_score, scene_title, scene_summary, key_quote
- 不要输出任何其他文字，只输出合法 JSON
""".strip()
```

🟡 **[建议]** 复杂的 Prompt 抽取到 `ai/prompts/` 目录下独立文件，便于迭代和版本管理。

### 7.3 LLM 输出解析规范

🔴 **[强制]** LLM 输出解析必须有降级处理，不能因 LLM 格式抖动导致整个任务 FAILED：

```python
def _parse(self, raw: str) -> list[SceneClipData]:
    # 1. 去除 markdown 代码块包裹
    raw = re.sub(r"```(?:json)?\n?", "", raw).strip()

    # 2. 尝试解析
    try:
        data = json.loads(raw)
        return [SceneClipData.model_validate(item) for item in data]
    except (json.JSONDecodeError, ValidationError) as e:
        logger.warning("LLM output parse failed: %s | raw: %.200s", e, raw)
        # 3. 降级：返回空列表或默认值，由上层决定如何处理
        return []
```

### 7.4 LLM 调用日志

🔴 **[强制]** 每次 LLM 调用结束后，必须写入 `llm_call_logs` 表（成功和失败均需记录）：

```python
# 通过 LlmCallLogRepository 写入
await llm_log_repo.create(
    job_id=job_id,
    provider=settings.llm_provider,
    model_name=settings.llm_model,
    call_purpose=LlmCallPurpose.SCENE_ANALYSIS,
    status=LlmCallStatus.SUCCESS,
    prompt_tokens=response.usage.prompt_tokens,
    completion_tokens=response.usage.completion_tokens,
    cost_usd=calculate_cost(...),
    latency_ms=latency,
)
```

---

## 8. 前端规范 — 分层与职责

### 8.1 层次结构

```
views/          ← 页面组件，负责布局和数据协调
  └── 调用
composables/    ← 可复用逻辑（SSE、表单、权限等）
stores/         ← 全局状态（任务列表、UI状态）
  └── 调用
api/            ← 纯 HTTP 调用，不含任何业务逻辑
components/     ← 纯展示组件，只接收 props，通过 emit 向上通信
```

### 8.2 各层职责

**`views/`**（页面）：
- 负责页面级布局
- 整合 composables、stores、components
- 包含页面级别的业务逻辑（跳转、错误提示）
- 🔴 **[强制]** 不直接调用 `api/`，必须通过 store 或 composable

**`composables/`**（组合式函数）：
- 封装带状态的可复用逻辑
- 每个 composable 专注一件事（SSE 连接、文件上传进度等）
- 🔴 **[强制]** 文件名和函数名以 `use` 开头

**`stores/`**（Pinia）：
- 存放跨组件共享的状态（任务列表、全局 loading）
- 🟡 **[建议]** 单个 store 文件不超过 100 行，超过则拆分
- 🔴 **[强制]** 不在 store 中直接操作 DOM

**`api/`**（接口层）：
- 每个函数只做一件事：发请求，返回数据
- 🔴 **[强制]** 不包含业务逻辑，不做任何条件判断
- 🔴 **[强制]** 所有请求通过 `api/client.js` 的 Axios 实例

**`components/`**（展示组件）：
- 只接收 `props`，只通过 `emit` 通信
- 不调用 api，不使用 store（除非是纯 UI store）

---

## 9. 前端规范 — 命名约定

### 9.1 文件命名

| 类型 | 规则 | 示例 |
|---|---|---|
| View 组件 | `{名词}View.vue` PascalCase | `JobDetailView.vue` |
| 普通组件 | `{名词}.vue` PascalCase | `JobStatusBadge.vue`, `ScriptPanel.vue` |
| Composable | `use{名词}.js` camelCase | `useJobSSE.js`, `useUpload.js` |
| Pinia Store | `{名词}.js` camelCase | `jobs.js`, `ui.js` |
| API 模块 | `{资源名}.js` camelCase | `jobs.js`, `files.js` |

### 9.2 组件内部命名

```javascript
// 变量：camelCase
const jobId = ref('')
const isLoading = ref(false)

// 常量：UPPER_SNAKE_CASE
const POLL_INTERVAL = 3000
const TERMINAL_STATUSES = ['SUCCEEDED', 'FAILED']

// 事件名：kebab-case（emit）
emit('upload-success', job)
emit('status-change', newStatus)

// Props：camelCase（定义） → kebab-case（使用）
defineProps({ jobStatus: String })      // 定义
<JobStatusBadge job-status="..." />     // 使用
```

### 9.3 Pinia Store 规范

🔵 **[参考]** 标准 Store 写法（使用 Composition API 风格）：

```javascript
// stores/jobs.js
import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import * as jobsApi from '../api/jobs'

export const useJobsStore = defineStore('jobs', () => {
  // state — ref
  const jobs = ref([])
  const currentJob = ref(null)
  const isLoading = ref(false)

  // getters — computed
  const pendingJobs = computed(() =>
    jobs.value.filter(j => !['SUCCEEDED', 'FAILED'].includes(j.status))
  )

  // actions — async functions
  async function fetchJobs() {
    isLoading.value = true
    try {
      const { data } = await jobsApi.fetchJobs()
      jobs.value = data.jobs
    } finally {
      isLoading.value = false
    }
  }

  return { jobs, currentJob, isLoading, pendingJobs, fetchJobs }
})
```

---

## 10. 前端规范 — SSE 与 API 调用

### 10.1 SSE 标准写法

🔴 **[强制]** 所有 SSE 逻辑封装在 `composables/useJobSSE.js`，View 层直接使用，不自行创建 `EventSource`。

🔵 **[参考]** 标准 SSE Composable：

```javascript
// composables/useJobSSE.js
import { ref, onMounted, onUnmounted } from 'vue'

export function useJobSSE(jobId) {
  const status     = ref(null)
  const progressPct = ref(0)
  const stageLabel  = ref('')
  const isDone      = ref(false)
  const errorMsg    = ref(null)

  let es = null

  function connect() {
    if (!jobId) return
    es = new EventSource(`/api/jobs/${jobId}/events`)

    es.addEventListener('progress', (e) => {
      const d = JSON.parse(e.data)
      status.value      = d.status
      progressPct.value = d.progress_pct
      stageLabel.value  = d.stage_label
    })

    es.addEventListener('done', (e) => {
      const d = JSON.parse(e.data)
      status.value = d.status
      errorMsg.value = d.failure_reason ?? null
      isDone.value = true
      es.close()
    })

    es.onerror = () => {
      // 已终态则不重连
      if (isDone.value) es.close()
    }
  }

  onMounted(connect)
  onUnmounted(() => es?.close())

  return { status, progressPct, stageLabel, isDone, errorMsg }
}
```

### 10.2 API 调用规范

🔴 **[强制]** `api/` 目录下的函数只做请求，不做业务判断，不处理异常：

```javascript
// api/jobs.js — ✅ 正确：只发请求
export const uploadJob = (file, params) => {
  const form = new FormData()
  form.append('file', file)
  form.append('target_duration', params.targetDuration)
  form.append('ad_tone', params.adTone)
  return client.post('/api/jobs', form)
}

export const fetchJob    = (id) => client.get(`/api/jobs/${id}`)
export const fetchResult = (id) => client.get(`/api/jobs/${id}/result`)
export const fetchJobs   = ()   => client.get('/api/jobs')
```

🔴 **[强制]** 错误处理在 View / Composable 层：

```javascript
// views/UploadView.vue — ✅ 正确：View 层处理异常
async function handleUpload(file) {
  try {
    const { data } = await store.uploadVideo(file)
    router.push(`/jobs/${data.id}`)
  } catch (e) {
    ElMessage.error(e.response?.data?.detail ?? '上传失败，请重试')
  }
}
```

### 10.3 Axios 实例规范

🔴 **[强制]** 全局只有一个 Axios 实例，定义在 `api/client.js`：

```javascript
// api/client.js
import axios from 'axios'

const client = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || '',
  timeout: 60_000,
})

// 响应拦截器：统一处理网络错误日志
client.interceptors.response.use(
  (res) => res,
  (err) => {
    console.error('[API]', err.config?.url, err.response?.status, err.message)
    return Promise.reject(err)
  }
)

export default client
```

---

## 11. Git 规范

### 11.1 分支策略

| 分支 | 用途 | 命名规则 |
|---|---|---|
| `main` | 生产可用代码 | 固定名称 |
| `dev` | 开发集成分支 | 固定名称 |
| 功能分支 | 新功能开发 | `feat/{简短描述}` |
| 修复分支 | Bug 修复 | `fix/{简短描述}` |
| 文档分支 | 文档更新 | `docs/{简短描述}` |

示例：`feat/sse-progress-stream`、`fix/whisper-timeout`、`docs/update-api-spec`

### 11.2 Commit 信息规范

格式：`{类型}: {简短描述}`（中英文均可，不超过 60 字符）

| 类型 | 使用场景 |
|---|---|
| `feat` | 新增功能 |
| `fix` | 修复 Bug |
| `refactor` | 重构（不改变功能） |
| `docs` | 文档变更 |
| `test` | 测试相关 |
| `chore` | 构建工具、依赖更新等杂项 |
| `style` | 代码格式（不影响逻辑） |

示例：
```
feat: 实现 SSE 进度推送接口
fix: 修复 Whisper API 超时未重试的问题
feat: 新增 LLM 调用日志写入
refactor: 将状态机转换规则提取为独立常量
docs: 更新数据库设计文档
```

### 11.3 基本要求

🔴 **[强制]** 禁止直接向 `main` 分支推送代码。

🔴 **[强制]** 每次 Commit 只包含一件事，不把多个不相关改动混在一起。

🟡 **[建议]** 每个功能完成后及时提交，不积累大量改动后一次性提交。

---

## 12. 文件与目录规范

### 12.1 后端目录规范

🔴 **[强制]** 新增功能按照以下路径放置，不得随意创建新目录：

```
api/routers/      ← 新增 API 路由
domain/           ← 新增业务 Service
ai/               ← 新增 LLM 相关逻辑
services/         ← 新增外部依赖封装
db/models/        ← 新增 ORM 模型
db/repositories/  ← 新增 Repository
schemas/          ← 新增 Pydantic Schema
migrations/versions/ ← 新增 Alembic 迁移
utils/exceptions.py  ← 新增自定义异常（集中管理）
```

### 12.2 前端目录规范

🔴 **[强制]** 新增功能按照以下路径放置：

```
views/            ← 新增页面
components/       ← 新增通用展示组件
composables/      ← 新增可复用逻辑
stores/           ← 新增全局状态
api/              ← 新增 API 调用函数
```

### 12.3 存储文件路径规范

🔴 **[强制]** 任务相关文件统一存放在 `storage/{job_id}/` 目录下：

```
storage/
└── {job_id}/
    ├── {原始文件名}.mp4     # SOURCE_VIDEO
    ├── audio.wav            # EXTRACTED_AUDIO
    ├── subtitle.srt         # SUBTITLE_SRT
    ├── edit_script.json     # 剪辑脚本（非数据库字段，落盘备份）
    ├── clip_000.mp4         # CLIP_SEGMENT
    ├── clip_001.mp4
    └── output.mp4           # OUTPUT_VIDEO
```

🔴 **[强制]** 存储路径通过 `services/storage/local_storage.py` 的方法获取，禁止在其他地方硬拼路径字符串：

```python
# ✅ 正确
audio_path = storage.job_file_path(job_id, "audio.wav")

# ❌ 错误
audio_path = f"storage/{job_id}/audio.wav"
```

### 12.4 环境变量规范

🔴 **[强制]** 所有配置通过 `.env` 文件 + `config.py`（pydantic-settings）读取，禁止在代码中硬编码任何密钥、URL、模型名。

🔴 **[强制]** `.env` 文件禁止提交到 Git，只提交 `.env.example`（含说明，不含真实值）。

🟡 **[建议]** 配置项命名使用 `UPPER_SNAKE_CASE`，按功能分组加前缀：

```ini
# .env.example

# 服务配置
BACKEND_HOST=0.0.0.0
BACKEND_PORT=8000

# 数据库
DATABASE_URL=postgresql+asyncpg://user:pass@localhost:5432/drama_agent

# 存储
STORAGE_BASE_DIR=./storage

# LLM
LLM_PROVIDER=openai
LLM_MODEL=gpt-4o
OPENAI_API_KEY=sk-...

# ASR
WHISPER_MODEL=whisper-1
WHISPER_LANGUAGE=zh

# FFmpeg
FFMPEG_BIN=ffmpeg
```

---

*文档版本: v1.0 | 最后更新: 2026-03-25*
*有争议的规则或需要补充的场景，请提 Issue 或直接修改本文档并升级版本号。*
