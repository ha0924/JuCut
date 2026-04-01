"""
Layer1 接入层 - Jobs 路由
职责：
  - POST   /api/jobs            创建任务并触发 Celery pipeline
  - GET    /api/jobs            任务列表查询
  - GET    /api/jobs/{job_id}   任务状态快照
  - GET    /api/jobs/{job_id}/events   SSE 订阅
  - GET    /api/jobs/{job_id}/result   成功后结果查询
"""
import uuid
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form
from sse_starlette.sse import EventSourceResponse

from app.api.deps import get_db, get_redis
from app.db.repositories.job_file_repo import JobFileRepository
from app.db.repositories.job_repo import JobRepository
from app.services.storage.oss_storage import OSSStorage
# NOTE: start_pipeline is imported lazily inside create_job to avoid Celery
# being imported at module load time (Celery may not be installed in all envs)

router = APIRouter()


# ─────────────────────────────────────────────────────────────
# POST /api/jobs  → 创建任务
# ─────────────────────────────────────────────────────────────
@router.post("", status_code=202)
async def create_job(
    video: UploadFile = File(..., description="源视频文件"),
    target_duration_seconds: int = Form(30, description="期望广告成片时长（秒）"),
    ad_tone: str = Form(None, description="广告风格，如 emotional / humor"),
    db=Depends(get_db),
):
    """
    接收视频上传，创建 Job 记录，触发 Celery 任务链。
    立即返回 job_id，前端凭此建立 SSE 订阅。

    执行流程：
      1. 预生成 job_id（UUID），用作 OSS key 命名空间
      2. 读取视频 bytes → 上传到 OSS（SOURCE_VIDEO）
      3. 在 jobs 表 INSERT（status=CREATED）
      4. 写 job_files（SOURCE_VIDEO）
      5. 触发 Celery pipeline
      6. 返回 {job_id, status, created_at}
    """
    # Step 1: 预生成 job_id（避免 DB insert 后再重命名 OSS key）
    job_id = str(uuid.uuid4())

    # Step 2: 读取文件并上传到 OSS
    oss = OSSStorage()
    original_filename = video.filename or "video.mp4"
    data = await video.read()

    storage_key = await oss.save(
        job_id=job_id,
        file_type="SOURCE_VIDEO",
        filename=original_filename,
        data=data,
    )

    # Step 3: 在 DB 中创建 Job（status 默认 CREATED）
    job_repo = JobRepository(db)
    job = await job_repo.create(
        id=UUID(job_id),
        original_filename=original_filename,
        target_duration_seconds=target_duration_seconds,
        ad_tone=ad_tone,
    )

    # Step 4: 写 job_files 记录
    job_file_repo = JobFileRepository(db)
    await job_file_repo.create(
        job_id=UUID(job_id),
        file_type="SOURCE_VIDEO",
        storage_key=storage_key,
        size_bytes=len(data),
    )

    # Step 5: 触发 Celery pipeline（异步，不等待）
    try:
        from backend.app.workers.pipeline import start_pipeline
    except ModuleNotFoundError:
        from app.workers.pipeline import start_pipeline  # 兼容 PYTHONPATH=backend 的启动方式

    try:
        start_pipeline(job_id)
    except Exception:
        # 任务已创建成功，调度失败不应导致上传接口整体返回 500
        pass

    # Step 6: 返回响应
    return {
        "job_id": str(job.id),
        "status": job.status.value if hasattr(job.status, "value") else str(job.status),
        "created_at": job.created_at.isoformat(),
    }


# ─────────────────────────────────────────────────────────────
# GET /api/jobs  → 任务列表
# ─────────────────────────────────────────────────────────────
@router.get("")
async def list_jobs(
    page: int = 1,
    page_size: int = 20,
    db=Depends(get_db),
):
    """
    分页返回任务列表（按 created_at DESC）。
    """
    job_repo = JobRepository(db)
    items, total = await job_repo.list_jobs(page=page, page_size=page_size)
    return {
        "items": [
            {
                "job_id": str(job.id),
                "status": job.status.value if hasattr(job.status, "value") else str(job.status),
                "progress_pct": job.progress_pct,
                "original_filename": job.original_filename,
                "created_at": job.created_at.isoformat(),
            }
            for job in items
        ],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


# ─────────────────────────────────────────────────────────────
# GET /api/jobs/{job_id}  → 状态快照
# ─────────────────────────────────────────────────────────────
@router.get("/{job_id}")
async def get_job(
    job_id: UUID,
    redis=Depends(get_redis),
    db=Depends(get_db),
):
    """
    优先从 Redis Hash 快照读取任务状态，Miss 时回落 DB。
    """
    job_id_str = str(job_id)

    # 优先读 Redis 快照
    snapshot = await redis.get_snapshot(job_id_str)
    if snapshot:
        return snapshot

    # Redis Miss → 从 DB 查询
    job_repo = JobRepository(db)
    job = await job_repo.get_by_id(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail=f"Job {job_id} 不存在")

    result = {
        "job_id": job_id_str,
        "status": job.status.value if hasattr(job.status, "value") else str(job.status),
        "progress_pct": int(job.progress_pct),
        "original_filename": job.original_filename,
        "failure_reason": job.failure_reason,
        "failure_step": job.failure_step,
        "created_at": job.created_at.isoformat(),
        "updated_at": job.updated_at.isoformat(),
    }

    # 回填 Redis 快照（progress_pct 统一存 int，避免 Redis 路径返回 str）
    await redis.set_snapshot(job_id_str, {
        "job_id": job_id_str,
        "status": job.status.value if hasattr(job.status, "value") else str(job.status),
        "progress_pct": int(job.progress_pct),
        "stage_label": job.failure_step or "",
    })

    return result


# ─────────────────────────────────────────────────────────────
# GET /api/jobs/{job_id}/events  → SSE 订阅
# ─────────────────────────────────────────────────────────────
@router.get("/{job_id}/events")
async def job_events(
    job_id: UUID,
    redis=Depends(get_redis),
):
    """
    建立 SSE 长连接，订阅 Redis Pub/Sub 频道 job:events:{job_id}。
    事件类型：progress / log / done
    """
    async def event_generator():
        # TODO: 实现真实的 Redis Pub/Sub 消费
        # 参考 docs/SSE任务执行情况响应.md § 4 后端实现建议
        yield {"event": "ping", "data": ""}

    return EventSourceResponse(
        event_generator(),
        headers={
            "X-Accel-Buffering": "no",  # 禁止 Nginx 缓冲
        },
    )


# ─────────────────────────────────────────────────────────────
# GET /api/jobs/{job_id}/result  → 成品结果
# ─────────────────────────────────────────────────────────────
@router.get("/{job_id}/result")
async def get_job_result(
    job_id: UUID,
    db=Depends(get_db),
):
    """
    任务 SUCCEEDED 后，返回成品视频 URL、剪辑脚本、字幕等完整结果。

    TODO:
      1. 校验 jobs.status == SUCCEEDED，否则 404/409
      2. 联合查询 job_files, ad_scripts, subtitles
      3. 返回结构化结果
    """
    raise NotImplementedError
