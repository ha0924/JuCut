import asyncio
import json
import logging

from fastapi import APIRouter, Depends, File, UploadFile
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from api.deps import get_db
from domain.job_service import JobService
from domain.result_service import ResultService
from schemas.job import JobCreateRequest, JobOut, JobListOut
from schemas.result import JobResultOut

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/jobs", tags=["jobs"])

# 阶段标签映射（用于 SSE 推送）
STAGE_LABELS = {
    "CREATED": "任务已创建，等待启动...",
    "AUDIO_EXTRACTING": "FFmpeg 提取音频中...",
    "ASR_PROCESSING": "Whisper 语音识别中...",
    "ANALYZING": "AI 剧情分析中...",
    "SCRIPT_GENERATING": "AI 生成剪辑脚本中...",
    "RENDERING": "视频渲染剪辑中...",
    "SUCCEEDED": "处理完成！",
    "FAILED": "处理失败",
}


@router.post("", response_model=JobOut, status_code=202)
async def create_job(
    file: UploadFile = File(..., description="视频文件（mp4/mov/avi）"),
    target_duration: int = 30,
    ad_tone: str = "emotional",
    db: AsyncSession = Depends(get_db),
):
    """上传视频，创建并异步启动处理任务。"""
    service = JobService(db)
    job = await service.create_job(
        file=file,
        target_duration=target_duration,
        ad_tone=ad_tone,
    )
    return JobOut.model_validate(job)


@router.get("", response_model=JobListOut)
async def list_jobs(
    limit: int = 20,
    offset: int = 0,
    db: AsyncSession = Depends(get_db),
):
    """获取任务列表（分页）。"""
    service = JobService(db)
    jobs, total = await service.list_jobs(limit=limit, offset=offset)
    return JobListOut(
        jobs=[JobOut.model_validate(j) for j in jobs],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/{job_id}", response_model=JobOut)
async def get_job(
    job_id: str,
    db: AsyncSession = Depends(get_db),
):
    """查询任务当前状态快照。"""
    service = JobService(db)
    job = await service.get_job(job_id)
    return JobOut.model_validate(job)


@router.get("/{job_id}/events")
async def job_events(
    job_id: str,
    db: AsyncSession = Depends(get_db),
):
    """SSE 进度流 — 任务详情页订阅实时进度。"""

    async def event_generator():
        # 使用独立 session（SSE 连接可能跨越多个 DB 事务）
        from db.base import async_session_factory
        from db.repositories.job_repo import JobRepository

        while True:
            try:
                async with async_session_factory() as _db:
                    repo = JobRepository(_db)
                    job = await repo.get(job_id)

                if job is None:
                    yield f"event: error\ndata: {json.dumps({'message': 'Job not found'})}\n\n"
                    return

                # 推送 progress 事件
                payload = json.dumps(
                    {
                        "status": job.status.value,
                        "progress_pct": job.progress_pct,
                        "stage_label": STAGE_LABELS.get(job.status.value, "处理中..."),
                    },
                    ensure_ascii=False,
                )
                yield f"event: progress\ndata: {payload}\n\n"

                # 终态：推送 done 事件后关闭
                if job.status.value in ("SUCCEEDED", "FAILED"):
                    done = json.dumps(
                        {
                            "status": job.status.value,
                            "failure_reason": job.failure_reason,
                        },
                        ensure_ascii=False,
                    )
                    yield f"event: done\ndata: {done}\n\n"
                    return

                # 根据阶段动态调整推送间隔
                interval = 1.0 if job.status.value in ("AUDIO_EXTRACTING", "RENDERING") else 2.0
                await asyncio.sleep(interval)

            except Exception as e:
                logger.error("SSE generator error for job %s: %s", job_id, e)
                yield f"event: error\ndata: {json.dumps({'message': str(e)})}\n\n"
                return

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",  # 禁用 Nginx 缓冲
            "Connection": "keep-alive",
        },
    )


@router.get("/{job_id}/result", response_model=JobResultOut)
async def get_job_result(
    job_id: str,
    db: AsyncSession = Depends(get_db),
):
    """获取任务结果（仅 SUCCEEDED 状态可用）。"""
    service = ResultService(db)
    return await service.get_result(job_id)
