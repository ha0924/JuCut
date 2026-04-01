"""
Layer7 数据层 - ORM Model: RenderTask
对应数据库表 render_tasks（MoviePy 渲染执行记录）
"""
import uuid
from sqlalchemy import Column, SmallInteger, String, Text, TIMESTAMP, ForeignKey
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.sql import func

from app.db.base import Base


class RenderTask(Base):
    __tablename__ = "render_tasks"

    id             = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    job_id         = Column(UUID(as_uuid=True), ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False)
    status         = Column(String(32), nullable=False, default="PENDING")  # PENDING / RUNNING / SUCCEEDED / FAILED
    progress_pct   = Column(SmallInteger, nullable=False, default=0)
    output_file_id = Column(UUID(as_uuid=True), nullable=True)             # 关联 job_files 的 OUTPUT_VIDEO
    error_message  = Column(Text, nullable=True)
    created_at     = Column(TIMESTAMP(timezone=True), server_default=func.now(), nullable=False)
    updated_at     = Column(TIMESTAMP(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
