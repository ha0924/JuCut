"""
Layer7 数据层 - ORM Model: AdScript
对应数据库表 ad_scripts（LLM 生成的剪辑脚本，MoviePy 直接消费）
"""
import uuid
from sqlalchemy import Column, SmallInteger, Boolean, Text, TIMESTAMP, ForeignKey, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.sql import func

from app.db.base import Base


class AdScript(Base):
    __tablename__ = "ad_scripts"
    __table_args__ = (
        UniqueConstraint("job_id", "version", name="uq_adscript_job_ver"),
    )

    id             = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    job_id         = Column(UUID(as_uuid=True), ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False)
    version        = Column(SmallInteger, nullable=False, default=1)
    is_active      = Column(Boolean, nullable=False, default=True)
    script_json    = Column(JSONB, nullable=False)   # EditScript，Pydantic 强校验后入库
    llm_raw_output = Column(Text, nullable=True)
    created_at     = Column(TIMESTAMP(timezone=True), server_default=func.now(), nullable=False)
    updated_at     = Column(TIMESTAMP(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
