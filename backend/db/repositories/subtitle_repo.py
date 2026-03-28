import logging
import uuid
from datetime import datetime

from sqlalchemy import select, insert
from sqlalchemy.ext.asyncio import AsyncSession

from db.models.subtitle import Subtitle
from services.asr.asr_interface import SubtitleSegment

logger = logging.getLogger(__name__)


class SubtitleRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def bulk_create(self, job_id: str, segments: list[SubtitleSegment]) -> None:
        """批量插入字幕行。"""
        if not segments:
            return
        records = [
            {
                "id": str(uuid.uuid4()),
                "job_id": job_id,
                "sequence_index": i + 1,  # SRT 从 1 开始
                "start_ms": seg.start_ms,
                "end_ms": seg.end_ms,
                "text_original": seg.text,
                "confidence": seg.confidence,
                "created_at": datetime.utcnow(),
            }
            for i, seg in enumerate(segments)
        ]
        await self.db.execute(insert(Subtitle), records)
        await self.db.flush()
        logger.debug("Bulk inserted %d subtitles for job %s", len(records), job_id)

    async def list_by_job(self, job_id: str) -> list[Subtitle]:
        result = await self.db.execute(
            select(Subtitle)
            .where(Subtitle.job_id == job_id)
            .order_by(Subtitle.sequence_index)
        )
        return list(result.scalars().all())

    async def list_key_lines(self, job_id: str) -> list[Subtitle]:
        result = await self.db.execute(
            select(Subtitle)
            .where(Subtitle.job_id == job_id, Subtitle.is_key_line == True)
            .order_by(Subtitle.sequence_index)
        )
        return list(result.scalars().all())
