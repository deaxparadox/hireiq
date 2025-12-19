"""
Ontology Quality Metrics Framework

Measures precision, recall, accuracy, and weight accuracy for ontology mappings
by comparing against ground truth data sources.

Metrics Explained:
- Precision: Of mappings we return, how many are correct? (quality)
- Recall: Of correct mappings that exist, how many did we find? (completeness)
- F1 Score: Harmonic mean of precision and recall
- Weight Accuracy: How close are our employment shares to real data?

Ground Truth Sources:
- BLS Occupational Employment Statistics (USA)
- O*NET occupation-industry matrices
- ESCO (European Skills/Competences, qualifications and Occupations)
- CBS StatLine (Netherlands)
"""

import json
from pathlib import Path
from dataclasses import dataclass, field
from typing import Dict, List, Set, Optional, Tuple
from collections import defaultdict
import math

ONTOLOGIES_DIR = Path(__file__).parent.parent / "ontologies"


@dataclass
class QualityMetrics:
    """Container for quality metrics."""
    precision: float = 0.0
    recall: float = 0.0
    f1_score: float = 0.0
    accuracy: float = 0.0
    weight_mae: float = 0.0  # Mean Absolute Error for weights
    weight_rmse: float = 0.0  # Root Mean Square Error for weights
    coverage: float = 0.0  # % of ground truth covered
    sample_size: int = 0
    # Top-K metrics (more meaningful for thresholded data like BLS)
    top_k: int = 5
    precision_at_k: float = 0.0  # Of our top K, how many in ground truth top K?
    recall_at_k: float = 0.0  # Of ground truth top K, how many in our top K?
    ndcg_at_k: float = 0.0  # Normalized DCG - ranking quality

    def to_dict(self) -> dict:
        return {
            "precision": round(self.precision, 4),
            "recall": round(self.recall, 4),
            "f1_score": round(self.f1_score, 4),
            "accuracy": round(self.accuracy, 4),
            "weight_mae": round(self.weight_mae, 4),
            "weight_rmse": round(self.weight_rmse, 4),
            "coverage": round(self.coverage, 4),
            "sample_size": self.sample_size,
            "top_k": self.top_k,
            "precision_at_k": round(self.precision_at_k, 4),
            "recall_at_k": round(self.recall_at_k, 4),
            "ndcg_at_k": round(self.ndcg_at_k, 4)
        }


@dataclass
class GroundTruthEntry:
    """A single ground truth mapping."""
    from_key: str
    to_key: str
    weight: Optional[float] = None  # Expected weight (if known)
    source: str = "unknown"
    confidence: float = 1.0


@dataclass
class ValidationResult:
    """Result of validating one mapping against ground truth."""
    from_key: str
    to_key: str
    predicted_weight: Optional[float]
    actual_weight: Optional[float]
    is_true_positive: bool = False
    is_false_positive: bool = False
    is_false_negative: bool = False
    weight_error: Optional[float] = None


