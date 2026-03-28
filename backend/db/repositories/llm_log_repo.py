import logging
import uuid
from datetime import datetime

from sqlalchemy.ext.asyncio import AsyncSession

from db.models.llm_call_log import LlmCallLog
from db.enums import LlmCallPurpose, LlmCallStatus
from config import settings

logger = logging.getLogger(__name__)


class LlmLogRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create(
        self,
        job_id: str | None,
        provider: str,
        model_name: str,
        call_purpose: LlmCallPurpose,
        status: LlmCallStatus,
        prompt_tokens: int = 0,
        completion_tokens: int = 0,
        cost_usd: float = 0.0,
        latency_ms: int | None = None,
        prompt_summary: str | None = None,
        response_summary: str | None = None,
        error_message: str | None = None,
    ) -> LlmCallLog:
        log = LlmCallLog(
            id=str(uuid.uuid4()),
            job_id=job_id,
            tenant_id=settings.default_tenant_id,
            provider=provider,
            model_name=model_name,
            call_purpose=call_purpose,
            status=status,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            cost_usd=cost_usd,
            latency_ms=latency_ms,
            prompt_summary=prompt_summary,
            response_summary=response_summary,
            error_message=error_message,
            called_at=datetime.utcnow(),
        )
        self.db.add(log)
        await self.db.flush()
        return log
