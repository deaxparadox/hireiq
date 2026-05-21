"""
Ontology Runtime Translator (Sprint 2b Story 3; Sprint 3b Story 1 alignment)

DEPRECATED for search pipeline use as of Search Simplification (2026-05).
The retriever and ranker now use expand_for_search() from industry_expansion.py
which uses ontology synonyms/keywords instead of hardcoded category maps.

Still used by:
  - resolve_industry_key() — profile ingestion, graph ranking, industry resolver
  - LINKEDIN_TO_INDUSTRY_KEY — industry resolver lookup
  - translate_categories_to_industry() — graph ranking
  - translate_profession_to_pl_categories() — apply_now_composite_scoring

Functions no longer used by search pipeline (retriever/ranker):
  - translate_industry_to_categories()
  - translate_user_industry_phrase_to_categories()
  - translate_profession_to_onet()
  - INDUSTRY_TO_CATEGORIES dict
  - PROFESSION_TO_ONET dict
"""

from __future__ import annotations

from typing import Dict, List, Optional, Set
import logging

logger = logging.getLogger(__name__)


# Canonical PredictLeads job categories we currently target in runtime queries.
PL_CATEGORIES: Set[str] = {
    "software_development",
    "engineering",
    "it",
    "data_science",
    "finance",
    "accounting",
    "healthcare",
    "medical",
    "marketing",
    "advertising",
    "education",
    "training",
    "manufacturing",
    "production",
    "retail",
    "sales",
    "media",
    "entertainment",
    "legal",
    "real_estate",
    "hospitality",
    "food_service",
    "transportation",
    "logistics",
    "energy",
    "utilities",
    "construction",
    "agriculture",
}


# Ontology industry key -> PredictLeads categories
# Note: This map is intentionally explicit for common keys; unknown keys fall back
# using token heuristics and safe defaults.
INDUSTRY_TO_CATEGORIES: Dict[str, List[str]] = {
    # Legacy keys (kept for backward compatibility)
    "information_technology": ["software_development", "engineering", "it", "data_science"],
    "software": ["software_development", "engineering", "it"],
    "technology": ["software_development", "engineering", "it"],
    "banking": ["finance", "accounting"],
    "fintech": ["finance", "software_development"],
    "healthcare": ["healthcare", "medical"],
    "biotechnology": ["medical", "healthcare"],
    "pharmaceuticals": ["medical", "healthcare"],
    "marketing_advertising": ["marketing", "advertising"],
    "education": ["education", "training"],
    "retail_wholesale": ["retail", "sales"],
    "media_entertainment": ["media", "entertainment"],
    "legal": ["legal"],
    "hospitality_tourism": ["hospitality", "food_service"],
    "transportation_logistics": ["transportation", "logistics"],
    "energy_utilities": ["energy", "utilities"],
    "telecommunications": ["it", "engineering"],
    "ecommerce": ["retail", "sales", "software_development"],
    "automotive": ["manufacturing", "engineering"],
    "aerospace_defense": ["engineering", "manufacturing"],
    "government_public_sector": ["legal"],
    "nonprofit": ["education", "training"],
    # Canonical ontology keys (match industries.json top-level keys)
    "agriculture_forestry_fishing": ["agriculture"],
    "mining_quarrying_oil_gas": ["energy"],
    "utilities": ["energy", "utilities"],
    "construction": ["construction"],
    "manufacturing": ["manufacturing", "production"],
    "wholesale_trade": ["retail", "sales"],
    "retail_trade": ["retail", "sales"],
    "transportation_warehousing": ["transportation", "logistics"],
    "information": ["software_development", "engineering", "it", "data_science"],
    "finance_insurance": ["finance", "accounting"],
    "real_estate": ["real_estate"],
    "professional_services": ["engineering", "legal", "marketing"],
    "management_companies": ["finance"],
    "administrative_support": ["sales"],
    "educational_services": ["education", "training"],
    "healthcare_social": ["healthcare", "medical"],
    "arts_entertainment": ["media", "entertainment"],
    "accommodation_food": ["hospitality", "food_service"],
    "other_services": ["retail"],
    "public_administration": ["legal"],
    "nonprofit_social": ["education", "training"],
    "religious_cultural": ["education"],
    "energy_oil_gas": ["energy", "utilities"],
    "fashion_luxury": ["retail", "sales"],
    "artificial_intelligence": ["software_development", "engineering", "it", "data_science"],
    "computer_systems": ["software_development", "engineering", "it"],
}


