import uuid
from datetime import datetime

from sqlalchemy import String, Integer, SmallInteger, Text, TIMESTAMP, Boolean, Numeric
from sqlalchemy.orm import Mapped, mapped_column

from db.base import Base


class Subtitle(Base):
    __tablename__ = "subtitles"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    job_id: Mapped[str] = mapped_column(String(36), nullable=False)
    scene_clip_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    sequence_index: Mapped[int] = mapped_column(Integer, nullable=False)

    # 时间定位
    start_ms: Mapped[int] = mapped_column(Integer, nullable=False)
    end_ms: Mapped[int] = mapped_column(Integer, nullable=False)

    # 文本
    text_original: Mapped[str] = mapped_column(Text, nullable=False)
    text_corrected: Mapped[str | None] = mapped_column(Text, nullable=True)
    confidence: Mapped[float | None] = mapped_column(Numeric(4, 3), nullable=True)

    # 说话人
    speaker_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    speaker_name: Mapped[str | None] = mapped_column(String(128), nullable=True)

    # 标记
    is_key_line: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    created_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True), nullable=False, default=datetime.utcnow
    )