class OntologyQualityValidator:
    """
    Validates ontology mappings against ground truth data.

    Usage:
        validator = OntologyQualityValidator()

        # Load ground truth (from file or add manually)
        validator.add_ground_truth("software_developers", "information", 0.35, "BLS")
        validator.add_ground_truth("software_developers", "finance_insurance", 0.15, "BLS")

        # Or load from file
        validator.load_ground_truth("ground_truth/bls_occupation_industry.json")

        # Run validation
        metrics = validator.validate_p2i_mappings()
        print(metrics.to_dict())
    """

    def __init__(self):
        self.ground_truth: Dict[str, List[GroundTruthEntry]] = defaultdict(list)
        self.ontology_cache = {}

    def _load_ontology(self, name: str) -> dict:
        """Load and cache ontology file."""
        if name not in self.ontology_cache:
            with open(ONTOLOGIES_DIR / name, encoding="utf-8") as f:
                self.ontology_cache[name] = json.load(f)
        return self.ontology_cache[name]

    # =========================================================================
    # Ground Truth Management
    # =========================================================================

    def add_ground_truth(
        self,
        from_key: str,
        to_key: str,
        weight: Optional[float] = None,
        source: str = "manual",
        confidence: float = 1.0
    ):
        """Add a single ground truth entry."""
        entry = GroundTruthEntry(
            from_key=from_key,
            to_key=to_key,
            weight=weight,
            source=source,
            confidence=confidence
        )
        self.ground_truth[from_key].append(entry)

    def load_ground_truth(self, filepath: str):
        """
        Load ground truth from JSON file.

        Expected format:
        {
            "source": "BLS OES 2023",
            "mappings": {
                "software_developers": [
                    {"to_key": "information", "weight": 0.35},
                    {"to_key": "finance_insurance", "weight": 0.15}
                ]
            }
        }
        """
        with open(filepath, encoding="utf-8") as f:
            data = json.load(f)

        source = data.get("source", "unknown")
        for from_key, entries in data.get("mappings", {}).items():
            for entry in entries:
                self.add_ground_truth(
                    from_key=from_key,
                    to_key=entry["to_key"],
                    weight=entry.get("weight"),
                    source=source,
                    confidence=entry.get("confidence", 1.0)
                )

    def load_ground_truth_from_bls_api(
        self,
        series_ids: List[str],
        api_key: Optional[str] = None
    ):
        """
        Load ground truth from BLS Public Data API v2.

        BLS API: https://www.bls.gov/developers/api_signature_v2.htm

        Series IDs for occupation-industry data follow pattern:
        OEUM{area}{industry}{occupation}{datatype}

        Example:
            OEUM000000000000015-1256{employment}

        Args:
            series_ids: List of BLS series IDs to fetch
            api_key: Optional API key for higher rate limits (get from bls.gov)
        """
        import urllib.request
        import urllib.parse

        url = "https://api.bls.gov/publicAPI/v2/timeseries/data/"

        headers = {"Content-type": "application/json"}
        payload = {
            "seriesid": series_ids,
            "startyear": "2022",
            "endyear": "2023",
        }
        if api_key:
            payload["registrationkey"] = api_key

        # Note: This is a stub - implement actual parsing based on your needs
        # BLS returns JSON with employment counts by series
        print(f"Would fetch from BLS API: {url}")
        print(f"Series: {series_ids[:3]}...")
        print("Download matrices manually from: https://www.bls.gov/emp/tables/emp-by-detailed-occupation.htm")

    def load_ground_truth_from_bls_matrix(self, csv_path: str):
        """
        Load ground truth from downloaded BLS National Employment Matrix.

        Download from: https://www.bls.gov/emp/tables/emp-by-detailed-occupation.htm
        File: "Employment by detailed occupation" → Excel/CSV

        The matrix has:
        - Rows: SOC occupation codes
        - Columns: NAICS industry sectors
        - Values: Employment counts

        Args:
            csv_path: Path to downloaded BLS matrix CSV
        """
        # Map SOC codes to our profession keys
        soc_to_key = {
            "15-1256": "software_developers",  # Software Developers
            "15-2051": "data_scientists",  # Data Scientists
            "13-1111": "management_consultant",  # Management Analysts
            "11-1021": "administrative_managers",  # General and Operations Managers
            # Add more mappings as needed
        }

        # Map NAICS to our industry keys
        naics_to_key = {
            "51": "information",
            "52": "finance_insurance",
            "54": "professional_services",
            "31-33": "manufacturing",
            "62": "healthcare_social",
            "5416": "management_consulting",
            # Add more mappings as needed
        }

        print(f"Would parse BLS matrix from: {csv_path}")
        print("Implement CSV parsing with pandas or csv module")
        print("Convert employment counts to shares: share = emp_in_industry / total_emp")

    def load_ground_truth_from_cbs_odata(
        self,
        table_id: str = "84738NED"  # Example: Employment by occupation
    ):
        """
        Load ground truth from CBS StatLine OData API (Netherlands).

        CBS OData: https://www.cbs.nl/en-gb/our-services/open-data/statline-as-open-data

        Example tables:
        - 84738NED: Employment by occupation and industry
        - 82808NED: Labor force by profession

        Args:
            table_id: CBS table identifier
        """
        base_url = f"https://opendata.cbs.nl/ODataApi/OData/{table_id}"

        print(f"CBS OData endpoint: {base_url}")
        print("Fetch with: requests.get(f'{base_url}/TypedDataSet')")
        print("Returns JSON with employment data by occupation × industry")

        # Example parsing (implement based on actual table structure):
        # response = requests.get(f"{base_url}/TypedDataSet")
        # data = response.json()["value"]
        # for row in data:
        #     occupation = row["Beroepsgroep"]
        #     industry = row["Bedrijfstakken"]
        #     employment = row["AantalWerkzamePersonen_1"]
        #     self.add_ground_truth(...)

    # =========================================================================
    # Metric Calculation
    # =========================================================================

    def _extract_p2i_edges(self) -> Dict[str, Dict[str, float]]:
        """Extract all P→I edges from ontology."""
        p2i = self._load_ontology("profession_to_industries.json")
        edges = {}

        for prof_key, prof_data in p2i.get("mappings", {}).items():
            edges[prof_key] = {}
            industry_dist = prof_data.get("industry_distribution", {})

            for tier in ["primary_industries", "secondary_industries"]:
                for edge in industry_dist.get(tier, []):
                    to_key = edge.get("to_key")
                    weight = edge.get("employment_share", edge.get("weight"))
                    if to_key:
                        edges[prof_key][to_key] = weight

        return edges

    def _extract_e2p_edges(self) -> Dict[str, Dict[str, float]]:
        """Extract all E→P edges from ontology."""
        e2p = self._load_ontology("education_to_professions.json")
        edges = {}

        for edu_key, edu_data in e2p.get("mappings", {}).items():
            edges[edu_key] = {}
            for pathway_data in edu_data.get("pathways", {}).values():
                for prof in pathway_data.get("professions", []):
                    to_key = prof.get("to_key")
                    weight = prof.get("confidence", prof.get("weight"))
                    if to_key:
                        edges[edu_key][to_key] = weight

        return edges

    def validate_p2i_mappings(self) -> QualityMetrics:
        """
        Validate Profession → Industry mappings against ground truth.

        Returns precision, recall, F1, and weight accuracy metrics.
        """
        if not self.ground_truth:
            print("WARNING: No ground truth loaded. Add ground truth first.")
            return QualityMetrics()

        ontology_edges = self._extract_p2i_edges()
        results: List[ValidationResult] = []

        # Track for precision/recall
        true_positives = 0
        false_positives = 0
        false_negatives = 0
        weight_errors = []

        # For each profession in ground truth
        for from_key, gt_entries in self.ground_truth.items():
            ontology_targets = ontology_edges.get(from_key, {})
            gt_targets = {e.to_key: e.weight for e in gt_entries}

            # Check what ontology predicts
            for to_key, predicted_weight in ontology_targets.items():
                if to_key in gt_targets:
                    # True Positive: ontology has it, ground truth has it
                    true_positives += 1
                    actual_weight = gt_targets[to_key]

                    # Calculate weight error if both have weights
                    if predicted_weight is not None and actual_weight is not None:
                        error = abs(predicted_weight - actual_weight)
                        weight_errors.append(error)

                    results.append(ValidationResult(
                        from_key=from_key,
                        to_key=to_key,
                        predicted_weight=predicted_weight,
                        actual_weight=actual_weight,
                        is_true_positive=True,
                        weight_error=error if predicted_weight and actual_weight else None
                    ))
                else:
                    # False Positive: ontology has it, ground truth doesn't
                    false_positives += 1
                    results.append(ValidationResult(
                        from_key=from_key,
                        to_key=to_key,
                        predicted_weight=predicted_weight,
                        actual_weight=None,
                        is_false_positive=True
                    ))

            # Check what ground truth has that ontology missed
            for to_key in gt_targets:
                if to_key not in ontology_targets:
                    # False Negative: ground truth has it, ontology doesn't
                    false_negatives += 1
                    results.append(ValidationResult(
                        from_key=from_key,
                        to_key=to_key,
                        predicted_weight=None,
                        actual_weight=gt_targets[to_key],
                        is_false_negative=True
                    ))

        # Calculate metrics
        precision = true_positives / (true_positives + false_positives) if (true_positives + false_positives) > 0 else 0
        recall = true_positives / (true_positives + false_negatives) if (true_positives + false_negatives) > 0 else 0
        f1 = 2 * (precision * recall) / (precision + recall) if (precision + recall) > 0 else 0
        accuracy = true_positives / len(results) if results else 0

        # Weight accuracy
        mae = sum(weight_errors) / len(weight_errors) if weight_errors else 0
        rmse = math.sqrt(sum(e**2 for e in weight_errors) / len(weight_errors)) if weight_errors else 0

        # Coverage
        covered_professions = len([k for k in self.ground_truth if k in ontology_edges])
        coverage = covered_professions / len(self.ground_truth) if self.ground_truth else 0

        return QualityMetrics(
            precision=precision,
            recall=recall,
            f1_score=f1,
            accuracy=accuracy,
            weight_mae=mae,
            weight_rmse=rmse,
            coverage=coverage,
            sample_size=len(results)
        )

    def validate_p2i_top_k(self, k: int = 5) -> QualityMetrics:
        """
        Validate P→I mappings using Top-K comparison.

        This is the RIGHT way to compare against BLS-style data, which is
        effectively thresholded/Top-K. Compares only the top K industries
        by weight for each profession.

        Args:
            k: Number of top industries to compare (default 5)

        Returns:
            QualityMetrics with precision@k, recall@k, and NDCG@k
        """
        if not self.ground_truth:
            print("WARNING: No ground truth loaded.")
            return QualityMetrics(top_k=k)

        ontology_edges = self._extract_p2i_edges()

        # Aggregate metrics across all professions
        precision_scores = []
        recall_scores = []
        ndcg_scores = []
        weight_errors = []

        for from_key, gt_entries in self.ground_truth.items():
            ont_targets = ontology_edges.get(from_key, {})
            if not ont_targets:
                continue

            # Get top K from ontology (sorted by weight desc)
            ont_sorted = sorted(
                ont_targets.items(),
                key=lambda x: x[1] if x[1] else 0,
                reverse=True
            )[:k]
            ont_top_k = {item[0] for item in ont_sorted}
            ont_top_k_weights = {item[0]: item[1] for item in ont_sorted}

            # Get top K from ground truth (sorted by weight desc)
            gt_sorted = sorted(
                gt_entries,
                key=lambda x: x.weight if x.weight else 0,
                reverse=True
            )[:k]
            gt_top_k = {e.to_key for e in gt_sorted}
            gt_top_k_weights = {e.to_key: e.weight for e in gt_sorted}

            # Precision@K: Of our top K, how many are in GT top K?
            hits = len(ont_top_k & gt_top_k)
            p_at_k = hits / k if k > 0 else 0
            precision_scores.append(p_at_k)

            # Recall@K: Of GT top K, how many are in our top K?
            r_at_k = hits / len(gt_top_k) if gt_top_k else 0
            recall_scores.append(r_at_k)

            # NDCG@K: Normalized Discounted Cumulative Gain (ranking quality)
            dcg = 0.0
            for i, (to_key, weight) in enumerate(ont_sorted):
                if to_key in gt_top_k:
                    # Relevance = 1 if in GT, could be weighted by GT weight
                    relevance = gt_top_k_weights.get(to_key, 0) or 1
                    dcg += relevance / math.log2(i + 2)  # +2 because log2(1)=0

            # Ideal DCG (if we had perfect ranking)
            ideal_dcg = 0.0
            ideal_sorted = sorted(gt_top_k_weights.values(), reverse=True)
            for i, rel in enumerate(ideal_sorted[:k]):
                ideal_dcg += (rel or 1) / math.log2(i + 2)

            ndcg = dcg / ideal_dcg if ideal_dcg > 0 else 0
            ndcg_scores.append(ndcg)

            # Weight errors for matching industries
            for to_key in ont_top_k & gt_top_k:
                pred = ont_top_k_weights.get(to_key)
                actual = gt_top_k_weights.get(to_key)
                if pred is not None and actual is not None:
                    weight_errors.append(abs(pred - actual))

        # Aggregate
        avg_precision = sum(precision_scores) / len(precision_scores) if precision_scores else 0
        avg_recall = sum(recall_scores) / len(recall_scores) if recall_scores else 0
        avg_ndcg = sum(ndcg_scores) / len(ndcg_scores) if ndcg_scores else 0
        f1 = 2 * (avg_precision * avg_recall) / (avg_precision + avg_recall) if (avg_precision + avg_recall) > 0 else 0

        mae = sum(weight_errors) / len(weight_errors) if weight_errors else 0
        rmse = math.sqrt(sum(e**2 for e in weight_errors) / len(weight_errors)) if weight_errors else 0

        covered = len([k for k in self.ground_truth if k in ontology_edges])
        coverage = covered / len(self.ground_truth) if self.ground_truth else 0

        return QualityMetrics(
            precision=avg_precision,  # This IS precision@k
            recall=avg_recall,  # This IS recall@k
            f1_score=f1,
            accuracy=avg_precision,  # Same as precision for top-k
            weight_mae=mae,
            weight_rmse=rmse,
            coverage=coverage,
            sample_size=len(precision_scores),
            top_k=k,
            precision_at_k=avg_precision,
            recall_at_k=avg_recall,
            ndcg_at_k=avg_ndcg
        )

    def generate_detailed_report(self) -> dict:
        """Generate detailed validation report with per-profession breakdown."""
        ontology_edges = self._extract_p2i_edges()
        report = {
            "summary": {},
            "per_profession": {},
            "missing_mappings": [],
            "extra_mappings": [],
            "weight_discrepancies": []
        }

        for from_key, gt_entries in self.ground_truth.items():
            ontology_targets = ontology_edges.get(from_key, {})
            gt_targets = {e.to_key: e for e in gt_entries}

            prof_report = {
                "ground_truth_count": len(gt_entries),
                "ontology_count": len(ontology_targets),
                "matched": 0,
                "missing": [],
                "extra": [],
                "weight_errors": []
            }

            # Check matches
            for to_key, gt_entry in gt_targets.items():
                if to_key in ontology_targets:
                    prof_report["matched"] += 1
                    pred_weight = ontology_targets[to_key]
                    if gt_entry.weight and pred_weight:
                        error = pred_weight - gt_entry.weight
                        if abs(error) > 0.05:  # >5% discrepancy
                            prof_report["weight_errors"].append({
                                "to_key": to_key,
                                "predicted": pred_weight,
                                "actual": gt_entry.weight,
                                "error": round(error, 4)
                            })
                            report["weight_discrepancies"].append({
                                "from_key": from_key,
                                "to_key": to_key,
                                "predicted": pred_weight,
                                "actual": gt_entry.weight
                            })
                else:
                    prof_report["missing"].append(to_key)
                    report["missing_mappings"].append({
                        "from_key": from_key,
                        "to_key": to_key,
                        "expected_weight": gt_entry.weight
                    })

            # Check extras
            for to_key in ontology_targets:
                if to_key not in gt_targets:
                    prof_report["extra"].append(to_key)
                    report["extra_mappings"].append({
                        "from_key": from_key,
                        "to_key": to_key,
                        "predicted_weight": ontology_targets[to_key]
                    })

            report["per_profession"][from_key] = prof_report

        # Summary metrics
        metrics = self.validate_p2i_mappings()
        report["summary"] = metrics.to_dict()

        return report


