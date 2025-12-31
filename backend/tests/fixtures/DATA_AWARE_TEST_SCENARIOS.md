# Data-Aware Test Scenarios for Search + Matches

**Generated:** 2025-12-27
**Database Snapshot:** 618 companies, 13 with jobs in `jobs` table, 415 with `active_job_count > 0`

---

## Step 1: Database Inventory Summary

### Total Companies
- **618** companies in `companies` table
- **415** companies with `active_job_count > 0` (have jobs)
- **13** companies with entries in `jobs` table

### Key Column Population Status

| Column | Populated | NULL | Notes |
|--------|-----------|------|-------|
| `industry_key` | 507 | 111 | ✅ Well-populated |
| `location_key` | 570 | 48 | ✅ Well-populated |
| `career_level_key` | **0** | **618** | ❌ COMPLETELY EMPTY |
| `profession_keys` | **0** | **618** | ❌ COMPLETELY EMPTY |
| `language_keys` | **0** | **618** | ❌ COMPLETELY EMPTY |
| `skill_ids` | **0** | **618** | ❌ COMPLETELY EMPTY |

### Critical Finding: Key Columns Are Empty

**The strict AND search on `career_level_key`, `profession_keys`, `language_keys`, `skill_ids` will ALWAYS return 0 results because these columns are NULL for all 618 companies.**

This is the root cause of the "0-result" bug for queries like:
- "mental_health_tech senior Spanish" → industry_key=mental_health_tech AND career_level_key=senior → 0 results

---

### Industry Key Distribution (Top 15)

| industry_key | total | with_jobs | without_jobs | main_locations |
|--------------|-------|-----------|--------------|----------------|
| `computer_systems` | 251 | 182 | 69 | california, silicon_valley, paris |
| `finance_insurance` | 60 | 52 | 8 | copenhagen, dakar, paris |
| `information` | 53 | 34 | 19 | paris, abu_dhabi |
| `healthcare_social` | 32 | 27 | 5 | california, singapore_city |
| `biotechnology` | 26 | 19 | 7 | cambridge_uk, california |
| `cybersecurity` | 18 | 12 | 6 | california, bristol |
| `edtech` | 16 | 8 | 8 | california, oslo |
| `mental_health_tech` | 7 | 6 | 1 | california, new_york, stockholm |
| `educational_services` | 6 | 2 | 4 | florida, bangalore |
| `specialized_design` | 6 | 2 | 4 | california, madrid |
| `internet_publishing` | 5 | 3 | 2 | california, singapore_city |
| `transportation_warehousing` | 4 | 2 | 2 | berlin, lagos |
| `other_information` | 2 | 1 | 1 | new_york, silicon_valley |
| `colleges_universities` | 2 | 1 | 1 | nairobi, eindhoven_region |
| NULL (no industry_key) | 111 | 49 | 62 | various |

### Location Key Distribution (Top 15)

| location_key | total | with_jobs |
|--------------|-------|-----------|
| `california` | 92 | 63 |
| `new_york` | 51 | 35 |
| `silicon_valley` | 47 | 31 |
| `london` | 33 | 28 |
| `boston` | 26 | 21 |
| `paris` | 16 | 13 |
| `amsterdam_region` | 16 | 9 |
| `seattle` | 14 | 8 |
| `singapore_city` | 13 | 10 |
| `berlin` | 12 | 10 |
| `sao_paulo` | 12 | 11 |
| `denver` | 11 | 7 |
| `tel_aviv` | 11 | 5 |
| `toronto` | 10 | 8 |
| `stockholm` | 9 | 8 |

---

## Step 2: Test Personas (Grounded in Real Data)

Based on the actual database distribution, here are 5 personas that will produce meaningful Tier A/B/C results:

### Persona P1: Computer Systems Engineer, California

**Why this works:**
- `computer_systems` has 251 companies (182 with jobs, 69 without)
- `california` has 92 companies (63 with jobs)
- High density = good Tier A/B/C distribution

```json
{
  "id": "P1",
  "name": "Software Engineer - Computer Systems, California",
  "profile": {
    "target_industries": ["computer_systems"],
    "location_preferences": ["california"],
    "career_level": null,
    "target_roles": null,
    "languages": null,
    "skills": null
  },
  "query": "software companies in California with open jobs",
  "expected_keys": {
    "industry_key": "computer_systems",
    "location_key": "california",
    "career_level_key": null,
    "profession_keys": null,
    "language_keys": null
  }
}
```

