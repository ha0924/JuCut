"""
Layer2 Worker 层 - Task: extract_audio
队列：audio_queue
职责：调用 FFmpeg 从源视频抽取 16kHz 单声道 WAV，上传至 OSS

执行流程（严格顺序）：
  1. advance(AUDIO_EXTRACTING, 10, "音频提取中")  — 三相状态推进
  2. 查询 SOURCE_VIDEO storage_key
  3. 生成预签名 URL → httpx 下载视频到 /tmp/jucut/{job_id}/
  4. FFmpegService.extract_audio → WAV 文件
  5. OSSStorage.save_file → EXTRACTED_AUDIO storage_key
  6. JobFileRepository.create → 写 job_files 表
  7. 清理 /tmp/jucut/{job_id}/
  8. 返回 context dict 供下游任务消费

失败处理：
  - 捕获所有异常 → mark_failed → 指数退避重试（countdown=2**retries）
  - 超过 max_retries 后 Celery 自动放弃（不再 retry）
"""
import asyncio
import logging
import os
import shutil
from uuid import UUID

import httpx
from celery import Task

from app.db.base import AsyncSessionLocal
from app.db.enums import JobStatus
from app.db.repositories.job_file_repo import JobFileRepository
from app.orchestration.job_orchestrator import JobOrchestrator
from app.services.media.ffmpeg_service import FFmpegService, FFmpegError
from app.services.redis_client import RedisClient
from app.services.storage.oss_storage import OSSStorage
from app.workers.celery_app import celery_app

logger = logging.getLogger(__name__)


@celery_app.task(
    bind=True,
    max_retries=3,
    name="app.workers.tasks.audio.extract_audio",
    queue="audio_queue",
)
def extract_audio(self: Task, job_id: str) -> dict:
    """
    阶段 1：音频提取
    入参：job_id (str)
    返回：{"job_id": str, "audio_storage_key": str}  传递给下一 chain task
    """
    try:
        return asyncio.run(_extract_audio_async(job_id))
    except Exception as exc:
        logger.exception("[extract_audio] job_id=%s 失败，准备重试", job_id)
        raise self.retry(exc=exc, countdown=2 ** self.request.retries)


async def _extract_audio_async(job_id: str) -> dict:
    """
    实际业务逻辑（全异步）。
    在 asyncio.run() 的新事件循环中执行，与 Celery 同步 Worker 兼容。
    """
    redis = RedisClient()
    oss = OSSStorage()
    ffmpeg_svc = FFmpegService()
    tmp_dir = f"/tmp/jucut/{job_id}"

    async with AsyncSessionLocal() as db:
        async with db.begin():
            orchestrator = JobOrchestrator(db, redis)
            job_file_repo = JobFileRepository(db)

            # ── Phase 1: 状态推进 ────────────────────────────────
            await orchestrator.advance(
                job_id=job_id,
                new_status=JobStatus.AUDIO_EXTRACTING,
                progress_pct=10,
                stage_label="音频提取中",
            )

            # ── Phase 2: 查询 SOURCE_VIDEO storage_key ───────────
            source_file = await job_file_repo.get_by_job_and_type(
                UUID(job_id), "SOURCE_VIDEO"
            )
            if source_file is None:
                raise RuntimeError(
                    f"[extract_audio] job_id={job_id} 未找到 SOURCE_VIDEO 文件记录"
                )

            # ── Phase 3: 下载视频到 /tmp ──────────────────────────
            presigned_url = oss.get_presigned_url(source_file.storage_key)
            os.makedirs(tmp_dir, exist_ok=True)
            video_filename = source_file.storage_key.rsplit("/", 1)[-1]
            local_video_path = os.path.join(tmp_dir, video_filename)

            logger.info(
                "[extract_audio] 下载视频 job_id=%s → %s", job_id, local_video_path
            )
            async with httpx.AsyncClient(follow_redirects=True, timeout=300.0) as client:
                async with client.stream("GET", presigned_url) as response:
                    response.raise_for_status()
                    with open(local_video_path, "wb") as f:
                        async for chunk in response.aiter_bytes(chunk_size=1024 * 1024):
                            f.write(chunk)

            # ── Phase 4: FFmpeg 提取音频 ──────────────────────────
            logger.info("[extract_audio] FFmpeg 提取音频 job_id=%s", job_id)
            try:
                wav_path = await ffmpeg_svc.extract_audio(local_video_path, tmp_dir)
            except FFmpegError as exc:
                stderr_text = exc.stderr.decode("utf-8", errors="replace") if exc.stderr else ""
                await orchestrator.mark_failed(
                    job_id=job_id,
                    failure_step="AUDIO_EXTRACTING",
                    failure_reason=f"FFmpeg 失败: {exc}\n{stderr_text}",
                    retry_count=0,
                )
                raise

            # ── Phase 5: 上传 WAV 到 OSS ─────────────────────────
            audio_filename = os.path.basename(wav_path)
            logger.info(
                "[extract_audio] 上传音频到 OSS job_id=%s filename=%s",
                job_id,
                audio_filename,
            )
            audio_storage_key = await oss.save_file(
                job_id=job_id,
                file_type="EXTRACTED_AUDIO",
                filename=audio_filename,
                local_path=wav_path,
            )

            # ── Phase 6: 写 job_files 表 ─────────────────────────
            await job_file_repo.create(
                job_id=UUID(job_id),
                file_type="EXTRACTED_AUDIO",
                storage_key=audio_storage_key,
            )

    # ── Phase 7: 清理 /tmp ────────────────────────────────────
    try:
        shutil.rmtree(tmp_dir, ignore_errors=True)
        logger.info("[extract_audio] 清理临时目录 %s", tmp_dir)
    except Exception as cleanup_exc:
        # 清理失败不影响主流程
        logger.warning("[extract_audio] 清理临时目录失败: %s", cleanup_exc)

    logger.info(
        "[extract_audio] 完成 job_id=%s audio_storage_key=%s",
        job_id,
        audio_storage_key,
    )
    return {
        "job_id": job_id,
        "audio_storage_key": audio_storage_key,
    }
