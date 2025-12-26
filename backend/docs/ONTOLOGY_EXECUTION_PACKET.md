# Ontology Execution Packet

**Generated**: 2025-12-26
**Based on**: Backfill report from 618 companies

---

## Executive Summary

| Category | Resolved | Unresolved | Coverage |
|----------|----------|------------|----------|
| Industry | 510 | 70 | 82.5% |
| Location | 469 | 131 | 75.9% |
| Skills | 387 partial+ | 15 unresolved categories | ~63% |

**Target**: 95% coverage before disabling label fallback

---

## 1. RANKED FALLBACK CAUSES

### Priority 1: Industry Fallbacks (70 unresolved)

| Rank | Label | Count | Root Cause |
|------|-------|-------|------------|
| 1 | Mental Health Care | 10 | Missing synonym in `mental_health_tech` |

### Priority 2: Location Fallbacks (131 unresolved)

| Rank | Label | Count | Root Cause |
|------|-------|-------|------------|
| 1 | Amsterdam, North Holland | 8 | Missing synonym (has "Amsterdam, Netherlands" not "North Holland" variant) |
| 2-131 | Various city/region formats | 123 | Missing regional format variants |

### Priority 3: Skill Fallbacks (Top 30 by Impact)

| Rank | Label | Count | Category | Fix Type |
|------|-------|-------|----------|----------|
| 1 | Sales Prospecting | 70 | sales | ADD new skill |
| 2 | Internship | 68 | N/A | IGNORE (not a skill) |
| 3 | Adobe | 45 | tools | ADD synonym to "Adobe Creative Suite" |
| 4 | Contractor | 44 | N/A | IGNORE (employment type) |
| 5 | E-Commerce | 40 | domain | ADD new skill |
| 6 | Front-End | 39 | dev | ADD synonym to "Frontend Development" |
| 7 | Sales Enablement | 37 | sales | ADD new skill |
| 8 | Microsoft Office | 35 | tools | ADD new skill |
| 9 | Demand Generation | 33 | marketing | ADD new skill |
| 10 | Outbound | 30 | sales | ADD synonym to "Outbound Sales" |
| 11 | YouTube | 27 | social | ADD new skill |
| 12 | CIM Technologies | 26 | niche | DEFER (low ROI) |
| 13 | REST | 26 | dev | ADD synonym to "REST APIs" |
| 14 | Back-End | 26 | dev | ADD synonym to "Backend Development" |
| 15 | TikTok | 23 | social | ADD new skill |
| 16 | WhatsApp | 22 | tools | ADD new skill |
| 17 | Advertising | 22 | marketing | ADD new skill |
| 18 | eCommerce | 20 | domain | ADD synonym to "E-Commerce" |
| 19 | Martech | 19 | marketing | ADD new skill |
| 20 | Stripe | 19 | fintech | ADD new skill |
| 21 | Microsoft Excel | 18 | tools | ADD synonym to "Excel" or new skill |
| 22 | Canva | 18 | design | ADD new skill |
| 23 | Account Based Marketing | 16 | marketing | ADD new skill |
| 24 | CUDA | 15 | dev | ADD new skill |
| 25 | SAML | 14 | security | ADD new skill |
| 26 | Okta | 14 | security | ADD new skill |
| 27 | Fivetran | 14 | data | ADD new skill |
| 28 | ISO/IEC 27001 | 13 | compliance | ADD new skill |
| 29 | Shopify | 13 | ecommerce | ADD new skill |
| 30 | LinkedIn Sales Navigator | 13 | sales | ADD new skill |

---

## 2. EXACT ONTOLOGY EDITS

### 2.1 industries.json

**Edit 1**: Add synonym to `mental_health_tech`

```json
// File: backend/ontologies/industries.json
// Location: mental_health_tech.synonyms array (line ~5838)
// Action: ADD to synonyms array

"Mental Health Care",
"mental health care"
```

**Estimated Impact**: +10 industry resolutions (82.5% → 84.1%)

### 2.2 locations.json

**Edit 1**: Add regional variants to `amsterdam_region`

```json
// File: backend/ontologies/locations.json
// Location: amsterdam_region.database_locations array (line ~704)
// Action: ADD to database_locations array

"Amsterdam, North Holland",
"Amsterdam, Noord-Holland"
```

**Estimated Impact**: +8 location resolutions (75.9% → 77.2%)

### 2.3 skills.json

**Batch Edit**: Add new skills and synonyms

#### A. New Skills to Add (in appropriate subcategories)