**Expected Results:**
- **Tier A:** Companies where `industry_key=computer_systems` AND `location_key=california` AND `active_job_count > 0`
- **Tier B:** Companies where `industry_key=computer_systems` AND (`location_key≠california` OR `active_job_count=0`)
- **Tier C:** Companies found via label search only (no industry_key match)

---

### Persona P2: Fintech Professional, New York

**Why this works:**
- `finance_insurance` has 60 companies (52 with jobs, 8 without)
- `new_york` has 51 companies (35 with jobs)

```json
{
  "id": "P2",
  "name": "Finance Professional - Fintech, New York",
  "profile": {
    "target_industries": ["finance_insurance"],
    "location_preferences": ["new_york"],
    "career_level": null,
    "target_roles": null,
    "languages": null,
    "skills": null
  },
  "query": "fintech companies in New York hiring now",
  "expected_keys": {
    "industry_key": "finance_insurance",
    "location_key": "new_york",
    "career_level_key": null,
    "profession_keys": null,
    "language_keys": null
  }
}
```

**Expected Results:**
- **Tier A:** `finance_insurance` + `new_york` + has jobs
- **Tier B:** `finance_insurance` but different location or no jobs
- **Tier C:** Related financial companies without industry_key

---

### Persona P3: Healthcare Tech, Boston

**Why this works:**
- `healthcare_social` has 32 companies (27 with jobs, 5 without)
- `boston` has 26 companies (21 with jobs)

```json
{
  "id": "P3",
  "name": "Healthcare Tech Professional, Boston",
  "profile": {
    "target_industries": ["healthcare_social"],
    "location_preferences": ["boston"],
    "career_level": null,
    "target_roles": null,
    "languages": null,
    "skills": null
  },
  "query": "healthcare companies in Boston area",
  "expected_keys": {
    "industry_key": "healthcare_social",
    "location_key": "boston",
    "career_level_key": null,
    "profession_keys": null,
    "language_keys": null
  }
}
```

---

### Persona P4: Cybersecurity, Silicon Valley

**Why this works:**
- `cybersecurity` has 18 companies (12 with jobs, 6 without)
- `silicon_valley` has 47 companies (31 with jobs)

```json
{
  "id": "P4",
  "name": "Cybersecurity Engineer, Silicon Valley",
  "profile": {
    "target_industries": ["cybersecurity"],
    "location_preferences": ["silicon_valley"],
    "career_level": null,
    "target_roles": null,
    "languages": null,
    "skills": null
  },
  "query": "cybersecurity startups in Silicon Valley",
  "expected_keys": {
    "industry_key": "cybersecurity",
    "location_key": "silicon_valley",
    "career_level_key": null,
    "profession_keys": null,
    "language_keys": null
  }
}
```

---

### Persona P5: Mental Health Tech, Remote/Multi-location

**Why this works:**
- `mental_health_tech` has 7 companies (6 with jobs, 1 without)
- Tests a smaller niche industry

```json
{
  "id": "P5",
  "name": "Mental Health Tech Professional",
  "profile": {
    "target_industries": ["mental_health_tech"],
    "location_preferences": null,
    "career_level": null,
    "target_roles": null,
    "languages": null,
    "skills": null
  },
  "query": "mental health tech companies hiring",
  "expected_keys": {
    "industry_key": "mental_health_tech",
    "location_key": null,
    "career_level_key": null,
    "profession_keys": null,
    "language_keys": null
  }
}
```

---

## Step 3: Tier Expectation Templates

### Tier Definitions (Backend Contract)

| Tier | Definition | Hard Requirements |
|------|------------|-------------------|
| **A** | Verified company with matching jobs | `is_verified=True` AND `has_matching_jobs=True` |
| **B** | Verified company, jobs but no match | `is_verified=True` AND `has_open_jobs=True` AND `has_matching_jobs=False` |
| **C** | Unverified prospect | `is_verified=False` (typically LLM-generated) |

### Per-Persona Expectations

#### P1: Computer Systems, California
```python
{
    "persona_id": "P1",
    "tier_a_criteria": {
        "industry_key": "computer_systems",
        "location_key": "california",
        "active_job_count": "> 0"
    },
    "tier_b_criteria": {
        "industry_key": "computer_systems",
        # location_key != california OR active_job_count = 0
    },
    "expected_counts": {
        "tier_a_min": 1,
        "tier_b_min": 1,
        "total_min": 5
    },
    "sample_tier_a_companies": [
        # Will be populated from DB query
    ]
}
```

