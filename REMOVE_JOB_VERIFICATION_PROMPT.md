# Prompt: Remove Job Verification System Completely

## Objective
Remove all job verification code, infrastructure, and references from the codebase. The system should only show companies and recruiters, with no job-related features.

## Scope of Removal

### 1. Database Schema Changes

**Remove from `companies` table:**
- `active_job_count` column
- `headcount_growth_rate` column
- `job_verification_last_updated` column
- Any indexes related to job verification

**Remove entire tables:**
- `job_postings` (if exists)
- `job_verification_logs` (if exists)
- `job_scraping_queue` (if exists)

**SQL Migration Required:**
```sql
ALTER TABLE companies DROP COLUMN IF EXISTS active_job_count;
ALTER TABLE companies DROP COLUMN IF EXISTS headcount_growth_rate;
ALTER TABLE companies DROP COLUMN IF EXISTS job_verification_last_updated;
DROP TABLE IF EXISTS job_postings;
DROP TABLE IF EXISTS job_verification_logs;
DROP TABLE IF EXISTS job_scraping_queue;
```

### 2. Backend Code Removal

#### Configuration Files
**File: `backend/config/settings.py`**
- Remove `ENABLE_JOB_VERIFICATION` setting
- Remove `JOB_SCRAPING_INTERVAL` setting
- Remove `JOB_VERIFICATION_API_KEY` setting
- Remove any job-related configuration parameters

**File: `backend/.env` and `.env.example`**
- Remove `ENABLE_JOB_VERIFICATION=false`
- Remove any job scraping API keys
- Remove job verification service URLs

#### Service Files to DELETE Entirely
- `backend/services/job_verification_service.py`
- `backend/services/job_scraper_service.py`
- `backend/services/job_aggregator_service.py`
- `backend/utils/job_parser.py`
- `backend/workers/job_verification_worker.py`

#### Response Generation
**File: `backend/graph/nodes/response/response.py`**

**Lines to remove:**
1. Around line 678: Remove active_job_count logic entirely
```python
# DELETE THIS BLOCK
active_job_count = company.get("active_job_count") or 0
if active_job_count >= 1:
    hiring_signals.append(f"{company_name} has {active_job_count} active job posting{'s' if active_job_count != 1 else ''}")
```

2. Around lines 692-701: Remove headcount_growth_rate logic
```python
# DELETE THIS BLOCK
if company.get("headcount_growth_rate"):
    growth = (company.get("headcount_growth_rate") or "").replace("%", "")
    if growth and growth.strip():
        try:
            if float(growth) > 20:
                hiring_signals.append(f"{company_name} is rapidly growing ({company['headcount_growth_rate']} growth)")
        except (ValueError, AttributeError):
            pass
```

3. Remove any references to `hiring_signals` that mention jobs
4. Remove job-related metadata from company descriptions

#### Search and Filter Logic
**File: `backend/graph/nodes/search/companies.py`**
- Remove any filtering by `active_job_count > 0`
- Remove sorting/ranking by job availability
- Remove job verification status checks

#### Data Models
**File: `backend/models/company.py`**
```python
# REMOVE these fields from CompanySchema
class CompanySchema(BaseModel):
    # DELETE these lines:
    active_job_count: Optional[int] = None
    headcount_growth_rate: Optional[str] = None
    job_verification_last_updated: Optional[datetime] = None
    has_active_jobs: Optional[bool] = None
```

**File: `backend/models/response.py`**
- Remove `JobPosting` model (if exists)
- Remove `JobVerificationStatus` model (if exists)
- Remove job-related fields from `ChatResponse`

#### API Endpoints to DELETE
**File: `backend/main.py` or `backend/routes/`**
- `GET /jobs/` - List jobs endpoint
- `GET /jobs/{job_id}` - Job details endpoint
- `POST /jobs/verify` - Job verification trigger
- `GET /admin/job-verification-status` - Admin job stats
- Any job-related webhooks or callbacks

#### Background Tasks
**File: `backend/tasks/` or `backend/workers/`**
- Remove job scraping scheduled tasks
- Remove job verification cron jobs
- Remove job data sync workers

### 3. Frontend Code Removal

#### Components to DELETE
- `frontend/components/jobs/JobCard.tsx`
- `frontend/components/jobs/JobList.tsx`
- `frontend/components/jobs/JobFilters.tsx`
- `frontend/components/jobs/JobDetails.tsx`

