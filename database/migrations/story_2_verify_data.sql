-- ============================================================================
-- Story 2: Verify Data Quality After Re-Import
-- ============================================================================
--
-- PURPOSE:
--   Verify that re-imported data has all expected fields populated
--   and matches the new schema from Story 1 mappers.
--
-- WHEN TO RUN:
--   AFTER re-importing data with sync_companies.py and sync_jobs.py
--
-- ============================================================================

-- ────────────────────────────────────────────────────────────────────────────
-- TEST 1: Check Company Count
-- ────────────────────────────────────────────────────────────────────────────
SELECT COUNT(*) as total_companies FROM companies;
-- Expected: > 0 (depends on your import limit)


-- ────────────────────────────────────────────────────────────────────────────
-- TEST 2: Check Job Count
-- ────────────────────────────────────────────────────────────────────────────
SELECT COUNT(*) as total_jobs FROM jobs;
-- Expected: > 0


-- ────────────────────────────────────────────────────────────────────────────
-- TEST 3: Verify Company Fields Are Populated (NOT None)
-- ────────────────────────────────────────────────────────────────────────────
SELECT 
  COUNT(*) as total,
  COUNT(company_id) as has_company_id,
  COUNT(name) as has_name,
  COUNT(description) as has_description,
  COUNT(website) as has_website,
  COUNT(location) as has_location,
  COUNT(location_data) as has_location_data,
  COUNT(company_name_full) as has_company_name_full,
  COUNT(description_short) as has_description_short
FROM companies;
-- All counts should be > 0
-- location_data should be close to total (structured location)


-- ────────────────────────────────────────────────────────────────────────────
-- TEST 4: Verify location_data is Valid JSONB
-- ────────────────────────────────────────────────────────────────────────────
SELECT 
  name,
  location,
  location_data,
  jsonb_array_length(location_data) as location_count,
  location_data->0->>'city' as first_city,
  location_data->0->>'country' as first_country
FROM companies
WHERE location_data IS NOT NULL
LIMIT 5;
-- Should see structured location data with city/country


-- ────────────────────────────────────────────────────────────────────────────
-- TEST 5: Verify Job Fields Are Populated
-- ────────────────────────────────────────────────────────────────────────────
SELECT 
  COUNT(*) as total,
  COUNT(company_id) as has_company_id,
  COUNT(title) as has_title,
  COUNT(source_url) as has_source_url,
  COUNT(categories) as has_categories,
  COUNT(onet_code) as has_onet_code,
  COUNT(onet_family) as has_onet_family,
  COUNT(salary_min_usd) as has_salary_min_usd
FROM jobs;
-- All counts should be > 0
-- categories and onet_* should be close to total


-- ────────────────────────────────────────────────────────────────────────────
-- TEST 6: Verify categories is Valid Array
-- ────────────────────────────────────────────────────────────────────────────
SELECT 
  title,
  categories,
  array_length(categories, 1) as category_count,
  seniority,
  onet_code,
  onet_occupation
FROM jobs
WHERE categories IS NOT NULL
LIMIT 5;
-- Should see categories like ["software_development", "engineering"]


-- ────────────────────────────────────────────────────────────────────────────
-- TEST 7: Verify O*NET Data is Populated
-- ────────────────────────────────────────────────────────────────────────────
SELECT 
  onet_code,
  onet_family,
  onet_occupation,
  COUNT(*) as job_count
FROM jobs
WHERE onet_code IS NOT NULL
GROUP BY onet_code, onet_family, onet_occupation
ORDER BY job_count DESC
LIMIT 10;
-- Should see O*NET codes like "15-1252.00" grouped


-- ────────────────────────────────────────────────────────────────────────────
-- TEST 8: Verify USD Salary Normalization
-- ────────────────────────────────────────────────────────────────────────────
SELECT 
  title,
  salary_min,
  salary_max,
  salary_currency,
  salary_min_usd,
  salary_max_usd,
  salary_time_unit
FROM jobs
WHERE salary_min_usd IS NOT NULL
LIMIT 10;
-- Should see EUR/GBP converted to USD equivalents


-- ────────────────────────────────────────────────────────────────────────────
-- TEST 9: Check for Data Quality Issues
-- ────────────────────────────────────────────────────────────────────────────

-- Companies with missing required fields
SELECT 
  'Missing company_id' as issue,
  COUNT(*) as count
FROM companies
WHERE company_id IS NULL
UNION ALL
SELECT 
  'Missing name',
  COUNT(*)
FROM companies
WHERE name IS NULL OR name = '';
-- Expected: 0 for both


-- Jobs with missing required fields
SELECT 
  'Missing company_id' as issue,
  COUNT(*) as count
FROM jobs
WHERE company_id IS NULL
UNION ALL
SELECT 
  'Missing title',
  COUNT(*)
FROM jobs
WHERE title IS NULL OR title = ''
UNION ALL
SELECT 
  'Missing source_url',
  COUNT(*)
FROM jobs
WHERE source_url IS NULL;
-- Expected: 0 for all


-- ────────────────────────────────────────────────────────────────────────────
-- TEST 10: Verify Company-Job Relationships
-- ────────────────────────────────────────────────────────────────────────────
SELECT 
  c.name as company_name,
  COUNT(j.id) as job_count,
  array_agg(DISTINCT j.categories) FILTER (WHERE j.categories IS NOT NULL) as all_categories
FROM companies c
LEFT JOIN jobs j ON j.company_id = c.id
GROUP BY c.id, c.name
HAVING COUNT(j.id) > 0
ORDER BY job_count DESC
LIMIT 10;
-- Should see companies with their job counts and aggregated categories


-- ────────────────────────────────────────────────────────────────────────────
-- TEST 11: Verify Old Columns Are Gone
-- ────────────────────────────────────────────────────────────────────────────
SELECT column_name 
FROM information_schema.columns
WHERE table_name = 'companies'
  AND column_name IN (
    'industry_key', 'location_key', 'company_type', 'employee_count',
    'tech_stack', 'active_job_count', 'visa_sponsorship'
  );
-- Expected: 0 rows (all should be dropped)


-- ============================================================================
-- VERIFICATION COMPLETE
-- ============================================================================
--
-- If all tests pass:
--   ✅ Schema migration successful
--   ✅ Data re-import successful
--   ✅ Ready for Story 3 (Rewrite Backend Search)
--
-- If any tests fail:
--   ❌ Check mapper code in predictleads-enrichment repo
--   ❌ Re-run sync scripts with --limit flag for testing
--   ❌ Check PredictLeads API responses
--
-- ============================================================================
