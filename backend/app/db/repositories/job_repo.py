"""
Layer7 数据层 - JobRepository
职责：封装 jobs 表的所有数据库操作
"""
from datetime import datetime, timezone
from typing import Optional
from uuid import UUID

from sqlalchemy import select, update, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.job import Job
from app.db.enums import JobStatus


class JobRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create(self, **kwargs) -> Job:
        """INSERT jobs，返回新建 Job 对象"""
        job = Job(**kwargs)
        self.db.add(job)
        await self.db.flush()
        await self.db.refresh(job)
        return job

    async def get_by_id(self, job_id: UUID) -> Optional[Job]:
        """SELECT * FROM jobs WHERE id = :job_id"""
        result = await self.db.execute(
            select(Job).where(Job.id == job_id)
        )
        return result.scalar_one_or_none()

    async def list_jobs(self, page: int, page_size: int) -> tuple[list[Job], int]:
        """分页查询，返回 (items, total)"""
        offset = (page - 1) * page_size

        # total count
        count_result = await self.db.execute(
            select(func.count()).select_from(Job)
        )
        total = count_result.scalar_one()

        # paginated items
        items_result = await self.db.execute(
            select(Job)
            .order_by(Job.created_at.desc())
            .offset(offset)
            .limit(page_size)
        )
        items = list(items_result.scalars().all())
        return items, total

    async def update_status(
        self, job_id: UUID, status: JobStatus, progress_pct: int
    ) -> None:
        """UPDATE jobs SET status, progress_pct, updated_at"""
        await self.db.execute(
            update(Job)
            .where(Job.id == job_id)
            .values(
                status=status,
                progress_pct=progress_pct,
                updated_at=datetime.now(timezone.utc),
            )
        )

    async def update_failed(
        self, job_id: UUID, failure_step: str, failure_reason: str, retry_count: int
    ) -> None:
        """UPDATE jobs SET status=FAILED, failure_reason, failure_step, retry_count"""
        await self.db.execute(
            update(Job)
            .where(Job.id == job_id)
            .values(
                status=JobStatus.FAILED,
                failure_step=failure_step,
                failure_reason=failure_reason,
                retry_count=retry_count,
                updated_at=datetime.now(timezone.utc),
            )
        )