# Reverse map (category -> ontology industry key) used by graph ranking runtime
CATEGORY_TO_INDUSTRY: Dict[str, str] = {
    "software_development": "information_technology",
    "engineering": "information_technology",
    "it": "information_technology",
    "data_science": "information_technology",
    "finance": "finance_insurance",
    "accounting": "finance_insurance",
    "healthcare": "healthcare",
    "medical": "healthcare",
    "marketing": "marketing_advertising",
    "advertising": "marketing_advertising",
    "education": "education",
    "training": "education",
    "manufacturing": "manufacturing",
    "production": "manufacturing",
    "retail": "retail_wholesale",
    "sales": "retail_wholesale",
    "media": "media_entertainment",
    "entertainment": "media_entertainment",
    "legal": "legal",
    "real_estate": "real_estate",
    "hospitality": "hospitality_tourism",
    "food_service": "hospitality_tourism",
    "transportation": "transportation_logistics",
    "logistics": "transportation_logistics",
    "energy": "energy_utilities",
    "utilities": "energy_utilities",
    "construction": "construction",
    "agriculture": "agriculture",
}


# Ontology profession key -> O*NET family prefixes (used with jobs.onet_family)
PROFESSION_TO_ONET: Dict[str, List[str]] = {
    "software_developers": ["15-1252", "15-1253", "15-1254"],
    "data_scientists": ["15-2051"],
    "data_analysts": ["15-2051", "15-1211"],
    "financial_analysts": ["13-2051"],
    "accountants": ["13-2011"],
    "marketing_managers": ["11-2021"],
    "sales_representatives": ["41-4011", "41-3091"],
    "product_managers": ["11-2021", "15-1299"],
    "project_managers": ["11-1021", "13-1082"],
    "ux_designers": ["15-1255", "27-1024"],
    "nurses": ["29-1141"],
    "physicians": ["29-1210", "29-1220"],
    "mechanical_engineers": ["17-2141"],
    "civil_engineers": ["17-2051"],
    "electrical_engineers": ["17-2071"],
    "lawyers": ["23-1011"],
    "teachers": ["25-2021", "25-2031", "25-3099"],
    # Modern role name aliases
    "full_stack_developer":      ["15-1252", "15-1254"],
    "fullstack_developer":       ["15-1252", "15-1254"],
    "frontend_developer":        ["15-1254"],
    "frontend_engineer":         ["15-1254"],
    "backend_developer":         ["15-1252"],
    "backend_engineer":          ["15-1252"],
    "web_developer":             ["15-1254"],
    "mobile_developer":          ["15-1252"],
    "ios_developer":             ["15-1252"],
    "android_developer":         ["15-1252"],
    "devops_engineer":           ["15-1244"],
    "data_engineer":             ["15-1242", "15-2051"],
    "machine_learning_engineer": ["15-2051"],
    "ai_engineer":               ["15-2051"],
    "cloud_engineer":            ["15-1244"],
    "site_reliability_engineer": ["15-1244"],
    "platform_engineer":         ["15-1244"],
}


# Reverse map for role explainability
ONET_TO_PROFESSION: Dict[str, str] = {
    "15-1252": "software_developers",
    "15-1253": "software_developers",
    "15-1254": "software_developers",
    "15-2051": "data_scientists",
    "13-2051": "financial_analysts",
    "13-2011": "accountants",
    "11-2021": "marketing_managers",
    "41-4011": "sales_representatives",
    "41-3091": "sales_representatives",
    "29-1141": "nurses",
    "23-1011": "lawyers",
}


_LINKEDIN_SUFFIXES = (
    " and Services", " Services", " & Services", " Products",
    " and Supplies", " and Mining", " and Tobacco",
)

def _build_linkedin_to_industry_key() -> Dict[str, str]:
    """Build LinkedIn label -> ontology key mapping from industries.json linkedin_labels field."""
    import json
    from pathlib import Path

    json_path = Path(__file__).resolve().parent.parent.parent / "ontologies" / "industries.json"
    if not json_path.exists():
        logger.warning(f"industries.json not found at {json_path}, falling back to empty dict")
        return {}

    with open(json_path, "r") as f:
        data = json.load(f)

    mapping: Dict[str, str] = {}
    for section_name in ["industries", "cross_sector_themes", "common_abbreviations", "regional_specializations"]:
        section = data.get(section_name, {})
        for entry_key, entry in section.items():
            if not isinstance(entry, dict):
                continue
            for label in entry.get("linkedin_labels", []):
                mapping[label] = entry_key
            # Also check subcategories
            for sub_key, sub_entry in entry.get("subcategories", {}).items():
                if not isinstance(sub_entry, dict):
                    continue
                for label in sub_entry.get("linkedin_labels", []):
                    mapping[label] = sub_key

    return mapping


