# Job Scraping & Re-ranking Implementation Plan

**Status**: 📋 Proposed (Not Yet Implemented)
**Date**: 2025-12-05
**Purpose**: Reference document for potential implementation of crawl4ai-based job scraping to replace Serper.dev

---

## Executive Summary

Replace Serper.dev job verification with direct company career page scraping using crawl4ai. Scrape top 10 companies in parallel, match jobs to user profile, and re-rank companies based on actual job availability.

### Key Decisions (User-Confirmed)

✅ **Re-ranking weight**: 25% job match + 75% original score (Balanced)
✅ **Serper.dev**: Remove completely (no fallback)
✅ **Scope**: Top 10 companies only
✅ **UI Display**: Just show final ranking (no explicit position changes)
✅ **Caching**: 24-hour TTL

---

## Problem Statement

**Current Issue**: Serper.dev doesn't surface jobs clearly enough
- Uses Google Search API to check for job postings
- Returns job board results rather than direct company job pages
- Limited job detail extraction
- Relies on third-party API ($0.002-0.005 per search)

**Desired Outcome**:
- Scrape actual company career pages
- Extract structured job data (title, skills, seniority, location)
- Match jobs to user's skills and role
- Re-rank companies by job availability + profile fit

---

## Proposed Architecture

### High-Level Flow

```
USER QUERY
    ↓
SEARCH NODE
    ↓ Database search + 14-dimensional ranking
    ↓ Returns top 20 companies
    ↓
[NEW] JOB SCRAPING NODE
    ↓ Scrapes top 10 companies' career pages (parallel)
    ↓ Extracts jobs with LLM
    ↓ Matches jobs to user skills/role
    ↓ Calculates job_match_score per company
    ↓
[NEW] RE-RANKING NODE
    ↓ Blends: 75% original_score + 25% job_match_score
    ↓ Re-sorts companies
    ↓
ENRICHMENT NODE
    ↓ Generates match_reasons (aware of job data)
    ↓
RESPONSE NODE
    ↓ Displays re-ranked companies with job details
```

### Technology Stack

**Scraping**: crawl4ai (from company-enrichment-tool)
- Smart two-step: HTTP first (96% of cases), browser only when needed
- 2-3 seconds per company
- Production-tested in enrichment tool

**LLM Extraction**: Google Gemini 2.5 Flash (existing)
- Structured job data extraction
- Skills/seniority/location parsing

**Matching**: Custom scoring algorithm
- Skills overlap: 50% weight
- Role alignment: 30% weight
- Seniority match: 20% weight

---

## Implementation Plan

### Phase 1: Setup Dependencies

Add to `backend/requirements.txt`:
```
crawl4ai>=0.3.0
beautifulsoup4>=4.12.0
```

Install:
```bash
cd backend
source venv/bin/activate
pip install crawl4ai>=0.3.0 beautifulsoup4>=4.12.0
```

---

### Phase 2: Create Job Scraper Service

**New File**: `backend/services/job_scraper_service.py`

**Key Functions**:

1. **`scrape_job_postings(company: Dict, user_profile: Dict) -> Dict`**
   - Find careers URL (`/careers`, `/jobs`, `/opportunities`)
   - HTTP first, browser if JS-heavy
   - Extract HTML
   - Returns: `{jobs: [...], job_match_score: 0.85, best_job: {...}}`

2. **`extract_jobs_with_llm(html: str, company_name: str) -> List[Dict]`**
   - Gemini prompt: "Extract job listings, return title/skills/seniority/location"
   - Structured output validation
   - Returns list of job dicts

3. **`match_jobs_to_user(jobs: List[Dict], profile: Dict) -> Dict`**
   - Score each job (0.0-1.0):
     - Skills overlap (50%)
     - Role alignment (30%)
     - Seniority match (20%)
   - Aggregate to company-level score
   - Return best match + distribution

4. **`scrape_companies_parallel(companies: List[Dict], profile: Dict) -> Dict`**
   - Top 10 companies only
   - `asyncio.gather()` for parallelism
   - 10-second timeout per company
   - 24-hour cache
   - Returns: `{company_name: job_data}`

**Adaptation from company-enrichment-tool**:
- Copy from `/Users/amritabhui/Desktop/company-enrichment-tool/src/enrichers/`:
  - `website_enricher.py:549-628` - Two-step crawling
  - `website_enricher.py:265-408` - LLM extraction
  - `website_enricher.py:436-472` - JS detection
  - `hiring_signals_enricher.py` - Job posting patterns

---

### Phase 3: Create Re-ranking Node

**New File**: `backend/graph/nodes/job_ranking/job_ranking.py`

**Main Function**: `rerank_companies_by_jobs(state: ConversationState)`