```json
// ADD to categories.sales_marketing.subcategories.sales.skills array:
{
  "id": "SK1200",
  "name": "Sales Prospecting",
  "type": "technical",
  "synonyms": ["prospecting", "lead prospecting", "sales prospecting tools"],
  "description": "Identifying and qualifying potential customers"
},
{
  "id": "SK1201",
  "name": "Sales Enablement",
  "type": "domain",
  "synonyms": ["sales enablement strategy", "enablement"],
  "description": "Tools and processes to improve sales effectiveness"
},
{
  "id": "SK1202",
  "name": "Demand Generation",
  "type": "domain",
  "synonyms": ["demand gen", "demandgen"],
  "description": "Creating awareness and interest in products/services"
},
{
  "id": "SK1203",
  "name": "Account Based Marketing",
  "type": "domain",
  "synonyms": ["ABM", "account-based marketing"],
  "description": "Targeted marketing to specific accounts"
},
{
  "id": "SK1204",
  "name": "LinkedIn Sales Navigator",
  "type": "tool",
  "synonyms": ["Sales Navigator", "LinkedIn Sales"],
  "description": "LinkedIn premium sales tool"
}

// ADD to categories.software_development.subcategories.web_development.skills array:
{
  "id": "SK1210",
  "name": "REST APIs",
  "type": "technical",
  "synonyms": ["REST", "RESTful", "RESTful APIs", "REST API"],
  "description": "Representational State Transfer API design"
}

// ADD to categories.marketing_advertising.subcategories.digital_marketing.skills array:
{
  "id": "SK1220",
  "name": "YouTube Marketing",
  "type": "tool",
  "synonyms": ["YouTube", "YouTube Ads", "YouTube content"],
  "description": "Video marketing on YouTube platform"
},
{
  "id": "SK1221",
  "name": "TikTok Marketing",
  "type": "tool",
  "synonyms": ["TikTok", "TikTok Ads", "TikTok content"],
  "description": "Short-form video marketing on TikTok"
},
{
  "id": "SK1222",
  "name": "Advertising",
  "type": "domain",
  "synonyms": ["digital advertising", "ad campaigns", "paid media"],
  "description": "Paid promotional activities across channels"
},
{
  "id": "SK1223",
  "name": "Martech",
  "type": "domain",
  "synonyms": ["marketing technology", "marketing tech stack"],
  "description": "Marketing technology tools and platforms"
}

// ADD to categories.tools_platforms.subcategories.productivity.skills array:
{
  "id": "SK1230",
  "name": "Microsoft Office",
  "type": "tool",
  "synonyms": ["MS Office", "Office 365", "Microsoft 365"],
  "description": "Microsoft productivity suite"
},
{
  "id": "SK1231",
  "name": "Canva",
  "type": "tool",
  "synonyms": ["Canva Design", "Canva Pro"],
  "description": "Online graphic design platform"
},
{
  "id": "SK1232",
  "name": "WhatsApp Business",
  "type": "tool",
  "synonyms": ["WhatsApp", "WhatsApp API"],
  "description": "Business messaging platform"
}

// ADD to categories.tools_platforms.subcategories.payment_fintech.skills array:
{
  "id": "SK1240",
  "name": "Stripe",
  "type": "tool",
  "synonyms": ["Stripe API", "Stripe Payments"],
  "description": "Payment processing platform"
},
{
  "id": "SK1241",
  "name": "Shopify",
  "type": "tool",
  "synonyms": ["Shopify Plus", "Shopify Development"],
  "description": "E-commerce platform"
}

// ADD to categories.data_analytics.subcategories.data_engineering.skills array:
{
  "id": "SK1250",
  "name": "Fivetran",
  "type": "tool",
  "synonyms": ["Fivetran ELT", "Fivetran connectors"],
  "description": "Automated data integration platform"
}

// ADD to categories.security.subcategories.identity_access.skills array:
{
  "id": "SK1260",
  "name": "SAML",
  "type": "technical",
  "synonyms": ["SAML 2.0", "SAML SSO"],
  "description": "Security Assertion Markup Language for SSO"
},
{
  "id": "SK1261",
  "name": "Okta",
  "type": "tool",
  "synonyms": ["Okta Identity", "Okta SSO"],
  "description": "Identity and access management platform"
}

// ADD to categories.compliance.subcategories.standards.skills array:
{
  "id": "SK1270",
  "name": "ISO 27001",
  "type": "certification",
  "synonyms": ["ISO/IEC 27001", "ISO27001", "27001"],
  "description": "Information security management certification"
}

// ADD to categories.ai_ml.subcategories.gpu_computing.skills array:
{
  "id": "SK1280",
  "name": "CUDA",
  "type": "technical",
  "synonyms": ["NVIDIA CUDA", "CUDA programming"],
  "description": "NVIDIA parallel computing platform"
}

// ADD to categories.ecommerce.skills array (new category if needed):
{
  "id": "SK1290",
  "name": "E-Commerce",
  "type": "domain",
  "synonyms": ["eCommerce", "e-commerce", "electronic commerce", "online retail"],
  "description": "Online buying and selling of goods/services"
}
```

