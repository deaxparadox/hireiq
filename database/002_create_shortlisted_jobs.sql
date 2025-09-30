-- Migration: Create shortlisted_jobs table for persistent job shortlisting
-- Version: 002
-- Created: 2025-09-30
-- Description: E-commerce cart behavior for shortlisted jobs across sessions

-- Enable UUID extension if not exists
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- Create shortlisted_jobs table
CREATE TABLE IF NOT EXISTS shortlisted_jobs (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    
    -- User reference
    user_id UUID NOT NULL, -- References auth.users(id) in Supabase
    
    -- Job reference (unique identifier for the job)
    job_id TEXT NOT NULL, -- Frontend-generated job ID (e.g., "Google-llm-1", "Microsoft-3")
    
    -- Complete job data as displayed on cards (JSON)
    job_data JSONB NOT NULL,
    
    -- Company reference for context
    company_name TEXT NOT NULL,
    company_id UUID NULL, -- References companies(id) for database companies only
    
    -- Conversation context for traceability
    chat_id VARCHAR(255) NOT NULL, -- Links back to original conversation
    search_context JSONB NOT NULL, -- Search context when job was found
    
    -- Source tracking
    source TEXT NOT NULL CHECK (source IN ('db', 'llm')),
    
    -- Timestamps
    shortlisted_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    
    -- Constraints
    CONSTRAINT shortlisted_jobs_valid_job_data CHECK (
        job_data ? 'title' AND 
        job_data ? 'company'
    ),
    CONSTRAINT shortlisted_jobs_valid_search_context CHECK (
        search_context ? 'query' AND 
        search_context ? 'intent'
    ),
    
    -- Unique constraint: one user cannot shortlist the same job twice
    CONSTRAINT unique_user_job UNIQUE (user_id, job_id)
);

-- Create indexes for performance
CREATE INDEX IF NOT EXISTS idx_shortlisted_jobs_user_id ON shortlisted_jobs(user_id);
CREATE INDEX IF NOT EXISTS idx_shortlisted_jobs_company_id ON shortlisted_jobs(company_id) WHERE company_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_shortlisted_jobs_company_name ON shortlisted_jobs(company_name);
CREATE INDEX IF NOT EXISTS idx_shortlisted_jobs_chat_id ON shortlisted_jobs(chat_id);
CREATE INDEX IF NOT EXISTS idx_shortlisted_jobs_source ON shortlisted_jobs(source);
CREATE INDEX IF NOT EXISTS idx_shortlisted_jobs_shortlisted_at ON shortlisted_jobs(shortlisted_at DESC);
CREATE INDEX IF NOT EXISTS idx_shortlisted_jobs_job_title ON shortlisted_jobs((job_data->>'title'));

-- Create GIN indexes for JSON fields
CREATE INDEX IF NOT EXISTS idx_shortlisted_jobs_job_data_gin ON shortlisted_jobs USING GIN (job_data);
CREATE INDEX IF NOT EXISTS idx_shortlisted_jobs_search_context_gin ON shortlisted_jobs USING GIN (search_context);

-- Create trigger to update updated_at timestamp
CREATE OR REPLACE FUNCTION update_shortlisted_jobs_timestamp()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trigger_update_shortlisted_jobs_timestamp
    BEFORE UPDATE ON shortlisted_jobs
    FOR EACH ROW EXECUTE FUNCTION update_shortlisted_jobs_timestamp();

-- Add comments for documentation
COMMENT ON TABLE shortlisted_jobs IS 'E-commerce cart behavior for job shortlisting with session persistence';
COMMENT ON COLUMN shortlisted_jobs.job_id IS 'Frontend-generated unique job identifier (e.g., Google-llm-1)';
COMMENT ON COLUMN shortlisted_jobs.job_data IS 'Complete job card data (title, description, requirements, location, etc.)';
COMMENT ON COLUMN shortlisted_jobs.company_name IS 'Company name for job grouping and reference';
COMMENT ON COLUMN shortlisted_jobs.company_id IS 'FK to companies table for DB companies, NULL for LLM companies';
COMMENT ON COLUMN shortlisted_jobs.chat_id IS 'Links back to original conversation for context';
COMMENT ON COLUMN shortlisted_jobs.search_context IS 'Search context when job was found: {query, intent, filters}';
COMMENT ON COLUMN shortlisted_jobs.source IS 'Explicit source tracking: db or llm';

-- Enable Row Level Security (RLS) for data isolation
ALTER TABLE shortlisted_jobs ENABLE ROW LEVEL SECURITY;

-- RLS Policies: Users can only access their own shortlisted jobs
CREATE POLICY "Users can view own shortlisted jobs" ON shortlisted_jobs
    FOR SELECT USING (auth.uid() = user_id);

CREATE POLICY "Users can insert own shortlisted jobs" ON shortlisted_jobs
    FOR INSERT WITH CHECK (auth.uid() = user_id);

CREATE POLICY "Users can update own shortlisted jobs" ON shortlisted_jobs
    FOR UPDATE USING (auth.uid() = user_id);

CREATE POLICY "Users can delete own shortlisted jobs" ON shortlisted_jobs
    FOR DELETE USING (auth.uid() = user_id);