#### Component Modifications
**File: `frontend/components/companies/CompanyCard.tsx`**
- Remove job count badges
- Remove "X jobs available" indicators
- Remove job-related icons/badges

**File: `frontend/components/companies/CompaniesPanel.tsx`**
- Remove job filtering options
- Remove "Only show companies with jobs" toggle
- Remove job count sorting

**File: `frontend/components/sidebar/FilterPanel.tsx`**
- Remove "Has active jobs" filter checkbox
- Remove job-related filter options

#### Type Definitions
**File: `frontend/types/company.ts`**
```typescript
// REMOVE these fields
export interface Company {
  // DELETE these lines:
  active_job_count?: number;
  headcount_growth_rate?: string;
  has_active_jobs?: boolean;
  job_verification_last_updated?: string;
}
```

**File: `frontend/types/job.ts`**
- DELETE this entire file if it exists

#### API Calls
**File: `frontend/lib/api.ts` or similar**
- Remove `fetchJobs()` function
- Remove `fetchJobDetails()` function
- Remove `verifyJobs()` function

### 4. Documentation Updates

**Files to update:**
- `README.md` - Remove job verification features
- `CLAUDE.md` - Remove job verification architecture notes
- `CHANGELOG.md` - Add entry about job verification removal
- `backend/graph/CLAUDE.md` - Remove job verification node references
- `backend/services/CLAUDE.md` - Remove job service documentation

**Remove sections mentioning:**
- Job verification system
- Job scraping
- Job count filtering
- Job-related UI components

### 5. Test Files to DELETE or MODIFY

**DELETE these test files:**
- `tests/unit/test_job_verification.py`
- `tests/unit/test_job_scraper.py`
- `tests/integration/test_job_api.py`
- `tests/e2e/test_job_search.py`

**MODIFY these test files:**
- `tests/integration/test_search.py` - Remove job count assertions
- `tests/unit/test_response.py` - Remove job-related response tests
- `tests/e2e/test_company_display.py` - Remove job count checks

### 6. Search for All References

Use these commands to find remaining traces:

```bash
# Search for job-related code
grep -r "active_job_count" backend/ frontend/
grep -r "headcount_growth_rate" backend/ frontend/
grep -r "job_verification" backend/ frontend/
grep -r "ENABLE_JOB_VERIFICATION" backend/ frontend/
grep -r "has_active_jobs" backend/ frontend/
grep -r "job_scraping" backend/ frontend/

# Search for job models/types
grep -r "JobPosting" backend/ frontend/
grep -r "JobVerification" backend/ frontend/

# Search for job endpoints
grep -r "/jobs/" backend/ frontend/
grep -r "job_count" backend/ frontend/
```

### 7. Environment & Config Cleanup

**Remove from:**
- `.env`
- `.env.example`
- `.env.production`
- `docker-compose.yml` (if job verification services exist)
- `kubernetes/` configs (if deployed)

### 8. Dependencies to Remove

**Backend (`backend/requirements.txt`):**
- Job scraping libraries (BeautifulSoup, Selenium, etc.)
- Job API client libraries
- Celery workers (if only used for jobs)

**Frontend (`frontend/package.json`):**
- Any job-specific UI libraries

### 9. Clean Up Process

**Step-by-step execution order:**

1. **Database Backup**
   ```bash
   # Backup production database first
   pg_dump career_advisor > backup_before_job_removal.sql
   ```

2. **Run Database Migrations**
   ```bash
   # Remove columns and tables
   psql -f migrations/remove_job_verification.sql
   ```

3. **Backend Code Removal**
   ```bash
   # Delete service files
   rm -rf backend/services/job_*.py
   rm -rf backend/workers/job_*.py
   rm -rf backend/utils/job_*.py
   ```

4. **Update Models and Schemas**
   - Edit `backend/models/company.py`
   - Edit `backend/models/response.py`
   - Remove job-related Pydantic models

5. **Update Response Generation**
   - Edit `backend/graph/nodes/response/response.py`
   - Remove all job count logic
   - Remove hiring signals based on jobs

6. **Frontend Component Removal**
   ```bash
   # Delete job components
   rm -rf frontend/components/jobs/
   ```

7. **Update Type Definitions**
   - Edit `frontend/types/company.ts`
   - Remove `frontend/types/job.ts`

8. **Remove API Endpoints**
   - Edit `backend/main.py`
   - Remove job-related routes

