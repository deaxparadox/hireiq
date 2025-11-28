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

## 3. Features to Build

### Phase 1: Data Enrichment
1. Run existing enrichment pipeline for logos & career URLs
2. Build recruiters scraper
3. Build job listings scraper (ATS platforms)

### Phase 2: User Features
4. Trending companies (track views/searches)
5. Show recruiters by industry/location
6. Show active job count per company

### Phase 3: Intelligence
7. Transition intelligence - skill gaps, success rates for role changes
8. Company graph navigation - "companies similar to X"
9. Outcome tracking - did user get hired?

---

## 4. Priority Order

| # | Task | Impact | Effort | Monetizable |
|---|------|--------|--------|-------------|
| 1 | Run enrichment pipeline (logos, career URLs) | High | Low | No |
| 2 | Build recruiters scraper | High | Medium | **Yes** |
| 3 | Build events search (SERP + Grounded) | High | Low | **Yes** |
| 4 | Build job listings scraper | High | Medium | No |
| 5 | Add trending/analytics tracking | Medium | Low | No |
| 6 | Implement paywall (Stripe) | High | Medium | **Yes** |
| 7 | Transition intelligence | High | High | No |
