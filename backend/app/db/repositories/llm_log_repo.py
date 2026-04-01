"""
Layer7 数据层 - LLMLogRepository
"""
from uuid import UUID

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.llm_call_log import LLMCallLog


class LLMLogRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create(self, **kwargs) -> LLMCallLog:
        """INSERT llm_call_logs（不可变日志），返回新建记录"""
        log = LLMCallLog(**kwargs)
        self.db.add(log)
        await self.db.flush()
        await self.db.refresh(log)
        return log

    async def sum_cost_by_job(self, job_id: UUID) -> float:
        """SUM(cost_usd) WHERE job_id = :id，用于成本统计"""
        result = await self.db.execute(
            select(func.sum(LLMCallLog.cost_usd))
            .where(LLMCallLog.job_id == job_id)
        )
        total = result.scalar_one_or_none()
        return float(total) if total is not None else 0.0
