-- open-smm core schema

CREATE TYPE job_status AS ENUM (
    'pending',
    'downloading',
    'analyzing',
    'rendering',
    'captioning',
    'awaiting_approval',
    'posting',
    'posted',
    'failed',
    'rejected',
    'needs_clarification'
);

CREATE TYPE caption_platform AS ENUM ('tiktok', 'instagram');

CREATE TYPE approval_decision AS ENUM ('pending', 'approved', 'rejected', 'regenerate');

CREATE TYPE post_platform AS ENUM ('instagram', 'tiktok');

CREATE TABLE brand_voices (
    id SERIAL PRIMARY KEY,
    name VARCHAR(128) NOT NULL,
    tone TEXT NOT NULL DEFAULT '',
    example_captions TEXT[] NOT NULL DEFAULT '{}',
    active BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

INSERT INTO brand_voices (name, tone, example_captions, active)
VALUES (
    'default',
    'energetic, casual, motivational',
    ARRAY['Hook first line — then value', 'CTA: follow for more'],
    TRUE
);

CREATE TABLE media_jobs (
    id SERIAL PRIMARY KEY,
    source_chat_id BIGINT NOT NULL,
    source_message_id BIGINT NOT NULL,
    telegram_file_ids TEXT[] NOT NULL DEFAULT '{}',
    raw_dir TEXT,
    status job_status NOT NULL DEFAULT 'pending',
    error_message TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE media_analysis (
    job_id INTEGER PRIMARY KEY REFERENCES media_jobs(id) ON DELETE CASCADE,
    subject TEXT,
    mood TEXT,
    theme TEXT,
    story TEXT,
    hook_idea TEXT,
    quality_ok BOOLEAN NOT NULL DEFAULT TRUE,
    raw_json JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE rendered_videos (
    job_id INTEGER PRIMARY KEY REFERENCES media_jobs(id) ON DELETE CASCADE,
    mp4_path TEXT NOT NULL,
    duration_sec DOUBLE PRECISION NOT NULL,
    width INTEGER NOT NULL,
    height INTEGER NOT NULL,
    render_params JSONB,
    byte_size BIGINT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE captions (
    id SERIAL PRIMARY KEY,
    job_id INTEGER NOT NULL REFERENCES media_jobs(id) ON DELETE CASCADE,
    platform caption_platform NOT NULL,
    body TEXT NOT NULL,
    hashtags TEXT[] NOT NULL DEFAULT '{}',
    suggested_sound TEXT,
    lang VARCHAR(8) NOT NULL DEFAULT 'en',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (job_id, platform)
);

CREATE TABLE approvals (
    job_id INTEGER PRIMARY KEY REFERENCES media_jobs(id) ON DELETE CASCADE,
    owner_chat_id BIGINT NOT NULL,
    decision approval_decision NOT NULL DEFAULT 'pending',
    decided_at TIMESTAMPTZ,
    telegram_message_id BIGINT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE posts (
    id SERIAL PRIMARY KEY,
    job_id INTEGER NOT NULL REFERENCES media_jobs(id) ON DELETE CASCADE,
    platform post_platform NOT NULL,
    postiz_post_id TEXT,
    external_url TEXT,
    status VARCHAR(64) NOT NULL DEFAULT 'pending',
    posted_at TIMESTAMPTZ,
    raw_response JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (job_id, platform)
);

CREATE TABLE post_metrics (
    id SERIAL PRIMARY KEY,
    post_id INTEGER NOT NULL REFERENCES posts(id) ON DELETE CASCADE,
    views BIGINT,
    likes BIGINT,
    comments BIGINT,
    shares BIGINT,
    fetched_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE ai_usage (
    id SERIAL PRIMARY KEY,
    input_tokens INTEGER NOT NULL,
    output_tokens INTEGER NOT NULL,
    cost_usd NUMERIC(12, 6) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_ai_usage_created ON ai_usage(created_at);

CREATE TABLE ai_few_shots (
    id SERIAL PRIMARY KEY,
    brand_voice_id INTEGER NOT NULL REFERENCES brand_voices(id) ON DELETE CASCADE,
    platform caption_platform NOT NULL,
    media_subject TEXT NOT NULL DEFAULT '',
    original_caption TEXT NOT NULL DEFAULT '',
    approved_caption TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_ai_few_shots_platform_created ON ai_few_shots(platform, created_at DESC);
