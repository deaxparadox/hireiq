# Ontology Quality Metrics Framework

**Version:** 1.1.0
**Last Updated:** 2025-12-19
**Status:** Schema Frozen - Data Enrichment Only

---

## Official Validation Benchmark

> **Top-K metrics are the official benchmark for this ontology.**
>
> BLS/Eurostat data is effectively thresholded (reports only industries with >1% employment).
> Comparing all edges inflates false positives. **Use Top-3 or Top-5 for meaningful comparison.**

| Metric | Target | Alert |
|--------|--------|-------|
| **Precision@3** | > 85% | < 70% |
| **Recall@3** | > 85% | < 70% |
| **NDCG@3** | > 90% | < 80% |
| **Weight MAE** | < 0.05 | > 0.10 |

---

## Schema Status: FROZEN

The ontology schema is architecturally complete. From this point forward:

- ✅ **Data enrichment** - Add new professions, industries, edges
- ✅ **Weight calibration** - Adjust employment shares based on ground truth
- ✅ **Coverage expansion** - Add missing mappings
- ❌ **Schema changes** - No new fields, no structural changes
- ❌ **Contract changes** - `to_key`/`weight` invariants are locked

---

## Overview

This document explains how to measure and improve the quality of ontology mappings using standard ML metrics.

---

## Core Metrics

### 1. Precision (Quality)

**Question:** Of all mappings we return, how many are actually correct?

```
Precision = True Positives / (True Positives + False Positives)
```

| Score | Interpretation |
|-------|----------------|
| > 90% | Excellent - our mappings are highly accurate |
| 80-90% | Good - minor false positives |
| < 80% | Needs review - too many incorrect mappings |

**Example:** If we say "Software Developers work in Information, Finance, Healthcare" but ground truth only has "Information, Finance" → Precision = 2/3 = 67%

---

### 2. Recall (Completeness)

**Question:** Of all correct mappings that exist, how many did we capture?

```
Recall = True Positives / (True Positives + False Negatives)
```

| Score | Interpretation |
|-------|----------------|
| > 90% | Excellent - we capture most relevant mappings |
| 80-90% | Good - minor gaps |
| < 80% | Needs expansion - missing important mappings |

**Example:** If ground truth has "Software Developers → Information, Finance, Manufacturing" but we only have "Information, Finance" → Recall = 2/3 = 67%

---

### 3. F1 Score (Balance)

**Question:** What's the balanced measure of precision and recall?

```
F1 = 2 × (Precision × Recall) / (Precision + Recall)
```

F1 Score penalizes models that optimize one metric at the expense of the other.

---

### 4. Weight Accuracy

**Question:** How accurate are our employment shares compared to real data?

**Mean Absolute Error (MAE):**
```
MAE = Σ |predicted_weight - actual_weight| / n
```

**Root Mean Square Error (RMSE):**
```
RMSE = √(Σ (predicted_weight - actual_weight)² / n)
```

| MAE | Interpretation |
|-----|----------------|
| < 0.05 | Excellent - weights within 5% of reality |
| 0.05-0.10 | Acceptable - weights within 10% |
| > 0.10 | Needs calibration - weights significantly off |

---

## Ground Truth Sources

### Data Import Strategy

> **Ground truth is imported periodically, not fetched live.**
>
> BLS, CBS, and ESCO data should be downloaded/exported and committed to
> `ontologies/ground_truth/` as versioned JSON files. This ensures:
> - Reproducible validation runs
> - No external API dependencies in CI
> - Clear audit trail of calibration sources

**Recommended cadence:** Annual refresh after BLS OES release (typically May)

### Primary Sources

| Source | Coverage | Data Type | Update Frequency |
|--------|----------|-----------|------------------|
| **BLS OES** | USA | Occupation-Industry matrices | Annual (May) |
| **O*NET** | USA | Detailed occupation data | Quarterly |
| **ESCO** | Europe | Skills/Occupations taxonomy | Ongoing |
| **CBS StatLine** | Netherlands | Employment statistics | Annual |
| **Eurostat** | EU | Labor force surveys | Annual |

### How to Obtain Ground Truth

#### BLS Occupational Employment Statistics (USA)
```
https://www.bls.gov/oes/
→ Tables → Industry-Occupation Matrix
→ Download: Employment by detailed occupation and industry
```

The BLS provides exact employment counts by occupation × industry, which can be converted to employment shares.

