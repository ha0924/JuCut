import logging
from datetime import datetime

from fastapi import BackgroundTasks, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from db.enums import JobStatus
from db.models.job import Job
from db.repositories.job_repo import JobRepository
from orchestration.job_orchestrator import JobOrchestrator
from schemas.job import JobOut
from utils.exceptions import JobNotFoundError, InvalidStatusTransitionError

logger = logging.getLogger(__name__)

# 合法的状态机转换路径
VALID_TRANSITIONS: dict[JobStatus, list[JobStatus]] = {
    JobStatus.CREATED: [JobStatus.AUDIO_EXTRACTING, JobStatus.FAILED],
    JobStatus.AUDIO_EXTRACTING: [JobStatus.ASR_PROCESSING, JobStatus.FAILED],
    JobStatus.ASR_PROCESSING: [JobStatus.ANALYZING, JobStatus.FAILED],
    JobStatus.ANALYZING: [JobStatus.SCRIPT_GENERATING, JobStatus.FAILED],
    JobStatus.SCRIPT_GENERATING: [JobStatus.RENDERING, JobStatus.FAILED],
    JobStatus.RENDERING: [JobStatus.SUCCEEDED, JobStatus.FAILED],
    JobStatus.SUCCEEDED: [],  # 终态
    JobStatus.FAILED: [],  # 终态
}


class JobService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.repo = JobRepository(db)

    async def create_job(
        self,
        file: UploadFile,
        target_duration: int = 30,
        ad_tone: str = "emotional",
    ) -> Job:
        """创建任务，保存原视频，并在后台启动流水线。"""
        from config import settings
        from services.storage.local_storage import LocalStorage

        storage = LocalStorage(settings.storage_base_dir)

        # 创建 Job 记录
        job = Job(
            tenant_id=settings.default_tenant_id,
            original_filename=file.filename or "unknown.mp4",
            status=JobStatus.CREATED,
            progress_pct=0,
            target_duration_seconds=target_duration,
            ad_tone=ad_tone,
        )
        job = await self.repo.save(job)
        logger.info("Job %s created for file %s", job.id, job.original_filename)

        # 保存原视频到本地存储
        file_content = await file.read()
        source_path = storage.job_file_path(job.id, job.original_filename)
        await storage.write_bytes(source_path, file_content)

        # 后台启动流水线（通过 BackgroundTasks 或直接异步）
        import asyncio
        asyncio.create_task(self._start_pipeline(job.id))

        return job

    async def _start_pipeline(self, job_id: str) -> None:
        """在独立 Session 中启动编排器流水线。"""
        from db.base import async_session_factory

        async with async_session_factory() as db:
            async with db.begin():
                orchestrator = JobOrchestrator()
                await orchestrator.run(job_id, db)

    async def get_job(self, job_id: str) -> Job:
        job = await self.repo.get(job_id)
        if job is None:
            raise JobNotFoundError(job_id)
        return job

    async def list_jobs(
        self, limit: int = 20, offset: int = 0
    ) -> tuple[list[Job], int]:
        from config import settings

        jobs = await self.repo.list_by_tenant(
            settings.default_tenant_id, limit=limit, offset=offset
        )
        total = await self.repo.count_by_tenant(settings.default_tenant_id)
        return jobs, total

    async def advance(self, job_id: str, new_status: JobStatus) -> Job:
        """推进状态机，写入进度。"""
        job = await self.repo.get_or_raise(job_id)

        if new_status not in VALID_TRANSITIONS.get(job.status, []):
            raise InvalidStatusTransitionError(
                str(job.status.value), str(new_status.value)
            )

        job.status = new_status
        job.progress_pct = _status_to_progress(new_status)
        job.updated_at = datetime.utcnow()

        # 记录各阶段完成时间
        _mark_stage_time(job, new_status)

        logger.info("Job %s advanced to %s (progress=%d%%)", job_id, new_status.value, job.progress_pct)
        return await self.repo.save(job)

    async def fail(self, job_id: str, error: str, step: str = "") -> Job:
        """将任务置为失败状态。"""
        job = await self.repo.get_or_raise(job_id)
        job.status = JobStatus.FAILED
        job.failure_reason = error
        job.failure_step = step
        job.failed_at = datetime.utcnow()
        logger.error("Job %s FAILED at step=%r: %s", job_id, step, error)
        return await self.repo.save(job)

    async def update_progress(self, job_id: str, pct: int) -> Job:
        """仅更新进度百分比（不改变状态）。"""
        job = await self.repo.get_or_raise(job_id)
        job.progress_pct = max(0, min(100, pct))
        return await self.repo.save(job)


def _status_to_progress(status: JobStatus) -> int:
    mapping = {
        JobStatus.CREATED: 0,
        JobStatus.AUDIO_EXTRACTING: 10,
        JobStatus.ASR_PROCESSING: 30,
        JobStatus.ANALYZING: 50,
        JobStatus.SCRIPT_GENERATING: 70,
        JobStatus.RENDERING: 85,
        JobStatus.SUCCEEDED: 100,
        JobStatus.FAILED: 0,
    }
    return mapping.get(status, 0)


def _mark_stage_time(job: Job, status: JobStatus) -> None:
    now = datetime.utcnow()
    if status == JobStatus.AUDIO_EXTRACTING:
        job.audio_extracted_at = now
    elif status == JobStatus.ASR_PROCESSING:
        job.asr_completed_at = now
    elif status == JobStatus.ANALYZING:
        job.subtitle_generated_at = now
    elif status == JobStatus.SCRIPT_GENERATING:
        job.analysis_completed_at = now
    elif status == JobStatus.RENDERING:
        job.script_generated_at = now
    elif status == JobStatus.SUCCEEDED:
        job.rendering_completed_at = now
        job.succeeded_at = now
    elif status == JobStatus.FAILED:
        job.failed_at = now
