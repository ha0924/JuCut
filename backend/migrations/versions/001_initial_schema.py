"""Alembic 初始迁移：创建完整数据库 Schema。

请在执行前确保 PostgreSQL 已启动并配置了正确的连接字符串。
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # 创建扩展
    op.execute('CREATE EXTENSION IF NOT EXISTS "uuid-ossp"')
    op.execute('CREATE EXTENSION IF NOT EXISTS "pg_trgm"')

    # ── 枚举类型 ────────────────────────────────────────────────────
    op.execute("""
        CREATE TYPE job_status AS ENUM (
            'CREATED', 'AUDIO_EXTRACTING', 'ASR_PROCESSING',
            'ANALYZING', 'SCRIPT_GENERATING', 'RENDERING',
            'SUCCEEDED', 'FAILED'
        )
    """)
    op.execute("""
        CREATE TYPE scene_emotion AS ENUM (
            'SUSPENSE', 'ROMANCE', 'CONFLICT', 'COMEDY',
            'DRAMATIC', 'EMOTIONAL', 'ACTION', 'NEUTRAL', 'OTHER'
        )
    """)
    op.execute("""
        CREATE TYPE script_status AS ENUM ('DRAFT', 'READY', 'ARCHIVED', 'FAILED')
    """)
    op.execute("""
        CREATE TYPE llm_call_status AS ENUM (
            'SUCCESS', 'FAILED', 'TIMEOUT', 'RATE_LIMITED', 'INVALID_RESPONSE'
        )
    """)
    op.execute("""
        CREATE TYPE llm_call_purpose AS ENUM (
            'SCENE_ANALYSIS', 'SCRIPT_GENERATION', 'SUBTITLE_CORRECTION', 'SUMMARY', 'OTHER'
        )
    """)
    op.execute("""
        CREATE TYPE render_status AS ENUM ('PENDING', 'RUNNING', 'SUCCEEDED', 'FAILED')
    """)

    # ── 表 ──────────────────────────────────────────────────────────
    op.create_table(
        "jobs",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("tenant_id", sa.String(36), nullable=False),
        sa.Column("user_id", sa.String(36), nullable=True),
        sa.Column("title", sa.String(255), nullable=True),
        sa.Column("original_filename", sa.String(512), nullable=False),
        sa.Column("video_duration_seconds", sa.Numeric(10, 3), nullable=True),
        sa.Column("video_size_bytes", sa.BigInteger, nullable=True),
        sa.Column("video_fps", sa.Numeric(6, 3), nullable=True),
        sa.Column("video_resolution", sa.String(32), nullable=True),
        sa.Column("status", sa.Enum("CREATED", "AUDIO_EXTRACTING", "ASR_PROCESSING",
                                    "ANALYZING", "SCRIPT_GENERATING", "RENDERING",
                                    "SUCCEEDED", "FAILED", name="job_status"),
                  nullable=False, server_default="CREATED"),
        sa.Column("progress_pct", sa.SmallInteger, nullable=False, server_default="0"),
        sa.Column("failure_reason", sa.Text, nullable=True),
        sa.Column("failure_step", sa.String(64), nullable=True),
        sa.Column("retry_count", sa.SmallInteger, nullable=False, server_default="0"),
        sa.Column("max_retries", sa.SmallInteger, nullable=False, server_default="3"),
        sa.Column("target_duration_seconds", sa.Integer, nullable=False, server_default="30"),
        sa.Column("ad_product_name", sa.String(255), nullable=True),
        sa.Column("ad_tone", sa.String(64), nullable=True),
        sa.Column("extra_params", postgresql.JSONB, nullable=True),
        sa.Column("audio_extracted_at", sa.TIMESTAMP(timezone=True), nullable=True),
        sa.Column("asr_completed_at", sa.TIMESTAMP(timezone=True), nullable=True),
        sa.Column("subtitle_generated_at", sa.TIMESTAMP(timezone=True), nullable=True),
        sa.Column("analysis_completed_at", sa.TIMESTAMP(timezone=True), nullable=True),
        sa.Column("script_generated_at", sa.TIMESTAMP(timezone=True), nullable=True),
        sa.Column("rendering_completed_at", sa.TIMESTAMP(timezone=True), nullable=True),
        sa.Column("succeeded_at", sa.TIMESTAMP(timezone=True), nullable=True),
        sa.Column("failed_at", sa.TIMESTAMP(timezone=True), nullable=True),
        sa.Column("total_llm_tokens_used", sa.Integer, nullable=False, server_default="0"),
        sa.Column("total_llm_cost_usd", sa.Numeric(10, 6), nullable=False, server_default="0"),
        sa.Column("created_at", sa.TIMESTAMP(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("updated_at", sa.TIMESTAMP(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("deleted_at", sa.TIMESTAMP(timezone=True), nullable=True),
    )
    op.create_index("idx_jobs_tenant_status", "jobs", ["tenant_id", "status"])
    op.create_index("idx_jobs_created_at", "jobs", [sa.text("created_at DESC")])

    op.create_table(
        "scene_clips",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("job_id", sa.String(36), sa.ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("clip_index", sa.SmallInteger, nullable=False),
        sa.Column("start_ms", sa.Integer, nullable=False),
        sa.Column("end_ms", sa.Integer, nullable=False),
        sa.Column("scene_title", sa.String(255), nullable=True),
        sa.Column("scene_summary", sa.Text, nullable=True),
        sa.Column("emotion", sa.Enum("SUSPENSE", "ROMANCE", "CONFLICT", "COMEDY",
                                     "DRAMATIC", "EMOTIONAL", "ACTION", "NEUTRAL", "OTHER",
                                     name="scene_emotion"), nullable=False, server_default="NEUTRAL"),
        sa.Column("tension_score", sa.Numeric(3, 2), nullable=True),
        sa.Column("ad_value_score", sa.Numeric(3, 2), nullable=True),
        sa.Column("key_quote", sa.Text, nullable=True),
        sa.Column("characters", postgresql.ARRAY(sa.String), nullable=False, server_default="{}"),
        sa.Column("visual_tags", postgresql.ARRAY(sa.String), nullable=False, server_default="{}"),
        sa.Column("shot_types", postgresql.ARRAY(sa.String), nullable=False, server_default="{}"),
        sa.Column("is_ad_candidate", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("llm_raw_output", postgresql.JSONB, nullable=True),
        sa.Column("created_at", sa.TIMESTAMP(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("updated_at", sa.TIMESTAMP(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.UniqueConstraint("job_id", "clip_index"),
    )
    op.create_index("idx_scene_clips_job_id", "scene_clips", ["job_id"])

    op.create_table(
        "subtitles",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("job_id", sa.String(36), sa.ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("scene_clip_id", sa.String(36), sa.ForeignKey("scene_clips.id", ondelete="SET NULL"), nullable=True),
        sa.Column("sequence_index", sa.Integer, nullable=False),
        sa.Column("start_ms", sa.Integer, nullable=False),
        sa.Column("end_ms", sa.Integer, nullable=False),
        sa.Column("text_original", sa.Text, nullable=False),
        sa.Column("text_corrected", sa.Text, nullable=True),
        sa.Column("confidence", sa.Numeric(4, 3), nullable=True),
        sa.Column("speaker_id", sa.String(64), nullable=True),
        sa.Column("speaker_name", sa.String(128), nullable=True),
        sa.Column("is_key_line", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("created_at", sa.TIMESTAMP(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.UniqueConstraint("job_id", "sequence_index"),
    )
    op.create_index("idx_subtitles_job_id", "subtitles", ["job_id", "sequence_index"])

    op.create_table(
        "ad_scripts",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("job_id", sa.String(36), sa.ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("version", sa.SmallInteger, nullable=False, server_default="1"),
        sa.Column("status", sa.Enum("DRAFT", "READY", "ARCHIVED", "FAILED", name="script_status"),
                  nullable=False, server_default="DRAFT"),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("hook_text", sa.Text, nullable=True),
        sa.Column("cta_text", sa.Text, nullable=True),
        sa.Column("voiceover_text", sa.Text, nullable=True),
        sa.Column("planned_duration_seconds", sa.Integer, nullable=True),
        sa.Column("scene_count", sa.SmallInteger, nullable=True),
        sa.Column("generation_params", postgresql.JSONB, nullable=True),
        sa.Column("llm_raw_output", sa.Text, nullable=True),
        sa.Column("created_at", sa.TIMESTAMP(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("updated_at", sa.TIMESTAMP(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.UniqueConstraint("job_id", "version"),
    )

    op.create_table(
        "ad_script_segments",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("script_id", sa.String(36), sa.ForeignKey("ad_scripts.id", ondelete="CASCADE"), nullable=False),
        sa.Column("scene_clip_id", sa.String(36), sa.ForeignKey("scene_clips.id", ondelete="SET NULL"), nullable=True),
        sa.Column("segment_index", sa.SmallInteger, nullable=False),
        sa.Column("segment_type", sa.String(32), nullable=False, server_default="HIGHLIGHT"),
        sa.Column("planned_start_ms", sa.Integer, nullable=True),
        sa.Column("planned_end_ms", sa.Integer, nullable=True),
        sa.Column("planned_duration_ms", sa.Integer, nullable=True),
        sa.Column("source_start_ms", sa.Integer, nullable=False),
        sa.Column("source_end_ms", sa.Integer, nullable=False),
        sa.Column("narration_text", sa.Text, nullable=True),
        sa.Column("subtitle_text", sa.Text, nullable=True),
        sa.Column("overlay_text", sa.Text, nullable=True),
        sa.Column("transition_in", sa.String(64), nullable=True),
        sa.Column("transition_out", sa.String(64), nullable=True),
        sa.Column("bgm_volume", sa.Numeric(3, 2), server_default="0.3"),
        sa.Column("editor_note", sa.Text, nullable=True),
        sa.Column("created_at", sa.TIMESTAMP(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.UniqueConstraint("script_id", "segment_index"),
    )

    op.create_table(
        "llm_call_logs",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("job_id", sa.String(36), sa.ForeignKey("jobs.id", ondelete="SET NULL"), nullable=True),
        sa.Column("tenant_id", sa.String(36), nullable=False),
        sa.Column("user_id", sa.String(36), nullable=True),
        sa.Column("provider", sa.String(64), nullable=False),
        sa.Column("model_name", sa.String(128), nullable=False),
        sa.Column("call_purpose", sa.Enum("SCENE_ANALYSIS", "SCRIPT_GENERATION",
                                           "SUBTITLE_CORRECTION", "SUMMARY", "OTHER",
                                           name="llm_call_purpose"),
                  nullable=False, server_default="OTHER"),
        sa.Column("status", sa.Enum("SUCCESS", "FAILED", "TIMEOUT", "RATE_LIMITED",
                                     "INVALID_RESPONSE", name="llm_call_status"), nullable=False),
        sa.Column("prompt_tokens", sa.Integer, nullable=False, server_default="0"),
        sa.Column("completion_tokens", sa.Integer, nullable=False, server_default="0"),
        sa.Column("cost_usd", sa.Numeric(10, 6), nullable=False, server_default="0"),
        sa.Column("latency_ms", sa.Integer, nullable=True),
        sa.Column("prompt_summary", sa.Text, nullable=True),
        sa.Column("response_summary", sa.Text, nullable=True),
        sa.Column("error_message", sa.Text, nullable=True),
        sa.Column("request_id", sa.String(255), nullable=True),
        sa.Column("called_at", sa.TIMESTAMP(timezone=True), nullable=False, server_default=sa.text("NOW()")),
    )
    op.create_index("idx_llm_logs_job_id", "llm_call_logs", ["job_id"])
    op.create_index("idx_llm_logs_tenant_date", "llm_call_logs", ["tenant_id", sa.text("called_at DESC")])

    op.create_table(
        "render_tasks",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("job_id", sa.String(36), sa.ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("script_id", sa.String(36), sa.ForeignKey("ad_scripts.id", ondelete="CASCADE"), nullable=False),
        sa.Column("status", sa.Enum("PENDING", "RUNNING", "SUCCEEDED", "FAILED", name="render_status"),
                  nullable=False, server_default="PENDING"),
        sa.Column("progress_pct", sa.SmallInteger, nullable=False, server_default="0"),
        sa.Column("worker_id", sa.String(128), nullable=True, server_default="local"),
        sa.Column("render_params", postgresql.JSONB, nullable=True),
        sa.Column("ffmpeg_command", sa.Text, nullable=True),
        sa.Column("ffmpeg_log", sa.Text, nullable=True),
        sa.Column("output_file_id", sa.String(36), nullable=True),
        sa.Column("error_message", sa.Text, nullable=True),
        sa.Column("retry_count", sa.SmallInteger, nullable=False, server_default="0"),
        sa.Column("started_at", sa.TIMESTAMP(timezone=True), nullable=True),
        sa.Column("completed_at", sa.TIMESTAMP(timezone=True), nullable=True),
        sa.Column("created_at", sa.TIMESTAMP(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("updated_at", sa.TIMESTAMP(timezone=True), nullable=False, server_default=sa.text("NOW()")),
    )
    op.create_index("idx_render_tasks_job_id", "render_tasks", ["job_id"])

    # ── 触发器：状态机终态保护 ──────────────────────────────────────
    op.execute("""
        CREATE OR REPLACE FUNCTION trigger_jobs_state_machine()
        RETURNS TRIGGER AS $$
        BEGIN
            IF OLD.status IN ('SUCCEEDED', 'FAILED') AND NEW.status != OLD.status THEN
                RAISE EXCEPTION 'Job % is in terminal state % and cannot be transitioned to %',
                    OLD.id, OLD.status, NEW.status;
            END IF;
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql;

        CREATE TRIGGER trg_jobs_state_machine
            BEFORE UPDATE OF status ON jobs
            FOR EACH ROW EXECUTE FUNCTION trigger_jobs_state_machine();
    """)

    # ── 触发器：updated_at 自动维护 ────────────────────────────────
    op.execute("""
        CREATE OR REPLACE FUNCTION trigger_set_updated_at()
        RETURNS TRIGGER AS $$
        BEGIN
            NEW.updated_at = NOW();
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql;

        CREATE TRIGGER trg_jobs_updated_at
            BEFORE UPDATE ON jobs
            FOR EACH ROW EXECUTE FUNCTION trigger_set_updated_at();

        CREATE TRIGGER trg_scene_clips_updated_at
            BEFORE UPDATE ON scene_clips
            FOR EACH ROW EXECUTE FUNCTION trigger_set_updated_at();

        CREATE TRIGGER trg_ad_scripts_updated_at
            BEFORE UPDATE ON ad_scripts
            FOR EACH ROW EXECUTE FUNCTION trigger_set_updated_at();

        CREATE TRIGGER trg_render_tasks_updated_at
            BEFORE UPDATE ON render_tasks
            FOR EACH ROW EXECUTE FUNCTION trigger_set_updated_at();
    """)


def downgrade() -> None:
    op.drop_table("render_tasks")
    op.drop_table("llm_call_logs")
    op.drop_table("ad_script_segments")
    op.drop_table("ad_scripts")
    op.drop_table("subtitles")
    op.drop_table("scene_clips")
    op.drop_table("jobs")

    for enum_name in ["job_status", "scene_emotion", "script_status",
                      "llm_call_status", "llm_call_purpose", "render_status"]:
        op.execute(f"DROP TYPE IF EXISTS {enum_name}")
