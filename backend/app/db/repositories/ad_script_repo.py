"""
Layer7 数据层 - AdScriptRepository
"""
from typing import Optional
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.ad_script import AdScript


class AdScriptRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create(
        self, job_id: UUID, script_json: dict, llm_raw_output: Optional[str] = None
    ) -> AdScript:
        """INSERT ad_scripts，先将旧版本 is_active 设为 False，再 insert 新记录（version 自增）"""
        # 将该 job 所有旧版本设为非 active
        await self.db.execute(
            update(AdScript)
            .where(AdScript.job_id == job_id, AdScript.is_active.is_(True))
            .values(is_active=False)
        )

        # 计算下一个 version 号
        result = await self.db.execute(
            select(AdScript.version)
            .where(AdScript.job_id == job_id)
            .order_by(AdScript.version.desc())
            .limit(1)
        )
        last_version = result.scalar_one_or_none()
        next_version = (last_version or 0) + 1

        ad_script = AdScript(
            job_id=job_id,
            version=next_version,
            is_active=True,
            script_json=script_json,
            llm_raw_output=llm_raw_output,
        )
        self.db.add(ad_script)
        await self.db.flush()
        await self.db.refresh(ad_script)
        return ad_script

    async def get_active(self, job_id: UUID) -> Optional[AdScript]:
        """SELECT * WHERE job_id = :id AND is_active = TRUE"""
        result = await self.db.execute(
            select(AdScript)
            .where(AdScript.job_id == job_id, AdScript.is_active.is_(True))
        )
        return result.scalar_one_or_none()
