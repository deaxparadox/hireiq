# GTM Test Queries - Grounded in Real Database Data

**Generated:** 2025-12-30
**Database Snapshot:** 618 companies, 412 with jobs, 86,439 open jobs in jobs table

---

## Database Summary

| Metric | Value |
|--------|-------|
| Total Companies | 618 |
| Companies with Jobs | 412 |
| Total Active Job Count | 14,537 |
| Open Jobs in jobs table | 86,439 |

---

## High-Value Industry + Location Combinations

| Combination | Companies | Jobs | Sample Companies |
|-------------|-----------|------|------------------|
| `computer_systems` + `california` | 40 | 1,152 | Render, Opus, Harvey.ai |
| `mental_health_tech` + `new_york` | 3 | 1,051 | Headway, Spring Health |
| `computer_systems` + `silicon_valley` | 20 | 555 | lumalabs.ai, ConductorOne, Glean |
| `healthcare_social` + `silicon_valley` | 4 | 356 | Transcarent, Omada Health |
| `information` + `amsterdam_region` | 3 | 402 | Crobox, Felyx |
| `finance_insurance` + `london` | 7 | 289 | Moniepoint, Uncapped, GoCardless |
| `finance_insurance` + `bangalore` | 5 | 247 | Sliceit, Fi.Money |
| `computer_systems` + `london` | 14 | 246 | Treatwell, Busuu |

---

## Test Query Categories

### 1. Company Discovery Queries

| Query | Expected industry_key | Expected location_key | Tier A Companies | Sample Companies |
|-------|----------------------|----------------------|------------------|------------------|
| "AI companies in California" | `computer_systems` | `california` | 40 (1,152 jobs) | Render, Opus, Harvey.ai |
| "AI companies in Silicon Valley" | `computer_systems` | `silicon_valley` | 20 (555 jobs) | lumalabs.ai, ConductorOne, Glean |
| "Fintech companies in London" | `finance_insurance` | `london` | 7 (289 jobs) | Moniepoint, Uncapped, GoCardless |
| "Healthcare startups in New York" | `healthcare_social` | `new_york` | 7 (204 jobs) | Maven, Progyny, Thirty Madison |
| "Biotech in Boston" | `biotechnology` | `boston` | 3+ | Intellia, Generate Bio |
| "Cybersecurity in DC" | `cybersecurity` | `washington_dc` | 2+ | Cofense |
| "Mental health tech companies" | `mental_health_tech` | (any) | 6 (1,454 jobs) | Headway, Spring Health, Lyra |

### 2. Role/Skill Intent Queries

| Query | Expected Keys | Tier A Potential |
|-------|--------------|------------------|
| "Python developer jobs in California" | `computer_systems` + `california` | 40 companies |
| "Data scientist in New York" | `computer_systems`/`information` + `new_york` | 35 companies |
| "DevOps engineer in Berlin" | `computer_systems` + `berlin` | 10 companies |
| "Backend developer in Singapore" | `computer_systems` + `singapore_city` | 10 companies |
| "Product manager in London" | (various) + `london` | 28 companies |

### 3. Career Transition Queries

| Query | Expected Behavior |
|-------|------------------|
| "PM in banking → AI PM" | finance_insurance → computer_systems, show AI companies |
| "Healthcare consultant → health tech" | healthcare_social, show health tech companies |
| "Financial analyst → fintech startup" | finance_insurance, startup filter |

### 4. Location Refinement Queries

| Query | Expected Keys |
|-------|--------------|
| "prefer Amsterdam" | `amsterdam_region` (9 companies, 434 jobs) |
| "switch to Paris" | `paris` (13 companies, 382 jobs) |
| "looking in Singapore" | `singapore_city` (10 companies, 362 jobs) |
| "move to Berlin" | `berlin` (10 companies) |

### 5. Work Mode Queries

| Query | Expected Behavior |
|-------|------------------|
| "remote only AI companies" | `computer_systems` + work_env filter |
| "hybrid in London" | `london` + hybrid filter |

### 6. Explicit Anchor Switch

| Query | Expected Behavior |
|-------|------------------|
| "switch to Germany" | `berlin` (10 companies) |
| "show me Singapore instead" | `singapore_city` (10 companies, 362 jobs) |
| "try Toronto" | `toronto` (8 companies) |

### 7. New Search Queries

| Query | Expected industry_key | Expected location_key | Tier A Companies |
|-------|----------------------|----------------------|------------------|
| "biotech in Singapore" | `biotechnology` | `singapore_city` | May need LLM (sparse) |
| "edtech in London" | `edtech` | `london` | 1-2 companies |
| "accounting software in Paris" | `accounting` | `paris` | 1 company (Pennylane, 47 jobs) |

