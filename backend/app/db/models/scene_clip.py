"""
Layer7 数据层 - ORM Model: SceneClip
对应数据库表 scene_clips（LLM 剧情分析结果）
"""
import uuid
from sqlalchemy import Column, SmallInteger, Integer, String, TIMESTAMP, ForeignKey, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.types import Numeric
from sqlalchemy.sql import func

from app.db.base import Base


class SceneClip(Base):
    __tablename__ = "scene_clips"
    __table_args__ = (
        UniqueConstraint("job_id", "clip_index", name="uq_scene_job_clip"),
    )

    id              = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    job_id          = Column(UUID(as_uuid=True), ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False)
    clip_index      = Column(SmallInteger, nullable=False)
    start_ms        = Column(Integer, nullable=False)
    end_ms          = Column(Integer, nullable=False)
    emotion         = Column(String(32), nullable=True)
    ad_value_score  = Column(Numeric(3, 2), nullable=True)
    llm_raw_output  = Column(JSONB, nullable=True)
    created_at      = Column(TIMESTAMP(timezone=True), server_default=func.now(), nullable=False)
