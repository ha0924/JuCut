"""
Layer7 数据层 - ORM Model: Subtitle
对应数据库表 subtitles（ASR 字幕时间轴）
"""
import uuid
from sqlalchemy import Column, Integer, Text, TIMESTAMP, ForeignKey, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.types import Numeric
from sqlalchemy.sql import func

from app.db.base import Base


class Subtitle(Base):
    __tablename__ = "subtitles"
    __table_args__ = (
        UniqueConstraint("job_id", "sequence_index", name="uq_subtitle_job_seq"),
    )

    id             = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    job_id         = Column(UUID(as_uuid=True), ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False)
    sequence_index = Column(Integer, nullable=False)
    start_ms       = Column(Integer, nullable=False)
    end_ms         = Column(Integer, nullable=False)
    text_original  = Column(Text, nullable=False)
    confidence     = Column(Numeric(4, 3), nullable=True)
    created_at     = Column(TIMESTAMP(timezone=True), server_default=func.now(), nullable=False)
