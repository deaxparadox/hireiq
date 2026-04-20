"""
Ontology Runtime Translator (Sprint 2b Story 3; Sprint 3b Story 1 alignment)

Bridges ontology concepts (industry/profession keys) to PredictLeads-native
search fields (jobs.categories, jobs.onet_code / jobs.onet_family) at runtime.

Sprint 3b Story 1 (Apply Now): use ``translate_profession_to_onet`` and
``translate_industry_to_categories`` when building open-job queries — no derived DB columns.

Important:
- This module does NOT write derived fields to the database.
- It translates concepts at query/ranking time only.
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

# Direct lookup table: LinkedIn industry string -> ontology industry key.
# Covers all 241 distinct LinkedIn industry values observed in the companies table.
# This is the fastest path — no ontology cache or suffix stripping needed.
LINKEDIN_TO_INDUSTRY_KEY: Dict[str, str] = {
    "Farming": "agriculture_forestry_fishing",
    "Ranching": "agriculture_forestry_fishing",
    "Horticulture": "agriculture_forestry_fishing",
    "Animal Feed Manufacturing": "agriculture_forestry_fishing",
    "Dairy Product Manufacturing": "agriculture_forestry_fishing",
    "Mining": "mining_quarrying_oil_gas",
    "Oil, Gas, and Mining": "mining_quarrying_oil_gas",
    "Oil and Gas": "mining_quarrying_oil_gas",
    "Utilities": "utilities",
    "Construction": "construction",
    "Building Construction": "construction",
    "Building Materials": "construction",
    "Highway, Street, and Bridge Construction": "construction",
    "Civil Engineering": "construction",
    "Manufacturing": "manufacturing",
    "Apparel Manufacturing": "manufacturing",
    "Appliances, Electrical, and Electronics Manufacturing": "manufacturing",
    "Audio and Video Equipment Manufacturing": "manufacturing",
    "Automation Machinery Manufacturing": "manufacturing",
    "Beverage Manufacturing": "manufacturing",
    "Chemical Manufacturing": "manufacturing",
    "Computers and Electronics Manufacturing": "manufacturing",
    "Defense and Space Manufacturing": "manufacturing",
    "Electrical Equipment Manufacturing": "manufacturing",
    "Fabricated Metal Products": "manufacturing",
    "Food and Beverage Manufacturing": "manufacturing",
    "Furniture and Home Furnishings Manufacturing": "manufacturing",
    "Glass Product Manufacturing": "manufacturing",
    "Glass, Ceramics and Concrete Manufacturing": "manufacturing",
    "Industrial Automation": "manufacturing",
    "Industrial Machinery Manufacturing": "manufacturing",
    "Machinery Manufacturing": "manufacturing",
    "Medical Equipment Manufacturing": "manufacturing",
    "Metal Treatments": "manufacturing",
    "Motor Vehicle Manufacturing": "manufacturing",
    "Motor Vehicle Parts Manufacturing": "manufacturing",
    "Nanotechnology Research": "manufacturing",
    "Packaging & Containers": "manufacturing",
    "Packaging and Containers Manufacturing": "manufacturing",
    "Paint, Coating, and Adhesive Manufacturing": "manufacturing",
    "Paper & Forest Products": "manufacturing",
    "Paper and Forest Product Manufacturing": "manufacturing",
    "Personal Care Product Manufacturing": "manufacturing",
    "Pharmaceutical Manufacturing": "manufacturing",
    "Plastics Manufacturing": "manufacturing",
    "Primary Metal Manufacturing": "manufacturing",
    "Renewable Energy Equipment Manufacturing": "manufacturing",
    "Renewable Energy Semiconductor Manufacturing": "manufacturing",
    "Semiconductor Manufacturing": "manufacturing",
    "Shipbuilding": "manufacturing",
    "Sporting Goods Manufacturing": "manufacturing",
    "Textile Manufacturing": "manufacturing",
    "Transportation Equipment Manufacturing": "manufacturing",
    "Commercial and Service Industry Machinery Manufacturing": "manufacturing",
    "Commercial and Industrial Machinery Maintenance": "manufacturing",
    "Wholesale": "wholesale_trade",
    "Wholesale Appliances, Electrical, and Electronics": "wholesale_trade",
    "Wholesale Building Materials": "wholesale_trade",
    "Wholesale Import and Export": "wholesale_trade",
    "Wholesale Metals and Minerals": "wholesale_trade",
    "Wholesale Motor Vehicles and Parts": "wholesale_trade",
    "Consumer Goods": "wholesale_trade",
    "Import & Export": "wholesale_trade",
    "Retail": "retail_trade",
    "Retail Apparel and Fashion": "retail_trade",
    "Retail Appliances, Electrical, and Electronic Equipment": "retail_trade",
    "Retail Art Supplies": "retail_trade",
    "Retail Groceries": "retail_trade",
    "Retail Health and Personal Care Products": "retail_trade",
    "Retail Luxury Goods and Jewelry": "retail_trade",
    "Retail Motor Vehicles": "retail_trade",
    "Retail Office Equipment": "retail_trade",
    "Retail Pharmacies": "retail_trade",
    "Consumer Electronics": "retail_trade",
    "Freight and Package Transportation": "transportation_warehousing",
    "Ground Passenger Transportation": "transportation_warehousing",
    "Maritime Transportation": "transportation_warehousing",
    "Maritime": "transportation_warehousing",
    "Rail Transportation": "transportation_warehousing",
    "Truck Transportation": "transportation_warehousing",
    "Urban Transit Services": "transportation_warehousing",
    "Transportation, Logistics, Supply Chain and Storage": "transportation_warehousing",
    "Transportation/Trucking/Railroad": "transportation_warehousing",
    "Transportation Programs": "transportation_warehousing",
    "Warehousing and Storage": "transportation_warehousing",
    "Shuttles and Special Needs Transportation Services": "transportation_warehousing",
    "Taxi and Limousine Services": "transportation_warehousing",
    "IT Services and IT Consulting": "information",
    "Information Services": "information",
    "Information Technology & Services": "information",
    "Software Development": "information",
    "Technology, Information and Internet": "information",
    "Technology, Information and Media": "information",
    "Business Intelligence Platforms": "information",
    "Computer and Network Security": "cybersec",
    "Computer Games": "information",
    "Internet Marketplace Platforms": "information",
    "Online Audio and Video Media": "information",
    "Social Networking Platforms": "information",
    "Telecommunications": "information",
    "Book and Periodical Publishing": "information",
    "Newspaper Publishing": "information",
    "Movies, Videos, and Sound": "information",
    "Broadcast Media Production and Distribution": "information",
    "Accounting": "finance_insurance",
    "Banking": "finance_insurance",
    "Capital Markets": "finance_insurance",
    "Financial Services": "finance_insurance",
    "Insurance": "finance_insurance",
    "Investment Management": "finance_insurance",
    "Real Estate": "real_estate",
    "Leasing Non-residential Real Estate": "real_estate",
    "Leasing Residential Real Estate": "real_estate",
    "Business Consulting and Services": "professional_services",
    "Engineering Services": "professional_services",
    "Architecture and Planning": "professional_services",
    "Design": "professional_services",
    "Design Services": "professional_services",
    "Graphic Design": "professional_services",
    "Law Practice": "professional_services",
    "Legal Services": "professional_services",
    "Market Research": "data_analytics",
    "Marketing Services": "professional_services",
    "Advertising Services": "professional_services",
    "Professional Services": "professional_services",
    "Professional Training and Coaching": "professional_services",
    "Public Relations and Communications Services": "professional_services",
    "Research": "professional_services",
    "Research Services": "professional_services",
    "Strategic Management Services": "professional_services",
    "Translation and Localization": "professional_services",
    "Outsourcing and Offshoring Consulting": "professional_services",
    "Outsourcing/Offshoring": "professional_services",
    "Mechanical Or Industrial Engineering": "professional_services",
    "Veterinary Services": "professional_services",
    "Events Services": "professional_services",
    "Holding Companies": "management_companies",
    "Executive Offices": "management_companies",
    "Administrative and Support Services": "administrative_support",
    "Consumer Services": "administrative_support",
    "Facilities Services": "administrative_support",
    "Human Resources": "administrative_support",
    "Human Resources Services": "administrative_support",
    "Staffing and Recruiting": "administrative_support",
    "Security Guards and Patrol Services": "administrative_support",
    "Security and Investigations": "professional_services",
    "Landscaping Services": "administrative_support",
    "Laundry and Drycleaning Services": "administrative_support",
    "Commercial and Industrial Equipment Rental": "administrative_support",
    "Waste Collection": "administrative_support",
    "Waste Treatment and Disposal": "administrative_support",
    "Vehicle Repair and Maintenance": "administrative_support",
    "Printing Services": "administrative_support",
    "Education": "educational_services",
    "Education Administration Programs": "educational_services",
    "Education Management": "educational_services",
    "E-Learning Providers": "educational_services",
    "E-learning": "educational_services",
    "Higher Education": "educational_services",
    "Language Schools": "educational_services",
    "Libraries": "educational_services",
    "Primary and Secondary Education": "educational_services",
    "Biotechnology": "healthcare_social",
    "Biotechnology Research": "healthcare_social",
    "Dentists": "healthcare_social",
    "Health and Human Services": "healthcare_social",
    "Health, Wellness & Fitness": "healthcare_social",
    "Home Health Care Services": "healthcare_social",
    "Hospitals and Health Care": "healthcare_social",
    "Medical Device": "healthcare_social",
    "Medical Practices": "healthcare_social",
    "Medical and Diagnostic Laboratories": "healthcare_social",
    "Mental Health Care": "healthcare_social",
    "Nursing Homes and Residential Care Facilities": "healthcare_social",
    "Alternative Medicine": "healthcare_social",
    "Individual and Family Services": "healthcare_social",
    "Services for the Elderly and Disabled": "healthcare_social",
    "Child Day Care Services": "healthcare_social",
    "Wellness and Fitness Services": "healthcare_social",
    "Public Health": "healthcare_social",
    "Arts & Crafts": "arts_entertainment",
    "Entertainment": "arts_entertainment",
    "Entertainment Providers": "arts_entertainment",
    "Fine Art": "arts_entertainment",
    "Museums": "arts_entertainment",
    "Museums, Historical Sites, and Zoos": "arts_entertainment",
    "Music": "arts_entertainment",
    "Musicians": "arts_entertainment",
    "Performing Arts": "arts_entertainment",
    "Performing Arts and Spectator Sports": "arts_entertainment",
    "Spectator Sports": "arts_entertainment",
    "Gambling Facilities and Casinos": "arts_entertainment",
    "Amusement Parks and Arcades": "arts_entertainment",
    "Recreational Facilities": "arts_entertainment",
    "Sporting Goods": "arts_entertainment",
    "Sports Teams and Clubs": "arts_entertainment",
    "Artists and Writers": "arts_entertainment",
    "Media Production": "arts_entertainment",
    "Hospitality": "accommodation_food",
    "Caterers": "accommodation_food",
    "Food & Beverages": "accommodation_food",
    "Food Production": "accommodation_food",
    "Food and Beverage Services": "accommodation_food",
    "Restaurants": "accommodation_food",
    "Leisure, Travel & Tourism": "accommodation_food",
    "Travel Arrangements": "accommodation_food",
    "Death Care Services": "other_services",
    "Personal Care Services": "other_services",
    "Government Administration": "public_administration",
    "Government Relations": "public_administration",
    "Government Relations Services": "public_administration",
    "Administration of Justice": "public_administration",
    "Air, Water, and Waste Program Management": "public_administration",
    "Fire Protection": "public_administration",
    "International Affairs": "public_administration",
    "International Trade and Development": "professional_services",
    "Military and International Affairs": "public_administration",
    "Public Policy": "public_administration",
    "Public Policy Offices": "public_administration",
    "Public Safety": "public_administration",
    "Civic and Social Organizations": "nonprofit_social",
    "Community Development and Urban Planning": "nonprofit_social",
    "Community Services": "nonprofit_social",
    "Fundraising": "nonprofit_social",
    "Non-profit Organization Management": "nonprofit_social",
    "Non-profit Organizations": "nonprofit_social",
    "Philanthropic Fundraising Services": "nonprofit_social",
    "Philanthropy": "nonprofit_social",
    "Political Organizations": "public_administration",
    "Think Tanks": "professional_services",
    "Religious Institutions": "religious_cultural",
    "Renewable Energy Power Generation": "energy_oil_gas",
    "Renewables & Environment": "energy_oil_gas",
    "Services for Renewable Energy": "energy_oil_gas",
    "Environmental Services": "energy_oil_gas",
    "Apparel & Fashion": "fashion_luxury",
    "Airlines and Aviation": "transportation_warehousing",
    "Aviation & Aerospace": "manufacturing",
    "Veterinary": "agriculture_forestry_fishing",
    "Package/Freight Delivery": "transportation_warehousing",
    "Nanotechnology": "manufacturing",
    "Legislative Offices": "public_administration",
    "Law Enforcement": "public_administration",
    "Judiciary": "public_administration",
    "Fisheries": "agriculture_forestry_fishing",
    "Emergency Services": "public_administration",
}

# Reverse index: ontology key → list of LinkedIn labels (for DB ILIKE matching).
# Built automatically from LINKEDIN_TO_INDUSTRY_KEY at module load time.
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
    except Exception as e:
        # Graceful degradation: if resolver fails, continue to fallbacks
        logger.debug("Industry resolver failed for '%s': %s", linkedin_industry, e)

    try:
        from core.ontology_cache import get_ontology_cache
        cache = get_ontology_cache()
        if not cache or not cache.is_loaded():
            return _resolve_industry_key_fallback(linkedin_industry)
    except Exception:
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
        except Exception as e:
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
        "finance": ["finance", "accounting"],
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
    }

    categories: List[str] = []
    for token, mapped in token_map.items():
        if token in key:
            categories.extend(mapped)

    if categories:
        return _dedupe_keep_order([c for c in categories if c in PL_CATEGORIES])

    # Safe default keeps search broad but not empty.
    logger.debug("Ontology translator fallback used for industry_key=%s", industry_key)
    return ["software_development", "engineering", "it"]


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
        _, meta = cache.normalize_term(str(phrase).strip(), "industries")
        key = meta.get("key") or _norm_key(str(phrase))
        return translate_industry_to_categories(str(key))
    except (ImportError, AttributeError, RuntimeError, ValueError, TypeError, KeyError):
        # TD1-2: Avoid blind exception handling; phrase→categories is best-effort and should degrade on expected dependency/shape errors.
        logger.debug("Industry phrase→categories fallback for %r", phrase)
        return translate_industry_to_categories(_norm_key(str(phrase)))