**Algorithm**:
```python
for company in companies:
    # Preserve original
    company["relevance_score_original"] = company["relevance_score"]

    # Get job data
    job_data = scraping_results.get(company["name"])

    if job_data:
        company["job_match_score"] = job_data["job_match_score"]
        company["best_job_match"] = job_data["best_job"]
        company["scraped_job_count"] = len(job_data["jobs"])

        # Blend: 75% original + 25% job match
        blended = original * 0.75 + job_match_score * 0.25
        company["relevance_score"] = min(1.0, blended)
        company["job_ranking_adjustment"] = blended - original
    else:
        # No jobs - keep original score (no penalty)
        company["job_match_score"] = 0.0

# Re-sort by new relevance_score
companies.sort(key=lambda c: c["relevance_score"], reverse=True)
```

---

### Phase 4: Update Data Models

**File**: `backend/models/profile.py` - `CompanyInfo` model

Add fields:
```python
# Job scraping data
job_match_score: Optional[float] = None
best_job_match: Optional[Dict[str, Any]] = None
scraped_job_count: Optional[int] = None
job_scraping_timestamp: Optional[str] = None
job_scraping_status: Optional[str] = None  # "pending", "completed", "failed"

# Score transparency
relevance_score_original: Optional[float] = None
job_ranking_adjustment: Optional[float] = None

# Job quality distribution
job_quality_distribution: Optional[Dict[str, int]] = None  # {excellent: 3, good: 2, decent: 1}
```

---

### Phase 5: Integrate into Workflow

**File**: `backend/graph/workflow_refactored.py`

**Changes**:

1. Import:
```python
from graph.nodes.job_ranking.job_ranking import rerank_companies_by_jobs
```

2. Add node (after search, before enrichment):
```python
workflow.add_node("job_ranking", rerank_companies_by_jobs)
```

3. Update routing:
```python
workflow.add_edge("search", "post_search_context")
workflow.add_edge("post_search_context", "job_ranking")  # NEW
workflow.add_edge("job_ranking", "enrichment")  # Changed
```

**Optional: Conditional routing**:
```python
def route_after_search(state):
    if settings.enable_job_scraping and state["query_results"].get("companies"):
        return "job_ranking"
    return "enrichment"

workflow.add_conditional_edges("post_search_context", route_after_search)
```

---

### Phase 6: Configuration

**File**: `backend/config/settings.py`

Add:
```python
# Job Scraping
enable_job_scraping: bool = os.getenv("ENABLE_JOB_SCRAPING", "True").lower() == "true"
job_scraping_timeout: int = int(os.getenv("JOB_SCRAPING_TIMEOUT", "10"))
job_scraping_max_companies: int = int(os.getenv("JOB_SCRAPING_MAX_COMPANIES", "10"))
job_cache_ttl_hours: int = int(os.getenv("JOB_CACHE_TTL_HOURS", "24"))
```

**File**: `.env`

Add:
```bash
# Job Scraping Configuration
ENABLE_JOB_SCRAPING=True
JOB_SCRAPING_TIMEOUT=10
JOB_SCRAPING_MAX_COMPANIES=10
JOB_CACHE_TTL_HOURS=24
```

---

### Phase 7: Remove Serper.dev

**Files to Delete**:
- `backend/services/serper_service.py`

**Files to Modify**:
- `backend/graph/nodes/search/companies.py:82-127` - Remove Serper integration
- `backend/config/settings.py` - Remove: `enable_job_verification`, `serper_api_key`, `job_verification_timeout`
- `.env` - Remove: `SERPER_API_KEY`, `ENABLE_JOB_VERIFICATION`

**Import Cleanup**:
```python
# Remove from companies.py
# from services.serper_service import serper_service
```

---

### Phase 8: Update Frontend (Optional)

**File**: `frontend/components/chat/InlineCompanyCard.tsx`

Display job match data (keep UI clean per user preference):

```tsx
{company.job_match_score && (
  <div className="job-match-indicator">
    <Badge variant="success">
      {Math.round(company.job_match_score * 100)}% Job Match
    </Badge>
    {company.best_job_match && (
      <div className="best-job">
        <h4>{company.best_job_match.title}</h4>
        <p>{company.best_job_match.location}</p>
        <a href={company.best_job_match.job_url}>View Job</a>
      </div>
    )}
  </div>
)}
```

---

## Performance Considerations

### Expected Timings

**Per-Company**:
- Simple HTTP: 0.5-1s
- With crawl4ai (JS-heavy): 2-3s
- Average: ~1-2s

**For 10 Companies (Parallel)**:
- Total scraping: 2-5 seconds
- Memory: 50-100MB per crawl4ai instance
- Cache hit rate: 50-70% (24-hour TTL)

