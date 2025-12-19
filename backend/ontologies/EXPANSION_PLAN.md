# Ontology Expansion Plan: Netherlands & EU Alignment

**Version:** 1.0.0
**Date:** 2025-12-19
**Goal:** Achieve Grade A audit by addressing gaps holistically

---

## Research Sources

| Source | Coverage | URL |
|--------|----------|-----|
| **ESCO** | 3,039 occupations, 13,939 skills | [esco.ec.europa.eu](https://esco.ec.europa.eu) |
| **UWV Kansrijke Beroepen** | 140+ in-demand Dutch professions | [werk.nl](https://www.werk.nl/arbeidsmarktinformatie/kansen-arbeidsmarkt/kansrijke-beroepen) |
| **CBS** | Dutch labor statistics by sector | [cbs.nl](https://www.cbs.nl/en-gb/visualisations/labour-market-dashboard) |
| **NLQF/EQF** | Dutch qualification levels 1-8 | [nuffic.nl](https://www.nuffic.nl/en/education-systems/the-netherlands/level-of-dutch-diplomas) |
| **ISCED-F 2013** | Education field classification | Already in education.json |

---

## Current Audit Warnings (3)

| Warning | Current State | Target |
|---------|---------------|--------|
| **Bidirectional Asymmetry** | 90.4% (P2I: 1775, I2P: 435) | <70% |
| **Skill Level Imbalance** | IC1: 1187, IC4: 55, M1: 12 | Balanced distribution |
| **Python Coverage** | 2 professions | 20+ tech professions |

---

## Expansion Phases

### Phase 1: Fix Audit Warnings (Immediate)

#### 1.1 Expand I2P Mappings (Reduce Asymmetry)

**Strategy:** For each industry, ensure top 10 professions are mapped bidirectionally.

| Industry | Current I2P Profs | Target | Action |
|----------|-------------------|--------|--------|
| information | 33 | 50 | Add 17 |
| healthcare_social | 5 | 25 | Add 20 |
| manufacturing | 30 | 35 | Add 5 |
| professional_services | 5 | 40 | Add 35 |
| retail_trade | 19 | 25 | Add 6 |
| educational_services | 16 | 25 | Add 9 |
| accommodation_food | 10 | 20 | Add 10 |
| construction | 11 | 20 | Add 9 |

**Implementation:**
```python
# For each profession in P2I with primary_industry = X
# Add reverse entry to I2P[X] if not exists
```

#### 1.2 Balance Skill Coverage Across Career Levels

**Current State:**
```
IC1: 1187 skills (37.5%)
IC2:  670 skills (21.2%)
IC3: 1075 skills (34.0%)
IC4:   55 skills (1.7%)  ← SPARSE
IC5:    5 skills (0.2%)  ← SPARSE
M1:    12 skills (0.4%)  ← SPARSE
```

**Target:** Each level has proportional coverage based on workforce distribution.

**Dutch Career Level Mapping:**
| Our Level | Dutch Equivalent | Years Exp | Target Skills % |
|-----------|------------------|-----------|-----------------|
| IC1 | Junior | 0-2 | 25% |
| IC2 | Medior | 3-5 | 30% |
| IC3 | Senior | 5-10 | 25% |
| IC4 | Lead/Principal | 10+ | 10% |
| IC5 | Staff/Distinguished | 15+ | 5% |
| M1 | Team Lead | varies | 5% |

**Action:** Add skill mappings for IC4, IC5, M1 levels across all professions in SPM.

#### 1.3 Expand Python Skill Coverage

**Current:** 2 professions (quantitative_analyst, ml_engineer)

**Target Professions (from ESCO + UWV):**
- software_developer, software_engineer
- data_scientist, data_analyst, data_engineer
- backend_developer, full_stack_developer
- devops_engineer, cloud_engineer
- ai_engineer, machine_learning_engineer
- research_scientist, bioinformatics
- automation_engineer, robotics_engineer
- financial_analyst (quantitative)
- business_intelligence_analyst

---

### Phase 2: Dutch Labor Market Alignment

#### 2.1 Add Dutch Education Levels (NLQF/EQF)

**New Taxonomy File:** `education_levels.json`

```json
{
  "education_levels": {
    "mbo_1": {
      "name": "MBO Level 1 (Entreeopleiding)",
      "nlqf_level": 1,
      "eqf_level": 1,
      "description": "Entry-level vocational training",
      "synonyms": ["entry qualification", "entreeopleiding"]
    },
    "mbo_2": {
      "name": "MBO Level 2 (Basisberoepsopleiding)",
      "nlqf_level": 2,
      "eqf_level": 2,
      "description": "Basic vocational training"
    },
    "mbo_3": {
      "name": "MBO Level 3 (Vakopleiding)",
      "nlqf_level": 3,
      "eqf_level": 3,
      "description": "Professional vocational training"
    },
    "mbo_4": {
      "name": "MBO Level 4 (Middenkaderopleiding)",
      "nlqf_level": 4,
      "eqf_level": 4,
      "description": "Middle management vocational training"
    },
    "havo": {
      "name": "HAVO",
      "nlqf_level": 4,
      "eqf_level": 4,
      "description": "Higher general secondary education"
    },
    "vwo": {
      "name": "VWO",
      "nlqf_level": 4,
      "eqf_level": 4,
      "description": "Pre-university education"
    },
    "associate_degree": {
      "name": "Associate Degree (Ad)",
      "nlqf_level": 5,
      "eqf_level": 5,
      "description": "2-year higher professional program"
    },
    "hbo_bachelor": {
      "name": "HBO Bachelor",
      "nlqf_level": 6,
      "eqf_level": 6,
      "description": "Higher professional bachelor's degree"
    },
    "wo_bachelor": {
      "name": "WO Bachelor",
      "nlqf_level": 6,
      "eqf_level": 6,
      "description": "Research university bachelor's degree"
    },
    "hbo_master": {
      "name": "HBO Master",
      "nlqf_level": 7,
      "eqf_level": 7,
      "description": "Higher professional master's degree"
    },
    "wo_master": {
      "name": "WO Master",
      "nlqf_level": 7,
      "eqf_level": 7,
      "description": "Research university master's degree"
    },
    "doctorate": {
      "name": "Doctorate (PhD)",
      "nlqf_level": 8,
      "eqf_level": 8,
      "description": "Doctoral degree"
    }
  }
}
```

#### 2.2 Add UWV Kansrijke Beroepen (In-Demand Professions)

Based on UWV 2024-2025 list, ensure these 16 sectors have comprehensive coverage:

| Dutch Sector | English | Key Professions to Add |
|--------------|---------|------------------------|
| Bouw & Infra | Construction | timmerman, metselaar, stratenmaker |
| ICT | ICT | systeembeheerder, ict_projectleider, data_engineer |
| Techniek | Engineering | elektromonteur, werktuigbouwkundige, mechatronicus |
| Zorg | Healthcare | verpleegkundige, verzorgende_ig, fysiotherapeut |
| Onderwijs | Education | docent_vo, leraar_basisonderwijs, onderwijsassistent |
| Transport & Logistiek | Transport | vrachtwagenchauffeur, planner_logistiek, magazijnmedewerker |
| Horeca | Hospitality | kok, hotelreceptionist, gastheer |
| Detailhandel | Retail | verkoopmedewerker, filiaalmanager, inkoper |
| Zakelijke Diensten | Business Services | accountant, jurist, hr_adviseur |
| Landbouw | Agriculture | agrarisch_medewerker, tuinbouwmedewerker, veehouder |
| Financiën | Finance | financial_controller, actuaris, compliance_officer |
| Overheid | Government | beleidsmedewerker, gemeenteambtenaar, toezichthouder |
| Industrie | Manufacturing | operator, procesoperator, productie_medewerker |
| Beveiliging | Security | beveiliger, toezichthouder, handhaver |
| Facilitair | Facilities | schoonmaker, cateringmedewerker, receptionist |
| Kunst & Cultuur | Arts & Culture | muzikant, beeldend_kunstenaar, podiumtechnicus |

---

### Phase 3: ESCO Alignment

#### 3.1 Add ESCO Skill Categories

Current skills taxonomy has 68 categories. ESCO has 4 pillars:

1. **Knowledge** (conceptual) - Partially covered
2. **Skills** (practical) - Well covered
3. **Language Skills** - Need expansion
4. **Transversal Skills** - Need formal structure

**New Skill Categories to Add:**
```json
{
  "transversal_skills": {
    "thinking_skills": {
      "skills": ["critical_thinking", "problem_solving", "analytical_thinking", "creative_thinking"]
    },
    "self_management": {
      "skills": ["time_management", "adaptability", "stress_management", "self_motivation"]
    },
    "social_interaction": {
      "skills": ["teamwork", "communication", "negotiation", "networking"]
    },
    "working_with_others": {
      "skills": ["leadership", "mentoring", "conflict_resolution", "collaboration"]
    }
  },
  "language_skills": {
    "dutch": {"levels": ["A1", "A2", "B1", "B2", "C1", "C2", "native"]},
    "english": {"levels": ["A1", "A2", "B1", "B2", "C1", "C2", "native"]},
    "german": {"levels": ["A1", "A2", "B1", "B2", "C1", "C2"]},
    "french": {"levels": ["A1", "A2", "B1", "B2", "C1", "C2"]}
  }
}
```

#### 3.2 ESCO Occupation Code Mapping

For each profession, add ESCO occupation code (maps to ISCO-08):

```json
{
  "software_developer": {
    "esco_code": "http://data.europa.eu/esco/occupation/f2b15a0e-e65a-438a-affb-29b9d50b77d1",
    "isco_08": "2512",
    "name": "Software Developer"
  }
}
```

---

### Phase 4: New Mapping Files

#### 4.1 Education → Career Level Mapping

**New File:** `education_to_career_levels.json`

```json
{
  "mappings": {
    "mbo_2": {
      "career_paths": [
        {"to_key": "IC1", "weight": 0.90, "typical_entry": true},
        {"to_key": "IC2", "weight": 0.10, "years_to_reach": 3}
      ]
    },
    "mbo_4": {
      "career_paths": [
        {"to_key": "IC1", "weight": 0.70},
        {"to_key": "IC2", "weight": 0.25},
        {"to_key": "IC3", "weight": 0.05}
      ]
    },
    "hbo_bachelor": {
      "career_paths": [
        {"to_key": "IC1", "weight": 0.50},
        {"to_key": "IC2", "weight": 0.40},
        {"to_key": "IC3", "weight": 0.10}
      ]
    },
    "wo_master": {
      "career_paths": [
        {"to_key": "IC2", "weight": 0.40},
        {"to_key": "IC3", "weight": 0.45},
        {"to_key": "IC4", "weight": 0.15}
      ]
    }
  }
}
```

#### 4.2 Skill → Career Level Mapping

**New File:** `skill_to_career_levels.json`

Map skills to typical career levels where they become relevant:

```json
{
  "mappings": {
    "python": {
      "career_levels": [
        {"to_key": "IC1", "weight": 0.30, "proficiency": "beginner"},
        {"to_key": "IC2", "weight": 0.50, "proficiency": "intermediate"},
        {"to_key": "IC3", "weight": 0.70, "proficiency": "advanced"},
        {"to_key": "IC4", "weight": 0.90, "proficiency": "expert"}
      ]
    },
    "leadership": {
      "career_levels": [
        {"to_key": "IC3", "weight": 0.30},
        {"to_key": "IC4", "weight": 0.60},
        {"to_key": "M1", "weight": 0.90}
      ]
    }
  }
}
```

---

## Implementation Order

### Sprint 1: Fix Audit Warnings (Target: Grade B → A)
1. ✅ Expand I2P to reduce asymmetry to <70%
2. ✅ Add skill mappings for IC4, IC5, M1
3. ✅ Add Python skill to 20+ tech professions

### Sprint 2: Dutch Education System
1. Create `education_levels.json` with NLQF/EQF levels
2. Create `education_to_career_levels.json` mapping
3. Update education_to_professions.json with level info

### Sprint 3: UWV Alignment
1. Add missing Dutch in-demand professions to P2I
2. Add Dutch synonyms to existing professions
3. Ensure all 16 UWV sectors have coverage

### Sprint 4: ESCO Integration
1. Add ESCO codes to professions.json
2. Expand transversal skills category
3. Add language skills with CEFR levels

---

## Contract Compliance Checklist

| Rule | Status |
|------|--------|
| Every node has `key` + `name` | ✅ Enforced |
| Every edge has `to_key` + `weight` | ✅ Enforced |
| No new schema fields | ✅ Using existing structure |
| Keys are snake_case, stable | ✅ Following pattern |
| Weights are 0-1 or null | ✅ Following pattern |

---

## Success Metrics

| Metric | Before | Target |
|--------|--------|--------|
| Audit Grade | B | A |
| Bidirectional Asymmetry | 90.4% | <70% |
| IC4+ Skill Coverage | 2.3% | >10% |
| Python Profession Coverage | 2 | 20+ |
| Dutch Education Levels | 0 | 12 (NLQF 1-8) |
| UWV Sector Coverage | ~70% | 100% |
| ESCO Code Coverage | 92% | 98% |

---

## Files to Create/Modify

### New Files
- `education_levels.json` - Dutch NLQF/EQF levels
- `education_to_career_levels.json` - Education → Career path mapping
- `skill_to_career_levels.json` - Skill → Level mapping

### Modified Files
- `industry_to_professions.json` - Expand for bidirectional balance
- `skill_profession_mappings.json` - Add IC4/IC5/M1 skills
- `professions.json` - Add ESCO codes, Dutch synonyms
- `skills.json` - Add transversal skills, language skills

---

## Validation Commands

```bash
# Run full audit
python scripts/audit_ontology_professional.py

# Validate invariants
python scripts/validate_ontology_invariants.py

# Check coverage
python scripts/graph_walk_coverage.py

# Expected output: Grade A, 0 errors, 0 warnings
```