# =============================================================================
# Sample Ground Truth Data (for demonstration)
# =============================================================================

SAMPLE_GROUND_TRUTH = {
    "source": "BLS OES 2023 (Sample)",
    "description": "Sample ground truth data based on BLS Occupational Employment Statistics",
    "mappings": {
        "software_developers": [
            {"to_key": "information", "weight": 0.33, "confidence": 0.95},
            {"to_key": "computer_systems", "weight": 0.22, "confidence": 0.95},
            {"to_key": "finance_insurance", "weight": 0.12, "confidence": 0.90},
            {"to_key": "manufacturing", "weight": 0.09, "confidence": 0.85},
            {"to_key": "professional_services", "weight": 0.08, "confidence": 0.85}
        ],
        "data_scientists": [
            {"to_key": "information", "weight": 0.28, "confidence": 0.90},
            {"to_key": "finance_insurance", "weight": 0.18, "confidence": 0.90},
            {"to_key": "professional_services", "weight": 0.15, "confidence": 0.85},
            {"to_key": "healthcare_social", "weight": 0.10, "confidence": 0.80}
        ],
        "management_consultant": [
            {"to_key": "management_consulting", "weight": 0.48, "confidence": 0.95},
            {"to_key": "professional_services", "weight": 0.22, "confidence": 0.90},
            {"to_key": "finance_insurance", "weight": 0.12, "confidence": 0.85}
        ],
        "strategy_consultant": [
            {"to_key": "management_consulting", "weight": 0.52, "confidence": 0.95},
            {"to_key": "professional_services", "weight": 0.28, "confidence": 0.90},
            {"to_key": "finance_insurance", "weight": 0.10, "confidence": 0.85}
        ]
    }
}


