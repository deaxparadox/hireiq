-- database/job_seeker_priority_data.sql
-- Sample data for job security, leadership, and client base enhancements
-- Customized for YOUR specific 10 companies

-- ============================================
-- JOB SEEKER PRIORITY DATA - YOUR COMPANIES
-- ============================================

-- Adyen - Global Payment Platform (Amsterdam, Netherlands)
UPDATE companies 
SET 
    financial_health_score = 8.7,
    recent_layoffs = '{"has_layoffs": false, "last_layoff_date": null, "context": "Strong financial performance, growing team"}'::jsonb,
    hiring_trends = '{"current_openings": 450, "growth_rate": "15% annually", "hiring_velocity": "high", "focus_areas": ["engineering", "data science", "sales"]}'::jsonb,
    funding_status = '{"type": "public", "market_cap": "45B EUR", "last_earnings": "strong", "runway": "self-sustaining"}'::jsonb,
    revenue_stability = 'growing',
    leadership_style = 'flat hierarchy with strong engineering culture',
    management_transparency_score = 7.8,
    notable_clients = ARRAY['Microsoft', 'Meta', 'Spotify', 'Uber', 'eBay', 'McDonald''s'],
    industry_impact_level = 'global'
WHERE name = 'Adyen';

-- Booking.com - Travel Technology Platform (Amsterdam, Netherlands)
UPDATE companies 
SET 
    financial_health_score = 8.2,
    recent_layoffs = '{"has_layoffs": true, "percentage": 8, "date": "2023-03-15", "context": "Travel industry recovery optimization", "departments": ["operations", "customer service"]}'::jsonb,
    hiring_trends = '{"current_openings": 380, "growth_rate": "12% annually", "hiring_velocity": "moderate", "focus_areas": ["product", "engineering", "data"]}'::jsonb,
    funding_status = '{"type": "public", "market_cap": "32B USD", "last_earnings": "recovery strong", "runway": "self-sustaining"}'::jsonb,
    revenue_stability = 'growing',
    leadership_style = 'data-driven management with autonomous teams',
    management_transparency_score = 7.2,
    notable_clients = ARRAY['Global travelers', 'Hotels worldwide', 'Airlines', 'Rental car companies'],
    industry_impact_level = 'global'
WHERE name = 'Booking.com';

-- Spotify - Music Streaming Platform (Stockholm, Sweden)
UPDATE companies 
SET 
    financial_health_score = 7.9,
    recent_layoffs = '{"has_layoffs": true, "percentage": 6, "date": "2023-01-23", "context": "Strategic reorganization for profitability", "departments": ["content", "marketing"]}'::jsonb,
    hiring_trends = '{"current_openings": 220, "growth_rate": "8% annually", "hiring_velocity": "selective", "focus_areas": ["AI/ML", "platform engineering", "product"]}'::jsonb,
    funding_status = '{"type": "public", "market_cap": "28B USD", "last_earnings": "improving", "runway": "self-sustaining"}'::jsonb,
    revenue_stability = 'stable',
    leadership_style = 'squad model with servant leadership',
    management_transparency_score = 8.1,
    notable_clients = ARRAY['500M+ users globally', 'Record labels', 'Podcasters', 'Artists'],
    industry_impact_level = 'global'
WHERE name = 'Spotify';

-- Tesla - Electric Vehicle & Clean Energy (Austin, TX, USA)
UPDATE companies 
SET 
    financial_health_score = 8.5,
    recent_layoffs = '{"has_layoffs": true, "percentage": 3, "date": "2024-04-15", "context": "Efficiency improvements and focus on core products", "departments": ["supercharger team", "new vehicle development"]}'::jsonb,
    hiring_trends = '{"current_openings": 800, "growth_rate": "20% annually", "hiring_velocity": "aggressive", "focus_areas": ["manufacturing", "software", "AI", "energy"]}'::jsonb,
    funding_status = '{"type": "public", "market_cap": "800B USD", "last_earnings": "strong growth", "runway": "self-sustaining"}'::jsonb,
    revenue_stability = 'growing',
    leadership_style = 'mission-driven with direct communication from leadership',
    management_transparency_score = 7.0,
    notable_clients = ARRAY['Individual consumers', 'Government fleets', 'Commercial customers', 'Energy utilities'],
    industry_impact_level = 'global'
WHERE name = 'Tesla';

-- Monzo - Digital Bank (London, UK)
UPDATE companies 
SET 
    financial_health_score = 7.5,
    recent_layoffs = '{"has_layoffs": false, "last_layoff_date": null, "context": "Sustainable growth with careful hiring"}'::jsonb,
    hiring_trends = '{"current_openings": 85, "growth_rate": "25% annually", "hiring_velocity": "steady", "focus_areas": ["engineering", "product", "compliance"]}'::jsonb,
    funding_status = '{"type": "private", "last_round": "Series G", "valuation": "4.5B GBP", "runway": "3+ years"}'::jsonb,
    revenue_stability = 'growing',
    leadership_style = 'transparent flat hierarchy with open communication',
    management_transparency_score = 9.2,
    notable_clients = ARRAY['5M+ UK customers', 'Small businesses', 'Freelancers'],
    industry_impact_level = 'national'
WHERE name = 'Monzo';

