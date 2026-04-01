"""
Layer7 数据层 - JobFileRepository
"""
from typing import Optional
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.job_file import JobFile


class JobFileRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create(self, job_id: UUID, file_type: str, storage_key: str, **kwargs) -> JobFile:
        """INSERT job_files，返回新建 JobFile 对象"""
        job_file = JobFile(
            job_id=job_id,
            file_type=file_type,
            storage_key=storage_key,
            **kwargs,
        )
        self.db.add(job_file)
        await self.db.flush()
        await self.db.refresh(job_file)
        return job_file

    async def get_by_job_and_type(self, job_id: UUID, file_type: str) -> Optional[JobFile]:
        """按 job_id + file_type 查询"""
        result = await self.db.execute(
            select(JobFile)
            .where(JobFile.job_id == job_id, JobFile.file_type == file_type)
        )
        return result.scalar_one_or_none()

    async def list_by_job(self, job_id: UUID) -> list[JobFile]:
        """查询 job 下所有文件，按 created_at ASC"""
        result = await self.db.execute(
            select(JobFile)
            .where(JobFile.job_id == job_id)
            .order_by(JobFile.created_at.asc())
        )
        return list(result.scalars().all())
