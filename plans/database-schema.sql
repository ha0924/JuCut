-- ============================================================
-- 短剧广告剪辑 Agent — PostgreSQL 数据库设计
-- 版本: v1.1
-- 日期: 2026-03-26
-- 变更说明: 移除状态机中不存在的 SUBTITLE_GENERATING 状态（字幕入库合并入 ASR_PROCESSING 阶段），
--           同步修正运维注释中的数据库写入时序，与实际枚举定义保持一致。
-- ============================================================
-- 表清单（9张）：
--   users, jobs, job_files, subtitles, scene_clips,
--   ad_scripts, ad_script_segments, llm_call_logs, render_tasks
-- 枚举类型（10个）：job_status, file_type, storage_backend,
--   scene_emotion, script_status, segment_type,
--   llm_call_status, render_status, user_role, llm_call_purpose
-- 视图（4个）：v_job_overview, v_llm_cost_daily,
--   v_ad_script_full, v_ad_candidate_scenes
-- ============================================================

-- ============================================================
-- SECTION 0: 扩展
-- ============================================================

CREATE EXTENSION IF NOT EXISTS "uuid-ossp";   -- gen_random_uuid() / uuid_generate_v4()
CREATE EXTENSION IF NOT EXISTS "pg_trgm";     -- 模糊搜索（文件名/脚本内容）


-- ============================================================
-- SECTION 1: 枚举类型
-- ============================================================

-- 任务状态机（严格按流水线阶段推进）
-- 注意：ASR_PROCESSING 阶段同时完成音频转写和字幕入库，无独立 SUBTITLE_GENERATING 状态
CREATE TYPE job_status AS ENUM (
    'CREATED',              -- 已创建，等待启动
    'AUDIO_EXTRACTING',     -- FFmpeg 提取音频中（步骤①）
    'ASR_PROCESSING',       -- 调用 Whisper API 转写 + 字幕解析入库（步骤②）
    'ANALYZING',            -- LLM 读取字幕进行剧情分析（步骤③前半）
    'SCRIPT_GENERATING',    -- LLM 生成结构化剪辑脚本（步骤③后半）
    'RENDERING',            -- Python 剪辑库执行渲染（步骤④，接口占位中）
    'SUCCEEDED',            -- 全流程成功
    'FAILED'                -- 失败（任意阶段）
);

-- 任务关联文件类型
CREATE TYPE file_type AS ENUM (
    'SOURCE_VIDEO',         -- 原始上传视频
    'EXTRACTED_AUDIO',      -- 提取出的音频
    'ASR_RAW',              -- ASR 原始识别结果（JSON）
    'SUBTITLE_SRT',         -- SRT 格式字幕
    'SUBTITLE_VTT',         -- WebVTT 格式字幕
    'SUBTITLE_ASS',         -- ASS/SSA 格式字幕（带样式）
    'SCENE_THUMBNAIL',      -- 场景封面截图
    'CLIP_SEGMENT',         -- 单个渲染片段
    'OUTPUT_VIDEO',         -- 最终广告成片
    'OUTPUT_THUMBNAIL',     -- 成片封面
    'OTHER'                 -- 其他（中间产物）
);

-- 文件存储后端
CREATE TYPE storage_backend AS ENUM (
    'LOCAL',                -- 本地文件系统（MVP 默认）
    'OSS',                  -- 阿里云 OSS
    'S3',                   -- AWS S3 / 兼容接口
    'COS'                   -- 腾讯云 COS
);

-- 场景情感标签
CREATE TYPE scene_emotion AS ENUM (
    'SUSPENSE',             -- 悬疑
    'ROMANCE',              -- 浪漫
    'CONFLICT',             -- 冲突
    'COMEDY',               -- 喜剧
    'DRAMATIC',             -- 戏剧性
    'EMOTIONAL',            -- 感人
    'ACTION',               -- 动作
    'NEUTRAL',              -- 中性
    'OTHER'                 -- 其他
);

-- 广告脚本状态
CREATE TYPE script_status AS ENUM (
    'DRAFT',                -- 草稿（生成中）
    'READY',                -- 就绪（可下发渲染）
    'ARCHIVED',             -- 已归档（被更新版本替代）
    'FAILED'                -- 生成失败
);

-- 广告脚本分镜类型
CREATE TYPE segment_type AS ENUM (
    'HOOK',                 -- 钩子（开场吸引眼球）
    'CONFLICT',             -- 冲突/矛盾
    'RESOLUTION',           -- 解决/转折
    'HIGHLIGHT',            -- 高光场景
    'CTA',                  -- 行动号召结尾
    'TRANSITION',           -- 过渡段
    'OTHER'                 -- 其他
);

-- LLM 调用状态
CREATE TYPE llm_call_status AS ENUM (
    'SUCCESS',
    'FAILED',
    'TIMEOUT',
    'RATE_LIMITED',
    'INVALID_RESPONSE'      -- 响应格式不符合预期（JSON 解析失败等）
);

-- LLM 调用用途（用于成本分析）
CREATE TYPE llm_call_purpose AS ENUM (
    'SCENE_ANALYSIS',           -- 视频场景分析
    'SCRIPT_GENERATION',        -- 广告脚本生成
    'SUBTITLE_CORRECTION',      -- 字幕 ASR 纠错
    'SUMMARY',                  -- 剧情摘要
    'OTHER'
);

-- 渲染任务状态
CREATE TYPE render_status AS ENUM (
    'PENDING',              -- 等待渲染
    'RUNNING',              -- 渲染中
    'SUCCEEDED',            -- 渲染成功
    'FAILED'                -- 渲染失败
);

-- 用户角色（预留，MVP 可不使用）
CREATE TYPE user_role AS ENUM (
    'ADMIN',
    'EDITOR',
    'VIEWER'
);


-- ============================================================
-- SECTION 2: users（用户表，预留后续扩展）
-- ============================================================

