import uuid
from datetime import datetime

from sqlalchemy import String, Integer, SmallInteger, Text, TIMESTAMP, Boolean, Numeric, BigInteger
from sqlalchemy import Enum as PgEnum
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from db.base import Base
from db.enums import JobStatus


class Job(Base):
    __tablename__ = "jobs"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    tenant_id: Mapped[str] = mapped_column(String(36), nullable=False)
    user_id: Mapped[str | None] = mapped_column(String(36), nullable=True)

    # 基本信息
    title: Mapped[str | None] = mapped_column(String(255), nullable=True)
    original_filename: Mapped[str] = mapped_column(String(512), nullable=False)
    video_duration_seconds: Mapped[float | None] = mapped_column(Numeric(10, 3), nullable=True)
    video_size_bytes: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    video_fps: Mapped[float | None] = mapped_column(Numeric(6, 3), nullable=True)
    video_resolution: Mapped[str | None] = mapped_column(String(32), nullable=True)

    # 状态机
    status: Mapped[JobStatus] = mapped_column(
        PgEnum(JobStatus, name="job_status"), nullable=False, default=JobStatus.CREATED
    )
    progress_pct: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=0)
    failure_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    failure_step: Mapped[str | None] = mapped_column(String(64), nullable=True)
    retry_count: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=0)
    max_retries: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=3)

    # 处理参数
    target_duration_seconds: Mapped[int] = mapped_column(Integer, nullable=False, default=30)
    ad_product_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    ad_tone: Mapped[str | None] = mapped_column(String(64), nullable=True)
    extra_params: Mapped[dict | None] = mapped_column(JSONB, nullable=True)

    # 各阶段完成时间戳
    audio_extracted_at: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True), nullable=True)
    asr_completed_at: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True), nullable=True)
    subtitle_generated_at: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True), nullable=True)
    analysis_completed_at: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True), nullable=True)
    script_generated_at: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True), nullable=True)
    rendering_completed_at: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True), nullable=True)
    succeeded_at: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True), nullable=True)
    failed_at: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True), nullable=True)

    # 费用统计
    total_llm_tokens_used: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_llm_cost_usd: Mapped[float] = mapped_column(Numeric(10, 6), nullable=False, default=0)

    # 时间戳
    created_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True), nullable=False, default=datetime.utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True), nullable=False, default=datetime.utcnow
    )
    deleted_at: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True), nullable=True)
