"""
Layer7 数据层 - ORM Model: JobFile
对应数据库表 job_files（记录任务全生命周期文件）
"""
import uuid
from sqlalchemy import Column, String, BigInteger, Text, TIMESTAMP, ForeignKey
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.sql import func

from app.db.base import Base


class JobFile(Base):
    __tablename__ = "job_files"

    id          = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    job_id      = Column(UUID(as_uuid=True), ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False)
    file_type   = Column(String(32), nullable=False)   # SOURCE_VIDEO / EXTRACTED_AUDIO / SUBTITLE_SRT / ASR_RAW / OUTPUT_VIDEO
    storage_key = Column(Text, nullable=False)
    access_url  = Column(Text, nullable=True)
    size_bytes  = Column(BigInteger, nullable=True)
    created_at  = Column(TIMESTAMP(timezone=True), server_default=func.now(), nullable=False)
