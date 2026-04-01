"""
Layer7 数据层 - SubtitleRepository
"""
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.subtitle import Subtitle


class SubtitleRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def bulk_create(self, job_id: UUID, utterances: list[dict]) -> int:
        """批量 INSERT subtitles，返回插入条数"""
        if not utterances:
            return 0
        records = [{"job_id": job_id, **u} for u in utterances]
        await self.db.execute(insert(Subtitle), records)
        return len(records)

    async def list_by_job(self, job_id: UUID) -> list[Subtitle]:
        """按 sequence_index ASC 查询全量字幕"""
        result = await self.db.execute(
            select(Subtitle)
            .where(Subtitle.job_id == job_id)
            .order_by(Subtitle.sequence_index.asc())
        )
        return list(result.scalars().all())