# Direct lookup table: LinkedIn industry string -> ontology industry key.
# Generated from industries.json linkedin_labels field at module load time.
LINKEDIN_TO_INDUSTRY_KEY: Dict[str, str] = _build_linkedin_to_industry_key()

# Reverse index: ontology key → list of LinkedIn labels (for DB ILIKE matching).
# Built from the dynamically-generated LINKEDIN_TO_INDUSTRY_KEY.
INDUSTRY_KEY_TO_LINKEDIN_LABELS: Dict[str, List[str]] = {}
for _label, _key in LINKEDIN_TO_INDUSTRY_KEY.items():
    INDUSTRY_KEY_TO_LINKEDIN_LABELS.setdefault(_key, []).append(_label)


def resolve_industry_key(linkedin_industry: Optional[str]) -> Optional[str]:
    """
    Resolve a LinkedIn industry string to an ontology industry key.

    Priority:
      1. Direct LINKEDIN_TO_INDUSTRY_KEY lookup (covers all 241 DB values)
      2. Ontology cache synonym lookup (9,200+ synonyms)
      3. LinkedIn suffix stripping + retry
      4. Token fallback via INDUSTRY_TO_CATEGORIES keys

    Returns None if unresolvable (graph ranking gracefully skips).
    """
    if not linkedin_industry:
        return None

    # 1. Fast direct lookup (covers all known LinkedIn industry strings)
    direct = LINKEDIN_TO_INDUSTRY_KEY.get(linkedin_industry)
    if direct:
        return direct

    # 2. SC-18: Industry resolver (DB-backed cache + fuzzy matching)
    try:
        from services.search.industry_resolver import get_industry_resolver
        resolver = get_industry_resolver()
        resolved = resolver.resolve(linkedin_industry)
        if resolved:
            return resolved
    except Exception as e:  # noqa: BLE001 — resolver is best-effort; fall through to ontology cache + token fallbacks
        logger.debug("Industry resolver failed for '%s': %s", linkedin_industry, e)

    try:
        from core.ontology_cache import get_ontology_cache
        cache = get_ontology_cache()
        if not cache or not cache.is_loaded():
            return _resolve_industry_key_fallback(linkedin_industry)
    except Exception:  # noqa: BLE001 — cache not loaded yet at startup; fall back to deterministic token mapping
        return _resolve_industry_key_fallback(linkedin_industry)

    # 3. Ontology cache synonym lookup
    result = cache.lookup_term(linkedin_industry, "industry")
    if result:
        return result["key"]

    # 4. Strip common LinkedIn suffixes and retry
    for suffix in _LINKEDIN_SUFFIXES:
        if linkedin_industry.endswith(suffix):
            stripped = linkedin_industry[: -len(suffix)]
            result = cache.lookup_term(stripped, "industry")
            if result:
                return result["key"]

    # 5. Token fallback via INDUSTRY_TO_CATEGORIES keys
    fallback_result = _resolve_industry_key_fallback(linkedin_industry)
    
    # 6. SC-18: Log unmapped if all layers failed
    if not fallback_result:
        try:
            from services.search.industry_resolver import get_industry_resolver
            resolver = get_industry_resolver()
            resolver.log_unmapped(linkedin_industry)
        except Exception as e:  # noqa: BLE001 — best-effort telemetry write; never block the resolver path on a logging failure
            logger.debug("Failed to log unmapped industry '%s': %s", linkedin_industry, e)
    
    return fallback_result


def _resolve_industry_key_fallback(industry: str) -> Optional[str]:
    """Last-resort fallback: normalize and check INDUSTRY_TO_CATEGORIES keys."""
    key = _norm_key(industry)
    if key in INDUSTRY_TO_CATEGORIES:
        return key
    # Try partial token match against known keys
    for known_key in INDUSTRY_TO_CATEGORIES:
        if known_key in key or key in known_key:
            return known_key
    return None


def _norm_key(value: Optional[str]) -> str:
    """Normalize ontology keys for map lookups."""
    return (value or "").strip().lower().replace(" ", "_")


def _dedupe_keep_order(items: List[str]) -> List[str]:
    seen: Set[str] = set()
    out: List[str] = []
    for item in items:
        if item not in seen:
            seen.add(item)
            out.append(item)
    return out


