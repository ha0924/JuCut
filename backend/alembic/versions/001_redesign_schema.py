"""
Alembic 初始 Migration
版本：001_redesign_schema
描述：按 architecture-v2.md § 9 创建全部 7 张核心表

执行：alembic upgrade head
"""
from alembic import op
import sqlalchemy as sa

revision = "001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # ── 枚举类型 ──────────────────────────────────────────────
    op.execute("CREATE EXTENSION IF NOT EXISTS \"pgcrypto\"")
    op.execute("""
        DO $$
        BEGIN
            IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'job_status') THEN
                CREATE TYPE job_status AS ENUM (
                    'CREATED','AUDIO_EXTRACTING','ASR_PROCESSING','ANALYZING',
                    'SCRIPT_GENERATING','RENDERING','SUCCEEDED','FAILED'
                );
            END IF;
        END
        $$;
    """)

    # ── jobs ─────────────────────────────────────────────────
    op.execute("""
        CREATE TABLE IF NOT EXISTS jobs (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            status job_status NOT NULL DEFAULT 'CREATED',
            progress_pct SMALLINT NOT NULL DEFAULT 0 CHECK (progress_pct BETWEEN 0 AND 100),
            original_filename VARCHAR(512) NOT NULL,
            failure_reason TEXT,
            failure_step VARCHAR(64),
            retry_count SMALLINT NOT NULL DEFAULT 0,
            target_duration_seconds INTEGER NOT NULL DEFAULT 30,
            ad_tone VARCHAR(64),
            extra_params JSONB,
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
        )
    """)

    # ── job_files ────────────────────────────────────────────
    op.execute("""
        CREATE TABLE IF NOT EXISTS job_files (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            job_id UUID NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
            file_type VARCHAR(32) NOT NULL,
            storage_key TEXT NOT NULL,
            access_url TEXT,
            size_bytes BIGINT,
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
        )
    """)

    # ── subtitles ────────────────────────────────────────────
    op.execute("""
        CREATE TABLE IF NOT EXISTS subtitles (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            job_id UUID NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
            sequence_index INTEGER NOT NULL,
            start_ms INTEGER NOT NULL CHECK (start_ms >= 0),
            end_ms INTEGER NOT NULL CHECK (end_ms > start_ms),
            text_original TEXT NOT NULL,
            confidence NUMERIC(4,3),
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            UNIQUE (job_id, sequence_index)
        )
    """)

    # ── scene_clips ──────────────────────────────────────────
    op.execute("""
        CREATE TABLE IF NOT EXISTS scene_clips (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            job_id UUID NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
            clip_index SMALLINT NOT NULL,
            start_ms INTEGER NOT NULL,
            end_ms INTEGER NOT NULL,
            emotion VARCHAR(32),
            ad_value_score NUMERIC(3,2),
            llm_raw_output JSONB,
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            UNIQUE (job_id, clip_index)
        )
    """)

    # ── ad_scripts ───────────────────────────────────────────
    op.execute("""
        CREATE TABLE IF NOT EXISTS ad_scripts (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            job_id UUID NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
            version SMALLINT NOT NULL DEFAULT 1,
            is_active BOOLEAN NOT NULL DEFAULT TRUE,
            script_json JSONB NOT NULL,
            llm_raw_output TEXT,
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            UNIQUE (job_id, version)
        )
    """)

    # ── llm_call_logs ────────────────────────────────────────
    op.execute("""
        CREATE TABLE IF NOT EXISTS llm_call_logs (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            job_id UUID REFERENCES jobs(id) ON DELETE SET NULL,
            provider VARCHAR(64) NOT NULL,
            model_name VARCHAR(128) NOT NULL,
            call_purpose VARCHAR(64) NOT NULL,
            status VARCHAR(32) NOT NULL,
            prompt_tokens INTEGER NOT NULL DEFAULT 0,
            completion_tokens INTEGER NOT NULL DEFAULT 0,
            cost_usd NUMERIC(10,6) NOT NULL DEFAULT 0,
            latency_ms INTEGER,
            error_message TEXT,
            called_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
        )
    """)

    # ── render_tasks ─────────────────────────────────────────
    op.execute("""
        CREATE TABLE IF NOT EXISTS render_tasks (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            job_id UUID NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
            status VARCHAR(32) NOT NULL DEFAULT 'PENDING',
            progress_pct SMALLINT NOT NULL DEFAULT 0,
            output_file_id UUID,
            error_message TEXT,
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
        )
    """)


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS render_tasks CASCADE")
    op.execute("DROP TABLE IF EXISTS llm_call_logs CASCADE")
    op.execute("DROP TABLE IF EXISTS ad_scripts CASCADE")
    op.execute("DROP TABLE IF EXISTS scene_clips CASCADE")
    op.execute("DROP TABLE IF EXISTS subtitles CASCADE")
    op.execute("DROP TABLE IF EXISTS job_files CASCADE")
    op.execute("DROP TABLE IF EXISTS jobs CASCADE")
    op.execute("DROP TYPE IF EXISTS job_status")
