"""
Constants for fact-based filtering.

All magic numbers and configuration values are defined here.
No hardcoded values in business logic.

Responsibility: Configuration only. No logic.
"""

from typing import Dict, Set, Tuple

# =============================================================================
# LEVEL FILTERING CONSTANTS
# =============================================================================

# Maximum distance between user level and job level to be considered compatible
# Example: Mid-level user can apply to Senior (distance=1) but not VP (distance=3)
MAX_LEVEL_DISTANCE: int = 2

# Ordered list of career levels from lowest to highest.
# Single source of truth — also imported by company_tiering_service.
# Distance is calculated as abs(index difference).
LEVEL_ORDER: Tuple[str, ...] = (
    "intern",
    "entry",
    "junior",
    "mid",
    "senior",
    "lead",
    "staff",
    "principal",
    "director",
    "vp",
    "c-level",
    "executive",
)

# Common aliases for level names
# Normalized to lowercase keys
LEVEL_ALIASES: Dict[str, str] = {
    # Intern variations
    "internship": "intern",
    "trainee": "intern",
    # Junior variations
    "jr": "junior",
    "junior level": "junior",
    "entry": "junior",
    "entry level": "junior",
    "entry-level": "junior",
    "associate": "junior",
    # Mid variations
    "mid level": "mid",
    "mid-level": "mid",
    "intermediate": "mid",
    "regular": "mid",
    # Senior variations
    "sr": "senior",
    "senior level": "senior",
    "senior-level": "senior",
    # Staff variations
    "staff engineer": "staff",
    "staff level": "staff",
    # Principal variations
    "principal engineer": "principal",
    "distinguished": "principal",
    "fellow": "principal",
    # Manager variations (between senior IC and director in career ladder)
    "manager": "director",
    "engineering manager": "director",
    "em": "director",
    # Director variations
    "engineering director": "director",
    "director of engineering": "director",
    "head of": "director",
    # VP variations
    "vice president": "vp",
    "vp of engineering": "vp",
    # C-level variations
    "cto": "c-level",
    "ceo": "c-level",
    "c-level": "c-level",
    "chief": "c-level",
}


# =============================================================================
# LANGUAGE FILTERING CONSTANTS
# =============================================================================

# Common language aliases
# Normalized to lowercase keys
LANGUAGE_ALIASES: Dict[str, str] = {
    # English variations
    "en": "english",
    "eng": "english",
    "en-us": "english",
    "en-gb": "english",
    "en-au": "english",
    # Dutch variations
    "nl": "dutch",
    "ned": "dutch",
    "netherlands": "dutch",
    "flemish": "dutch",
    # German variations
    "de": "german",
    "deu": "german",
    "deutsch": "german",
    # French variations
    "fr": "french",
    "fra": "french",
    "français": "french",
    # Spanish variations
    "es": "spanish",
    "spa": "spanish",
    "español": "spanish",
    "castellano": "spanish",
    # Italian variations
    "it": "italian",
    "ita": "italian",
    "italiano": "italian",
    # Portuguese variations
    "pt": "portuguese",
    "por": "portuguese",
    "português": "portuguese",
    "pt-br": "portuguese",
    # Chinese variations
    "zh": "chinese",
    "cn": "chinese",
    "mandarin": "chinese",
    "cantonese": "chinese",
    # Japanese variations
    "ja": "japanese",
    "jp": "japanese",
    "jpn": "japanese",
    # Korean variations
    "ko": "korean",
    "kor": "korean",
}

# Languages where speakers typically also know English
# If job requires one of these AND English, single-language English speakers may still fit
BILINGUAL_ASSUMPTION_LANGUAGES: Set[str] = {
    "dutch",  # Most Dutch speakers know English
    "swedish",
    "norwegian",
    "danish",
    "finnish",
}


# =============================================================================
# LOCATION / REMOTE FILTERING CONSTANTS
# =============================================================================

# Region to country mappings for remote job filtering
# All values lowercase for case-insensitive matching
REGION_COUNTRIES: Dict[str, Set[str]] = {
    "emea": {
        "netherlands",
        "germany",
        "uk",
        "united kingdom",
        "france",
        "spain",
        "italy",
        "belgium",
        "austria",
        "switzerland",
        "sweden",
        "norway",
        "denmark",
        "finland",
        "ireland",
        "portugal",
        "poland",
        "czech republic",
        "czechia",
        "hungary",
        "romania",
        "greece",
        "israel",
        "uae",
        "united arab emirates",
        "south africa",
        "egypt",
        "nigeria",
        "kenya",
    },
    "eu": {
        "netherlands",
        "germany",
        "france",
        "spain",
        "italy",
        "belgium",
        "austria",
        "sweden",
        "denmark",
        "finland",
        "ireland",
        "portugal",
        "poland",
        "czech republic",
        "czechia",
        "hungary",
        "romania",
        "greece",
        "croatia",
        "bulgaria",
        "slovakia",
        "slovenia",
        "lithuania",
        "latvia",
        "estonia",
        "luxembourg",
        "malta",
        "cyprus",
    },
    "apac": {
        "australia",
        "new zealand",
        "japan",
        "south korea",
        "korea",
        "singapore",
        "hong kong",
        "taiwan",
        "china",
        "india",
        "indonesia",
        "malaysia",
        "philippines",
        "thailand",
        "vietnam",
    },
    "americas": {
        "usa",
        "us",
        "united states",
        "canada",
        "mexico",
        "brazil",
        "argentina",
        "chile",
        "colombia",
        "peru",
    },
    "us": {
        "usa",
        "us",
        "united states",
    },
    "north america": {
        "usa",
        "us",
        "united states",
        "canada",
    },
}

# Work arrangement values that indicate onsite requirement
ONSITE_ARRANGEMENTS: Set[str] = {
    "onsite",
    "on-site",
    "on site",
    "in-office",
    "in office",
    "office",
}

# Work arrangement values that indicate remote is allowed
REMOTE_ARRANGEMENTS: Set[str] = {
    "remote",
    "fully remote",
    "100% remote",
    "work from home",
    "wfh",
}

# Work arrangement values that indicate hybrid
HYBRID_ARRANGEMENTS: Set[str] = {
    "hybrid",
    "flexible",
    "partial remote",
}


# =============================================================================
# FLAG MESSAGES (for UI display)
# =============================================================================

FLAG_MESSAGES: Dict[str, str] = {
    "language_unknown": "Language not specified — may require local language",
    "location_unknown": "Location not specified",
    "level_unknown": "Seniority level not specified",
    "remote_region_unclear": "Remote (region unclear)",
    "work_arrangement_unknown": "Work arrangement not specified",
    "salary_unknown": "Salary not listed",
}
