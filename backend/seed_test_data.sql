-- Safe SQL seed script for golden journey test data
-- This ONLY inserts data - does NOT modify table structure or RLS policies
-- Run this in Supabase SQL Editor

-- Check if test companies already exist (to avoid duplicates)
-- If you see results, you can skip this script
SELECT name, industries, location
FROM companies
WHERE name IN (
    'PayFlow Netherlands',
    'CryptoVault Amsterdam',
    'FinanceAI Solutions',
    'MediTech Munich',
    'BioScan Berlin',
    'TechRecruit London',
    'Executive Search Partners'
);

-- If above query returns 0 rows, proceed with inserts below:

-- 1. Fintech companies in Amsterdam (3 companies)
INSERT INTO companies (
    name,
    industries,
    location,
    description,
    website,
    flexibility,
    employee_count,
    founded
) VALUES
(
    'PayFlow Netherlands',
    ARRAY['Financial Technology', 'Payments'],
    'Amsterdam, Netherlands',
    'Leading payment processing platform in Europe',
    'https://payflow.example.com',
    'remote',
    350,
    2015
),
(
    'CryptoVault Amsterdam',
    ARRAY['Financial Technology', 'Cryptocurrency'],
    'Amsterdam, Netherlands',
    'Secure cryptocurrency exchange and wallet provider',
    'https://cryptovault.example.com',
    'hybrid',
    120,
    2017
),
(
    'FinanceAI Solutions',
    ARRAY['Financial Technology', 'Artificial Intelligence'],
    'Amsterdam, Netherlands',
    'AI-powered financial analytics for SMEs',
    'https://financeai.example.com',
    'onsite',
    35,
    2019
);

-- 2. Medical device companies in Germany (2 companies)
INSERT INTO companies (
    name,
    industries,
    location,
    description,
    website,
    flexibility,
    employee_count,
    founded
) VALUES
(
    'MediTech Munich',
    ARRAY['Medical Devices', 'Healthcare'],
    'Munich, Germany',
    'Precision surgical instruments and devices',
    'https://meditech-munich.example.com',
    'onsite',
    750,
    2005
),
(
    'BioScan Berlin',
    ARRAY['Medical Devices', 'Diagnostic Equipment'],
    'Berlin, Germany',
    'Advanced diagnostic imaging equipment',
    'https://bioscan.example.com',
    'hybrid',
    400,
    2010
);

-- 3. Recruiters in London (2 companies)
INSERT INTO companies (
    name,
    industries,
    location,
    description,
    website,
    flexibility,
    employee_count,
    founded
) VALUES
(
    'TechRecruit London',
    ARRAY['Staffing and Recruiting', 'Technology'],
    'London, United Kingdom',
    'Specialized fintech recruitment agency',
    'https://techrecruit.example.com',
    'remote',
    25,
    2012
),
(
    'Executive Search Partners',
    ARRAY['Staffing and Recruiting', 'Executive Search'],
    'London, United Kingdom',
    'C-level executive recruitment for tech companies',
    'https://execsearch.example.com',
    'hybrid',
    80,
    2008
);

-- Verify the inserts worked
SELECT
    name,
    industries,
    location,
    employee_count,
    flexibility
FROM companies
WHERE name IN (
    'PayFlow Netherlands',
    'CryptoVault Amsterdam',
    'FinanceAI Solutions',
    'MediTech Munich',
    'BioScan Berlin',
    'TechRecruit London',
    'Executive Search Partners'
)
ORDER BY location, name;

-- Expected result: 7 rows
-- 3 fintech in Amsterdam
-- 2 medical device in Germany
-- 2 recruiters in London
