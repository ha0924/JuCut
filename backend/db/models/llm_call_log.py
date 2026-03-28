import uuid
from datetime import datetime

from sqlalchemy import String, Integer, Text, TIMESTAMP, Numeric
from sqlalchemy import Enum as PgEnum
from sqlalchemy.orm import Mapped, mapped_column

from db.base import Base
from db.enums import LlmCallStatus, LlmCallPurpose


class LlmCallLog(Base):
    __tablename__ = "llm_call_logs"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    job_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    tenant_id: Mapped[str] = mapped_column(String(36), nullable=False)
    user_id: Mapped[str | None] = mapped_column(String(36), nullable=True)

    # 调用信息
    provider: Mapped[str] = mapped_column(String(64), nullable=False)
    model_name: Mapped[str] = mapped_column(String(128), nullable=False)
    call_purpose: Mapped[LlmCallPurpose] = mapped_column(
        PgEnum(LlmCallPurpose, name="llm_call_purpose"), nullable=False, default=LlmCallPurpose.OTHER
    )
    status: Mapped[LlmCallStatus] = mapped_column(
        PgEnum(LlmCallStatus, name="llm_call_status"), nullable=False
    )

    # Token 用量
    prompt_tokens: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    completion_tokens: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    cost_usd: Mapped[float] = mapped_column(Numeric(10, 6), nullable=False, default=0)

    # 性能
    latency_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)

    # 摘要
    prompt_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    response_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    request_id: Mapped[str | None] = mapped_column(String(255), nullable=True)

    called_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True), nullable=False, default=datetime.utcnow
    )
