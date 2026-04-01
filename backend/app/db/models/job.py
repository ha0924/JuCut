"""
Layer7 数据层 - ORM Model: Job
对应数据库表 jobs（状态机真相源）
"""
import uuid
from sqlalchemy import Column, String, SmallInteger, Integer, Text, TIMESTAMP
from sqlalchemy.dialects.postgresql import UUID, JSONB, ENUM
from sqlalchemy.sql import func

from app.db.base import Base
from app.db.enums import JobStatus

job_status_enum = ENUM(
    *[s.value for s in JobStatus],   # PROGRESS_MAP 已移出枚举，直接迭代所有成员
    name="job_status",
    create_type=False,  # 由 Alembic migration 创建
)


class Job(Base):
    __tablename__ = "jobs"

    id                      = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    status                  = Column(job_status_enum, nullable=False, default=JobStatus.CREATED)
    progress_pct            = Column(SmallInteger, nullable=False, default=0)
    original_filename       = Column(String(512), nullable=False)
    failure_reason          = Column(Text, nullable=True)
    failure_step            = Column(String(64), nullable=True)
    retry_count             = Column(SmallInteger, nullable=False, default=0)
    target_duration_seconds = Column(Integer, nullable=False, default=30)
    ad_tone                 = Column(String(64), nullable=True)
    extra_params            = Column(JSONB, nullable=True)
    created_at              = Column(TIMESTAMP(timezone=True), server_default=func.now(), nullable=False)
    updated_at              = Column(TIMESTAMP(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