#### P2: Fintech, New York
```python
{
    "persona_id": "P2",
    "tier_a_criteria": {
        "industry_key": "finance_insurance",
        "location_key": "new_york",
        "active_job_count": "> 0"
    },
    "expected_counts": {
        "tier_a_min": 1,
        "tier_b_min": 1,
        "total_min": 3
    }
}
```

#### P3: Healthcare, Boston
```python
{
    "persona_id": "P3",
    "tier_a_criteria": {
        "industry_key": "healthcare_social",
        "location_key": "boston",
        "active_job_count": "> 0"
    },
    "expected_counts": {
        "tier_a_min": 1,
        "tier_b_min": 1,
        "total_min": 3
    }
}
```

#### P4: Cybersecurity, Silicon Valley
```python
{
    "persona_id": "P4",
    "tier_a_criteria": {
        "industry_key": "cybersecurity",
        "location_key": "silicon_valley",
        "active_job_count": "> 0"
    },
    "expected_counts": {
        "tier_a_min": 1,
        "tier_b_min": 1,
        "total_min": 3
    }
}
```

#### P5: Mental Health Tech
```python
{
    "persona_id": "P5",
    "tier_a_criteria": {
        "industry_key": "mental_health_tech",
        "active_job_count": "> 0"
    },
    "expected_counts": {
        "tier_a_min": 1,
        "tier_b_min": 0,  # Only 1 company without jobs
        "total_min": 2
    }
}
```

---

## Step 4: Test Harness Outline

### Test File: `tests/integration/test_data_aware_search.py`