CREATE TABLE users (
    id              UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id       UUID        NOT NULL,                   -- 租户 ID（多租户预留）
    username        VARCHAR(64) NOT NULL,
    display_name    VARCHAR(128),
    email           VARCHAR(256) UNIQUE,
    password_hash   VARCHAR(256),                           -- NULL 表示 OAuth 登录
    role            user_role   NOT NULL DEFAULT 'EDITOR',
    is_active       BOOLEAN     NOT NULL DEFAULT TRUE,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    deleted_at      TIMESTAMPTZ                             -- 软删除
);

COMMENT ON TABLE  users              IS '用户表，支持密码登录和 OAuth 登录，预留多租户字段';
COMMENT ON COLUMN users.tenant_id    IS '租户 ID，MVP 单租户时全部填同一个固定 UUID';
COMMENT ON COLUMN users.password_hash IS 'bcrypt 哈希，OAuth 用户此字段为 NULL';

CREATE UNIQUE INDEX idx_users_tenant_username ON users (tenant_id, username) WHERE deleted_at IS NULL;
CREATE INDEX idx_users_tenant_id ON users (tenant_id);


-- ============================================================
-- SECTION 3: jobs（任务主表）
-- ============================================================

CREATE TABLE jobs (
    id                      UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id               UUID        NOT NULL,
    user_id                 UUID        REFERENCES users(id) ON DELETE SET NULL,

    -- 基本信息
    title                   VARCHAR(255),                   -- 任务标题（可选，默认取文件名）
    original_filename       VARCHAR(512) NOT NULL,          -- 原始上传文件名
    video_duration_seconds  NUMERIC(10, 3),                 -- 视频时长（秒），探测后填入
    video_size_bytes        BIGINT,                         -- 视频文件大小（字节）
    video_fps               NUMERIC(6, 3),                  -- 帧率
    video_resolution        VARCHAR(32),                    -- 如 "1920x1080"

    -- 状态机
    status                  job_status  NOT NULL DEFAULT 'CREATED',
    progress_pct            SMALLINT    NOT NULL DEFAULT 0
                            CHECK (progress_pct BETWEEN 0 AND 100),
    failure_reason          TEXT,                           -- 失败原因（人类可读）
    failure_step            VARCHAR(64),                    -- 哪个步骤失败（便于重试）
    retry_count             SMALLINT    NOT NULL DEFAULT 0,
    max_retries             SMALLINT    NOT NULL DEFAULT 3,

    -- 处理参数（用户输入）
    target_duration_seconds INTEGER     NOT NULL DEFAULT 30
                            CHECK (target_duration_seconds BETWEEN 5 AND 300),
    ad_product_name         VARCHAR(255),                   -- 广告产品名称（可选）
    ad_tone                 VARCHAR(64),                    -- 广告风格（如 emotional/humor/epic）
    extra_params            JSONB,                          -- 其他扩展参数（LLM Prompt 追加等）

    -- 各阶段完成时间戳（用于性能分析）
    audio_extracted_at      TIMESTAMPTZ,
    asr_completed_at        TIMESTAMPTZ,
    subtitle_generated_at   TIMESTAMPTZ,
    analysis_completed_at   TIMESTAMPTZ,
    script_generated_at     TIMESTAMPTZ,
    rendering_completed_at  TIMESTAMPTZ,
    succeeded_at            TIMESTAMPTZ,
    failed_at               TIMESTAMPTZ,

    -- 费用统计（汇总，来自 llm_call_logs 触发器累计）
    total_llm_tokens_used   INTEGER     NOT NULL DEFAULT 0,
    total_llm_cost_usd      NUMERIC(10, 6) NOT NULL DEFAULT 0,

    -- 时间戳
    created_at              TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at              TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    deleted_at              TIMESTAMPTZ                     -- 软删除
);

COMMENT ON TABLE  jobs                       IS '任务主表，每条记录对应一次短剧视频的完整处理流水线';
COMMENT ON COLUMN jobs.tenant_id             IS '租户 ID，多租户隔离';
COMMENT ON COLUMN jobs.status                IS '任务状态，严格按状态机流转';
COMMENT ON COLUMN jobs.progress_pct          IS '0-100 整体进度，由 Orchestrator 更新';
COMMENT ON COLUMN jobs.failure_step          IS '失败所在阶段，便于定点重试';
COMMENT ON COLUMN jobs.target_duration_seconds IS '期望广告成片时长（秒），5-300';
COMMENT ON COLUMN jobs.extra_params          IS '扩展参数 JSON，如 {"prompt_hint": "强调爱情线"}';
COMMENT ON COLUMN jobs.total_llm_cost_usd    IS '本任务累计 LLM 费用（美元），由触发器自动累计';

-- 常用查询索引
CREATE INDEX idx_jobs_tenant_status    ON jobs (tenant_id, status) WHERE deleted_at IS NULL;
CREATE INDEX idx_jobs_user_id          ON jobs (user_id) WHERE deleted_at IS NULL;
CREATE INDEX idx_jobs_created_at       ON jobs (created_at DESC) WHERE deleted_at IS NULL;
-- 调度队列：找到待处理任务（按优先级+创建时间）
CREATE INDEX idx_jobs_queue            ON jobs (tenant_id, created_at) WHERE status = 'CREATED' AND deleted_at IS NULL;
-- JSONB 扩展参数 GIN 索引（可选，数据量大时开启）
-- CREATE INDEX idx_jobs_extra_params_gin ON jobs USING GIN (extra_params);

-- 状态机终态保护（防止 SUCCEEDED/FAILED 再次流转，由触发器实现）


-- ============================================================
-- SECTION 4: job_files（任务关联文件表）
-- ============================================================