### 8. Ambiguous / Mixed Intent

| Query | Expected Behavior |
|-------|------------------|
| "best startups for me" | Use profile context, company_type=startup |
| "interesting companies nearby" | Use profile location |
| "good places to work" | Broad search with scoring |

### 9. Noise / OOD Terms

| Query | Expected Handling |
|-------|------------------|
| "DACH region" | Should map to germany/austria/switzerland → `berlin`, `zurich`, `vienna` |
| "EMEA" | Region recognition → map to europe locations |
| "Bay Area" | Should map to `silicon_valley` or `california` |
| "The Valley" | Should map to `silicon_valley` |
| "typo: Californai" | Should normalize to `california` |

---

## High-Confidence Test Suite (10 Queries)

These queries are **guaranteed** to find Tier A companies based on current database:

```python
HIGH_CONFIDENCE_QUERIES = [
    # 1. Company Discovery - AI California
    {
        "query": "AI companies in California",
        "expected_tier_a_min": 5,
        "expected_keys": {"industry": "computer_systems", "location": "california"},
        "db_stats": {"companies": 40, "jobs": 1152}
    },

    # 2. Company Discovery - Fintech London
    {
        "query": "fintech startups in London",
        "expected_tier_a_min": 3,
        "expected_keys": {"industry": "finance_insurance", "location": "london"},
        "db_stats": {"companies": 7, "jobs": 289}
    },

    # 3. Company Discovery - Healthcare Silicon Valley
    {
        "query": "healthcare tech in Silicon Valley",
        "expected_tier_a_min": 3,
        "expected_keys": {"industry": "healthcare_social", "location": "silicon_valley"},
        "db_stats": {"companies": 4, "jobs": 356}
    },

    # 4. Company Discovery - Mental Health NYC
    {
        "query": "mental health companies in New York",
        "expected_tier_a_min": 2,
        "expected_keys": {"industry": "mental_health_tech", "location": "new_york"},
        "db_stats": {"companies": 3, "jobs": 1051}
    },

    # 5. Role/Skill Intent - Software Boston
    {
        "query": "software engineer jobs in Boston",
        "expected_tier_a_min": 3,
        "expected_keys": {"industry": "computer_systems", "location": "boston"},
        "db_stats": {"companies": 21, "jobs": 417}
    },

    # 6. Role/Skill Intent - Data Science Singapore
    {
        "query": "data science roles in Singapore",
        "expected_tier_a_min": 3,
        "expected_keys": {"industry": "computer_systems", "location": "singapore_city"},
        "db_stats": {"companies": 10, "jobs": 362}
    },

    # 7. Location - Amsterdam Tech
    {
        "query": "tech companies in Amsterdam",
        "expected_tier_a_min": 3,
        "expected_keys": {"location": "amsterdam_region"},
        "db_stats": {"companies": 9, "jobs": 434}
    },

    # 8. Location - Paris Startups
    {
        "query": "startups in Paris",
        "expected_tier_a_min": 5,
        "expected_keys": {"location": "paris"},
        "db_stats": {"companies": 13, "jobs": 382}
    },

    # 9. Niche - Cybersecurity DC
    {
        "query": "cybersecurity in Washington DC",
        "expected_tier_a_min": 1,
        "expected_keys": {"industry": "cybersecurity", "location": "washington_dc"},
        "db_stats": {"companies": 2}
    },

    # 10. Niche - Biotech Cambridge UK
    {
        "query": "biotech companies in Cambridge UK",
        "expected_tier_a_min": 2,
        "expected_keys": {"industry": "biotechnology", "location": "cambridge_uk"},
        "db_stats": {"companies": 3}
    },
]
```

---

## Tier Definitions

| Tier | Definition | Criteria |
|------|------------|----------|
| **A** | Verified company with matching jobs | `source=db` AND `active_job_count > 0` AND matches search criteria |
| **B** | Verified company, no matching jobs | `source=db` AND (`active_job_count = 0` OR doesn't perfectly match) |
| **C** | Unverified prospect | `source=llm` (LLM-generated company) |

---

## Usage

Run individual queries via the chat endpoint:

```bash
curl -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{
    "message": "AI companies in California",
    "thread_id": "test_gtm_001",
    "debug": true
  }'
```

Check response for:
- `companies[]` - List of returned companies
- `companies[].source` - "db" (Tier A/B) or "llm" (Tier C)
- `companies[].active_job_count` - Job count (Tier A if > 0)
- `debug.normalized_keys` - Verify correct normalization