def create_sample_ground_truth_file():
    """Create a sample ground truth file for testing."""
    output_path = ONTOLOGIES_DIR / "ground_truth" / "sample_bls_ground_truth.json"
    output_path.parent.mkdir(exist_ok=True)

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(SAMPLE_GROUND_TRUTH, f, indent=2)

    print(f"Created sample ground truth file: {output_path}")
    return output_path


# =============================================================================
# CLI Entry Point
# =============================================================================

def main():
    """Run ontology quality validation."""
    print("=" * 70)
    print("ONTOLOGY QUALITY METRICS")
    print("=" * 70)

    validator = OntologyQualityValidator()

    # Load sample ground truth
    print("\n[1] Loading sample ground truth data...")
    source = SAMPLE_GROUND_TRUTH["source"]
    for from_key, entries in SAMPLE_GROUND_TRUTH["mappings"].items():
        for entry in entries:
            validator.add_ground_truth(
                from_key=from_key,
                to_key=entry["to_key"],
                weight=entry.get("weight"),
                source=source,
                confidence=entry.get("confidence", 1.0)
            )

    print(f"  Loaded {sum(len(v) for v in validator.ground_truth.values())} ground truth edges")
    print(f"  Covering {len(validator.ground_truth)} professions")

    # Run Top-K validation (the RIGHT way for BLS-style data)
    print("\n[2] Validating P→I mappings (Top-K comparison)...")
    print("    Note: BLS data is effectively top-K/thresholded, so Top-K metrics are meaningful")

    for k in [3, 5]:
        top_k_metrics = validator.validate_p2i_top_k(k=k)
        print(f"""
┌─────────────────────────────────────────────────────────────────────┐
│  TOP-{k} METRICS (Recommended for BLS comparison)                     │
├─────────────────────────────────────────────────────────────────────┤
│  Precision@{k}:  {top_k_metrics.precision_at_k:.2%}  (of our top {k}, how many in GT top {k})       │
│  Recall@{k}:     {top_k_metrics.recall_at_k:.2%}  (of GT top {k}, how many in our top {k})        │
│  NDCG@{k}:       {top_k_metrics.ndcg_at_k:.2%}  (ranking quality - are top ones ranked right)  │
│  F1@{k}:         {top_k_metrics.f1_score:.2%}  (harmonic mean)                              │
├─────────────────────────────────────────────────────────────────────┤
│  Weight MAE:    {top_k_metrics.weight_mae:.4f}  (error on matched top-{k} edges)            │
│  Coverage:      {top_k_metrics.coverage:.2%}  ({top_k_metrics.sample_size} professions evaluated)                │
└─────────────────────────────────────────────────────────────────────┘""")

    # Also show all-edges comparison for reference
    print("\n[3] All-edges comparison (reference only)...")
    metrics = validator.validate_p2i_mappings()

    print(f"""
┌─────────────────────────────────────────────────────────────────────┐
│  ALL-EDGES METRICS (less meaningful for thresholded GT data)        │
├─────────────────────────────────────────────────────────────────────┤
│  Precision:     {metrics.precision:.2%}  (of ALL mappings we have, how many in GT)   │
│  Recall:        {metrics.recall:.2%}  (of ALL GT mappings, how many we have)       │
│  F1 Score:      {metrics.f1_score:.2%}                                              │
├─────────────────────────────────────────────────────────────────────┤
│  Note: Low precision here may be OK - we have more industries than  │
│  BLS reports (they threshold at ~1% employment share)               │
└─────────────────────────────────────────────────────────────────────┘""")

    # Detailed report
    print("\n[3] Generating detailed report...")
    report = validator.generate_detailed_report()

    if report["missing_mappings"]:
        print(f"\n⚠️  Missing Mappings ({len(report['missing_mappings'])}):")
        for m in report["missing_mappings"][:5]:
            print(f"    {m['from_key']} → {m['to_key']} (expected weight: {m['expected_weight']})")
        if len(report["missing_mappings"]) > 5:
            print(f"    ... and {len(report['missing_mappings']) - 5} more")

    if report["weight_discrepancies"]:
        print(f"\n⚠️  Weight Discrepancies > 5% ({len(report['weight_discrepancies'])}):")
        for d in report["weight_discrepancies"][:5]:
            diff = d['predicted'] - d['actual']
            print(f"    {d['from_key']} → {d['to_key']}: predicted {d['predicted']:.2%}, actual {d['actual']:.2%} (diff: {diff:+.2%})")

    print("\n" + "=" * 70)
    print("INTERPRETATION GUIDE")
    print("=" * 70)
    print("""
Precision > 90%:  Excellent - our mappings are highly accurate
Precision 80-90%: Good - minor false positives
Precision < 80%:  Needs review - too many incorrect mappings

Recall > 90%:     Excellent - we capture most relevant mappings
Recall 80-90%:    Good - minor gaps
Recall < 80%:     Needs expansion - missing important mappings

Weight MAE < 0.05: Excellent - weights within 5% of reality
Weight MAE 0.05-0.10: Acceptable - weights within 10%
Weight MAE > 0.10: Needs calibration - weights significantly off

To improve metrics:
1. Add more ground truth data from authoritative sources
2. Review and fix missing mappings
3. Calibrate weights against BLS/Eurostat data
4. Have domain experts validate edge cases
""")

    # Save report
    report_path = ONTOLOGIES_DIR / "quality_report.json"
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)
    print(f"\nDetailed report saved to: {report_path}")


if __name__ == "__main__":
    main()