```python
"""
Data-aware integration tests for search and matches endpoints.

These tests use actual database inventory to ensure:
1. Tier A companies (with jobs) are returned first
2. Tier B/C companies are included for completeness
3. Scoring correctly ranks Tier A > Tier B > Tier C

Based on: DATA_AWARE_TEST_SCENARIOS.md
Database snapshot: 618 companies, 415 with jobs
"""

import pytest
from typing import Dict, List
import httpx

# Test personas grounded in actual DB data
PERSONAS = {
    "P1": {
        "name": "Computer Systems, California",
        "profile": {
            "target_industries": ["computer_systems"],
            "location_preferences": ["california"]
        },
        "query": "software companies in California with open jobs",
        "expected_industry_key": "computer_systems",
        "expected_location_key": "california",
        "db_stats": {
            "industry_total": 251,
            "industry_with_jobs": 182,
            "location_total": 92,
            "location_with_jobs": 63
        }
    },
    "P2": {
        "name": "Fintech, New York",
        "profile": {
            "target_industries": ["finance_insurance"],
            "location_preferences": ["new_york"]
        },
        "query": "fintech companies in New York hiring now",
        "expected_industry_key": "finance_insurance",
        "expected_location_key": "new_york",
        "db_stats": {
            "industry_total": 60,
            "industry_with_jobs": 52,
            "location_total": 51,
            "location_with_jobs": 35
        }
    },
    "P3": {
        "name": "Healthcare, Boston",
        "profile": {
            "target_industries": ["healthcare_social"],
            "location_preferences": ["boston"]
        },
        "query": "healthcare companies in Boston area",
        "expected_industry_key": "healthcare_social",
        "expected_location_key": "boston",
        "db_stats": {
            "industry_total": 32,
            "industry_with_jobs": 27
        }
    },
    "P4": {
        "name": "Cybersecurity, Silicon Valley",
        "profile": {
            "target_industries": ["cybersecurity"],
            "location_preferences": ["silicon_valley"]
        },
        "query": "cybersecurity startups in Silicon Valley",
        "expected_industry_key": "cybersecurity",
        "expected_location_key": "silicon_valley",
        "db_stats": {
            "industry_total": 18,
            "industry_with_jobs": 12
        }
    },
    "P5": {
        "name": "Mental Health Tech",
        "profile": {
            "target_industries": ["mental_health_tech"],
            "location_preferences": []
        },
        "query": "mental health tech companies hiring",
        "expected_industry_key": "mental_health_tech",
        "expected_location_key": None,
        "db_stats": {
            "industry_total": 7,
            "industry_with_jobs": 6
        }
    }
}


class TestDataAwareSearch:
    """Search endpoint tests using data-aware personas."""

    @pytest.fixture
    def client(self):
        return httpx.Client(base_url="http://localhost:8000", timeout=60.0)

    @pytest.mark.parametrize("persona_id", ["P1", "P2", "P3", "P4", "P5"])
    def test_search_returns_tier_a_companies(self, client, persona_id):
        """
        For each persona, verify that search returns at least one Tier A company.

        Tier A = verified company with jobs in same industry/location.
        """
        persona = PERSONAS[persona_id]

        # Call chat/search endpoint
        response = client.post("/chat", json={
            "message": persona["query"],
            "thread_id": f"test_{persona_id}",
            "debug": True
        })

        assert response.status_code == 200
        data = response.json()

        companies = data.get("companies", [])
        assert len(companies) > 0, f"Expected at least 1 company for {persona['name']}"

        # Check for Tier A companies
        tier_a = [c for c in companies if c.get("tier") == "A"]
        assert len(tier_a) >= 1, (
            f"Expected at least 1 Tier A company for {persona['name']}. "
            f"Got {len(tier_a)} Tier A out of {len(companies)} total. "
            f"DB has {persona['db_stats']['industry_with_jobs']} companies with jobs."
        )

    @pytest.mark.parametrize("persona_id", ["P1", "P2", "P3", "P4"])
    def test_search_includes_tier_bc_companies(self, client, persona_id):
        """
        Verify search returns Tier B or C companies alongside Tier A.

        This ensures we don't over-filter to only job-having companies.
        """
        persona = PERSONAS[persona_id]

        response = client.post("/chat", json={
            "message": persona["query"],
            "thread_id": f"test_{persona_id}_bc",
            "debug": True
        })

        assert response.status_code == 200
        data = response.json()
        companies = data.get("companies", [])

        tier_bc = [c for c in companies if c.get("tier") in ["B", "C"]]

        # For industries with companies without jobs, expect some Tier B/C
        without_jobs = persona["db_stats"]["industry_total"] - persona["db_stats"]["industry_with_jobs"]
        if without_jobs > 0:
            assert len(tier_bc) >= 1, (
                f"Expected at least 1 Tier B/C company for {persona['name']}. "
                f"DB has {without_jobs} companies without jobs in this industry."
            )

    @pytest.mark.parametrize("persona_id", ["P1", "P2", "P3", "P4", "P5"])
    def test_tier_a_ranked_higher_than_bc(self, client, persona_id):
        """
        Verify Tier A companies have higher scores than Tier B/C.
        """
        persona = PERSONAS[persona_id]

        response = client.post("/chat", json={
            "message": persona["query"],
            "thread_id": f"test_{persona_id}_rank",
            "debug": True
        })

        assert response.status_code == 200
        data = response.json()
        companies = data.get("companies", [])

        if len(companies) < 2:
            pytest.skip("Not enough companies to compare ranking")

        tier_a = [c for c in companies if c.get("tier") == "A"]
        tier_bc = [c for c in companies if c.get("tier") in ["B", "C"]]

        if tier_a and tier_bc:
            max_tier_a_score = max(c.get("relevance_score", 0) for c in tier_a)
            min_tier_a_score = min(c.get("relevance_score", 0) for c in tier_a)
            max_tier_bc_score = max(c.get("relevance_score", 0) for c in tier_bc)

            # Average Tier A should rank higher than average Tier B/C
            avg_tier_a = sum(c.get("relevance_score", 0) for c in tier_a) / len(tier_a)
            avg_tier_bc = sum(c.get("relevance_score", 0) for c in tier_bc) / len(tier_bc)

            assert avg_tier_a >= avg_tier_bc, (
                f"Tier A avg score ({avg_tier_a:.2f}) should be >= Tier B/C avg ({avg_tier_bc:.2f})"
            )

    @pytest.mark.parametrize("persona_id", ["P1", "P2", "P3", "P4", "P5"])
    def test_normalized_keys_match_expected(self, client, persona_id):
        """
        Verify normalization produces expected keys for the query.
        """
        persona = PERSONAS[persona_id]

        response = client.post("/chat", json={
            "message": persona["query"],
            "thread_id": f"test_{persona_id}_norm",
            "debug": True
        })

        assert response.status_code == 200
        data = response.json()

        # Check debug info for normalized_keys
        debug_info = data.get("debug", {})
        normalized_keys = debug_info.get("normalized_keys", {})

        expected_industry = persona.get("expected_industry_key")
        if expected_industry:
            actual_industry = normalized_keys.get("target_industry")
            assert actual_industry == expected_industry, (
                f"Expected industry_key '{expected_industry}', got '{actual_industry}'"
            )

        expected_location = persona.get("expected_location_key")
        if expected_location:
            actual_location = normalized_keys.get("location")
            assert actual_location == expected_location, (
                f"Expected location_key '{expected_location}', got '{actual_location}'"
            )


class TestDataAwareMatches:
    """Matches endpoint tests using data-aware personas."""

    @pytest.fixture
    def client(self):
        return httpx.Client(base_url="http://localhost:8000", timeout=60.0)

    @pytest.mark.parametrize("persona_id", ["P1", "P2", "P3", "P4", "P5"])
    def test_matches_returns_tier_distribution(self, client, persona_id):
        """
        Verify matches endpoint returns companies across tiers.
        """
        persona = PERSONAS[persona_id]

        response = client.post("/matches", json={
            "profile": persona["profile"],
            "debug": True
        })

        assert response.status_code == 200
        data = response.json()

        companies = data.get("companies", [])
        assert len(companies) > 0, f"Expected companies for {persona['name']}"

        # Count tiers
        tiers = {"A": 0, "B": 0, "C": 0}
        for c in companies:
            tier = c.get("tier", "C")
            tiers[tier] = tiers.get(tier, 0) + 1

        # Should have at least one Tier A
        assert tiers["A"] >= 1, (
            f"Expected at least 1 Tier A company. Got distribution: {tiers}"
        )

    @pytest.mark.parametrize("persona_id", ["P1", "P2", "P3", "P4", "P5"])
    def test_matches_uses_same_keys_as_search(self, client, persona_id):
        """
        Verify matches and search endpoints normalize to same keys.
        """
        persona = PERSONAS[persona_id]

        # Call search
        search_response = client.post("/chat", json={
            "message": persona["query"],
            "thread_id": f"test_{persona_id}_compare",
            "debug": True
        })

        # Call matches
        matches_response = client.post("/matches", json={
            "profile": persona["profile"],
            "debug": True
        })

        assert search_response.status_code == 200
        assert matches_response.status_code == 200

        search_debug = search_response.json().get("debug", {})
        matches_debug = matches_response.json().get("debug", {})

        search_keys = search_debug.get("normalized_keys", {})
        matches_keys = matches_debug.get("normalized_keys", {})

        # Industry key should match
        if persona.get("expected_industry_key"):
            assert search_keys.get("target_industry") == matches_keys.get("target_industry"), (
                f"Industry key mismatch: search={search_keys.get('target_industry')}, "
                f"matches={matches_keys.get('target_industry')}"
            )
```

