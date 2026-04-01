"""
Layer7 数据层 - SceneClipRepository
"""
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.scene_clip import SceneClip


class SceneClipRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def bulk_create(self, job_id: UUID, clips: list[dict]) -> int:
        """批量 INSERT scene_clips，返回插入条数"""
        if not clips:
            return 0
        records = [{"job_id": job_id, **c} for c in clips]
        await self.db.execute(insert(SceneClip), records)
        return len(records)

    async def list_by_job(self, job_id: UUID, order_by_score: bool = True) -> list[SceneClip]:
        """查询 job 下全部场景，可按 ad_value_score DESC 或 clip_index ASC 排序"""
        order_col = (
            SceneClip.ad_value_score.desc().nulls_last()
            if order_by_score
            else SceneClip.clip_index.asc()
        )
        result = await self.db.execute(
            select(SceneClip)
            .where(SceneClip.job_id == job_id)
            .order_by(order_col)
        )
        return list(result.scalars().all())