def _industry_fallback(industry_key: str) -> List[str]:
    """
    Best-effort fallback for unknown industries.
    Keeps search functional even when ontology introduces new keys.
    """
    key = _norm_key(industry_key)

    token_map = {
        "tech": ["software_development", "engineering", "it"],
        "software": ["software_development", "it"],
        "data": ["data_science", "it"],
        "financ": ["finance", "accounting"],
        "bank": ["finance", "accounting"],
        "health": ["healthcare", "medical"],
        "medical": ["medical", "healthcare"],
        "market": ["marketing", "advertising"],
        "educat": ["education", "training"],
        "manufact": ["manufacturing", "production"],
        "retail": ["retail", "sales"],
        "media": ["media", "entertainment"],
        "legal": ["legal"],
        "real_estate": ["real_estate"],
        "hospital": ["hospitality", "food_service"],
        "logistic": ["transportation", "logistics"],
        "energy": ["energy", "utilities"],
        "construct": ["construction"],
        "agric": ["agriculture"],
        "product":   ["manufacturing", "production"],
        "equip":     ["manufacturing", "engineering"],
        "machin":    ["manufacturing", "engineering"],
        "aerospace": ["engineering", "manufacturing"],
        "chemical":  ["manufacturing", "production"],
        "textile":   ["manufacturing", "production"],
        "beverage":  ["manufacturing", "production"],
        "food":      ["manufacturing", "production"],
        "pharmac":   ["medical", "healthcare"],
        "semicon":   ["manufacturing", "engineering"],
        "shipbuild": ["manufacturing", "engineering"],
        "packag":    ["manufacturing", "production"],
        "plastics":  ["manufacturing", "production"],
        "metals":    ["manufacturing", "production"],
        "paper":     ["manufacturing", "production"],
        "tobacco":   ["manufacturing", "production"],
    }

    categories: List[str] = []
    for token, mapped in token_map.items():
        if token in key:
            categories.extend(mapped)

    if categories:
        return _dedupe_keep_order([c for c in categories if c in PL_CATEGORIES])

    # Unknown industry — return empty rather than guessing IT as default.
    # IT was the wrong default for non-IT industries like manufacturing sub-types.
    logger.debug("Ontology translator fallback used for industry_key=%s", industry_key)
    if "manufactur" in key or "metal" in key:
        return ["manufacturing", "production"]
    return []


# DB alias expansion: PredictLeads writes some categories with slightly
# different names than our internal PL_CATEGORIES set. Expand each mapped
# category to include its DB-side synonyms so `overlaps("categories", ...)`
# actually matches rows in jobs.categories. Verified live 2026-04-14 against
# `SELECT DISTINCT unnest(categories) FROM jobs`.
_DB_CATEGORY_ALIASES: Dict[str, List[str]] = {
    "it": ["it", "information_technology"],
    "data_science": ["data_science", "data_analysis"],
    "healthcare": ["healthcare", "healthcare_services"],
    "medical": ["medical", "healthcare_services"],
    "food_service": ["food_service", "food"],
    # direct matches stay as-is (software_development, engineering, finance,
    # marketing, sales, etc. -- already present in DB)
}


def _expand_db_aliases(cats: List[str]) -> List[str]:
    expanded: List[str] = []
    seen: Set[str] = set()
    for c in cats:
        for alias in _DB_CATEGORY_ALIASES.get(c, [c]):
            if alias not in seen:
                seen.add(alias)
                expanded.append(alias)
    return expanded


def translate_industry_to_categories(industry_key: str) -> List[str]:
    """
    Translate ontology industry key -> PredictLeads category list for jobs query.

    Example:
      information_technology -> ['software_development', 'engineering', 'it',
                                 'information_technology', 'data_science',
                                 'data_analysis']
    """
    key = _norm_key(industry_key)
    mapped = INDUSTRY_TO_CATEGORIES.get(key)
    if mapped:
        filtered = [c for c in mapped if c in PL_CATEGORIES]
        return _expand_db_aliases(_dedupe_keep_order(filtered))
    return _expand_db_aliases(_industry_fallback(key))


def translate_categories_to_industry(categories: List[str]) -> str:
    """
    Reverse translate PredictLeads categories -> ontology industry key.
    Used by graph ranking runtime enrichment.
    """
    if not categories:
        return "information_technology"

    # Majority vote by mapped industry
    counts: Dict[str, int] = {}
    for raw in categories:
        cat = _norm_key(raw)
        industry = CATEGORY_TO_INDUSTRY.get(cat)
        if industry:
            counts[industry] = counts.get(industry, 0) + 1

    if counts:
        return max(counts.items(), key=lambda kv: kv[1])[0]

    # Fallback when categories are unknown/new
    return "information_technology"