**Overall Response Time**:
- Current (with Serper): 7-13s
- With job scraping: 9-18s (adds ~2-5s)

### Optimization Strategies

1. **Limit scope**: Top 10 companies only (configurable)
2. **Aggressive caching**: 24-hour TTL
3. **Early stopping**: Stop after 5 good job matches
4. **Parallel execution**: asyncio.gather()
5. **HTTP-first**: 96% of pages work without browser

---

## Error Handling

**If scraping fails for one company**:
- Log error, continue with others
- Keep original relevance_score (no penalty)
- Set `job_scraping_status = "failed"`

**If all scraping fails**:
- Fallback to original ranking
- Log warning
- Don't break user experience
- No Serper.dev fallback (per user decision)

**If timeout**:
- 10-second timeout per company
- Use cached data if available
- Continue with other companies

---

## Testing Plan

### Unit Tests

1. **Job Scraper**:
   - Careers URL detection
   - HTML job extraction
   - LLM structuring
   - Skills matching

2. **Re-ranking Node**:
   - Score blending (75/25)
   - Re-sorting logic
   - Original score preservation

### Integration Tests

1. **Full workflow**:
   - Query → search → scraping → re-ranking → enrichment → response
   - Verify re-ranking correctness
   - Verify job data in response

2. **Performance**:
   - Scrape 10 companies in parallel
   - Measure time (target: <5s)
   - Check memory usage

### E2E Test

```bash
curl -X POST http://localhost:8000/chat \
  -H 'Content-Type: application/json' \
  -d '{
    "content": "Show me medical device companies hiring Quality Engineers",
    "session_id": "test-job-scraping"
  }'
```

**Expected**:
- Companies re-ranked by QA job matches
- `best_job_match` shows QA positions
- Response time < 15s

---

## Files Summary

### New Files (4)
- `backend/services/job_scraper_service.py` - Main scraping service
- `backend/graph/nodes/job_ranking/` - New directory
- `backend/graph/nodes/job_ranking/__init__.py` - Module init
- `backend/graph/nodes/job_ranking/job_ranking.py` - Re-ranking logic

### Modified Files (6)
- `backend/requirements.txt` - Add crawl4ai, beautifulsoup4
- `backend/models/profile.py` - Add job fields to CompanyInfo
- `backend/graph/workflow_refactored.py` - Add job_ranking node
- `backend/config/settings.py` - Add job scraping settings
- `.env` - Add job scraping config
- `frontend/components/chat/InlineCompanyCard.tsx` - Display job data (optional)

### Deleted Files (1)
- `backend/services/serper_service.py` - Remove Serper integration

### Modified for Cleanup (2)
- `backend/graph/nodes/search/companies.py:82-127` - Remove Serper calls
- `backend/config/settings.py` - Remove Serper config

---

## Success Criteria

✅ **Job scraping works**:
- Scrapes 10 companies in <5s
- Extracts job titles, skills, seniority
- LLM accuracy >80%

✅ **Re-ranking is accurate**:
- Companies with matching jobs rank higher
- Original scores preserved
- Blending (75/25) produces sensible results

✅ **UX improves**:
- Jobs surfaced more clearly than Serper
- Best matching jobs displayed
- Response time <15s

✅ **Error handling robust**:
- Individual failures don't break flow
- Graceful degradation
- Clear logging

---

## Rollback Plan

If implementation fails:

1. **Immediate**: Set `ENABLE_JOB_SCRAPING=False`
2. **Temporary**: Restore `serper_service.py` from git history
3. **Long-term**: Debug job scraping with extensive logging

---

## Timeline Estimate

**Phase 1-2** (Setup + Scraper): 2-3 hours
**Phase 3-4** (Re-ranking + Models): 1-2 hours
**Phase 5-6** (Workflow + Config): 1 hour
**Phase 7-8** (Serper removal + Frontend): 1-2 hours
**Testing**: 1-2 hours

**Total**: 6-10 hours implementation work

---

## References

**Existing Scraper**: `/Users/amritabhui/Desktop/company-enrichment-tool`
- `src/enrichers/website_enricher.py` - Smart two-step crawling
- `src/enrichers/hiring_signals_enricher.py` - Job patterns
- `src/enrichers/skills_enricher.py` - Skills extraction

**Current Serper Implementation**: `backend/services/serper_service.py`

**Current Ranking**: `backend/graph/nodes/search/legacy.py:2116-2243`

---

## Notes

- This is a **proposal** - not yet implemented
- User confirmed preferences noted above
- crawl4ai scraper is production-tested in company-enrichment-tool
- Implementation can proceed when approved
