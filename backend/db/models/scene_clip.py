import uuid
from datetime import datetime

from sqlalchemy import String, Integer, SmallInteger, Text, TIMESTAMP, Boolean, Numeric
from sqlalchemy import Enum as PgEnum
from sqlalchemy.dialects.postgresql import UUID, JSONB, ARRAY
from sqlalchemy.orm import Mapped, mapped_column

from db.base import Base
from db.enums import SceneEmotion


class SceneClip(Base):
    __tablename__ = "scene_clips"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    job_id: Mapped[str] = mapped_column(String(36), nullable=False)
    clip_index: Mapped[int] = mapped_column(SmallInteger, nullable=False)

    # 时间定位
    start_ms: Mapped[int] = mapped_column(Integer, nullable=False)
    end_ms: Mapped[int] = mapped_column(Integer, nullable=False)

    # AI 分析结果
    scene_title: Mapped[str | None] = mapped_column(String(255), nullable=True)
    scene_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    emotion: Mapped[SceneEmotion] = mapped_column(
        PgEnum(SceneEmotion, name="scene_emotion"), nullable=False, default=SceneEmotion.NEUTRAL
    )
    tension_score: Mapped[float | None] = mapped_column(Numeric(3, 2), nullable=True)
    ad_value_score: Mapped[float | None] = mapped_column(Numeric(3, 2), nullable=True)
    key_quote: Mapped[str | None] = mapped_column(Text, nullable=True)

    # 多值字段
    characters: Mapped[list] = mapped_column(ARRAY(String), nullable=False, default=list)
    visual_tags: Mapped[list] = mapped_column(ARRAY(String), nullable=False, default=list)
    shot_types: Mapped[list] = mapped_column(ARRAY(String), nullable=False, default=list)

    # 广告候选标记
    is_ad_candidate: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    # 原始 LLM 输出
    llm_raw_output: Mapped[dict | None] = mapped_column(JSONB, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True), nullable=False, default=datetime.utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True), nullable=False, default=datetime.utcnow
    )