CREATE TABLE job_files (
    id               UUID           PRIMARY KEY DEFAULT gen_random_uuid(),
    job_id           UUID           NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
    file_type        file_type      NOT NULL,
    original_name    VARCHAR(512),                          -- 原始文件名
    storage_backend  storage_backend NOT NULL DEFAULT 'LOCAL',
    storage_bucket   VARCHAR(255),                          -- OSS/S3 bucket 名（LOCAL 为 NULL）
    storage_key      TEXT           NOT NULL,               -- 文件路径或对象 Key
    access_url       TEXT,                                  -- 可访问 URL（本地: /api/files/...，云: 预签名 URL）
    mime_type        VARCHAR(128),
    size_bytes       BIGINT,
    checksum_sha256  CHAR(64),                              -- 文件校验（可选）
    duration_ms      INTEGER,                               -- 音视频文件时长（毫秒）
    extra_meta       JSONB,                                 -- 扩展元数据（视频分辨率、编码信息等）
    is_deleted       BOOLEAN        NOT NULL DEFAULT FALSE, -- 软删除（等待对象存储清理）
    created_at       TIMESTAMPTZ    NOT NULL DEFAULT NOW(),
    updated_at       TIMESTAMPTZ    NOT NULL DEFAULT NOW()
);

COMMENT ON TABLE  job_files              IS '任务关联文件表，记录每个任务产生的所有文件（原视频/音频/字幕/成片等）';
COMMENT ON COLUMN job_files.storage_key  IS '本地存储时为相对路径如 "{job_id}/audio.wav"，对象存储时为 Object Key';
COMMENT ON COLUMN job_files.access_url   IS '外部可访问地址，本地通过 /api/files/{job_id}/{filename} 提供';
COMMENT ON COLUMN job_files.extra_meta   IS '如 {"width": 1920, "height": 1080, "codec": "h264", "bitrate": 4000}';

CREATE INDEX idx_job_files_job_id          ON job_files (job_id);
CREATE INDEX idx_job_files_job_type        ON job_files (job_id, file_type) WHERE is_deleted = FALSE;
CREATE INDEX idx_job_files_pending_delete  ON job_files (created_at) WHERE is_deleted = TRUE;


-- ============================================================
-- SECTION 5: scene_clips（AI 分析识别的场景片段）
-- ============================================================

CREATE TABLE scene_clips (
    id              UUID          PRIMARY KEY DEFAULT gen_random_uuid(),
    job_id          UUID          NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
    clip_index      SMALLINT      NOT NULL,                 -- 场景序号（0开始）

    -- 时间定位
    start_ms        INTEGER       NOT NULL CHECK (start_ms >= 0),
    end_ms          INTEGER       NOT NULL CHECK (end_ms > start_ms),
    duration_ms     INTEGER       GENERATED ALWAYS AS (end_ms - start_ms) STORED,

    -- AI 分析结果
    scene_title     VARCHAR(255),                           -- AI 生成的场景标题
    scene_summary   TEXT,                                   -- 场景情节摘要
    emotion         scene_emotion NOT NULL DEFAULT 'NEUTRAL',
    tension_score   NUMERIC(3, 2) CHECK (tension_score BETWEEN 0 AND 1),  -- 张力评分
    ad_value_score  NUMERIC(3, 2) CHECK (ad_value_score BETWEEN 0 AND 1), -- 广告价值评分
    key_quote       TEXT,                                   -- 该场景最具代表性台词

    -- 多值字段（PostgreSQL 数组）
    characters      TEXT[]        NOT NULL DEFAULT '{}',    -- 出现的角色名
    visual_tags     TEXT[]        NOT NULL DEFAULT '{}',    -- 视觉标签（如 ["室内", "夜景", "特写"]）
    shot_types      TEXT[]        NOT NULL DEFAULT '{}',    -- 镜头类型（如 ["close-up", "wide"]）

    -- 广告候选标记
    is_ad_candidate BOOLEAN       NOT NULL DEFAULT FALSE,   -- 是否被选为广告素材候选

    -- 关联文件（场景截图，可选）
    thumbnail_file_id UUID        REFERENCES job_files(id) ON DELETE SET NULL,

    -- 原始 LLM 输出（审计用）
    llm_raw_output  JSONB,

    created_at      TIMESTAMPTZ   NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ   NOT NULL DEFAULT NOW(),

    UNIQUE (job_id, clip_index)
);

COMMENT ON TABLE  scene_clips              IS 'AI 分析识别的场景片段表，每行对应视频中一个语义场景';
COMMENT ON COLUMN scene_clips.tension_score IS '0.0-1.0，越高表示场景张力越强，越适合作广告钩子';
COMMENT ON COLUMN scene_clips.ad_value_score IS '0.0-1.0，综合评估广告使用价值，脚本生成时按此排序优先选取';
COMMENT ON COLUMN scene_clips.characters   IS 'PostgreSQL TEXT 数组，如 ARRAY["男主", "女主"]';
COMMENT ON COLUMN scene_clips.llm_raw_output IS '保存 LLM 返回的原始 JSON，便于调试和复现';

CREATE INDEX idx_scene_clips_job_id        ON scene_clips (job_id);
CREATE INDEX idx_scene_clips_ad_candidate  ON scene_clips (job_id, ad_value_score DESC) WHERE is_ad_candidate = TRUE;
-- GIN 索引用于数组字段查询（如按角色名过滤）
CREATE INDEX idx_scene_clips_characters    ON scene_clips USING GIN (characters);
CREATE INDEX idx_scene_clips_visual_tags   ON scene_clips USING GIN (visual_tags);


-- ============================================================
-- SECTION 6: subtitles（字幕时间轴）
-- ============================================================

