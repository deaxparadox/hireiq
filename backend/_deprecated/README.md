# Deprecated Code

This folder contains deprecated code that has been removed from active use.

## Removed: 2024-12-24

### Job Verification Services

The following services have been deprecated as part of the migration to DB-first job fetching:

| File | Purpose | Reason for Removal |
|------|---------|-------------------|
| `services/serper_service.py` | Serper.dev-based job search using web scraping | Replaced by DB jobs table |
| `services/grounded_job_service.py` | Gemini grounded search for job verification | Replaced by DB jobs table |
| `services/live_job_checker.py` | Career page scraping for job verification | Replaced by DB jobs table |
| `services/job_extraction/` | ATS extractors and URL filters | Only used by grounded_job_service |

### Settings Removed

The following settings from `config/settings.py` have been removed:

- `enable_job_verification` - Master switch for job verification
- `serper_api_key` - Serper.dev API key
- `job_verification_timeout` - Timeout per company
- `min_companies_with_jobs` - Threshold for search expansion
- `enable_grounded_job_verification` - Gemini grounded search flag
- `enable_llm_job_verification` - LLM verification flag
- `job_fetch_timeout` - Fetch timeout
- `job_max_urls_per_company` - Max URLs to fetch
- `job_min_text_length` - Minimum text length
- `job_embedding_threshold` - Relevance cutoff
- `job_cache_hours` - Cache duration
- `job_max_concurrent_fetches` - Parallel fetch limit

### Migration Notes

Jobs are now sourced from the Supabase `jobs` table instead of web search:

1. **View Jobs Endpoint** (`POST /api/companies/{company_name}/jobs`):
   - Now queries the `jobs` table directly
   - Filters: `status='open'` and `last_seen_at > now() - 60 days`
   - Returns `source: "db"` in response

2. **Company Search**:
   - No longer performs job verification during search
   - `active_job_count` field on companies is used for filtering (DB-derived)

3. **Shortlist Endpoints**:
   - Unchanged - still use the `shortlisted_jobs` table

### Restoration

If you need to restore these services (e.g., for debugging):

1. Move files back to `backend/services/`
2. Restore settings in `config/settings.py`
3. Set environment variables:
   - `ENABLE_JOB_VERIFICATION=true`
   - `ENABLE_GROUNDED_JOB_VERIFICATION=true`
   - `SERPER_API_KEY=your_key`
4. The code in `search/companies.py` would need to be restored (see git history)