---

## Summary

### Why These Tests Work

1. **Grounded in Real Data:** All industry_keys and location_keys are verified to exist in the database with sufficient density.

2. **Avoid the 0-Result Trap:** By NOT using `career_level_key`, `profession_keys`, or `language_keys` (which are all NULL in the DB), these tests will actually return results.

3. **Test Both Tiers:** Each persona targets industries with BOTH companies that have jobs (Tier A candidates) and companies without jobs (Tier B/C candidates).

4. **Verifiable Expectations:** The `db_stats` for each persona come from actual database queries, making assertions meaningful.

### Critical Action Item

**Before using `career_level_key`, `profession_keys`, `language_keys`, `skill_ids` as hard filters, these columns must be populated in the database.** Currently they are 100% NULL across all 618 companies.

Options:
1. **Backfill keys** via script that infers from existing company data
2. **Remove from hard filter** and use only in scoring (two-stage architecture)
3. **Make optional** - only filter when column has data

---

## Appendix: SQL Queries for Verification

```sql
-- Count companies with Tier A potential for P1 (computer_systems + california + jobs)
SELECT COUNT(*) FROM companies
WHERE industry_key = 'computer_systems'
  AND location_key = 'california'
  AND active_job_count > 0;

-- Count companies with Tier B potential for P1 (computer_systems but not california or no jobs)
SELECT COUNT(*) FROM companies
WHERE industry_key = 'computer_systems'
  AND (location_key != 'california' OR active_job_count = 0 OR active_job_count IS NULL);

-- Verify key column population
SELECT
    COUNT(*) as total,
    COUNT(industry_key) as has_industry_key,
    COUNT(location_key) as has_location_key,
    COUNT(career_level_key) as has_career_level_key,
    COUNT(profession_keys) as has_profession_keys,
    COUNT(language_keys) as has_language_keys
FROM companies;
```