-- Revolut - Global Digital Bank (London, UK)
UPDATE companies 
SET 
    financial_health_score = 8.1,
    recent_layoffs = '{"has_layoffs": true, "percentage": 4, "date": "2023-07-10", "context": "Organizational efficiency and focus on profitability", "departments": ["operations", "crypto"]}'::jsonb,
    hiring_trends = '{"current_openings": 320, "growth_rate": "18% annually", "hiring_velocity": "high", "focus_areas": ["compliance", "engineering", "international expansion"]}'::jsonb,
    funding_status = '{"type": "private", "last_round": "Series E", "valuation": "33B USD", "runway": "2+ years"}'::jsonb,
    revenue_stability = 'growing',
    leadership_style = 'high-performance culture with clear KPIs',
    management_transparency_score = 6.8,
    notable_clients = ARRAY['35M+ global customers', 'Small businesses', 'Crypto traders', 'International travelers'],
    industry_impact_level = 'global'
WHERE name = 'Revolut';

-- Northvolt - Battery Technology (Stockholm, Sweden)
UPDATE companies 
SET 
    financial_health_score = 7.2,
    recent_layoffs = '{"has_layoffs": false, "last_layoff_date": null, "context": "Rapid expansion in manufacturing and R&D"}'::jsonb,
    hiring_trends = '{"current_openings": 650, "growth_rate": "40% annually", "hiring_velocity": "aggressive", "focus_areas": ["manufacturing", "battery engineering", "quality"]}'::jsonb,
    funding_status = '{"type": "private", "last_round": "Series E", "valuation": "12B USD", "runway": "2+ years for expansion"}'::jsonb,
    revenue_stability = 'growing',
    leadership_style = 'mission-driven with engineering excellence focus',
    management_transparency_score = 7.9,
    notable_clients = ARRAY['BMW', 'Volvo', 'Polestar', 'Scania', 'European auto manufacturers'],
    industry_impact_level = 'regional'
WHERE name = 'Northvolt';

-- DeepMind - AI Research (London, UK)
UPDATE companies 
SET 
    financial_health_score = 9.5,
    recent_layoffs = '{"has_layoffs": false, "last_layoff_date": null, "context": "Google backing provides exceptional stability"}'::jsonb,
    hiring_trends = '{"current_openings": 45, "growth_rate": "10% annually", "hiring_velocity": "highly selective", "focus_areas": ["research scientists", "ML engineers", "safety research"]}'::jsonb,
    funding_status = '{"type": "subsidiary", "parent": "Alphabet/Google", "backing": "unlimited", "runway": "indefinite"}'::jsonb,
    revenue_stability = 'stable',
    leadership_style = 'research-oriented with academic freedom',
    management_transparency_score = 8.7,
    notable_clients = ARRAY['Google products', 'Scientific community', 'Healthcare researchers', 'Climate scientists'],
    industry_impact_level = 'global'
WHERE name = 'DeepMind';

-- OpenAI - AI Research & Deployment (San Francisco, CA, USA)
UPDATE companies 
SET 
    financial_health_score = 8.9,
    recent_layoffs = '{"has_layoffs": false, "last_layoff_date": null, "context": "Rapid growth and expansion across all teams"}'::jsonb,
    hiring_trends = '{"current_openings": 180, "growth_rate": "60% annually", "hiring_velocity": "aggressive", "focus_areas": ["AI safety", "research", "product", "scaling"]}'::jsonb,
    funding_status = '{"type": "private", "last_round": "Series C", "valuation": "86B USD", "runway": "5+ years", "major_investors": ["Microsoft"]}'::jsonb,
    revenue_stability = 'growing',
    leadership_style = 'mission-first with rapid iteration',
    management_transparency_score = 7.8,
    notable_clients = ARRAY['Enterprise customers', 'Developers worldwide', 'Microsoft', 'Governments'],
    industry_impact_level = 'global'
WHERE name = 'OpenAI';

-- Gaana - Music Streaming (Rotterdam, Netherlands)
UPDATE companies 
SET 
    financial_health_score = 6.5,
    recent_layoffs = '{"has_layoffs": true, "percentage": 12, "date": "2023-09-20", "context": "Market consolidation and cost optimization", "departments": ["content", "marketing"]}'::jsonb,
    hiring_trends = '{"current_openings": 25, "growth_rate": "5% annually", "hiring_velocity": "conservative", "focus_areas": ["product", "data science"]}'::jsonb,
    funding_status = '{"type": "private", "parent": "Times Internet", "last_funding": "internal", "runway": "18 months"}'::jsonb,
    revenue_stability = 'volatile',
    leadership_style = 'traditional hierarchy with regional focus',
    management_transparency_score = 6.2,
    notable_clients = ARRAY['Indian music listeners', 'Regional content creators', 'Record labels'],
    industry_impact_level = 'regional'
WHERE name = 'Gaana';

-- ============================================
-- VERIFICATION QUERIES
-- ============================================

-- Check that all companies were updated with new data
SELECT 
    name,
    CASE WHEN financial_health_score IS NOT NULL THEN '✅' ELSE '❌' END as has_financial_health,
    CASE WHEN revenue_stability IS NOT NULL THEN '✅' ELSE '❌' END as has_revenue_status,
    CASE WHEN leadership_style IS NOT NULL THEN '✅' ELSE '❌' END as has_leadership,
    CASE WHEN notable_clients IS NOT NULL THEN '✅' ELSE '❌' END as has_clients,
    financial_health_score,
    revenue_stability
FROM companies 
ORDER BY name;

-- Check job security scores
SELECT 
    name,
    financial_health_score,
    revenue_stability,
    ROUND(calculate_job_security_score(id), 2) as job_security_score
FROM companies
ORDER BY calculate_job_security_score(id) DESC;

-- View overall enhancement status
SELECT * FROM job_seeker_priority_status;