CREATE TABLE subtitles (
    id               UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
    job_id           UUID        NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
    scene_clip_id    UUID        REFERENCES scene_clips(id) ON DELETE SET NULL, -- 可回填关联场景
    sequence_index   INTEGER     NOT NULL,                  -- 字幕序号（1开始，与 SRT 对应）

    -- 时间定位
    start_ms         INTEGER     NOT NULL CHECK (start_ms >= 0),
    end_ms           INTEGER     NOT NULL CHECK (end_ms > start_ms),

    -- 文本内容
    text_original    TEXT        NOT NULL,                  -- ASR 原始识别文本
    text_corrected   TEXT,                                  -- LLM 纠错后文本（NULL 表示未纠错）
    confidence       NUMERIC(4, 3) CHECK (confidence BETWEEN 0 AND 1), -- ASR 置信度

    -- 说话人（ASR 支持时填入）
    speaker_id       VARCHAR(64),                           -- 说话人 ID（如 "SPEAKER_00"）
    speaker_name     VARCHAR(128),                          -- 说话人映射名称（如 "男主"）

    -- 标记
    is_key_line      BOOLEAN     NOT NULL DEFAULT FALSE,    -- 是否为关键台词（AI 或人工标记）

    created_at       TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    UNIQUE (job_id, sequence_index)
);

COMMENT ON TABLE  subtitles              IS '字幕时间轴表，存储 ASR 识别结果，支持 LLM 纠错后版本';
COMMENT ON COLUMN subtitles.text_corrected IS 'LLM 纠错文本，NULL 表示未启用纠错或无需修正，查询时优先使用此字段';
COMMENT ON COLUMN subtitles.scene_clip_id  IS '分析阶段完成后回填，将字幕行归属到对应场景';
COMMENT ON COLUMN subtitles.is_key_line    IS '用于脚本生成时快速提取关键台词，减少 Prompt token 消耗';

CREATE INDEX idx_subtitles_job_id          ON subtitles (job_id, sequence_index);
CREATE INDEX idx_subtitles_scene_clip_id   ON subtitles (scene_clip_id) WHERE scene_clip_id IS NOT NULL;
CREATE INDEX idx_subtitles_key_lines       ON subtitles (job_id) WHERE is_key_line = TRUE;
-- 全文搜索（可选，数据量大时改用 tsvector）
CREATE INDEX idx_subtitles_text_trgm       ON subtitles USING GIN (text_original gin_trgm_ops);


-- ============================================================
-- SECTION 7: ad_scripts（广告脚本，支持多版本）
-- ============================================================

CREATE TABLE ad_scripts (
    id                       UUID         PRIMARY KEY DEFAULT gen_random_uuid(),
    job_id                   UUID         NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
    version                  SMALLINT     NOT NULL DEFAULT 1,
    status                   script_status NOT NULL DEFAULT 'DRAFT',
    is_active                BOOLEAN      NOT NULL DEFAULT FALSE, -- 仅一个版本 is_active=TRUE

    -- 脚本内容
    hook_text                TEXT,                              -- 开场钩子文案
    cta_text                 TEXT,                              -- 结尾行动号召
    voiceover_text           TEXT,                              -- 完整旁白（可选）
    planned_duration_seconds INTEGER,                           -- 预计成片时长（秒）
    scene_count              SMALLINT,                          -- 分镜数量

    -- 生成参数（记录当时使用的参数，便于复现）
    generation_params        JSONB,                             -- 如 {"model": "gpt-4o", "prompt_version": "v2"}
    llm_raw_output           TEXT,                              -- LLM 完整原始输出（审计）

    created_at               TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    updated_at               TIMESTAMPTZ  NOT NULL DEFAULT NOW(),

    UNIQUE (job_id, version)
);

COMMENT ON TABLE  ad_scripts              IS '广告脚本表，支持同一任务多版本脚本，is_active=TRUE 的版本为当前生效版本';
COMMENT ON COLUMN ad_scripts.is_active    IS '每个 job_id 只允许一个 is_active=TRUE 的记录，由触发器保证';
COMMENT ON COLUMN ad_scripts.generation_params IS '记录生成时使用的参数，如模型版本、Prompt 版本，便于问题复现';

CREATE INDEX idx_ad_scripts_job_id        ON ad_scripts (job_id);
CREATE INDEX idx_ad_scripts_active        ON ad_scripts (job_id) WHERE is_active = TRUE;


-- ============================================================
-- SECTION 8: ad_script_segments（广告脚本分镜明细）
-- ============================================================

CREATE TABLE ad_script_segments (
    id                 UUID          PRIMARY KEY DEFAULT gen_random_uuid(),
    script_id          UUID          NOT NULL REFERENCES ad_scripts(id) ON DELETE CASCADE,
    scene_clip_id      UUID          REFERENCES scene_clips(id) ON DELETE SET NULL, -- 引用的源场景
    segment_index      SMALLINT      NOT NULL,               -- 分镜顺序（0开始）
    segment_type       segment_type  NOT NULL DEFAULT 'HIGHLIGHT',

    -- 时间规划
    planned_start_ms   INTEGER,                              -- 成片中的计划起始时间
    planned_end_ms     INTEGER,                              -- 成片中的计划结束时间
    planned_duration_ms INTEGER,                             -- 计划时长

    -- 源视频截取范围
    source_start_ms    INTEGER       NOT NULL CHECK (source_start_ms >= 0),
    source_end_ms      INTEGER       NOT NULL CHECK (source_end_ms > source_start_ms),

    -- 文案
    narration_text     TEXT,                                 -- 旁白/配音文本
    subtitle_text      TEXT,                                 -- 字幕文本（可与旁白不同）
    overlay_text       TEXT,                                 -- 叠加文字（大字幕/标题）

    -- 特效指令（FFmpeg/渲染引擎解析）
    transition_in      VARCHAR(64),                          -- 入场转场效果（如 "fade", "slide_left"）
    transition_out     VARCHAR(64),                          -- 出场转场效果
    filter_effects     TEXT[]        NOT NULL DEFAULT '{}',  -- 滤镜效果列表
    bgm_override       VARCHAR(255),                         -- 背景音乐文件名（覆盖全局 BGM）
    bgm_volume         NUMERIC(3, 2) DEFAULT 0.3
                       CHECK (bgm_volume BETWEEN 0 AND 1),  -- BGM 音量（0-1）

    editor_note        TEXT,                                 -- 编辑备注（AI 或人工注释）

    created_at         TIMESTAMPTZ   NOT NULL DEFAULT NOW(),

    UNIQUE (script_id, segment_index)
);

