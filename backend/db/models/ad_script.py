import uuid
from datetime import datetime

from sqlalchemy import String, Integer, SmallInteger, Text, TIMESTAMP, Boolean, Numeric
from sqlalchemy import Enum as PgEnum
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from db.base import Base
from db.enums import ScriptStatus


class AdScript(Base):
    __tablename__ = "ad_scripts"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    job_id: Mapped[str] = mapped_column(String(36), nullable=False)
    version: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=1)
    status: Mapped[ScriptStatus] = mapped_column(
        PgEnum(ScriptStatus, name="script_status"), nullable=False, default=ScriptStatus.DRAFT
    )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    # 脚本内容
    hook_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    cta_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    voiceover_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    planned_duration_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)
    scene_count: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)

    # 生成参数
    generation_params: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    llm_raw_output: Mapped[str | None] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True), nullable=False, default=datetime.utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True), nullable=False, default=datetime.utcnow
    )


class AdScriptSegment(Base):
    __tablename__ = "ad_script_segments"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    script_id: Mapped[str] = mapped_column(String(36), nullable=False)
    scene_clip_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    segment_index: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    segment_type: Mapped[str] = mapped_column(String(32), nullable=False, default="HIGHLIGHT")

    # 时间规划
    planned_start_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    planned_end_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    planned_duration_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)

    # 源视频截取范围
    source_start_ms: Mapped[int] = mapped_column(Integer, nullable=False)
    source_end_ms: Mapped[int] = mapped_column(Integer, nullable=False)

    # 文案
    narration_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    subtitle_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    overlay_text: Mapped[str | None] = mapped_column(Text, nullable=True)

    # 特效
    transition_in: Mapped[str | None] = mapped_column(String(64), nullable=True)
    transition_out: Mapped[str | None] = mapped_column(String(64), nullable=True)
    bgm_volume: Mapped[float] = mapped_column(Numeric(3, 2), default=0.3)
    editor_note: Mapped[str | None] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True), nullable=False, default=datetime.utcnow
    )