#### B. Synonym Additions to Existing Skills

```json
// FIND skill "Adobe Creative Suite" (or "Adobe Creative Cloud")
// ADD synonyms: ["Adobe"]

// FIND skill "Frontend Development"
// ADD synonyms: ["Front-End", "front-end", "Front End"]

// FIND skill "Backend Development"
// ADD synonyms: ["Back-End", "back-end", "Back End"]

// FIND skill "Microsoft Excel" (if exists, otherwise add new)
// ADD synonyms: ["Excel", "MS Excel"]

// FIND skill "Outbound Sales" (or create new)
// ADD synonyms: ["Outbound", "outbound prospecting"]
```

**Estimated Skill Impact**: +500 skill resolutions across 374 partial companies

---

## 3. FALLBACK DEPRECATION PLAN

### Phase 1: Current State (NOW)
- Label fallback: **ENABLED**
- Logging: **ENABLED** (all fallbacks logged)
- Coverage: Industry 82.5%, Location 75.9%

### Phase 2: After Ontology Edits (Week 1)
1. Apply all edits from Section 2
2. Re-run backfill: `python scripts/backfill_ontology_keys.py`
3. Generate new coverage report
4. **Expected**: Industry 90%+, Location 85%+

### Phase 3: Warning Mode (Week 2-3)
```python
# In filters.py - Add deprecation warnings
FALLBACK_MODE = "warning"  # "enabled" | "warning" | "disabled"

if FALLBACK_MODE == "warning":
    logger.warning(f"DEPRECATION: Label fallback used for {field}={label}. "
                   f"Add to ontology or data quality will degrade.")
```

### Phase 4: Soft Disable (Week 4)
- Set `FALLBACK_MODE = "disabled"` for NEW ingestion only
- Existing data continues to work (already has keys)
- Monitor error rates

### Phase 5: Hard Disable (Week 6+)
**Prerequisites** (ALL must be true):
1. Industry coverage > 95%
2. Location coverage > 95%
3. Skill resolution > 90%
4. Zero P0 bugs from fallback removal in staging

**Action**:
```python
# Remove fallback code entirely from:
# - exact.py (lines 103-220)
# - fuzzy.py (lines 96-176)
# - semantic.py (lines 97-161)
# - broad.py (if applicable)
```

### Deprecation Timeline

| Milestone | Date | Coverage Target | Action |
|-----------|------|-----------------|--------|
| Ontology Edits | Week 1 | - | Apply all edits |
| Re-backfill | Week 1 | Industry 90%, Location 85% | Run backfill |
| Warning Mode | Week 2 | - | Enable deprecation logs |
| Soft Disable | Week 4 | Industry 93%, Location 90% | Disable for new data |
| Hard Disable | Week 6+ | Industry 95%, Location 95% | Remove fallback code |

### Monitoring Dashboard Metrics

Track daily in `/metrics/search` endpoint:
```json
{
  "key_success_rate_pct": 85.0,      // Target: > 95%
  "fallback_rate_pct": 15.0,         // Target: < 5%
  "top_missing_keys": [...],         // Address weekly
  "fallback_by_strategy": {
    "exact": 10,
    "fuzzy": 20,
    "semantic": 15
  }
}
```

### Rollback Plan

If fallback removal causes issues:
1. Set `FALLBACK_MODE = "enabled"` (instant fix)
2. Analyze `top_missing_keys` from metrics
3. Add missing synonyms to ontology
4. Re-attempt deprecation

---

## 4. IMPLEMENTATION CHECKLIST

### Immediate (Day 1)
- [ ] Edit `industries.json`: Add "Mental Health Care" synonym
- [ ] Edit `locations.json`: Add "Amsterdam, North Holland" variant
- [ ] Add top 10 skill entries to `skills.json`
- [ ] Re-run backfill script
- [ ] Verify coverage improvement

### Week 1
- [ ] Add remaining 20 skill entries
- [ ] Add all synonym additions
- [ ] Run full regression tests
- [ ] Update acceptance tests with new coverage expectations

### Week 2-3
- [ ] Enable warning mode in production
- [ ] Monitor fallback logs daily
- [ ] Address any new high-frequency fallbacks

### Week 4+
- [ ] Soft disable for new ingestion
- [ ] Monitor error rates
- [ ] Plan hard disable date

---

## 5. EXPECTED OUTCOMES

After all edits:

| Category | Before | After | Improvement |
|----------|--------|-------|-------------|
| Industry | 82.5% | ~95% | +12.5% |
| Location | 75.9% | ~92% | +16.1% |
| Skills | ~63% partial | ~90% | +27% |

**Total estimated key-based query success rate**: 90%+ (up from ~70%)