COMMENT ON TABLE  ad_script_segments           IS '广告脚本分镜明细，每行对应成片中一个镜头/段落';
COMMENT ON COLUMN ad_script_segments.source_start_ms IS '从源视频截取的起始毫秒，FFmpeg 剪辑时使用';
COMMENT ON COLUMN ad_script_segments.filter_effects  IS '如 ARRAY["brightness=0.1", "contrast=1.1"]';
COMMENT ON COLUMN ad_script_segments.bgm_volume      IS '0=静音，1=原音量，默认0.3为背景音乐轻柔播放';

CREATE INDEX idx_ad_script_segments_script_id ON ad_script_segments (script_id, segment_index);
CREATE INDEX idx_ad_script_segments_scene     ON ad_script_segments (scene_clip_id) WHERE scene_clip_id IS NOT NULL;


-- ============================================================
-- SECTION 9: llm_call_logs（LLM 调用日志，用于审计和成本分析）
-- ============================================================

CREATE TABLE llm_call_logs (
    id                 UUID             PRIMARY KEY DEFAULT gen_random_uuid(),
    job_id             UUID             REFERENCES jobs(id) ON DELETE SET NULL,
    tenant_id          UUID             NOT NULL,
    user_id            UUID             REFERENCES users(id) ON DELETE SET NULL,

    -- 调用信息
    provider           VARCHAR(64)      NOT NULL,           -- 如 "openai", "anthropic", "qwen"
    model_name         VARCHAR(128)     NOT NULL,           -- 如 "gpt-4o", "claude-3-5-sonnet"
    call_purpose       llm_call_purpose NOT NULL DEFAULT 'OTHER',
    status             llm_call_status  NOT NULL,

    -- Token 用量与费用
    prompt_tokens      INTEGER          NOT NULL DEFAULT 0,
    completion_tokens  INTEGER          NOT NULL DEFAULT 0,
    total_tokens       INTEGER          GENERATED ALWAYS AS (prompt_tokens + completion_tokens) STORED,
    cost_usd           NUMERIC(10, 6)   NOT NULL DEFAULT 0, -- 本次调用费用（美元）

    -- 性能
    latency_ms         INTEGER,                             -- 端到端延迟（毫秒）

    -- 请求/响应摘要（不存完整内容，节省空间；完整内容可写对象存储）
    prompt_summary     TEXT,                                -- Prompt 前 500 字摘要
    response_summary   TEXT,                                -- 响应前 500 字摘要
    error_message      TEXT,                                -- 失败时的错误信息

    -- 用于追踪和关联
    request_id         VARCHAR(255),                        -- 上游 API 返回的 request_id
    trace_id           VARCHAR(255),                        -- 分布式追踪 ID

    called_at          TIMESTAMPTZ      NOT NULL DEFAULT NOW()
    -- 注意：此表只有 called_at，无 updated_at（日志不可变）
);

COMMENT ON TABLE  llm_call_logs           IS 'LLM 调用日志，不可变记录，用于成本审计、性能分析和故障排查';
COMMENT ON COLUMN llm_call_logs.cost_usd  IS '按各供应商公开定价计算，由应用层填入';
COMMENT ON COLUMN llm_call_logs.prompt_summary IS '截取前 500 字，完整 Prompt 可单独存对象存储并通过 request_id 关联';
COMMENT ON COLUMN llm_call_logs.called_at IS '分区键，按月 RANGE 分区时使用此字段';

CREATE INDEX idx_llm_logs_job_id      ON llm_call_logs (job_id) WHERE job_id IS NOT NULL;
CREATE INDEX idx_llm_logs_tenant_date ON llm_call_logs (tenant_id, called_at DESC);
CREATE INDEX idx_llm_logs_purpose     ON llm_call_logs (call_purpose, called_at DESC);
CREATE INDEX idx_llm_logs_model       ON llm_call_logs (provider, model_name, called_at DESC);
CREATE INDEX idx_llm_logs_status      ON llm_call_logs (status) WHERE status != 'SUCCESS';

-- 【可选】按月分区（数据量大时启用，需改为 PARTITION BY RANGE (called_at)）
-- 示例：
-- CREATE TABLE llm_call_logs_2026_03 PARTITION OF llm_call_logs
--     FOR VALUES FROM ('2026-03-01') TO ('2026-04-01');


-- ============================================================
-- SECTION 10: render_tasks（渲染任务，FFmpeg 执行追踪）
-- ============================================================

CREATE TABLE render_tasks (
    id               UUID          PRIMARY KEY DEFAULT gen_random_uuid(),
    job_id           UUID          NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
    script_id        UUID          NOT NULL REFERENCES ad_scripts(id) ON DELETE CASCADE,

    -- 渲染状态
    status           render_status NOT NULL DEFAULT 'PENDING',
    progress_pct     SMALLINT      NOT NULL DEFAULT 0
                     CHECK (progress_pct BETWEEN 0 AND 100),
    worker_id        VARCHAR(128),                           -- 执行的 Worker 实例 ID（分布式时使用）

    -- 执行参数
    render_params    JSONB,                                  -- 如 {"preset": "fast", "crf": 23, "resolution": "1080p"}
    ffmpeg_command   TEXT,                                   -- 实际执行的 FFmpeg 命令（调试用）
    ffmpeg_log       TEXT,                                   -- FFmpeg stderr 输出（截取末尾 5000 字）

    -- 关联输出文件
    output_file_id   UUID          REFERENCES job_files(id) ON DELETE SET NULL,

    -- 错误信息
    error_message    TEXT,
    retry_count      SMALLINT      NOT NULL DEFAULT 0,

    -- 时间戳
    started_at       TIMESTAMPTZ,
    completed_at     TIMESTAMPTZ,
    created_at       TIMESTAMPTZ   NOT NULL DEFAULT NOW(),
    updated_at       TIMESTAMPTZ   NOT NULL DEFAULT NOW()
);

