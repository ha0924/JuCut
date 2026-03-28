import logging

from sqlalchemy import select, insert
from sqlalchemy.ext.asyncio import AsyncSession

from db.models.scene_clip import SceneClip

logger = logging.getLogger(__name__)


class SceneClipRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def bulk_create(self, records: list[dict]) -> None:
        """批量插入场景片段。"""
        if not records:
            return
        await self.db.execute(insert(SceneClip), records)
        await self.db.flush()
        logger.debug("Bulk inserted %d scene_clips", len(records))

    async def list_by_job(self, job_id: str) -> list[SceneClip]:
        result = await self.db.execute(
            select(SceneClip)
            .where(SceneClip.job_id == job_id)
            .order_by(SceneClip.clip_index)
        )
        return list(result.scalars().all())

    async def list_ad_candidates(self, job_id: str) -> list[SceneClip]:
        result = await self.db.execute(
            select(SceneClip)
            .where(
                SceneClip.job_id == job_id,
                SceneClip.is_ad_candidate == True,
            )
            .order_by(SceneClip.ad_value_score.desc().nullslast())
        )
        return list(result.scalars().all())