def _profession_fallback(profession_key: str) -> List[str]:
    key = _norm_key(profession_key)
    if any(t in key for t in ("full_stack", "fullstack", "frontend", "web_dev", "backend", "mobile_dev", "ios", "android")):
        return ["15-1252", "15-1254"]
    if any(t in key for t in ("devops", "sre", "site_reliability", "platform_eng", "cloud_eng")):
        return ["15-1244"]
    if any(t in key for t in ("data_eng", "machine_learn", "ml_eng", "ai_eng")):
        return ["15-2051"]
    if any(t in key for t in ("software", "developer", "engineer")):
        return ["15-1252", "15-1253", "15-1254"]
    if "data" in key:
        return ["15-2051"]
    if any(t in key for t in ("finance", "account")):
        return ["13-2051", "13-2011"]
    if "marketing" in key:
        return ["11-2021"]
    return []


def translate_profession_to_onet(profession_key: str) -> List[str]:
    """
    Translate ontology profession key -> O*NET family prefixes for jobs.onet_family.
    """
    key = _norm_key(profession_key)
    mapped = PROFESSION_TO_ONET.get(key)
    if mapped:
        return _dedupe_keep_order(mapped)
    return _profession_fallback(key)


def translate_onet_to_profession(onet_code: str) -> str:
    """
    Reverse translate O*NET code/family -> ontology profession key.

    Accepts:
      - 15-1252.00
      - 15-1252
    """
    raw = (onet_code or "").strip()
    if not raw:
        return "software_developers"

    family = raw.split(".")[0]
    if family in ONET_TO_PROFESSION:
        return ONET_TO_PROFESSION[family]

    # Prefix heuristic for unknown variants
    if family.startswith("15-12"):
        return "software_developers"
    if family.startswith("15-20"):
        return "data_scientists"
    if family.startswith("13-20"):
        return "financial_analysts"
    return "software_developers"


# Profession key -> PredictLeads job categories for category-alignment scoring (Sprint 3b Story 2).
PROFESSION_TO_PL_CATEGORIES: Dict[str, List[str]] = {
    "software_developers": ["software_development", "engineering", "it", "data_science"],
    "data_scientists": ["data_science", "it", "software_development"],
    "data_analysts": ["data_science", "it", "finance"],
    "financial_analysts": ["finance", "accounting"],
    "accountants": ["accounting", "finance"],
    "marketing_managers": ["marketing", "advertising"],
    "sales_representatives": ["sales", "retail"],
    "product_managers": ["software_development", "marketing", "engineering"],
    "project_managers": ["engineering", "construction", "it"],
    "ux_designers": ["software_development", "media", "advertising"],
    "nurses": ["healthcare", "medical"],
    "physicians": ["medical", "healthcare"],
    "mechanical_engineers": ["engineering", "manufacturing"],
    "civil_engineers": ["engineering", "construction"],
    "electrical_engineers": ["engineering", "manufacturing"],
    "lawyers": ["legal"],
    "teachers": ["education", "training"],
}


def translate_profession_to_pl_categories(profession_key: str) -> List[str]:
    """
    Map ontology profession key -> PredictLeads categories for overlap with jobs.categories.

    Sprint 3b Story 2 (Apply Now composite): category_alignment uses this + target industry.
    """
    key = _norm_key(profession_key)
    mapped = PROFESSION_TO_PL_CATEGORIES.get(key)
    if mapped:
        return _dedupe_keep_order([c for c in mapped if c in PL_CATEGORIES])
    # Fallback: infer from O*NET families (same rough domain)
    onet = translate_profession_to_onet(key)
    if any(o.startswith("15-12") for o in onet):
        return _dedupe_keep_order(["software_development", "engineering", "it"])
    if any(o.startswith("15-20") for o in onet):
        return _dedupe_keep_order(["data_science", "it"])
    if any(o.startswith("13-20") or o.startswith("13-201") for o in onet):
        return _dedupe_keep_order(["finance", "accounting"])
    return _dedupe_keep_order(["software_development", "engineering", "it"])


def translate_user_industry_phrase_to_categories(phrase: Optional[str]) -> List[str]:
    """
    Best-effort: user-facing industry string -> PL categories via ontology industry key.
    """
    if not phrase or not str(phrase).strip():
        return []
    try:
        from core.ontology_cache import get_ontology_cache

        cache = get_ontology_cache()
        _, meta = cache.normalize_term(str(phrase).strip(), "industry")
        key = meta.get("key") or _norm_key(str(phrase))
        return translate_industry_to_categories(str(key))
    except (ImportError, AttributeError, RuntimeError, ValueError, TypeError, KeyError):
        # TD1-2: Avoid blind exception handling; phrase→categories is best-effort and should degrade on expected dependency/shape errors.
        logger.debug("Industry phrase→categories fallback for %r", phrase)
        return translate_industry_to_categories(_norm_key(str(phrase)))