COMMENT ON TABLE  render_tasks              IS '渲染任务表，追踪 FFmpeg 渲染执行过程，支持进度回写和失败重试';
COMMENT ON COLUMN render_tasks.worker_id    IS '分布式部署时标识执行 Worker，单机 MVP 可填固定值 "local"';
COMMENT ON COLUMN render_tasks.render_params IS '如 {"crf": 23, "preset": "fast", "vf": "scale=1080:-2"}';
COMMENT ON COLUMN render_tasks.ffmpeg_command IS '记录实际执行命令，便于手动复现和调试';
COMMENT ON COLUMN render_tasks.ffmpeg_log   IS 'FFmpeg stderr 末尾输出，截取最后 5000 字符';

CREATE INDEX idx_render_tasks_job_id    ON render_tasks (job_id);
CREATE INDEX idx_render_tasks_pending   ON render_tasks (created_at) WHERE status = 'PENDING';
CREATE INDEX idx_render_tasks_running   ON render_tasks (worker_id) WHERE status = 'RUNNING';


-- ============================================================
-- SECTION 11: 触发器 — updated_at 自动维护
-- ============================================================

CREATE OR REPLACE FUNCTION trigger_set_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- 为所有含 updated_at 的表挂载触发器
CREATE TRIGGER trg_users_updated_at
    BEFORE UPDATE ON users
    FOR EACH ROW EXECUTE FUNCTION trigger_set_updated_at();

CREATE TRIGGER trg_jobs_updated_at
    BEFORE UPDATE ON jobs
    FOR EACH ROW EXECUTE FUNCTION trigger_set_updated_at();

CREATE TRIGGER trg_job_files_updated_at
    BEFORE UPDATE ON job_files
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


-- ============================================================
-- SECTION 12: 触发器 — 状态机终态保护
-- 防止 SUCCEEDED / FAILED 的任务被再次流转
-- ============================================================

CREATE OR REPLACE FUNCTION trigger_jobs_state_machine()
RETURNS TRIGGER AS $$
BEGIN
    -- 终态不允许再次流转（仅允许管理员直接 UPDATE，跳过触发器需业务层控制）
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


-- ============================================================
-- SECTION 13: 触发器 — 脚本激活版本互斥
-- 同一 job_id 只能有一个 is_active=TRUE 的脚本
-- ============================================================

CREATE OR REPLACE FUNCTION trigger_ad_scripts_active_mutex()
RETURNS TRIGGER AS $$
BEGIN
    IF NEW.is_active = TRUE THEN
        -- 将同一 job 下其他版本全部置为非激活
        UPDATE ad_scripts
        SET    is_active = FALSE,
               status    = CASE WHEN status = 'READY' THEN 'ARCHIVED' ELSE status END
        WHERE  job_id = NEW.job_id
          AND  id     != NEW.id;
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_ad_scripts_active_mutex
    BEFORE INSERT OR UPDATE OF is_active ON ad_scripts
    FOR EACH ROW
    WHEN (NEW.is_active = TRUE)
    EXECUTE FUNCTION trigger_ad_scripts_active_mutex();


-- ============================================================
-- SECTION 14: 触发器 — LLM 费用自动累计到 jobs
-- ============================================================

CREATE OR REPLACE FUNCTION trigger_accumulate_llm_cost()
RETURNS TRIGGER AS $$
BEGIN
    IF NEW.job_id IS NOT NULL THEN
        UPDATE jobs
        SET    total_llm_tokens_used = total_llm_tokens_used + NEW.total_tokens,
               total_llm_cost_usd   = total_llm_cost_usd + NEW.cost_usd
        WHERE  id = NEW.job_id;
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_llm_logs_accumulate_cost
    AFTER INSERT ON llm_call_logs
    FOR EACH ROW EXECUTE FUNCTION trigger_accumulate_llm_cost();


-- ============================================================
-- SECTION 15: 视图 1 — v_job_overview（任务看板）
-- ============================================================

CREATE VIEW v_job_overview AS
SELECT
    j.id,
    j.tenant_id,
    j.user_id,
    u.username,
    u.display_name                                                          AS user_display_name,
    j.title,
    j.status,
    j.progress_pct,
    j.original_filename,
    j.ad_product_name,
    j.ad_tone,
    j.video_duration_seconds,
    j.video_size_bytes,
    j.total_llm_tokens_used,
    j.total_llm_cost_usd,
    j.retry_count,
    j.failure_reason,
    j.failure_step,
    -- 各阶段耗时（秒）
    EXTRACT(EPOCH FROM (j.asr_completed_at        - j.audio_extracted_at    )) AS audio_extract_duration_s,
    EXTRACT(EPOCH FROM (j.subtitle_generated_at   - j.asr_completed_at      )) AS asr_duration_s,
    EXTRACT(EPOCH FROM (j.analysis_completed_at   - j.subtitle_generated_at )) AS analysis_duration_s,
    EXTRACT(EPOCH FROM (j.script_generated_at     - j.analysis_completed_at )) AS script_duration_s,
    EXTRACT(EPOCH FROM (j.rendering_completed_at  - j.script_generated_at   )) AS render_duration_s,
    EXTRACT(EPOCH FROM (j.succeeded_at            - j.created_at            )) AS total_duration_s,
    -- 关联统计
    (SELECT COUNT(*)    FROM job_files jf WHERE jf.job_id = j.id AND jf.is_deleted = FALSE)                AS file_count,
    (SELECT COUNT(*)    FROM subtitles s  WHERE s.job_id = j.id)                                           AS subtitle_count,
    (SELECT COUNT(*)    FROM scene_clips sc WHERE sc.job_id = j.id)                                        AS scene_count,
    (SELECT COUNT(*)    FROM scene_clips sc WHERE sc.job_id = j.id AND sc.is_ad_candidate = TRUE)          AS ad_candidate_scene_count,
    -- 输出视频直链
    (SELECT jf.access_url FROM job_files jf
     WHERE  jf.job_id = j.id AND jf.file_type = 'OUTPUT_VIDEO' AND jf.is_deleted = FALSE LIMIT 1)         AS output_video_url,
    j.created_at,
    j.updated_at
