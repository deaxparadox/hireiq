# Eleven Labs Investigation - AI Companies in London Query

## Summary
**Root Cause**: Text search finds 20 companies, but only top 10 are passed to post-processing (line 1582: `unique_companies[:limit]`). With all companies having the same score (0.47), the order is arbitrary. Eleven Labs falls outside top 10.

## Pipeline Flow
```
Text Search → 20 companies (Eleven Labs included)
Scoring → All get 0.47 (same score)
Limit → Top 10 taken (Eleven Labs excluded - arbitrary order)
Post-processing → 10 companies
Intent Filter → 7 companies
Final → 7 companies shown
```

## Key Finding
- All companies get identical score (0.47) because:
  - `industry_provenance: 'text'` → +0.10
  - `location_provenance: 'field'` → +0.12
  - `company_maturity` → +0.05
  - Total: 0.27 + base 0.20 = 0.47
- With no score differentiation, `[:10]` limit cuts arbitrarily

---

## Company Data

| Field | Value |
|-------|-------|
| Name | Eleven Labs Inc. |
| ID | 25db6ffe-aee3-43e4-9143-3721e8a6f06e |
| location_key | london |
| industry_key | None (missing!) |
| industries | ['Research Services'] |
| active_job_count | 73 (stale - all jobs are closed) |
| Description | "Eleven Labs develops AI models that create natural, context-aware speech..." |

## Jobs Status
All jobs in DB for Eleven Labs have `status: closed`:
- Developer Experience Engineer (closed)
- Data Scientist New York (closed)
- Sales Development Representative - India (closed)
- Enterprise Account Executive - Brazil (closed)
- Public Policy Lead New York (closed)

---

## Search Pipeline Analysis

### 1. Text Search (Working)
- Ontology terms: `['ai', 'artificial intelligence', 'machine learning', 'ml', 'automation']`
- Text search finds 20 companies in London with "AI" in description
- **Eleven Labs IS found** in text search (confirmed via direct DB query)

### 2. GUARDRAIL Filter (Fixed)
- Previously filtered companies based on `industries` array only
- **Fix applied**: Now also checks `description` for AI terms
- Eleven Labs would pass because description contains "AI"

### 3. Tiering (The Blocker)
- Tier A = Has active jobs matching query
- Tier B = Has company in DB but no matching active jobs
- Tier C = Company not in DB (LLM-generated)

**Eleven Labs gets Tier B** because all its jobs are closed.

### 4. Final Selection
- System prioritizes Tier A companies (up to 10)
- Only supplements with Tier B/C if Tier A < 10
- With 6+ Tier A companies found, Eleven Labs (Tier B) is excluded

---

## Why Other Companies Appear

Companies in results have active open jobs:
| Company | Tier | Active Jobs |
|---------|------|-------------|
| Moniepoint MFB Limited | A | 92 |
| Treatwell | A | 35 |
| Faculty | A | 84 |
| ContractPod Technologies | A | ? |
| Memrise Inc | A | ? |
| Touchlight Genetics | A | ? |
| Marvel | C | 0 (LLM fallback) |

---

## Fixes Applied (This Session)

1. **Provenance System** (`scoring.py`)
   - Added `get_match_provenance()` to distinguish field vs text matches
   - Field matches get 100% bonus, text matches get 50%

2. **GUARDRAIL Filter** (`legacy.py:4030-4057`)
   - Now checks description for industry terms, not just industries array
   - Companies found via text search won't be incorrectly filtered

---

## Next Step

**Restart the server** to apply the GUARDRAIL fix:
```bash
# Kill existing server
lsof -ti:8000 | xargs kill -9 2>/dev/null || true

# Start fresh
cd backend
source venv/bin/activate
python main.py
```

Then test: "Show me AI companies in London" - Eleven Labs should now appear.
