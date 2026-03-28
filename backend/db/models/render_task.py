import uuid
from datetime import datetime

from sqlalchemy import String, Integer, SmallInteger, Text, TIMESTAMP, Numeric
from sqlalchemy import Enum as PgEnum
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from db.base import Base
from db.enums import RenderStatus


class RenderTask(Base):
    __tablename__ = "render_tasks"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    job_id: Mapped[str] = mapped_column(String(36), nullable=False)
    script_id: Mapped[str] = mapped_column(String(36), nullable=False)

    # 渲染状态
    status: Mapped[RenderStatus] = mapped_column(
        PgEnum(RenderStatus, name="render_status"), nullable=False, default=RenderStatus.PENDING
    )
    progress_pct: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=0)
    worker_id: Mapped[str | None] = mapped_column(String(128), nullable=True, default="local")

    # 执行参数
    render_params: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    ffmpeg_command: Mapped[str | None] = mapped_column(Text, nullable=True)
    ffmpeg_log: Mapped[str | None] = mapped_column(Text, nullable=True)
    output_file_id: Mapped[str | None] = mapped_column(String(36), nullable=True)

    # 错误
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    retry_count: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=0)

    # 时间戳
    started_at: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True), nullable=False, default=datetime.utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True), nullable=False, default=datetime.utcnow
    )