FROM  jobs j
LEFT JOIN users u ON u.id = j.user_id
WHERE j.deleted_at IS NULL;

COMMENT ON VIEW v_job_overview IS '任务看板视图，聚合各阶段耗时和关联统计，供任务列表页直接使用';


-- ============================================================
-- SECTION 16: 视图 2 — v_llm_cost_daily（LLM 每日费用汇总）
-- ============================================================

CREATE VIEW v_llm_cost_daily AS
SELECT
    DATE_TRUNC('day', called_at)                                        AS call_date,
    tenant_id,
    provider,
    model_name,
    call_purpose,
    COUNT(*)                                                            AS call_count,
    SUM(prompt_tokens)                                                  AS total_prompt_tokens,
    SUM(completion_tokens)                                              AS total_completion_tokens,
    SUM(total_tokens)                                                   AS total_tokens,
    SUM(cost_usd)                                                       AS total_cost_usd,
    AVG(latency_ms)                                                     AS avg_latency_ms,
    PERCENTILE_CONT(0.95) WITHIN GROUP (ORDER BY latency_ms)            AS p95_latency_ms,
    PERCENTILE_CONT(0.99) WITHIN GROUP (ORDER BY latency_ms)            AS p99_latency_ms,
    SUM(CASE WHEN status = 'SUCCESS'      THEN 1 ELSE 0 END)           AS success_count,
    SUM(CASE WHEN status = 'FAILED'       THEN 1 ELSE 0 END)           AS failed_count,
    SUM(CASE WHEN status = 'TIMEOUT'      THEN 1 ELSE 0 END)           AS timeout_count,
    SUM(CASE WHEN status = 'RATE_LIMITED' THEN 1 ELSE 0 END)           AS rate_limited_count,
    ROUND(
        100.0 * SUM(CASE WHEN status = 'SUCCESS' THEN 1 ELSE 0 END)
              / NULLIF(COUNT(*), 0), 2
    )                                                                   AS success_rate_pct
FROM  llm_call_logs
GROUP BY 1, 2, 3, 4, 5;

COMMENT ON VIEW v_llm_cost_daily IS 'LLM 调用每日费用汇总，按供应商/模型/用途分组，用于成本监控与报表';


-- ============================================================
-- SECTION 17: 视图 3 — v_ad_script_full（脚本完整分镜，渲染 Worker 专用）
-- ============================================================

CREATE VIEW v_ad_script_full AS
SELECT
    s.id                        AS script_id,
    s.job_id,
    s.version                   AS script_version,
    s.status                    AS script_status,
    s.hook_text,
    s.cta_text,
    s.voiceover_text,
    s.planned_duration_seconds,
    s.generation_params,
    -- 分镜信息
    seg.id                      AS segment_id,
    seg.segment_index,
    seg.segment_type,
    seg.planned_start_ms,
    seg.planned_end_ms,
    seg.planned_duration_ms,
    seg.source_start_ms,
    seg.source_end_ms,
    seg.narration_text,
    seg.subtitle_text,
    seg.overlay_text,
    seg.transition_in,
    seg.transition_out,
    seg.filter_effects,
    seg.bgm_override,
    seg.bgm_volume,
    seg.editor_note,
    -- 关联场景信息
    sc.emotion                  AS scene_emotion,
    sc.tension_score            AS scene_tension_score,
    sc.ad_value_score           AS scene_ad_value_score,
    sc.key_quote                AS scene_key_quote,
    -- 源视频存储信息（FFmpeg 截取时需要）
    jf.storage_backend          AS source_storage_backend,
    jf.storage_bucket           AS source_storage_bucket,
    jf.storage_key              AS source_video_key,
    jf.access_url               AS source_video_url
FROM  ad_scripts         s
JOIN  ad_script_segments seg ON seg.script_id = s.id
LEFT JOIN scene_clips    sc  ON sc.id         = seg.scene_clip_id
LEFT JOIN job_files      jf  ON jf.job_id     = s.job_id
                             AND jf.file_type  = 'SOURCE_VIDEO'
                             AND jf.is_deleted = FALSE
WHERE s.is_active = TRUE
ORDER BY s.id, seg.segment_index;

COMMENT ON VIEW v_ad_script_full IS '广告脚本完整分镜视图，渲染 Worker 一次 JOIN 读取所有渲染所需数据';


-- ============================================================
-- SECTION 18: 视图 4 — v_ad_candidate_scenes（广告候选场景，脚本生成 Agent 专用）
-- ============================================================

CREATE VIEW v_ad_candidate_scenes AS
SELECT
    sc.id                   AS scene_clip_id,
    sc.job_id,
    sc.clip_index,
    sc.start_ms,
    sc.end_ms,
    sc.duration_ms,
    sc.scene_title,
    sc.scene_summary,
    sc.emotion,
    sc.tension_score,
    sc.ad_value_score,
    sc.key_quote,
    sc.characters,
    sc.visual_tags,
    sc.shot_types,
    -- 该场景的字幕文本拼接（便于 Prompt 构建）
    STRING_AGG(
        COALESCE(sub.text_corrected, sub.text_original),
        ' '
        ORDER BY sub.sequence_index
    )                       AS scene_full_text,
    COUNT(sub.id) FILTER (WHERE sub.is_key_line = TRUE) AS key_line_count
