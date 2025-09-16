-- Migration: Create saved_companies table for minimal CRM MVP
-- Version: 001
-- Created: 2024-09-15
-- Description: Single table to save companies from chat with complete card data

-- Enable UUID extension if not exists
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- Create saved_companies table
CREATE TABLE IF NOT EXISTS saved_companies (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    
    -- User reference
    user_id UUID NOT NULL, -- References auth.users(id) in Supabase
    
    -- Company reference (nullable for LLM companies)
    company_id UUID NULL, -- References companies(id) for database companies only
    
    -- Complete company data as displayed on cards (JSON)
    company_data JSONB NOT NULL,
    
    -- Conversation context
    chat_id VARCHAR(255) NOT NULL, -- Links back to conversation
    search_context JSONB NOT NULL, -- Compact: {query, intent, filters}
    
    -- Application tracking
    status TEXT NOT NULL DEFAULT 'interested' CHECK (
        status IN ('interested', 'applied', 'interviewing', 'offer', 'rejected')
    ),
    previous_status TEXT NULL CHECK (
        previous_status IS NULL OR 
        previous_status IN ('interested', 'applied', 'interviewing', 'offer', 'rejected')
    ),
    
    -- Source tracking
    source TEXT NOT NULL CHECK (source IN ('db', 'llm')),
    
    -- Timestamps
    saved_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    status_updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    
    -- Constraints
    CONSTRAINT saved_companies_valid_company_data CHECK (
        company_data ? 'name' AND 
        company_data ? 'industry'
    ),
    CONSTRAINT saved_companies_valid_search_context CHECK (
        search_context ? 'query' AND 
        search_context ? 'intent'
    )
);

-- Create indexes for performance
CREATE INDEX IF NOT EXISTS idx_saved_companies_user_id ON saved_companies(user_id);
CREATE INDEX IF NOT EXISTS idx_saved_companies_company_id ON saved_companies(company_id) WHERE company_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_saved_companies_chat_id ON saved_companies(chat_id);
CREATE INDEX IF NOT EXISTS idx_saved_companies_status ON saved_companies(status);
CREATE INDEX IF NOT EXISTS idx_saved_companies_source ON saved_companies(source);
CREATE INDEX IF NOT EXISTS idx_saved_companies_saved_at ON saved_companies(saved_at DESC);
CREATE INDEX IF NOT EXISTS idx_saved_companies_company_name ON saved_companies((company_data->>'name'));

-- Create GIN indexes for JSON fields
CREATE INDEX IF NOT EXISTS idx_saved_companies_company_data_gin ON saved_companies USING GIN (company_data);
CREATE INDEX IF NOT EXISTS idx_saved_companies_search_context_gin ON saved_companies USING GIN (search_context);

-- Create trigger to update status_updated_at when status changes
CREATE OR REPLACE FUNCTION update_status_timestamp()
RETURNS TRIGGER AS $$
BEGIN
    IF OLD.status IS DISTINCT FROM NEW.status THEN
        NEW.previous_status = OLD.status;
        NEW.status_updated_at = NOW();
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trigger_update_status_timestamp
    BEFORE UPDATE ON saved_companies
    FOR EACH ROW EXECUTE FUNCTION update_status_timestamp();

-- Add comments for documentation
COMMENT ON TABLE saved_companies IS 'Minimal CRM for saved companies from chat interface';
COMMENT ON COLUMN saved_companies.company_id IS 'FK to companies table for DB companies, NULL for LLM companies';
COMMENT ON COLUMN saved_companies.company_data IS 'Complete card data as displayed (name, industry, scores, match_reasons, etc.)';
COMMENT ON COLUMN saved_companies.chat_id IS 'Links back to original conversation for context';
COMMENT ON COLUMN saved_companies.search_context IS 'Compact search context: {query, intent, filters}';
COMMENT ON COLUMN saved_companies.source IS 'Explicit source tracking: db or llm';

-- Enable Row Level Security (RLS) for data isolation
ALTER TABLE saved_companies ENABLE ROW LEVEL SECURITY;

-- RLS Policies: Users can only access their own saved companies
CREATE POLICY "Users can view own saved companies" ON saved_companies
    FOR SELECT USING (auth.uid() = user_id);

CREATE POLICY "Users can insert own saved companies" ON saved_companies
    FOR INSERT WITH CHECK (auth.uid() = user_id);

CREATE POLICY "Users can update own saved companies" ON saved_companies
    FOR UPDATE USING (auth.uid() = user_id);

CREATE POLICY "Users can delete own saved companies" ON saved_companies
    FOR DELETE USING (auth.uid() = user_id);