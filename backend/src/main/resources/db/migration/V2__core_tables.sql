-- ============================================================
-- V2__core_tables.sql — ResumeIQ core domain tables
-- Adds resumes, job_descriptions, and analyses tables linked
-- to the existing V1 users table.
-- ============================================================

-- ============================================================
-- RESUMES TABLE
-- ============================================================
CREATE TABLE resumes (
    id                 UUID         PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id            UUID         NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    original_file_name VARCHAR(255) NOT NULL,
    stored_file_name   VARCHAR(255) NOT NULL UNIQUE,
    file_type          VARCHAR(100) NOT NULL,
    file_size          BIGINT       NOT NULL CHECK (file_size > 0),
    storage_path       VARCHAR(500) NOT NULL,
    uploaded_at        TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_resumes_user_id ON resumes(user_id);
CREATE INDEX idx_resumes_user_uploaded ON resumes(user_id, uploaded_at DESC);

-- ============================================================
-- JOB DESCRIPTIONS TABLE
-- ============================================================
CREATE TABLE job_descriptions (
    id          UUID         PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id     UUID         NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    job_title   VARCHAR(255),
    description TEXT         NOT NULL,
    created_at  TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    updated_at  TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_job_descriptions_user_id ON job_descriptions(user_id);
CREATE INDEX idx_job_descriptions_user_created ON job_descriptions(user_id, created_at DESC);

-- ============================================================
-- ANALYSES TABLE
-- ============================================================
CREATE TABLE analyses (
    id                 UUID             PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id            UUID             NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    resume_id          UUID             NOT NULL REFERENCES resumes(id) ON DELETE CASCADE,
    job_description_id UUID             NOT NULL REFERENCES job_descriptions(id) ON DELETE CASCADE,
    overall_score      INTEGER          NOT NULL CHECK (overall_score >= 0 AND overall_score <= 100),
    ats_score          INTEGER          NOT NULL CHECK (ats_score >= 0 AND ats_score <= 100),
    semantic_score     DOUBLE PRECISION NOT NULL CHECK (semantic_score >= 0.0 AND semantic_score <= 100.0),
    analysis_result    JSONB            NOT NULL,
    created_at         TIMESTAMPTZ      NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_analyses_user_id ON analyses(user_id);
CREATE INDEX idx_analyses_user_created ON analyses(user_id, created_at DESC);
CREATE INDEX idx_analyses_resume_id ON analyses(resume_id);
CREATE INDEX idx_analyses_job_id ON analyses(job_description_id);

COMMENT ON TABLE resumes IS 'Uploaded resume metadata stored per user (binary files remain on disk storage)';
COMMENT ON TABLE job_descriptions IS 'Saved target job descriptions owned by users';
COMMENT ON TABLE analyses IS 'Persisted FastAPI ATS, semantic, and skill-gap analysis history';