FROM  scene_clips sc
LEFT JOIN subtitles sub ON sub.scene_clip_id = sc.id
WHERE sc.is_ad_candidate = TRUE
GROUP BY
    sc.id, sc.job_id, sc.clip_index,
    sc.start_ms, sc.end_ms, sc.duration_ms,
    sc.scene_title, sc.scene_summary, sc.emotion,
    sc.tension_score, sc.ad_value_score, sc.key_quote,
    sc.characters, sc.visual_tags, sc.shot_types
ORDER BY sc.job_id, sc.ad_value_score DESC NULLS LAST;

COMMENT ON VIEW v_ad_candidate_scenes IS '广告候选场景汇总视图，聚合字幕文本，供脚本生成 Agent 构建 Prompt 时使用';


-- ============================================================
-- SECTION 19: 字段注释补充（COMMENT ON COLUMN）
-- ============================================================

-- jobs 阶段时间戳
COMMENT ON COLUMN jobs.audio_extracted_at    IS 'FFmpeg 音频提取完成时间，用于计算各阶段耗时';
COMMENT ON COLUMN jobs.asr_completed_at      IS 'ASR 识别完成时间';
COMMENT ON COLUMN jobs.subtitle_generated_at IS '字幕生成/纠错完成时间';
COMMENT ON COLUMN jobs.analysis_completed_at IS 'AI 场景分析完成时间';
COMMENT ON COLUMN jobs.script_generated_at   IS '广告脚本生成完成时间';
COMMENT ON COLUMN jobs.rendering_completed_at IS 'FFmpeg 渲染完成时间';
COMMENT ON COLUMN jobs.succeeded_at          IS '任务整体成功时间';
COMMENT ON COLUMN jobs.failed_at             IS '任务失败时间';


-- ============================================================
-- SECTION 20: 运维说明（注释块，不执行）
-- ============================================================

/*
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
【分区策略（数据量增长后启用）】
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

1. llm_call_logs — 按月 RANGE 分区：
   CREATE TABLE llm_call_logs (...) PARTITION BY RANGE (called_at);
   CREATE TABLE llm_call_logs_2026_03 PARTITION OF llm_call_logs
       FOR VALUES FROM ('2026-03-01') TO ('2026-04-01');
   推荐使用 pg_partman 自动创建/删除分区。

2. subtitles — 单视频字幕超 5 万行时，按 job_id HASH 分区（8分区）

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
【Row-Level Security（多租户隔离，后续启用）】
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

ALTER TABLE jobs ENABLE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON jobs
    USING (tenant_id = current_setting('app.current_tenant_id')::UUID);

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
【数据库写入顺序（随状态机推进）】
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

CREATED             → INSERT jobs
AUDIO_EXTRACTING    → INSERT job_files (SOURCE_VIDEO)
                    → UPDATE jobs.audio_extracted_at
                    → INSERT job_files (EXTRACTED_AUDIO)
ASR_PROCESSING      → INSERT job_files (ASR_RAW)
                    → BULK INSERT subtitles（Whisper 返回后立即解析入库）
                    → INSERT job_files (SUBTITLE_SRT, SUBTITLE_VTT)
                    → INSERT llm_call_logs (SUBTITLE_CORRECTION，若启用 LLM 纠错)
                    → UPDATE jobs.asr_completed_at
                    → UPDATE jobs.subtitle_generated_at
ANALYZING           → BULK INSERT scene_clips
                    → UPDATE subtitles.scene_clip_id（回填）
                    → INSERT llm_call_logs (SCENE_ANALYSIS)
                    → UPDATE jobs.analysis_completed_at
SCRIPT_GENERATING   → INSERT ad_scripts (version=1, is_active=TRUE)
                    → BULK INSERT ad_script_segments
                    → INSERT llm_call_logs (SCRIPT_GENERATION)
                    → UPDATE jobs.script_generated_at
RENDERING           → INSERT render_tasks
                    → UPDATE render_tasks.progress_pct（Worker 定时回写）
                    → UPDATE jobs.rendering_completed_at
SUCCEEDED           → INSERT job_files (OUTPUT_VIDEO)
                    → UPDATE render_tasks.output_file_id
                    → UPDATE jobs (status=SUCCEEDED, succeeded_at=NOW())

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
【后续扩展点】
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

1. jobs 加 tags TEXT[] + GIN 索引          → 支持标签过滤
2. 新增 review_tasks 表                    → 支持人工审核工作流
3. 新增 bgm_library 表                     → 管理背景音乐素材库
4. 新增 prompt_templates 表               → 版本化管理 LLM Prompt
5. 新增 job_webhooks 表                    → 任务状态变更回调通知
6. users 集成 OAuth2                       → password_hash=NULL + oauth_providers 表
7. llm_call_logs 存完整 Prompt             → 字段改为对象存储 URL，节省 PG 空间

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
【定期运维（建议每日 Cron）】
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

VACUUM ANALYZE jobs;
VACUUM ANALYZE subtitles;
VACUUM ANALYZE llm_call_logs;
VACUUM ANALYZE scene_clips;

-- 监控死元组：
SELECT relname, n_dead_tup, n_live_tup,
       ROUND(100.0 * n_dead_tup / NULLIF(n_live_tup + n_dead_tup, 0), 1) AS dead_pct
FROM   pg_stat_user_tables
WHERE  n_dead_tup > 1000
ORDER  BY dead_pct DESC;
*/

-- ============================================================
-- END OF SCHEMA
-- ============================================================