#### O*NET (USA)
```
https://www.onetonline.org/
→ Data → Database Files
→ Download: Occupation Data, Industry Employment
```

O*NET provides occupation-level detail including skills, tasks, and industry distribution.

#### ESCO (Europe)
```
https://esco.ec.europa.eu/
→ API or bulk download
→ Maps: ESCO occupations ↔ ISCO codes
```

ESCO is the European standard for skills, competences, and occupations.

---

## Ground Truth File Format

Create ground truth files in `ontologies/ground_truth/`:

```json
{
  "source": "BLS OES 2023",
  "description": "Employment by occupation and industry from BLS",
  "methodology": "Converted employment counts to shares",
  "confidence": 0.95,
  "mappings": {
    "software_developers": [
      {"to_key": "information", "weight": 0.33, "confidence": 0.95},
      {"to_key": "finance_insurance", "weight": 0.15, "confidence": 0.90},
      {"to_key": "manufacturing", "weight": 0.09, "confidence": 0.85}
    ],
    "data_scientists": [
      {"to_key": "information", "weight": 0.28, "confidence": 0.90},
      {"to_key": "professional_services", "weight": 0.18, "confidence": 0.85}
    ]
  }
}
```

---

## Running Validation

```bash
cd backend
source venv/bin/activate

# Run with sample data
python scripts/ontology_quality_metrics.py

# Load your own ground truth
python -c "
from scripts.ontology_quality_metrics import OntologyQualityValidator

validator = OntologyQualityValidator()
validator.load_ground_truth('ontologies/ground_truth/bls_2023.json')
metrics = validator.validate_p2i_mappings()
print(metrics.to_dict())
"
```

---

## Improving Metrics

### Low Precision (too many false positives)

**Symptoms:** We have mappings that don't exist in reality.

**Actions:**
1. Review secondary industries - are they too speculative?
2. Increase confidence thresholds for including edges
3. Validate with domain experts

### Low Recall (missing mappings)

**Symptoms:** Ground truth has mappings we don't have.

**Actions:**
1. Add missing profession → industry edges
2. Review BLS data for industries we missed
3. Expand secondary_industries lists

### High Weight Error (inaccurate shares)

**Symptoms:** Our employment shares differ from BLS data.

**Actions:**
1. Recalibrate weights using BLS employment counts
2. Distinguish between primary/secondary more clearly
3. Consider regional variations (Netherlands vs USA)

---

## CI Integration

Add to CI pipeline:

```yaml
# .github/workflows/ontology-quality.yml
- name: Validate Ontology Quality
  run: |
    python scripts/ontology_quality_metrics.py
    # Fail if precision < 70%
    python -c "
    from scripts.ontology_quality_metrics import *
    v = OntologyQualityValidator()
    # load ground truth...
    m = v.validate_p2i_mappings()
    assert m.precision >= 0.70, f'Precision too low: {m.precision}'
    assert m.recall >= 0.70, f'Recall too low: {m.recall}'
    "
```

---

## Expert Validation Workflow

For mappings where ground truth doesn't exist:

1. **SME Review Panel**
   - Domain experts review sample mappings
   - Mark as: Correct / Incorrect / Uncertain
   - Calculate inter-rater agreement (Fleiss' kappa)

2. **User Feedback Loop**
   - Track implicit signals (clicks, engagement)
   - Track explicit signals ("This doesn't apply to me")
   - Feed back into ground truth

3. **A/B Testing**
   - Test different mapping strategies
   - Measure user satisfaction / task completion

---

## Metrics Dashboard (Future)

Recommended metrics to track over time:

| Metric | Target | Alert Threshold |
|--------|--------|-----------------|
| P→I Precision | > 85% | < 75% |
| P→I Recall | > 80% | < 70% |
| Weight MAE | < 0.05 | > 0.10 |
| Coverage | > 90% | < 80% |
| User Feedback Score | > 4.0/5 | < 3.5/5 |

---

## References

- [BLS Occupational Employment Statistics](https://www.bls.gov/oes/)
- [O*NET Online](https://www.onetonline.org/)
- [ESCO - European Skills/Competences](https://esco.ec.europa.eu/)
- [Eurostat Labor Force Survey](https://ec.europa.eu/eurostat/web/lfs)
- [CBS StatLine (Netherlands)](https://opendata.cbs.nl/)

---

*This framework follows industry best practices for knowledge graph quality assurance.*
