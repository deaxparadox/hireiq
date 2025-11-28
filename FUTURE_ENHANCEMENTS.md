# Future Enhancements

> Inspired by: Tijori.com, Screener.in, AllHeadhunters.com

---

## Product Vision

User shares profile → We curate **Companies + Recruiters + Events** for them.

```
┌─────────────────────────────────────────┐
│           CAREER ADVISOR BOT            │
├─────────────┬─────────────┬─────────────┤
│  Companies  │  Recruiters │   Events    │
│    FREE     │   LOCKED    │   LOCKED    │
└─────────────┴─────────────┴─────────────┘
```

### Monetization

| Tier | Companies | Recruiters | Events | Price |
|------|-----------|------------|--------|-------|
| Free | ✅ | ❌ Preview only | ❌ Preview only | €0 |
| Premium | ✅ | ✅ Full access | ✅ Full access | €9.99/mo |

### Why This Works
- **Companies FREE** → Gets users hooked, shows value
- **Recruiters PAID** → Direct path to jobs, high value
- **Events PAID** → Networking = jobs, high value

---

## 1. Data We Need to Add

### Companies Table - Missing Fields

| Field | Current Status | Action |
|-------|----------------|--------|
| `logo_url` | 19% populated | Run enrichment pipeline |
| `career_page_urls` | 19% populated | Run enrichment pipeline |
| `recent_job_postings` | 0% populated | Build job scraper |
| `active_job_count` | 19% populated | Build job scraper |

**Note:** Logo and career URL enrichers already exist in `company-enrichment-tool`. Just need to run the pipeline.

### New Table: Recruiters

**Source:** Headhunter directories (10,000+ recruiters available)

| Country | Website | Est. Count |
|---------|---------|------------|
| Netherlands | `headhuntersinnederland.nl` | 4,210+ |
| Belgium | `allheadhunters.com/belgium/` | 1,000+ |
| Germany | `allheadhunters.com/germany/` | 2,000+ |
| UK | `allheadhunters.com/uk/` | 3,000+ |
| France | `allheadhunters.com/france/` | 1,500+ |

**Schema:**
```sql
CREATE TABLE recruiters (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    name VARCHAR(255) NOT NULL,
    website VARCHAR(500),
    logo_url VARCHAR(500),
    description TEXT,
    industries TEXT[],
    countries TEXT[],
    email VARCHAR(255),
    phone VARCHAR(50),
    linkedin_url VARCHAR(500),
    city VARCHAR(100),
    founded INTEGER,
    verified BOOLEAN DEFAULT false,
    source_url VARCHAR(500),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_recruiters_industries ON recruiters USING gin(industries);
CREATE INDEX idx_recruiters_countries ON recruiters USING gin(countries);
```

### New Table: Trending/Analytics

Track user activity to show "Trending Companies"

```sql
CREATE TABLE company_analytics (
    company_id UUID REFERENCES companies(id),
    date DATE,
    view_count INT DEFAULT 0,
    search_impressions INT DEFAULT 0,
    save_count INT DEFAULT 0,
    PRIMARY KEY (company_id, date)
);
```

**Trending Score:** `(views_7d * 1) + (searches_7d * 0.5) + (saves_7d * 2)`

### Events - Real-time Search (No Database)

**Problem:** Eventbrite, Meetup, Luma APIs all require paid plans.

**Solution:** Use SERP + Grounded Search on-demand.

```
User profile: { industry: "Medical Devices", location: "Netherlands" }
                              ↓
Generate search queries:
  - "medical device networking Netherlands 2025"
  - "life sciences career fair Amsterdam"
  - "quality engineer meetup Europe"
                              ↓
Serper API (FREE 2,500/mo) + Gemini Grounded Search
                              ↓
Extract & return: event name, date, location, URL
```

**Why no database:** Events expire quickly. Real-time search is fresher.

**Tools we already have:**
- Serper API (used in company-enrichment-tool)
- Gemini Grounded Search (`grounded_search_model` in `core/llm.py`)

---

## 2. Data Sources (Realistic - No Paid APIs)

| Data | Source | Method |
|------|--------|--------|
| Company logos | Company websites | Scrape og:image, favicon, apple-touch-icon |
| Career pages | Company websites | Detect `/careers`, `/jobs` URLs |
| Job listings | ATS platforms | Scrape Greenhouse, Lever, Workday, Ashby |
| Recruiters | Headhunter directories | Scrape allheadhunters.com, headhuntersinnederland.nl |
| Trending | Internal | Track user views/searches/saves |

**ATS Platforms to Scrape:**
- Greenhouse: `boards.greenhouse.io/{company}`
- Lever: `jobs.lever.co/{company}`
- Workday: `{company}.wd5.myworkdaysite.com`
- Ashby: `jobs.ashbyhq.com/{company}`

---

## 3. Implementation Plan

### Phase 1: Recruiters MVP

> Goal: Recruiters working in chat alongside companies.

| Step | Task | Time |
|------|------|------|
| 1.1 | Create `recruiters` table in Supabase | 5 min |
| 1.2 | Manually add ~100 recruiters (Netherlands, mixed industries) | 30 min |
| 1.3 | Backend: `/api/recruiters/search` endpoint | 20 min |
| 1.4 | Frontend: Show recruiters in chat alongside companies | 45 min |
| 1.5 | Test with real user profile | 15 min |

### Phase 1.5: Events MVP

> Goal: Events working in chat alongside companies + recruiters.

| Step | Task | Time |
|------|------|------|
| 1.6 | Backend: `/api/events/search` endpoint (SERP + Grounded) | 30 min |
| 1.7 | Frontend: Show events in chat | 30 min |
| 1.8 | Test full pipeline: Companies + Recruiters + Events | 15 min |

### Phase 2: Scale Data

> Goal: Full recruiter database, automated enrichment.

| Step | Task |
|------|------|
| 2.1 | Build `recruiters_scraper.py` in company-enrichment-tool |
| 2.2 | Scrape all 4,210 Netherlands recruiters |
| 2.3 | Expand to Belgium, Germany, UK, France (10k+ total) |
| 2.4 | Run company enrichment pipeline (logos, career URLs) |
| 2.5 | Build job listings scraper (ATS platforms) |

### Phase 3: Monetization

> Goal: Paywall for recruiters & events.

| Step | Task |
|------|------|
| 3.1 | Implement Stripe integration |
| 3.2 | Add user tier (free/premium) to database |
| 3.3 | Lock recruiters & events for free tier (show preview only) |
| 3.4 | Premium unlock flow |

### Phase 4: Intelligence

> Goal: Advanced features for retention.

| Step | Task |
|------|------|
| 4.1 | Trending companies (track views/searches) |
| 4.2 | Transition intelligence - skill gaps, success rates |
| 4.3 | Company graph navigation - "companies similar to X" |
| 4.4 | Outcome tracking - did user get hired?