9. **Update Tests**
   ```bash
   # Delete job tests
   rm tests/**/test_job*.py
   ```

10. **Search for Remaining References**
    ```bash
    # Run all grep commands from section 6
    # Fix any remaining references found
    ```

11. **Update Documentation**
    - Edit all CLAUDE.md files
    - Update README.md
    - Update CHANGELOG.md

12. **Clean Dependencies**
    ```bash
    # Remove unused packages
    pip uninstall <job-scraping-packages>
    npm uninstall <job-related-packages>
    ```

13. **Test the System**
    ```bash
    # Run all tests
    cd backend && pytest tests/
    cd frontend && npm test
    ```

14. **Final Verification**
    - Search for any remaining "job" references
    - Test company search without jobs
    - Verify UI shows only companies and recruiters
    - Check database has no job-related columns

### 10. Verification Checklist

After removal, verify:

- [ ] No database columns related to jobs
- [ ] No job-related tables in database
- [ ] No job verification services in codebase
- [ ] No job scraping workers or scheduled tasks
- [ ] No job-related API endpoints
- [ ] No job UI components in frontend
- [ ] No job-related fields in TypeScript types
- [ ] No job filtering in search/display logic
- [ ] No job references in documentation
- [ ] No job-related environment variables
- [ ] No job-related dependencies in requirements.txt or package.json
- [ ] All tests pass without job-related assertions
- [ ] Company search works without job data
- [ ] Response generation works without job signals
- [ ] Frontend displays companies without job counts

### 11. Git Commit Message Template

```
feat: remove job verification system entirely

BREAKING CHANGE: Job verification, job scraping, and job-related features have been completely removed from the system.

Changes:
- Removed database columns: active_job_count, headcount_growth_rate, job_verification_last_updated
- Dropped tables: job_postings, job_verification_logs, job_scraping_queue
- Deleted services: job_verification_service.py, job_scraper_service.py
- Removed API endpoints: /jobs/*, /admin/job-verification-status
- Deleted frontend components: components/jobs/*
- Removed job-related fields from Company model and CompanySchema
- Cleaned up response generation to remove job-based hiring signals
- Removed job filtering and sorting from search logic
- Updated all documentation to reflect removal

The system now focuses exclusively on displaying companies and recruiters without job-related features.

Migration required: Run migrations/remove_job_verification.sql before deploying.
```

### 12. Rollback Plan (Just in Case)

**If you need to rollback:**

1. Restore database from backup
   ```bash
   psql career_advisor < backup_before_job_removal.sql
   ```

2. Revert git commit
   ```bash
   git revert <commit-hash>
   ```

3. Redeploy previous version

---

## Expected Result

After this removal:

1. **Companies panel shows:**
   - Company name
   - Industry
   - Location
   - Size/headcount
   - Description
   - Website/contact info
   - **NO job counts**
   - **NO hiring signals based on jobs**

2. **Recruiters panel shows:**
   - Recruiter name
   - Specialization
   - Location
   - Contact info
   - **NO job postings**

3. **Search results:**
   - Filtered by industry, location, company type, etc.
   - **NOT filtered by job availability**
   - **NO sorting by job count**

4. **Database:**
   - Clean schema without job-related columns
   - Smaller data footprint
   - Faster queries

5. **Performance:**
   - No background job scraping workers
   - No job verification API calls
   - Reduced system complexity

---

## Timeline Estimate

- Database migration: 30 minutes
- Backend code removal: 2-3 hours
- Frontend code removal: 1-2 hours
- Testing and verification: 2-3 hours
- Documentation updates: 1 hour

**Total: 6-9 hours of focused work**

---

## Risk Assessment

**Low Risk:**
- Job features are already disabled (ENABLE_JOB_VERIFICATION=false)
- No user-facing features depend on job data
- Database migration is straightforward

**Medium Risk:**
- May have hidden dependencies in code
- Search/filter logic might have job-related assumptions
- UI components might reference job fields

**Mitigation:**
- Comprehensive grep search before removal
- Test in staging environment first
- Have database backup ready
- Use feature flags for gradual rollout

---

## Questions to Answer Before Starting

1. Are there any analytics or reports that use job data?
2. Do any third-party integrations depend on job information?
3. Are there any cached job counts in Redis/memcache to clear?
4. Do any scheduled reports reference job metrics?
5. Are there any webhooks that receive job data?

---

**END OF REMOVAL PROMPT**
