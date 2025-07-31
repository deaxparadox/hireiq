-- database/init.sql
-- Career Advisor Bot Database Schema
-- Supports both Supabase and PostgreSQL deployments

-- Enable UUID extension
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- ============================================
-- COMPANIES TABLE
-- ============================================

CREATE TABLE companies (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    name VARCHAR(255) NOT NULL,
    industry VARCHAR(255),
    location VARCHAR(255),
    company_type VARCHAR(50) CHECK (company_type IN ('startup', 'scaleup', 'mid-size', 'enterprise', 'public', 'private')),
    size VARCHAR(50),
    description TEXT,
    website VARCHAR(500),
    founded INTEGER CHECK (founded >= 1800 AND founded <= EXTRACT(YEAR FROM CURRENT_DATE)),
    employees VARCHAR(50),
    
    -- Enhanced fields for better matching
    product_or_technology_area TEXT,
    required_skills TEXT[],
    gics_code VARCHAR(20),
    tags TEXT[],
    
    -- Metadata
    data_source VARCHAR(100) DEFAULT 'manual',
    confidence_score DECIMAL(3,2) DEFAULT 1.0 CHECK (confidence_score >= 0 AND confidence_score <= 1),
    last_verified TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    
    -- Timestamps
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ============================================
-- INDEXES FOR PERFORMANCE
-- ============================================

-- Core search indexes
CREATE INDEX idx_companies_name ON companies USING gin(to_tsvector('english', name));
CREATE INDEX idx_companies_industry ON companies(industry);
CREATE INDEX idx_companies_location ON companies(location);
CREATE INDEX idx_companies_company_type ON companies(company_type);
CREATE INDEX idx_companies_size ON companies(size);

-- Full-text search indexes
CREATE INDEX idx_companies_description_fts ON companies USING gin(to_tsvector('english', description));
CREATE INDEX idx_companies_tech_area_fts ON companies USING gin(to_tsvector('english', product_or_technology_area));

-- Array indexes for skills and tags
CREATE INDEX idx_companies_skills ON companies USING gin(required_skills);
CREATE INDEX idx_companies_tags ON companies USING gin(tags);

-- Composite indexes for common queries
CREATE INDEX idx_companies_industry_location ON companies(industry, location);
CREATE INDEX idx_companies_type_location ON companies(company_type, location);

-- ============================================
-- CONVERSATION SESSIONS TABLE (Optional - for advanced analytics)
-- ============================================

CREATE TABLE conversation_sessions (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    thread_id VARCHAR(255) UNIQUE NOT NULL,
    user_profile JSONB,
    conversation_context JSONB,
    
    -- Analytics
    total_turns INTEGER DEFAULT 0,
    successful_turns INTEGER DEFAULT 0,
    searches_performed INTEGER DEFAULT 0,
    companies_explored INTEGER DEFAULT 0,
    
    -- Timestamps
    started_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    last_activity TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    ended_at TIMESTAMP,
    
    -- Metadata
    user_agent TEXT,
    ip_address INET,
    session_duration_seconds INTEGER
);

CREATE INDEX idx_sessions_thread_id ON conversation_sessions(thread_id);
CREATE INDEX idx_sessions_started_at ON conversation_sessions(started_at);
CREATE INDEX idx_sessions_last_activity ON conversation_sessions(last_activity);

-- ============================================
-- INTERACTION LOGS TABLE (For advanced analytics)
-- ============================================

CREATE TABLE interaction_logs (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    thread_id VARCHAR(255) NOT NULL,
    turn_number INTEGER NOT NULL,
    
    -- Interaction data
    user_message TEXT,
    bot_response TEXT,
    intent VARCHAR(100),
    confidence_score DECIMAL(3,2),
    
    -- Processing metrics
    extraction_success BOOLEAN DEFAULT false,
    search_performed BOOLEAN DEFAULT false,
    companies_returned INTEGER DEFAULT 0,
    response_time_ms INTEGER,
    
    -- Error tracking
    errors JSONB,
    warnings JSONB,
    
    -- Metadata
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    processing_node VARCHAR(100),
    model_version VARCHAR(50)
);

CREATE INDEX idx_interaction_logs_thread_id ON interaction_logs(thread_id);
CREATE INDEX idx_interaction_logs_timestamp ON interaction_logs(timestamp);
CREATE INDEX idx_interaction_logs_intent ON interaction_logs(intent);

-- ============================================
-- SAMPLE DATA FOR TESTING
-- ============================================

INSERT INTO companies (name, industry, location, company_type, size, description, website, founded, required_skills, tags) VALUES
-- Technology Companies
('Adyen', 'Financial Technology', 'Amsterdam, Netherlands', 'public', 'Large', 'Global payment platform enabling businesses to accept payments anywhere', 'https://adyen.com', 2006, 
 ARRAY['Python', 'Java', 'Kubernetes', 'AWS'], ARRAY['fintech', 'payments', 'global']),

('Booking.com', 'Travel Technology', 'Amsterdam, Netherlands', 'public', 'Large', 'Global leader in online travel and related services', 'https://booking.com', 1996,
 ARRAY['Python', 'Java', 'React', 'Machine Learning'], ARRAY['travel', 'platform', 'global']),

('Spotify', 'Music Technology', 'Stockholm, Sweden', 'public', 'Large', 'Audio streaming and media services provider', 'https://spotify.com', 2006,
 ARRAY['Python', 'Java', 'React', 'Data Science'], ARRAY['music', 'streaming', 'audio']),

-- Startups
('Monzo', 'Financial Technology', 'London, UK', 'startup', 'Medium', 'Digital bank focused on transparency and user experience', 'https://monzo.com', 2015,
 ARRAY['Go', 'React', 'Kubernetes', 'AWS'], ARRAY['fintech', 'banking', 'mobile']),

('Revolut', 'Financial Technology', 'London, UK', 'scaleup', 'Large', 'Digital banking alternative with global money transfers', 'https://revolut.com', 2015,
 ARRAY['Java', 'Kotlin', 'React', 'AWS'], ARRAY['fintech', 'banking', 'international']),

-- Clean Technology
('Tesla', 'Electric Vehicle', 'Austin, TX, USA', 'public', 'Large', 'Electric vehicles, energy storage, and renewable energy solutions', 'https://tesla.com', 2003,
 ARRAY['Python', 'C++', 'Embedded Systems', 'Machine Learning'], ARRAY['cleantech', 'automotive', 'energy']),

('Northvolt', 'Battery Technology', 'Stockholm, Sweden', 'scaleup', 'Large', 'European battery manufacturer for electric vehicles', 'https://northvolt.com', 2016,
 ARRAY['Materials Science', 'Manufacturing', 'Engineering'], ARRAY['cleantech', 'batteries', 'manufacturing']),

-- AI/ML Companies
('DeepMind', 'Artificial Intelligence', 'London, UK', 'private', 'Medium', 'AI research company focused on solving intelligence', 'https://deepmind.com', 2010,
 ARRAY['Python', 'TensorFlow', 'Research', 'Mathematics'], ARRAY['ai', 'research', 'machine-learning']),

('OpenAI', 'Artificial Intelligence', 'San Francisco, CA, USA', 'private', 'Medium', 'AI research and deployment company', 'https://openai.com', 2015,
 ARRAY['Python', 'PyTorch', 'Distributed Systems', 'Research'], ARRAY['ai', 'research', 'language-models']);

-- ============================================
-- FUNCTIONS AND TRIGGERS
-- ============================================

-- Update timestamp function
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ language 'plpgsql';

-- Apply trigger to companies table
CREATE TRIGGER update_companies_updated_at 
    BEFORE UPDATE ON companies 
    FOR EACH ROW 
    EXECUTE FUNCTION update_updated_at_column();

-- Company search function with ranking
CREATE OR REPLACE FUNCTION search_companies(
    p_query TEXT DEFAULT '',
    p_industry TEXT DEFAULT '',
    p_location TEXT DEFAULT '',
    p_company_type TEXT DEFAULT '',
    p_limit INTEGER DEFAULT 10,
    p_offset INTEGER DEFAULT 0
)
RETURNS TABLE (
    id UUID,
    name VARCHAR,
    industry VARCHAR,
    location VARCHAR,
    company_type VARCHAR,
    description TEXT,
    relevance_score REAL
) AS $$
BEGIN
    RETURN QUERY
    SELECT 
        c.id,
        c.name,
        c.industry,
        c.location,
        c.company_type,
        c.description,
        CASE 
            WHEN p_query != '' THEN 
                ts_rank(to_tsvector('english', c.name || ' ' || COALESCE(c.description, '')), plainto_tsquery('english', p_query))
            ELSE 1.0
        END as relevance_score
    FROM companies c
    WHERE 
        (p_query = '' OR to_tsvector('english', c.name || ' ' || COALESCE(c.description, '')) @@ plainto_tsquery('english', p_query))
        AND (p_industry = '' OR c.industry ILIKE '%' || p_industry || '%')
        AND (p_location = '' OR c.location ILIKE '%' || p_location || '%')
        AND (p_company_type = '' OR c.company_type = p_company_type)
    ORDER BY relevance_score DESC, c.name
    LIMIT p_limit OFFSET p_offset;
END;
$$ LANGUAGE plpgsql;
