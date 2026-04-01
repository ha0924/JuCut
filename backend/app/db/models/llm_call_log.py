"""
Layer7 数据层 - ORM Model: LLMCallLog
对应数据库表 llm_call_logs（LLM 调用审计日志，不可变）
"""
import uuid
from sqlalchemy import Column, Integer, String, Text, TIMESTAMP, ForeignKey
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.types import Numeric
from sqlalchemy.sql import func

from app.db.base import Base


class LLMCallLog(Base):
    __tablename__ = "llm_call_logs"

    id                 = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    job_id             = Column(UUID(as_uuid=True), ForeignKey("jobs.id", ondelete="SET NULL"), nullable=True)
    provider           = Column(String(64), nullable=False)    # openai / anthropic / qwen
    model_name         = Column(String(128), nullable=False)
    call_purpose       = Column(String(64), nullable=False)    # SCENE_ANALYSIS / SCRIPT_GENERATION
    status             = Column(String(32), nullable=False)    # SUCCESS / FAILED / TIMEOUT / RATE_LIMITED
    prompt_tokens      = Column(Integer, nullable=False, default=0)
    completion_tokens  = Column(Integer, nullable=False, default=0)
    cost_usd           = Column(Numeric(10, 6), nullable=False, default=0)
    latency_ms         = Column(Integer, nullable=True)
    error_message      = Column(Text, nullable=True)
    called_at          = Column(TIMESTAMP(timezone=True), server_default=func.now(), nullable=False)
