import logging
import uuid
from datetime import datetime

from sqlalchemy import select, insert, update
from sqlalchemy.ext.asyncio import AsyncSession

from db.models.ad_script import AdScript, AdScriptSegment
from db.enums import ScriptStatus

logger = logging.getLogger(__name__)


class AdScriptRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_active(self, job_id: str) -> AdScript | None:
        result = await self.db.execute(
            select(AdScript).where(
                AdScript.job_id == job_id,
                AdScript.is_active == True,
            )
        )
        return result.scalar_one_or_none()

    async def create_with_segments(
        self,
        job_id: str,
        hook_text: str,
        cta_text: str,
        scene_count: int,
        llm_raw_output: str,
        segments: list[dict],
    ) -> AdScript:
        """创建脚本及其分镜明细（同一事务）。"""
        # 归档旧激活脚本
        await self.db.execute(
            update(AdScript)
            .where(AdScript.job_id == job_id, AdScript.is_active == True)
            .values(is_active=False, status=ScriptStatus.ARCHIVED)
        )

        # 获取下一个版本号
        existing = await self.db.execute(
            select(AdScript).where(AdScript.job_id == job_id).order_by(AdScript.version.desc())
        )
        latest = existing.scalars().first()
        version = (latest.version + 1) if latest else 1

        script = AdScript(
            job_id=job_id,
            version=version,
            status=ScriptStatus.READY,
            is_active=True,
            hook_text=hook_text,
            cta_text=cta_text,
            scene_count=scene_count,
            llm_raw_output=llm_raw_output,
        )
        self.db.add(script)
        await self.db.flush()
        await self.db.refresh(script)

        # 批量插入分镜
        if segments:
            segment_records = [
                {
                    "id": str(uuid.uuid4()),
                    "script_id": script.id,
                    "segment_index": seg["segment_index"],
                    "segment_type": seg.get("segment_type", "HIGHLIGHT"),
                    "source_start_ms": seg["source_start_ms"],
                    "source_end_ms": seg["source_end_ms"],
                    "subtitle_text": seg.get("subtitle_text", ""),
                    "created_at": datetime.utcnow(),
                }
                for seg in segments
            ]
            await self.db.execute(insert(AdScriptSegment), segment_records)

        await self.db.flush()
        logger.info("Created script v%d for job %s with %d segments", version, job_id, len(segments))
        return script
