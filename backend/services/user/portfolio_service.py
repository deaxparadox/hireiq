# backend/services/user/portfolio_service.py

import logging
import re
import time
from collections import Counter
from typing import Dict, Any, List, Optional, Tuple

import httpx
from postgrest.exceptions import APIError as PostgrestAPIError

# ── Market view cache ─────────────────────────────────────────────────────────
# Keyed by profession_key. TTL = 60 min: market_view derives from the jobs table
# which PredictLeads syncs at most once per day — no staleness risk at 60 min.
_market_view_cache: Dict[str, Any] = {}
_MARKET_VIEW_TTL: float = 3600.0  # 60 minutes

from models.portfolio_schemas import (
    PersonaSummaryResponse,
    PersonaBlock,
    StrengthItem,
    GrowthEdge,
    InterviewProfile,
    InterviewProfileHint,
    RecruiterView,
    SkillGapItem,
    SkillPlan,
    TransferableStrength,
    CriticalGap,
    ProofGap,
    NextMove,
    CareerIntelligence,
    IndustryFit,
    TransferableIndustries,
    MarketViewItem,
    MarketView,
    PersonaMetadata,
    FIELD_DISPLAY_MAP,
)
from core.llm import llm
from config.dimension_templates import DIMENSION_TEMPLATES
from utils.pii import prepare_profile_for_llm

logger = logging.getLogger(__name__)


# ═══════════════════════════════════════════════════════════════════════════════
# MODULE-LEVEL CONSTANTS
# ═══════════════════════════════════════════════════════════════════════════════

# Certification name patterns to filter out of skill gaps
CERT_PATTERNS = frozenset({
    "certified", "certificate", "certification",
    "specialty", "associate", "professional exam",
})

# Static map: skill name → 1 sentence explaining why it matters
WHY_IT_MATTERS: Dict[str, str] = {
    "mlops": "Lets you take models from notebooks into reliable production pipelines.",
    "kubernetes": "Required for deploying and scaling ML services in production.",
    "docker": "Standard containerization for reproducible ML environments.",
    "spark": "Handles large-scale data processing for training pipelines.",
    "airflow": "Orchestrates complex ML workflows and scheduled retraining.",
    "terraform": "Enables infrastructure-as-code for repeatable ML deployments.",
    "sql": "Essential for data extraction and feature engineering.",
    "python": "The primary language for ML, data science, and automation.",
    "pytorch": "Leading deep learning framework for research and production.",
    "tensorflow": "Widely adopted deep learning framework with strong deployment tooling.",
    "aws": "Cloud infrastructure skills are expected for production ML roles.",
    "gcp": "Google Cloud ML tools are widely used in ML-first organizations.",
    "azure": "Enterprise ML deployments increasingly rely on Azure ML services.",
    "react": "The most popular frontend framework for building web applications.",
    "typescript": "Adds type safety to JavaScript for larger, more maintainable codebases.",
    "java": "A core language for backend services and enterprise applications.",
    "go": "Increasingly used for high-performance backend services and infrastructure.",
    "rust": "Growing demand for systems programming with memory safety guarantees.",
    "kafka": "Standard for real-time event streaming and data pipelines.",
    "redis": "In-memory data store used for caching and real-time features.",
    "elasticsearch": "Powers search and analytics across large datasets.",
    "graphql": "Modern API query language used in many frontend-backend architectures.",
    "ci/cd": "Continuous integration and deployment is expected in modern engineering.",
    "agile": "Agile methodology is standard for software team collaboration.",
    "scrum": "Common project management framework for engineering teams.",
    "figma": "The industry-standard tool for collaborative UI/UX design.",
    "tableau": "Leading business intelligence tool for data visualization.",
    "powerbi": "Microsoft's BI tool widely used in enterprise analytics.",
    "dbt": "The standard for analytics engineering and data transformation.",
    "snowflake": "Cloud data warehouse increasingly adopted for analytics workloads.",
    "pandas": "Core Python library for data manipulation and analysis.",
    "numpy": "Fundamental library for numerical computing in Python.",
    "scikit-learn": "Essential library for classical machine learning algorithms.",
    "opencv": "Standard library for computer vision tasks.",
    "nlp": "Natural language processing is a fast-growing ML specialization.",
    "deep learning": "Core competency for advanced ML roles in vision, NLP, and generative AI.",
    "reinforcement learning": "Specialized ML technique for decision-making and robotics.",
    "computer vision": "Growing specialization for visual AI applications.",
    "data engineering": "Builds the pipelines that feed ML models with clean data.",
    "feature engineering": "Critical skill for translating raw data into model-ready features.",
    "model deployment": "Bridges the gap between ML research and production value.",
    "a/b testing": "Essential for measuring the real-world impact of ML models.",
    "statistics": "Foundational for rigorous data analysis and model evaluation.",
    "linear algebra": "Mathematical foundation for understanding ML algorithms.",
    "distributed systems": "Required for building scalable data and ML infrastructure.",
}

# Static mapping: taxonomy node key → (display vertical name, demand hint)
INDUSTRY_VERTICAL_MAP: Dict[str, Tuple[str, str]] = {
    "machine_learning": ("Technology", "High demand globally"),
    "artificial_intelligence": ("Technology", "High demand globally"),
    "deep_learning": ("Technology", "High demand globally"),
    "dl": ("Technology", "High demand globally"),
    "information": ("Technology", "High demand globally"),
    "information_technology": ("Technology", "High demand globally"),
    "software": ("Technology", "High demand globally"),
    "finance_insurance": ("Finance & Insurance", "Strong demand, competitive"),
    "finance": ("Finance & Insurance", "Strong demand, competitive"),
    "banking": ("Finance & Insurance", "Strong demand, competitive"),
    "other_professional": ("Professional Services", "Steady demand"),
    "professional_services": ("Professional Services", "Steady demand"),
    "consulting": ("Professional Services", "Steady demand"),
    "health_care": ("Healthcare", "Growing demand, especially AI/ML"),
    "healthcare": ("Healthcare", "Growing demand, especially AI/ML"),
    "biotech": ("Healthcare & Biotech", "Growing demand"),
    "pharmaceutical": ("Healthcare & Biotech", "Growing demand"),
    "manufacturing": ("Manufacturing", "Growing demand for automation"),
    "mining_oil_gas": ("Energy & Oil/Gas", "Highly paid, cyclical"),
    "energy": ("Energy & Utilities", "Emerging demand for tech roles"),
    "utilities": ("Energy & Utilities", "Emerging demand for tech roles"),
    "transportation_warehousing": ("Logistics & Transportation", "Growing with automation"),
    "logistics": ("Logistics & Transportation", "Growing with automation"),
    "retail_trade": ("Retail & E-Commerce", "High demand for data roles"),
    "retail": ("Retail & E-Commerce", "High demand for data roles"),
    "ecommerce": ("Retail & E-Commerce", "High demand for data roles"),
    "e_commerce": ("Retail & E-Commerce", "High demand for data roles"),
    "education": ("Education & EdTech", "Growing demand for tech integration"),
    "edtech": ("Education & EdTech", "Growing demand for tech integration"),
    "government": ("Government & Public Sector", "Stable demand, security clearance valued"),
    "defense": ("Aerospace & Defense", "Niche but growing"),
    "aerospace": ("Aerospace & Defense", "Niche but growing"),
    "automotive": ("Automotive", "Growing demand for ML in autonomous systems"),
    "telecommunications": ("Telecommunications", "Steady demand"),
    "media": ("Media & Entertainment", "Creative tech demand growing"),
    "entertainment": ("Media & Entertainment", "Creative tech demand growing"),
    "gaming": ("Gaming", "Growing demand for ML and real-time systems"),
    "real_estate": ("Real Estate & PropTech", "Emerging tech adoption"),
    "agriculture": ("Agriculture & AgTech", "Emerging demand for data roles"),
    # Technology subcategories
    "computer_systems": ("Technology", "High demand globally"),
    "data_analytics": ("Technology", "High demand globally"),
    "data_processing": ("Technology", "High demand globally"),
    "data_science_consulting": ("Technology", "High demand globally"),
    "enterprise_software": ("Technology", "High demand globally"),
    "cybersecurity": ("Technology", "High demand globally"),
    "cloud_transformation": ("Technology", "High demand globally"),
    "internet_publishing": ("Technology", "High demand globally"),
    "computer_electronic": ("Technology", "High demand globally"),
    "nlp_language": ("Technology", "High demand globally"),
    "computer_vision": ("Technology", "High demand globally"),
    "big_data_platforms": ("Technology", "High demand globally"),
    "ai_automation": ("Technology", "High demand globally"),
    "digital_transformation": ("Technology", "High demand globally"),
    "b2b_saas": ("Technology", "High demand globally"),
    # Finance subcategories
    "fintech": ("Finance & Insurance", "Strong demand, competitive"),
    "investment_banking": ("Finance & Insurance", "Strong demand, competitive"),
    "asset_management": ("Finance & Insurance", "Strong demand, competitive"),
    "financial_analytics": ("Finance & Insurance", "Strong demand, competitive"),
    # Healthcare subcategories
    "healthcare_social": ("Healthcare", "Growing demand, especially AI/ML"),
    "digital_health": ("Healthcare & Biotech", "Growing demand"),
    "biotechnology": ("Healthcare & Biotech", "Growing demand"),
    # Professional Services subcategories
    "professional_scientific": ("Professional Services", "Steady demand"),
    "management_consulting": ("Professional Services", "Steady demand"),
    "professional_training": ("Professional Services", "Steady demand"),
    # Education subcategories
    "educational_services": ("Education & EdTech", "Growing demand for tech integration"),
    "colleges_universities": ("Education & EdTech", "Growing demand for tech integration"),
    "business_schools": ("Education & EdTech", "Growing demand for tech integration"),
    # Other
    "accommodation_food": ("Hospitality & Tourism", "Growing with tech adoption"),
    "public_administration": ("Government & Public Sector", "Stable demand"),
    "wholesale_trade": ("Wholesale & Distribution", "Steady demand"),
}

# STEM boost industries for candidates with engineering education + ML skills
STEM_BOOST_INDUSTRIES: List[Tuple[str, str, str]] = [
    ("Energy & Oil/Gas", "Strong fit for STEM graduates with ML skills", "Highly paid, cyclical"),
    ("Automotive", "Growing demand for ML in autonomous systems", "Emerging demand"),
    ("Aerospace & Defense", "ML applications in simulation and analytics", "Niche but growing"),
    ("Manufacturing", "Industry 4.0 drives demand for ML engineers", "Growing demand for automation"),
    ("Healthcare & Biotech", "ML applications in diagnostics and drug discovery", "Growing demand"),
]

# Role family → generic interview tips (when no assessment is available)
ROLE_FAMILY_HINTS: Dict[str, List[str]] = {
    "engineering": [
        "Practice explaining 2-3 projects using problem \u2192 approach \u2192 impact.",
        "Prepare to discuss a system design decision and its trade-offs.",
    ],
    "data_ml": [
        "Practice explaining 2-3 projects using problem \u2192 approach \u2192 impact.",
        "Be ready to discuss how you evaluate model performance in production.",
    ],
    "product": [
        "Prepare a story about a product decision you influenced with data.",
        "Practice explaining how you prioritize features across stakeholders.",
    ],
    "design": [
        "Walk through your design process for a real project you shipped.",
        "Practice explaining how you handle feedback and iterate on designs.",
    ],
    "default": [
        "Practice explaining 2-3 projects using problem \u2192 approach \u2192 impact.",
        "Prepare a 2-minute career story that explains your transitions logically.",
    ],
}


# ─── Market view constants ───────────────────────────────────────────────────
MARKET_VIEW_MAX_INDUSTRIES: int = 5

OPPORTUNITY_SORT_ORDER: Dict[str, int] = {
    "sweet_spot": 0,
    "high_leverage": 1,
    "niche": 2,
    "hot_crowded": 3,
    "competitive": 4,
    "no_data": 5,
}

# Sprint 3c Story 4 — seniority tags (machine) and recruiter-style labels (human)
_EXPERIENCE_TAG_RANK: Dict[str, int] = {
    "early_career": 1,
    "mid_level": 2,
    "senior_ic": 3,
    "manager": 4,
    "director": 5,
    "vp": 6,
    "c_level": 7,
}

_EXPERIENCE_TAG_HUMAN: Dict[str, str] = {
    "early_career": "Early-career professional building core craft and delivery habits.",
    "mid_level": "Mid-level practitioner who owns substantial scope independently.",
    "senior_ic": "Senior individual contributor with deep execution ownership and technical judgment.",
    "manager": "People-leading manager balancing team outcomes with hands-on technical context.",
    "director": "Director-level leader accountable for multi-team or function-wide results.",
    "vp": "VP-level executive shaping strategy and investment for a major function.",
    "c_level": "C-suite leader accountable for company-wide direction and outcomes.",
}

# Narrative hints for work-experience descriptions (team / org scale)
_TEAM_SIZE_RE = re.compile(
    r"(?:team|org|organization|engineering group|group)\s+of\s+(\d+)\b|"
    r"(\d+)\s*[-–]\s*person\s+(?:team|engineering\s+team)|"
    r"led\s+(?:a\s+)?(?:team\s+of\s+)?(\d+)\b|"
    r"managed\s+(?:a\s+)?(?:team\s+of\s+)?(\d+)\b",
    re.IGNORECASE,
)


def _experience_tag_from_title(title: str) -> Optional[str]:
    """Map a single job title to the coarsest seniority tag it implies."""
    if not title or not str(title).strip():
        return None
    t = str(title).lower().strip()
    if any(
        k in t
        for k in (
            "chief executive",
            "chief technology",
            "chief information",
            "chief product",
            "chief financial",
            "chief operating",
            " cto",
            " ceo",
            " cfo",
            " coo",
            " cpdo",
        )
    ) or t.startswith("cto") or t.startswith("ceo"):
        return "c_level"
    if "vice president" in t or "vp," in t or t.startswith("vp ") or " svp" in t or " evp" in t:
        return "vp"
    if "director" in t and "director of photography" not in t:
        return "director"
    if any(
        k in t
        for k in (
            " manager",
            "manager,",
            "head of ",
            "people manager",
            "engineering manager",
            "product lead",
            "team lead",
        )
    ) or t.endswith(" manager"):
        if "product manager" in t and "group" not in t and "engineering" not in t:
            return "mid_level"
        return "manager"
    if any(
        k in t
        for k in (
            "senior ",
            "staff ",
            "principal ",
            " distinguished ",
            "lead engineer",
            "tech lead",
            "technical lead",
            "architect",
        )
    ):
        return "senior_ic"
    if any(k in t for k in ("junior ", " intern", "graduate ", "entry level", "associate ", " apprentice")):
        return "early_career"
    if "engineer" in t or "developer" in t or "analyst" in t or "designer" in t or "consultant" in t:
        return "mid_level"
    return None


def _parse_year(y: Any) -> Optional[int]:
    if y is None:
        return None
    if isinstance(y, int):
        return y if 1950 < y < 2100 else None
    s = str(y).strip()
    if not s or s.lower() in ("present", "current", "now"):
        return None
    m = re.search(r"(20\d{2}|19\d{2})", s)
    if m:
        try:
            v = int(m.group(1))
            return v if 1950 < v < 2100 else None
        except ValueError:
            return None
    return None


def _infer_years_from_work(work_exp: Any) -> Optional[float]:
    """Approximate total years in work history from start/end years when present."""
    if not work_exp or not isinstance(work_exp, list):
        return None
    total = 0.0
    for entry in work_exp[:8]:
        if not isinstance(entry, dict):
            continue
        sy = _parse_year(entry.get("startYear") or entry.get("start_year") or entry.get("from"))
        ey = _parse_year(entry.get("endYear") or entry.get("end_year") or entry.get("to"))
        if sy:
            end_y = ey if ey else 2026
            span = max(0.0, float(end_y - sy))
            if span > 0:
                total += min(span, 40.0)
    return total if total > 0 else None


def _tag_from_years(years: float) -> Optional[str]:
    if years < 1.5:
        return "early_career"
    if years < 5:
        return "mid_level"
    if years < 10:
        return "senior_ic"
    return "senior_ic"


def _max_tag(a: Optional[str], b: Optional[str]) -> Optional[str]:
    if not a:
        return b
    if not b:
        return a
    ra = _EXPERIENCE_TAG_RANK.get(a, 0)
    rb = _EXPERIENCE_TAG_RANK.get(b, 0)
    return a if ra >= rb else b


def _infer_experience_level(
    profile_data: Dict[str, Any],
    assessment_data: Optional[Dict[str, Any]] = None,
) -> Tuple[Optional[str], Optional[str]]:
    """Derive (human_readable, machine_tag) from titles, tenure, and light assessment signal. No LLM."""
    tag: Optional[str] = None
    work = profile_data.get("resume_work_experience")
    if isinstance(work, list):
        for entry in work:
            if not isinstance(entry, dict):
                continue
            title = entry.get("title") or entry.get("role") or ""
            tag = _max_tag(tag, _experience_tag_from_title(str(title)))

    years_prof = profile_data.get("years_experience")
    try:
        if years_prof is not None and str(years_prof).strip():
            ys = re.sub(r"[^\d.]", "", str(years_prof).replace(",", "."))
            if ys:
                yf = float(ys)
                if yf > 0:
                    tag = _max_tag(tag, _tag_from_years(yf))
    except (TypeError, ValueError):
        pass

    inferred_years = _infer_years_from_work(work)
    if inferred_years is not None:
        tag = _max_tag(tag, _tag_from_years(inferred_years))

    if assessment_data:
        td = assessment_data.get("technical_depth")
        ec = assessment_data.get("experience_consistency")
        try:
            td_f = float(td) if td is not None else None
            ec_f = float(ec) if ec is not None else None
        except (TypeError, ValueError):
            td_f = ec_f = None
        if (
            tag == "mid_level"
            and td_f is not None
            and ec_f is not None
            and td_f >= 0.78
            and ec_f >= 0.72
        ):
            tag = "senior_ic"

    if tag is None:
        return None, None
    human = _EXPERIENCE_TAG_HUMAN.get(tag)
    return human, tag


def _skill_category_display(cache: Any, cat_key: str) -> str:
    """Friendly category label from ontology skills.json."""
    try:
        cat = cache.skills.get("categories", {}).get(cat_key, {})
        name = cat.get("canonical_name")
        if name:
            return str(name)
    except (AttributeError, RuntimeError, ValueError, TypeError, KeyError):
        # TD1-2: Avoid blind exception handling; ontology lookup can fail for expected shape/runtime issues.
        # This is a deterministic ontology lookup; log and fall back to a
        # safe string transformation instead of swallowing errors silently.
        logger.exception("portfolio_service: skill category lookup failed for %r", cat_key)
    return cat_key.replace("_", " ").title()


def _build_skills_identity(profile_data: Dict[str, Any]) -> Optional[str]:
    """One-sentence archetype from resume skills clustered via ontology. No LLM."""
    skills = _sanitize_skills(profile_data.get("resume_skills"))
    if not skills:
        return None
    try:
        from core.ontology_cache import get_ontology_cache

        cache = get_ontology_cache()
    except (ImportError, AttributeError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; ontology cache init may fail and should not break persona generation.
        # Avoid breaking persona generation when ontology cache init fails.
        logger.exception("portfolio_service: failed to load ontology cache for skills identity: %s", e)
        cache = None

    if not cache:
        sample = ", ".join(skills[:4])
        return f"Hands-on professional with strengths across {sample}." if sample else None

    cat_counts: Counter = Counter()
    for s in skills:
        hit = cache.lookup_term(str(s).strip(), "skill")
        if hit and hit.get("category"):
            cat_counts[str(hit["category"])] += 1

    if not cat_counts:
        sample = ", ".join(skills[:4])
        return f"Hands-on professional with strengths across {sample}."

    target = str(profile_data.get("target_role", "")).strip()

    top = [(k, n) for k, n in cat_counts.most_common(3) if k != "generated"]
    if not top:
        sample = ", ".join(skills[:4])
        if target:
            return f"{target} professional with strengths across {sample}."
        return f"Hands-on professional with strengths across {sample}."
    top = top[:2]

    first_k, first_n = top[0]
    name0 = _skill_category_display(cache, first_k)

    if len(top) < 2 or top[1][1] < 2:
        if target:
            return f"{target} professional with strength in {name0}."
        return f"Professional with strength in {name0}."

    name1 = _skill_category_display(cache, top[1][0])
    if target:
        return f"{target} leader blending {name0} with {name1}."
    return f"Professional combining {name0} depth with {name1} expertise."


def _detect_career_transition(current_role: Optional[str], target_role: Optional[str]) -> Optional[str]:
    """Detect if the candidate is making a lateral move or a career pivot.

    Returns 'lateral', 'pivot', or None (insufficient data).
    """
    if not current_role or not target_role:
        return None

    import re
    from core.ontology_cache import get_ontology_cache

    prefix_re = re.compile(
        r"^(Sr\.?|Senior|Lead|Junior|Principal|Staff|Chief|Head\s+of|VP\s+of|Director\s+of)\s+",
        re.IGNORECASE,
    )

    stripped_current = prefix_re.sub("", current_role).strip()
    stripped_target = prefix_re.sub("", target_role).strip()

    try:
        cache = get_ontology_cache()
    except (ImportError, AttributeError, RuntimeError, ValueError, TypeError, KeyError):
        return None

    current_hit = cache.lookup_term(stripped_current, "profession")
    target_hit = cache.lookup_term(stripped_target, "profession")

    current_key = current_hit.get("key") if current_hit else None
    target_key = target_hit.get("key") if target_hit else None

    if not current_key and not target_key:
        return None
    if not current_key or not target_key:
        return "pivot"
    return "lateral" if current_key == target_key else "pivot"


def _collect_certification_snippets(profile_data: Dict[str, Any]) -> List[str]:
    """Pull likely certification lines from quantified achievements."""
    qa = profile_data.get("quantified_achievements")
    if not qa or not isinstance(qa, list):
        return []
    out: List[str] = []
    for a in qa:
        s = (a.get("text") or "").strip() if isinstance(a, dict) else str(a).strip()
        if not s:
            continue
        low = s.lower()
        if _is_certification(s) or any(
            k in low
            for k in (
                "certified",
                "certification",
                " aws ",
                "pmp",
                "scrum master",
                "cpa",
                "cfa",
            )
        ):
            out.append(s[:160])
        if len(out) >= 5:
            break
    return out


# ═══════════════════════════════════════════════════════════════════════════════
# PURE HELPERS (no I/O, no LLM, no DB)
# ═══════════════════════════════════════════════════════════════════════════════

def _build_headline(
    current_role: Optional[str],
    target_role: Optional[str],
    target_industry: Optional[str],
) -> str:
    """Build LinkedIn-style headline from profile fields. Pure function."""
    parts: list[str] = []
    if current_role:
        parts.append(current_role)
    if target_role and target_role != current_role:
        parts.append(f"Targeting {target_role}")
    if target_industry:
        parts.append(target_industry)
    if parts:
        return " | ".join(parts)
    return "Career explorer"


def _build_interview_profile(
    scores: Dict[str, Any],
) -> Optional[InterviewProfile]:
    """Build InterviewProfile from assessment scores. Pure function.

    Returns None if fewer than 2 dimensions have valid float values,
    or if no dimension scores >= 0.7 (nothing meaningful to show).
    """
    # Collect (dimension, score) pairs present in BOTH the assessment row AND templates
    valid_dims: List[Tuple[str, float]] = []
    for dim_key, tmpl in DIMENSION_TEMPLATES.items():
        raw = scores.get(dim_key)
        if raw is None:
            continue
        try:
            score = float(raw)
        except (TypeError, ValueError):
            continue
        valid_dims.append((dim_key, score))

    # Edge case: fewer than 2 valid dimensions → treat as no assessment
    if len(valid_dims) < 2:
        logger.warning(
            "Assessment row has < 2 valid dimension scores (%d found), skipping interview_profile",
            len(valid_dims),
        )
        return None

    # Sort descending by score
    valid_dims.sort(key=lambda x: x[1], reverse=True)

    # Strengths: top 2-3 with score >= 0.7
    strengths: List[StrengthItem] = []
    for dim_key, score in valid_dims:
        if score < 0.7:
            break
        tmpl = DIMENSION_TEMPLATES[dim_key]
        strengths.append(
            StrengthItem(
                label=tmpl["strength_label"],
                description=tmpl["strength_desc"],
                dimension=dim_key,
                score=round(score, 2),
            )
        )
        if len(strengths) >= 3:
            break

    # If no dimension >= 0.7, nothing meaningful to show
    if not strengths:
        return None

    # Growth edge: single lowest dimension with score <= 0.6
    growth_edge: Optional[GrowthEdge] = None
    lowest_key, lowest_score = valid_dims[-1]
    if lowest_score <= 0.6:
        tmpl = DIMENSION_TEMPLATES[lowest_key]
        growth_edge = GrowthEdge(
            label=tmpl["weak_label"],
            diagnosis=tmpl["weak_diagnosis"],
            tip=tmpl["weak_tip"],
            dimension=lowest_key,
            score=round(lowest_score, 2),
        )

    return InterviewProfile(strengths=strengths, growth_edge=growth_edge)


def _sanitize_skills(raw: Any) -> List[str]:
    """Ensure resume_skills is a flat list of non-empty strings."""
    if not raw:
        return []
    if not isinstance(raw, list):
        if isinstance(raw, str):
            return [s.strip() for s in raw.split(",") if s.strip()]
        return []
    return [str(s).strip() for s in raw if s and str(s).strip()]


def _match_label(pct: float) -> str:
    """Map match percentage to a human-readable label. Pure function."""
    if pct >= 80:
        return "High fit"
    if pct >= 50:
        return "Strong emerging fit"
    if pct >= 20:
        return "Developing fit"
    return "Early in journey"


def _is_certification(name: str) -> bool:
    """Check if a skill name looks like a certification. Pure function."""
    name_lower = name.lower()
    return any(pat in name_lower for pat in CERT_PATTERNS)


_EXCLUDED_SKILL_CATEGORIES = frozenset({"hr", "soft_skills", "certifications"})
_EXCLUDED_SKILL_TYPES = frozenset({"soft", "certification"})

_CATEGORY_DISPLAY = {
    "software_development": "Software Engineering",
    "data_analytics": "Data & Analytics",
    "artificial_intelligence": "AI & Machine Learning",
    "cloud_infrastructure": "Cloud & Infrastructure",
    "engineering": "Engineering",
    "science": "Science",
    "finance_accounting": "Finance",
    "design_creative": "Design",
    "business_management": "Business",
    "domain_specific": "Domain Knowledge",
}


def _is_hard_skill_gap(name: str) -> bool:
    """Return True if the skill is a genuine hard-skill gap (not HR/soft/cert)."""
    if _is_certification(name):
        return False
    try:
        from core.ontology_cache import get_ontology_cache
        hit = get_ontology_cache().lookup_term(name, "skill")
    except (ImportError, AttributeError, RuntimeError, ValueError, TypeError, KeyError):
        return True
    if not hit:
        return True
    if hit.get("category") in _EXCLUDED_SKILL_CATEGORIES:
        return False
    if hit.get("skill_type") in _EXCLUDED_SKILL_TYPES:
        return False
    return True


def _skill_category_label(skill_name: str) -> Optional[str]:
    """Look up the display label for a skill's ontology category."""
    try:
        from core.ontology_cache import get_ontology_cache
        hit = get_ontology_cache().lookup_term(skill_name, "skill")
    except (ImportError, AttributeError, RuntimeError, ValueError, TypeError, KeyError):
        return None
    if not hit:
        return None
    return _CATEGORY_DISPLAY.get(hit.get("category", ""))


def _why_it_matters(skill_name: str, target_role: str) -> str:
    """Return a 1-sentence explanation of why a skill matters. Pure function.

    Checks the static WHY_IT_MATTERS map first, then falls back to a generic sentence.
    """
    key = skill_name.lower().replace(" ", "").replace("-", "")
    for k, v in WHY_IT_MATTERS.items():
        k_normalized = k.replace(" ", "").replace("-", "")
        if k_normalized in key or key in k_normalized:
            return v
    cat_label = _skill_category_label(skill_name)
    if cat_label:
        return f"Core {cat_label} competency for {target_role} roles."
    return f"Frequently required for {target_role} positions."


def _build_interview_summary(
    strengths: List[StrengthItem],
    growth_edge: Optional[GrowthEdge],
) -> str:
    """Build a 1-sentence recruiter-language summary from scores. Pure, no LLM."""
    strength_labels = [s.label.lower() for s in strengths[:2]]

    if len(strength_labels) == 2:
        summary = f"Shows {strength_labels[0]} and {strength_labels[1]}"
    elif len(strength_labels) == 1:
        summary = f"Shows {strength_labels[0]}"
    else:
        return "Assessment data available but no standout strengths identified."

    if growth_edge:
        summary += f", but could {growth_edge.label.lower()}"

    return summary


def _build_recruiter_view(
    assessment: Dict[str, Any],
    templates: Dict[str, Dict[str, str]],
) -> RecruiterView:
    """Build RecruiterView from assessment scores. Pure, no LLM."""
    dims = [
        (dim, assessment.get(dim))
        for dim in templates
        if isinstance(assessment.get(dim), (int, float))
    ]
    dims_sorted = sorted(dims, key=lambda x: x[1], reverse=True)

    # Top 1-2 strengths (score >= 0.7)
    key_strengths: List[str] = []
    for dim, score in dims_sorted:
        if score >= 0.7 and len(key_strengths) < 2:
            key_strengths.append(templates[dim]["recruiter_strength"])

    # 0-1 concerns (lowest score, only if <= 0.6)
    concerns: List[str] = []
    if dims_sorted:
        lowest_dim, lowest_score = dims_sorted[-1]
        if lowest_score <= 0.6:
            concerns.append(templates[lowest_dim]["recruiter_concern"])

    return RecruiterView(key_strengths=key_strengths, concerns=concerns)


def _get_role_family(target_role: Optional[str]) -> str:
    """Classify a target role into a role family for interview hints. Pure function."""
    if not target_role:
        return "default"
    role_lower = target_role.lower()
    if any(kw in role_lower for kw in ["ml", "machine learning", "data scientist", "data engineer", "ai "]):
        return "data_ml"
    if any(kw in role_lower for kw in ["product manager", "product owner", "pm"]):
        return "product"
    if any(kw in role_lower for kw in ["designer", "ux", "ui"]):
        return "design"
    if any(kw in role_lower for kw in ["engineer", "developer", "sre", "devops", "architect"]):
        return "engineering"
    return "default"


def _map_to_vertical(industry_key: str, industry_name: str) -> Tuple[Optional[str], Optional[str]]:
    """Map industry key to a vertical name + demand hint. Pure function.

    Returns (None, None) if no mapping exists — caller must skip this entry.
    """
    key_lower = industry_key.lower()

    # 1. Direct lookup
    if key_lower in INDUSTRY_VERTICAL_MAP:
        return INDUSTRY_VERTICAL_MAP[key_lower]

    # 2. Substring fallback: check if any map key is a substring of industry_key
    for map_key, (display, hint) in INDUSTRY_VERTICAL_MAP.items():
        if map_key in key_lower:
            return display, hint

    # 3. No match → drop (do NOT pass through raw taxonomy name)
    return None, None


def _should_boost_stem(profile_data: Dict[str, Any]) -> bool:
    """Check if user has STEM/engineering education + ML/data skills. Pure function."""
    education = profile_data.get("resume_education", [])
    skills = _sanitize_skills(profile_data.get("resume_skills"))

    stem_keywords = ["engineering", "science", "physics", "math", "computer", "statistics"]
    ml_keywords = ["python", "tensorflow", "pytorch", "ml", "machine learning", "deep learning"]

    has_stem_edu = any(
        any(kw in str(e).lower() for kw in stem_keywords)
        for e in (education if isinstance(education, list) else [])
    )
    has_ml_skills = any(
        any(kw in s.lower() for kw in ml_keywords)
        for s in skills
    )
    return has_stem_edu and has_ml_skills


def _opportunity_from_signals(activity: str, fill_speed: Optional[str]) -> str:
    """Map activity + fill_speed axes to an opportunity label. Pure function."""
    if activity == "active_hiring":
        if fill_speed == "slow":
            return "sweet_spot"
        return "hot_crowded"
    if activity == "some_hiring":
        if fill_speed == "slow":
            return "high_leverage"
        return "competitive"
    if activity == "limited":
        return "niche"
    return "no_data"


def _compose_market_hint(
    activity: str,
    job_count_90d: int,
    employer_count: Optional[int],
    fill_speed: Optional[str],
    industry_name: str,
    target_role: str,
) -> str:
    """Compose a 1-liner from the three signal axes. No LLM. Pure function."""
    if activity == "no_data":
        return f"No current job data for {target_role} roles in {industry_name}."

    parts: List[str] = []

    # Activity line
    activity_label = {"active_hiring": "Active hiring", "some_hiring": "Some activity", "limited": "Limited"}.get(activity, activity)
    if employer_count and employer_count > 1:
        parts.append(f"{activity_label} — {job_count_90d} openings across {employer_count} employers in {industry_name}.")
    elif employer_count == 1:
        parts.append(f"{activity_label} — {job_count_90d} openings at 1 company in {industry_name}.")
    else:
        parts.append(f"{activity_label} — {job_count_90d} opening{'s' if job_count_90d != 1 else ''} found in {industry_name} in the past 90 days.")

    # Fill speed addendum
    if fill_speed == "fast":
        parts.append("Roles fill quickly.")
    elif fill_speed == "slow":
        parts.append("Roles stay open 60+ days.")

    return " ".join(parts)


def _generate_recommendation(
    items: List[MarketViewItem],
    target_role: str,
) -> str:
    """Generate 1-2 sentence strategic recommendation. Template-based, no LLM."""
    best = [it for it in items if it.opportunity_label in ("sweet_spot", "high_leverage")]
    active = [it for it in items if it.activity == "active_hiring" and it.opportunity_label not in ("sweet_spot", "high_leverage")]
    has_data = [it for it in items if it.activity != "no_data"]

    if not has_data:
        return f"No hiring data available yet for {target_role} roles. Check back as more data comes in."

    parts: List[str] = []
    if best:
        names = " and ".join(it.industry_name for it in best[:2])
        parts.append(f"Your best odds are in {names} — demand is strong and roles stay open longer.")
    if active:
        names = " and ".join(it.industry_name for it in active[:2])
        parts.append(f"{names} {'is' if len(active) == 1 else 'are'} actively hiring but roles fill fast — move quickly.")

    if not parts:
        return f"Explore niche markets where {target_role} specialists are rare — low volume but high leverage."

    return " ".join(parts)


# ═══════════════════════════════════════════════════════════════════════════════
# SERVICE CLASS
# ═══════════════════════════════════════════════════════════════════════════════

class PortfolioGeneratorService:
    """Service for generating lean persona summaries (1 LLM call)."""

    def __init__(self) -> None:
        self.llm = llm

    async def generate_persona_summary(
        self,
        profile_data: Dict[str, Any],
        user_id: Optional[str] = None,
    ) -> PersonaSummaryResponse:
        """Generate lean persona summary — the sole persona/portfolio function.

        Orchestration:
        1. Build headline (pure, no LLM)
        2. Fetch assessments (1 Supabase query)
        3. Build interview_profile (pure, no LLM)
        4. Build career_intelligence via GraphInsightsService.skill_gap() (no LLM)
        5. Build market_view via hiring_signals_service (companies + jobs tables)
        6. 1 LLM call for professional pitch
        7. Assemble response

        Each block independently failable — failure in one never crashes the endpoint.
        """
        t0 = time.time()
        llm_call_count = 0

        current_role = profile_data.get("current_role")
        target_role = profile_data.get("target_role")
        target_industry = profile_data.get("target_industry")

        # 1. Headline (pure)
        headline = _build_headline(current_role, target_role, target_industry)

        # 2. Fetch assessments
        assessment_data: Optional[Dict[str, Any]] = None
        has_assessment = False
        credibility_score: Optional[float] = None
        if user_id:
            try:
                from utils.db_auth import get_user_assessments
                assessment_data = await get_user_assessments(user_id)
                if assessment_data:
                    has_assessment = True
                    raw_cred = assessment_data.get("overall_credibility")
                    if raw_cred is not None:
                        try:
                            credibility_score = round(float(raw_cred), 2)
                        except (TypeError, ValueError):
                            pass
            except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
                # TD1-2: Avoid blind exception handling; assessments fetch is best-effort.
                logger.error("Failed to fetch assessments for user %s: %s", user_id, e)

        # 3. Interview profile (pure) + summary + recruiter_view
        interview_profile: Optional[InterviewProfile] = None
        interview_profile_hints: Optional[List[InterviewProfileHint]] = None
        if assessment_data:
            interview_profile = _build_interview_profile(assessment_data)
            if interview_profile:
                # Add 1-sentence summary
                interview_profile.summary = _build_interview_summary(
                    interview_profile.strengths, interview_profile.growth_edge
                )
                # Add recruiter view
                interview_profile.recruiter_view = _build_recruiter_view(
                    assessment_data, DIMENSION_TEMPLATES
                )

        # If no interview profile, provide generic hints based on role family
        if interview_profile is None:
            role_family = _get_role_family(target_role)
            hints = ROLE_FAMILY_HINTS.get(role_family, ROLE_FAMILY_HINTS["default"])
            interview_profile_hints = [InterviewProfileHint(tip=tip) for tip in hints]

        # Sprint 3c Story 4 — deterministic persona signals (no extra LLM calls)
        skills_identity = _build_skills_identity(profile_data)
        experience_level, experience_level_tag = _infer_experience_level(
            profile_data, assessment_data
        )

        # 4. Career intelligence (4-block layout replacing legacy skill_plan)
        # skill_plan is no longer computed at runtime — career_intelligence supersedes it.
        # The _build_skill_plan method is retained for existing unit tests.
        career_intelligence = await self._build_career_intelligence(
            profile_data, target_role, target_industry, assessment_data
        )

        # 4b. Resolve profession key ONCE — shared by transferable_industries + market_view
        resolved_profession_key: Optional[str] = None
        if target_role:
            try:
                from core.ontology_cache import get_ontology_cache
                cache = get_ontology_cache()
                normalized_role, role_meta = cache.normalize_term(target_role, "profession")
                primary_key = role_meta.get("key", target_role)

                # LLM fallback if static lookup missed
                if not role_meta.get("key"):
                    from graph.components.normalization.normalization_llm import llm_resolve_to_ontology
                    resolved = await llm_resolve_to_ontology(target_role, cache, "profession", "persona")
                    if resolved:
                        normalized_role, role_meta = cache.normalize_term(target_role, "profession")
                        primary_key = role_meta.get("key", target_role)

                alt_key = normalized_role.lower().replace(" ", "_")

                # Pick the key that produces more KG edges (same heuristic as _build_skill_plan)
                from core.knowledge_graph import get_knowledge_graph, EdgeType
                kg = get_knowledge_graph()
                primary_edges = kg.get_neighbors(f"profession:{primary_key}", EdgeType.PROFESSION_INDUSTRY)
                alt_edges = kg.get_neighbors(f"profession:{alt_key}", EdgeType.PROFESSION_INDUSTRY) if alt_key != primary_key else []

                if len(alt_edges) > len(primary_edges):
                    resolved_profession_key = alt_key
                    logger.info("Profession key resolved via alt: %s → %s (%d vs %d edges)",
                                primary_key, alt_key, len(primary_edges), len(alt_edges))
                else:
                    resolved_profession_key = primary_key
            except (ValueError, TypeError, KeyError) as e:
                # TD1-2: Avoid blind exception handling; profession key resolution is best-effort.
                logger.warning("Failed to resolve profession key: %s", e)

        # 5. Transferable industries — skipped; "Best Odds" (market_view) replaces this section
        transferable_industries = None

        # 5b. Market view: demand vs competition heatmap
        # SC-13: HS-LITE enriches KG-based market view with real job data where available
        market_view: Optional[MarketView] = None
        if target_role and resolved_profession_key:
            try:
                from services.hiring_signals_service import get_hiring_signals_service
                hs_service = await get_hiring_signals_service()
                market_view = await self._build_market_view(
                    target_role=target_role,
                    profession_key=resolved_profession_key,
                    display_role=target_role,
                    hs_service=hs_service,
                )
            except (ValueError, TypeError, KeyError) as e:
                # TD1-2: Avoid blind exception handling; market_view is best-effort.
                logger.warning("Failed to build market_view: %s", e)

        # 6. LLM pitch (1 call) — allowlisted profile + Story 4 recruiter brief
        pitch = headline  # fallback
        try:
            profile_summary = self._create_profile_summary(
                prepare_profile_for_llm(profile_data)
            )
            augment: List[str] = []
            if skills_identity:
                augment.append(f"Skills identity (derived, use as flavor not a quote): {skills_identity}")
            if experience_level and experience_level_tag:
                augment.append(
                    f"Estimated seniority (derived tag={experience_level_tag}): {experience_level}"
                )
            if interview_profile and interview_profile.strengths:
                labs = ", ".join(s.label for s in interview_profile.strengths[:3])
                augment.append(f"Validated interview strengths (AI conversation): {labs}")

            transition_type = _detect_career_transition(current_role, target_role)
            if transition_type == "pivot":
                augment.append(
                    f"Career transition: cross-domain pivot from {current_role} to {target_role}. "
                    "Identify which skills and experiences bridge these domains."
                )
            elif transition_type == "lateral":
                augment.append(
                    f"Career progression: lateral/upward move from {current_role} to {target_role}."
                )

            if augment:
                profile_summary = profile_summary + "\n\n" + "\n".join(augment)

            if len(profile_summary) >= 50:
                # Elevator pitch prompt — structured like a real 60-second pitch
                prompt_parts = [
                    "Write a 2-3 sentence recruiter snapshot in third person. "
                    "A recruiter will spend 6 seconds on this — every word must earn its place.\n\n"
                    "Sentence 1: State trajectory (where they come from → where they're heading) "
                    "and weave in their seniority and location naturally.\n"
                    "Sentence 2: Name 2-3 concrete strengths using action verbs, tied to outcomes "
                    "or domains — not a bare list.\n"
                    "Sentence 3 (only if career pivot or genuine gap): One honest watchout with "
                    "a brief mitigation. Skip entirely if not needed.\n",
                ]
                # Transition-specific guidance
                if transition_type == "pivot":
                    prompt_parts.append(
                        "This candidate is making a career pivot. Bridge the old and new domains "
                        "in sentence 1. Include sentence 3 to acknowledge the shift and explain "
                        "what mitigates it."
                    )
                elif transition_type == "lateral":
                    prompt_parts.append(
                        "This candidate is progressing within their domain. Sentence 3 is optional — "
                        "only include if there's a genuine gap worth flagging."
                    )
                # Rules (always)
                prompt_parts.append(
                    "Rules: 40-60 words max total. Plain prose — no labels like 'Strengths:' "
                    "or 'Watchouts:', no bullet points, no line breaks between sentences. "
                    "Third person, no name, no email. "
                    "No buzzwords: 'unique fusion', 'cutting-edge', 'passionate about', "
                    "'proven track record', 'world-class'. "
                    "Concrete verbs and outcomes. Senior, direct, recruiter-native tone."
                )
                raw_cv = str(profile_data.get("raw_cv_text") or "")[:3000]
                cv_block = (
                    f"\n\nCV excerpt (read this to understand the candidate's own narrative "
                    f"framing — use their voice and emphasis as cues, do not quote directly):\n{raw_cv}"
                    if raw_cv else ""
                )
                prompt = (
                    " ".join(prompt_parts) + f"\n\nProfile:\n{profile_summary}{cv_block}\n\nPitch:"
                )
                response = await self.llm.ainvoke(prompt)
                llm_call_count += 1
                pitch = response.content.strip()

                logger.info("LLM pitch generated (%d chars)", len(pitch))
        except (httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
            # TD1-2: Avoid blind exception handling; LLM pitch is best-effort.
            logger.error("LLM pitch call failed, using headline fallback: %s", e)

        # 7. AI verified description
        ai_verified_description: Optional[str] = None
        if has_assessment:
            ai_verified_description = (
                "Scored on clarity, technical depth, ownership, and impact "
                "based on a live AI conversation."
            )

        # 8. Assemble
        elapsed_ms = int((time.time() - t0) * 1000)
        completion = self._calculate_completion(profile_data)

        logger.info(
            "generate_persona_summary done: llm_calls=%d, has_assessment=%s, elapsed=%dms",
            llm_call_count, has_assessment, elapsed_ms,
        )

        return PersonaSummaryResponse(
            persona=PersonaBlock(
                headline=headline,
                pitch=pitch,
                skills_identity=skills_identity,
                experience_level=experience_level,
                experience_level_tag=experience_level_tag,
                ai_verified=has_assessment,
                credibility_score=credibility_score,
                ai_verified_description=ai_verified_description,
            ),
            interview_profile=interview_profile,
            interview_profile_hints=interview_profile_hints,
            skill_plan=None,
            career_intelligence=career_intelligence,
            transferable_industries=transferable_industries,
            market_view=market_view,
            metadata=PersonaMetadata(
                has_assessment=has_assessment,
                profile_completion=completion,
                llm_calls=llm_call_count,
                generation_time_ms=elapsed_ms,
                resolved_profession_key=resolved_profession_key,
            ),
        )

    # ─── Skill plan builder ──────────────────────────────────────────────

    async def _build_skill_plan(
        self,
        profile_data: Dict[str, Any],
        target_role: Optional[str],
        target_industry: Optional[str],
    ) -> Optional[SkillPlan]:
        """Build SkillPlan via GraphInsightsService.skill_gap(). No LLM."""
        if not target_role:
            return None

        try:
            from core.ontology_cache import get_ontology_cache
            from services.intelligence.graph_insights_service import get_graph_insights_service

            cache = get_ontology_cache()
            normalized_role, meta = cache.normalize_term(target_role, "profession")
            profession_key = meta.get("key", normalized_role)
            display_role = normalized_role  # Always human-readable

            resume_skills = _sanitize_skills(profile_data.get("resume_skills"))

            svc = get_graph_insights_service()
            gap_result = svc.skill_gap(
                user_skills=resume_skills,
                target_role_key=profession_key,
            )

            # Fallback: if match_pct is 0 and user has skills, try full name as key
            if gap_result and gap_result.get("match_pct", 0) == 0.0 and resume_skills:
                alt_key = normalized_role.lower().replace(" ", "_")
                if alt_key != profession_key:
                    alt_result = svc.skill_gap(
                        user_skills=resume_skills,
                        target_role_key=alt_key,
                    )
                    if alt_result and alt_result.get("match_pct", 0) > 0:
                        gap_result = alt_result
                        profession_key = alt_key

            if not gap_result:
                return None

            # Deduplicate missing skills by canonical name
            missing = gap_result.get("missing_skills", [])
            seen_names: set = set()
            unique_skills: List[Dict[str, Any]] = []
            for item in missing:
                name_lower = item.get("name", "").lower()
                if name_lower and name_lower not in seen_names:
                    seen_names.add(name_lower)
                    unique_skills.append(item)

            # Filter out soft skills, HR, and certifications
            unique_skills = [s for s in unique_skills if _is_hard_skill_gap(s.get("name", ""))]

            # Detect transition type once for reason text
            current_role = profile_data.get("current_role")
            transition_type = _detect_career_transition(current_role, target_role)

            # Build skill gap items from top 5 (after dedup + filter)
            hard_skill_gaps: List[SkillGapItem] = []
            for item in unique_skills[:5]:
                skill_name = item.get("name", item.get("skill_id", "Unknown"))
                if transition_type == "pivot":
                    reason = f"Bridges your background into {target_role} requirements"
                elif transition_type == "lateral":
                    reason = f"Deepens expertise for {target_role} progression"
                else:
                    reason = f"Key requirement for {target_role} roles"
                if target_industry:
                    reason += f" in {target_industry}"
                reason += "."
                hard_skill_gaps.append(
                    SkillGapItem(
                        skill=skill_name,
                        reason=reason,
                        why_it_matters=_why_it_matters(skill_name, target_role),
                        suggested_providers=["Coursera", "Udemy"],
                    )
                )

            match_pct = gap_result.get("match_pct", 0.0)

            return SkillPlan(
                target_role=display_role,
                match_pct=match_pct,
                match_label=_match_label(match_pct),
                hard_skill_gaps=hard_skill_gaps,
            )

        except (httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
            # TD1-2: Avoid blind exception handling; skill_plan is best-effort.
            logger.warning("Failed to build skill_plan: %s", e)
            return None

    # ─── Career intelligence builder ────────────────────────────────────

    async def _build_career_intelligence(
        self,
        profile_data: Dict[str, Any],
        target_role: Optional[str],
        target_industry: Optional[str],
        assessment_data: Optional[Dict[str, Any]] = None,
    ) -> Optional[CareerIntelligence]:
        """Build 4-block career intelligence. No LLM — all template-based."""
        if not target_role:
            return None

        try:
            from core.ontology_cache import get_ontology_cache
            from services.intelligence.graph_insights_service import get_graph_insights_service

            cache = get_ontology_cache()
            normalized_role, meta = cache.normalize_term(target_role, "profession")
            profession_key = meta.get("key", normalized_role)
            display_role = normalized_role

            # LLM fallback if static lookup missed
            if not meta.get("key"):
                from graph.components.normalization.normalization_llm import llm_resolve_to_ontology
                resolved = await llm_resolve_to_ontology(target_role, cache, "profession", "persona")
                if resolved:
                    normalized_role, meta = cache.normalize_term(target_role, "profession")
                    profession_key = meta.get("key", normalized_role)
                    display_role = normalized_role

            resume_skills = _sanitize_skills(profile_data.get("resume_skills"))

            svc = get_graph_insights_service()
            gap_result = svc.skill_gap(
                user_skills=resume_skills,
                target_role_key=profession_key,
            )

            # Fallback: try alt key if 0% match
            if gap_result and gap_result.get("match_pct", 0) == 0.0 and resume_skills:
                alt_key = normalized_role.lower().replace(" ", "_")
                if alt_key != profession_key:
                    alt_result = svc.skill_gap(
                        user_skills=resume_skills,
                        target_role_key=alt_key,
                    )
                    if alt_result and alt_result.get("match_pct", 0) > 0:
                        gap_result = alt_result
                        profession_key = alt_key

            if not gap_result:
                return None

            current_role = profile_data.get("current_role")
            transition_type = _detect_career_transition(current_role, target_role)
            match_pct = gap_result.get("match_pct", 0.0)

            # ── Block 1: Transferable Strengths ──
            matched_raw = gap_result.get("matched_skills", [])
            # Deduplicate by name
            seen_names: set = set()
            transferable_strengths: List[TransferableStrength] = []
            has_high_tech_depth = (
                assessment_data is not None
                and isinstance(assessment_data.get("technical_depth"), (int, float))
                and assessment_data["technical_depth"] >= 0.7
            )
            tech_categories = {"Software Engineering", "Data & Analytics", "AI & Machine Learning", "Cloud & Infrastructure", "Engineering"}
            for item in matched_raw:
                name = item.get("name", item.get("skill_id", ""))
                name_lower = name.lower()
                if name_lower in seen_names or not name_lower:
                    continue
                seen_names.add(name_lower)
                cat = _skill_category_label(name)
                verified = has_high_tech_depth and (cat in tech_categories) if cat else False
                transferable_strengths.append(TransferableStrength(
                    skill=name,
                    category=cat,
                    weight=item.get("weight", 0.0),
                    verified=verified,
                ))
                if len(transferable_strengths) >= 5:
                    break

            # ── Classify missing skills into proof gaps vs critical gaps ──
            missing_raw = gap_result.get("missing_skills", [])
            # Deduplicate missing
            seen_missing: set = set()
            unique_missing: List[Dict[str, Any]] = []
            for item in missing_raw:
                name_lower = item.get("name", "").lower()
                if name_lower and name_lower not in seen_missing:
                    seen_missing.add(name_lower)
                    unique_missing.append(item)

            # Build a map of user skill categories for proof gap detection
            user_skills_by_category: Dict[str, str] = {}
            for skill_str in resume_skills:
                cat = _skill_category_label(skill_str)
                if cat and cat not in user_skills_by_category:
                    user_skills_by_category[cat] = skill_str

            # ── Block 3: Proof Gaps (has adjacent skill in same category) ──
            proof_gaps: List[ProofGap] = []
            proof_gap_names: set = set()
            for item in unique_missing:
                if len(proof_gaps) >= 3:
                    break
                skill_name = item.get("name", item.get("skill_id", ""))
                if not skill_name:
                    continue
                cat = _skill_category_label(skill_name)
                if cat and cat in user_skills_by_category:
                    adjacent = user_skills_by_category[cat]
                    proof_gaps.append(ProofGap(
                        skill=skill_name,
                        weight=item.get("weight", 0.0),
                        adjacent_skill=adjacent,
                        evidence_hint=f"Your {adjacent} experience suggests familiarity with {skill_name}.",
                    ))
                    proof_gap_names.add(skill_name.lower())

            # ── Block 2: Critical Gaps (hard skill, NOT a proof gap) ──
            critical_gaps: List[CriticalGap] = []
            for item in unique_missing:
                if len(critical_gaps) >= 5:
                    break
                skill_name = item.get("name", item.get("skill_id", ""))
                if not skill_name:
                    continue
                if skill_name.lower() in proof_gap_names:
                    continue
                if not _is_hard_skill_gap(skill_name):
                    continue
                critical_gaps.append(CriticalGap(
                    skill=skill_name,
                    weight=item.get("weight", 0.0),
                    why_it_matters=_why_it_matters(skill_name, display_role),
                    suggested_providers=["Coursera", "Udemy"],
                ))

            # ── Readiness score ──
            if assessment_data:
                tech_d = assessment_data.get("technical_depth", 0) or 0
                domain_d = assessment_data.get("domain_expertise", 0) or 0
                problem_d = assessment_data.get("problem_solving_rigor", 0) or 0
                assessment_avg = (float(tech_d) + float(domain_d) + float(problem_d)) / 3.0
                readiness_pct = round(0.7 * match_pct + 0.3 * assessment_avg * 100, 1)
            else:
                readiness_pct = match_pct

            readiness_label = _match_label(readiness_pct)

            # ── Block 4: Next Moves (30/60/90) ──
            next_moves: List[NextMove] = []

            # 30-day: learn top critical gap
            if critical_gaps:
                next_moves.append(NextMove(
                    timeframe="30 days",
                    action_type="learn",
                    action=f"Learn {critical_gaps[0].skill} fundamentals",
                    target_skill=critical_gaps[0].skill,
                ))
            elif proof_gaps:
                next_moves.append(NextMove(
                    timeframe="30 days",
                    action_type="learn",
                    action=f"Learn {proof_gaps[0].skill} fundamentals",
                    target_skill=proof_gaps[0].skill,
                ))

            # 60-day: build proof
            proof_target = ""
            if proof_gaps:
                proof_target = proof_gaps[0].skill
            elif len(critical_gaps) >= 2:
                proof_target = critical_gaps[1].skill
            elif critical_gaps:
                proof_target = critical_gaps[0].skill
            if proof_target:
                action_text = f"Build a project demonstrating {proof_target}"
                if assessment_data and (assessment_data.get("impact_evidence") or 1.0) < 0.6:
                    action_text += " with measurable outcomes"
                next_moves.append(NextMove(
                    timeframe="60 days",
                    action_type="build_proof",
                    action=action_text,
                    target_skill=proof_target,
                ))

            # 90-day: apply or validate
            if readiness_pct > 60:
                next_moves.append(NextMove(
                    timeframe="90 days",
                    action_type="apply",
                    action=f"Apply to entry-level {display_role} roles",
                    target_skill=display_role,
                ))
            else:
                cert_category = _skill_category_label(critical_gaps[0].skill) if critical_gaps else "your target domain"
                next_moves.append(NextMove(
                    timeframe="90 days",
                    action_type="validate",
                    action=f"Pursue certification in {cert_category or 'your target domain'}",
                    target_skill=critical_gaps[0].skill if critical_gaps else display_role,
                ))

            return CareerIntelligence(
                target_role=display_role,
                current_role=current_role,
                readiness_pct=readiness_pct,
                readiness_label=readiness_label,
                transition_type=transition_type,
                has_assessment=assessment_data is not None,
                transferable_strengths=transferable_strengths,
                critical_gaps=critical_gaps,
                proof_gaps=proof_gaps,
                next_moves=next_moves,
            )

        except (httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
            logger.warning("Failed to build career_intelligence: %s", e)
            return None

    # ─── Transferable industries builder ─────────────────────────────────

    async def _build_transferable_industries(
        self,
        profile_data: Dict[str, Any],
        profession_key_override: Optional[str] = None,
    ) -> Optional[TransferableIndustries]:
        """Build TransferableIndustries via career_graph_service. No LLM."""
        try:
            from core.ontology_cache import get_ontology_cache
            from services.intelligence.career_graph_service import get_career_graph_service

            cache = get_ontology_cache()
            graph_svc = get_career_graph_service()

            primary_fits: List[IndustryFit] = []
            also_fits: List[IndustryFit] = []
            seen_keys: set = set()
            seen_verticals: set = set()  # Track mapped vertical names to dedup

            # P→I: profession-based industries
            target_role = profile_data.get("target_role")
            if target_role:
                # Use pre-resolved key if provided, otherwise resolve here
                if profession_key_override:
                    profession_key = profession_key_override
                else:
                    _, role_meta = cache.normalize_term(target_role, "profession")
                    profession_key = role_meta.get("key", target_role)
                try:
                    # Use limit=5 to align with market_view's MARKET_VIEW_MAX_INDUSTRIES
                    p2i_results = graph_svc.get_industries(profession_key, limit=5)

                    # Fallback: try full name as key if no results (only when no override)
                    if not p2i_results and not profession_key_override:
                        normalized_role, _ = cache.normalize_term(target_role, "profession")
                        alt_key = normalized_role.lower().replace(" ", "_")
                        if alt_key != profession_key:
                            p2i_results = graph_svc.get_industries(alt_key, limit=5)
                            if p2i_results:
                                profession_key = alt_key

                    for match in p2i_results:
                        key = match.to_key
                        if key not in seen_keys:
                            seen_keys.add(key)
                            display_name, demand_hint = _map_to_vertical(key, match.to_name)
                            if display_name is None:
                                continue  # Skip unmapped taxonomy entries
                            if display_name not in seen_verticals:
                                seen_verticals.add(display_name)
                                primary_fits.append(
                                    IndustryFit(
                                        industry=display_name,
                                        reason=f"Top industry for {target_role} professionals (rank #{match.rank})",
                                        source="profession",
                                        demand_hint=demand_hint,
                                    )
                                )
                except (httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
                    # TD1-2: Avoid blind exception handling; graph calls are best-effort.
                    logger.warning("P\u2192I graph call failed: %s", e)

            # E→I and E→P→I: education-based industries
            education_key = self._extract_education_key(profile_data, cache)
            if education_key:
                # E→I direct
                try:
                    e2i_results = graph_svc.get_industries_from_education(education_key, limit=3)
                    for item in e2i_results:
                        key = item.get("industry_key", "")
                        if key and key not in seen_keys:
                            seen_keys.add(key)
                            display_name, demand_hint = _map_to_vertical(
                                key, item.get("industry_name", key)
                            )
                            if display_name is None:
                                continue  # Skip unmapped taxonomy entries
                            if display_name not in seen_verticals:
                                seen_verticals.add(display_name)
                                also_fits.append(
                                    IndustryFit(
                                        industry=display_name,
                                        reason=item.get("why", "Relevant to your education background"),
                                        source="education",
                                        demand_hint=demand_hint,
                                    )
                                )
                except (httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
                    # TD1-2: Avoid blind exception handling; graph calls are best-effort.
                    logger.warning("E\u2192I graph call failed: %s", e)

                # E→P→I full path
                try:
                    career_path = graph_svc.get_education_career_path(education_key)
                    if career_path and not career_path.get("error"):
                        for prof in career_path.get("professions", [])[:2]:
                            for ind in prof.get("industries", [])[:2]:
                                key = ind.get("to_key") or ind.get("industry_key", "")
                                if key and key not in seen_keys:
                                    seen_keys.add(key)
                                    display_name, demand_hint = _map_to_vertical(
                                        key, ind.get("to_name") or ind.get("industry_name", key)
                                    )
                                    if display_name is None:
                                        continue  # Skip unmapped taxonomy entries
                                    if display_name not in seen_verticals:
                                        seen_verticals.add(display_name)
                                        also_fits.append(
                                            IndustryFit(
                                                industry=display_name,
                                                reason=f"Via {prof.get('profession_name', 'related profession')} career path",
                                                source="education_career_path",
                                                demand_hint=demand_hint,
                                            )
                                        )
                except (httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
                    # TD1-2: Avoid blind exception handling; graph calls are best-effort.
                    logger.warning("E\u2192P\u2192I graph call failed: %s", e)

            # STEM boost: engineering edu + ML skills → add relevant verticals
            if _should_boost_stem(profile_data):
                boost_added = 0
                for boost_name, boost_reason, boost_hint in STEM_BOOST_INDUSTRIES:
                    if boost_name not in seen_verticals:
                        seen_verticals.add(boost_name)
                        also_fits.append(
                            IndustryFit(
                                industry=boost_name,
                                reason=boost_reason,
                                source="education",
                                demand_hint=boost_hint,
                            )
                        )
                        boost_added += 1
                        if boost_added >= 2:
                            break

            # Cap lists to avoid overwhelming the UI
            primary_fits = primary_fits[:3]
            also_fits = also_fits[:4]

            if not primary_fits and not also_fits:
                return None

            return TransferableIndustries(primary=primary_fits, also_fits=also_fits)

        except (httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
            # TD1-2: Avoid blind exception handling; transferable_industries is best-effort.
            logger.error("Failed to build transferable_industries: %s", e)
            return None

    # ─── Market view builder ─────────────────────────────────────────────

    async def _build_market_view(
        self,
        target_role: str,
        profession_key: str,
        display_role: str,
        hs_service: Any = None,
    ) -> Optional[MarketView]:
        """Build MarketView from KG taxonomy + optional HS-LITE real demand data.

        KG determines WHICH industries are relevant (taxonomy).
        HS-LITE (SC-13) provides real job counts / demand level where available.
        Falls back to KG edge weights when HS-LITE is unavailable.

        Deterministic, no LLM calls.
        Returns None if no P→I edges exist for the profession.
        Result is cached for 60 minutes per profession_key (data source updates daily).
        """
        cached = _market_view_cache.get(profession_key)
        if cached and (time.time() - cached["ts"]) < _MARKET_VIEW_TTL:
            logger.debug("market_view cache hit for profession_key=%s", profession_key)
            return cached["value"]

        try:
            from core.knowledge_graph import get_knowledge_graph, EdgeType

            kg = get_knowledge_graph()
            prof_node_id = f"profession:{profession_key}"

            # KG determines WHICH industries are relevant (taxonomy)
            p2i_edges = kg.get_neighbors(
                node_id=prof_node_id,
                edge_type=EdgeType.PROFESSION_INDUSTRY,
            )
            if not p2i_edges:
                logger.info("No P→I edges for %s, skipping market_view", prof_node_id)
                return None

            # Pass 1: collect ALL ontology keys per display vertical.
            # The previous one-pass loop deduplicated by display name and
            # discarded any extra ind_keys that mapped to the same
            # vertical, which gave the HS service only one key per call.
            # Now we accumulate every key so HS can expand all of them
            # via get_db_label_terms in a single OR query.
            vertical_keys: Dict[str, List[str]] = {}
            for edge in p2i_edges:
                ind_key = edge.dst.split(":")[1] if ":" in edge.dst else edge.dst
                display_name, _ = _map_to_vertical(ind_key, ind_key)
                if display_name is None:
                    continue
                vertical_keys.setdefault(display_name, []).append(ind_key)

            # Pass 2: compute signals per vertical (all keys at once).
            items: List[MarketViewItem] = []
            for display_name, keys in vertical_keys.items():
                # Real data scores each industry via HS service
                if hs_service is not None:
                    try:
                        signals = await hs_service.compute_market_signals(
                            target_role=display_role,
                            target_industry=display_name,
                            industry_keys=keys,
                        )
                    except Exception as hs_err:  # noqa: BLE001 — HS is best-effort; fall back to no_data so the persona page still renders
                        logger.debug("HS market_signals failed for %s: %s", display_name, hs_err)
                        signals = {
                            "activity": "no_data", "job_count_90d": 0,
                            "employer_count": None, "fill_speed": None,
                            "salary_p25_usd": None, "salary_p50_usd": None,
                            "salary_p75_usd": None, "salary_sample_size": 0,
                        }
                else:
                    signals = {
                        "activity": "no_data", "job_count_90d": 0,
                        "employer_count": None, "fill_speed": None,
                        "salary_p25_usd": None, "salary_p50_usd": None,
                        "salary_p75_usd": None, "salary_sample_size": 0,
                    }

                activity = signals["activity"]
                job_count_90d = signals["job_count_90d"]
                employer_count = signals["employer_count"]
                fill_speed = signals["fill_speed"]

                opportunity_label = _opportunity_from_signals(activity, fill_speed)
                market_hint = _compose_market_hint(
                    activity=activity,
                    job_count_90d=job_count_90d,
                    employer_count=employer_count,
                    fill_speed=fill_speed,
                    industry_name=display_name,
                    target_role=display_role,
                )

                items.append(MarketViewItem(
                    industry_key=keys[0],
                    industry_name=display_name,
                    activity=activity,
                    job_count_90d=job_count_90d,
                    employer_count=employer_count,
                    fill_speed=fill_speed,
                    opportunity_label=opportunity_label,
                    market_hint=market_hint,
                    # Audit fix #3 — salary benchmark fields. .get with
                    # defaults so older HS responses (pre-fix or stale
                    # cache) don't crash the persona render.
                    salary_p25_usd=signals.get("salary_p25_usd"),
                    salary_p50_usd=signals.get("salary_p50_usd"),
                    salary_p75_usd=signals.get("salary_p75_usd"),
                    salary_sample_size=signals.get("salary_sample_size") or 0,
                ))

                if len(items) >= MARKET_VIEW_MAX_INDUSTRIES:
                    break

            if not items:
                return None

            items.sort(key=lambda it: OPPORTUNITY_SORT_ORDER.get(it.opportunity_label, 5))
            recommendation = _generate_recommendation(items, display_role)

            logger.info(
                "market_view built: role=%s, industries=%d, hs_service=%s",
                display_role, len(items), "yes" if hs_service else "no",
            )

            result = MarketView(
                target_role=display_role,
                industries=items,
                recommendation=recommendation,
            )
            _market_view_cache[profession_key] = {"value": result, "ts": time.time()}
            return result

        except (httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
            logger.error("Failed to build market_view: %s", e)
            return None

    def _extract_education_key(
        self,
        profile_data: Dict[str, Any],
        cache: Any,
    ) -> Optional[str]:
        """Extract normalized education key from profile data.

        Tries multiple candidates: explicit field/major, extracted discipline
        from degree string, and slug-form direct lookup.
        """
        education = profile_data.get("resume_education")
        if not education or not isinstance(education, list) or len(education) == 0:
            return None

        first = education[0]
        if not isinstance(first, dict):
            return None

        candidates: List[str] = []

        # 1. Explicit field of study
        field = first.get("field") or first.get("major")
        if field:
            candidates.append(str(field))

        # 2. Extract discipline from degree string (e.g. "MSc in Aerospace Engineering")
        degree = first.get("degree", "")
        if degree:
            match = re.search(r'(?:in|of)\s+(.+)', str(degree), re.IGNORECASE)
            if match:
                candidates.append(match.group(1).strip())
            candidates.append(str(degree))

        # 3. Try each candidate via normalize_term
        for candidate in candidates:
            _, meta = cache.normalize_term(candidate, "education")
            key = meta.get("key")
            if key:
                return key

        # 4. Try slug-form direct lookup
        for candidate in candidates:
            slug = candidate.lower().replace(" ", "_")
            _, meta = cache.normalize_term(slug, "education")
            key = meta.get("key")
            if key:
                return key

        return None

    # ─── Shared helpers ──────────────────────────────────────────────────

    def _create_profile_summary(self, profile_data: Dict[str, Any]) -> str:
        """Create a text summary of profile for LLM analysis."""
        summary_parts = []

        target_goal_parts: List[str] = []
        if profile_data.get("target_role"):
            target_goal_parts.append(f"Role: {profile_data['target_role']}")
        if profile_data.get("target_industry"):
            target_goal_parts.append(f"Industry: {profile_data['target_industry']}")
        if profile_data.get("target_company_type"):
            target_goal_parts.append(f"Company Type: {profile_data['target_company_type']}")
        if target_goal_parts:
            summary_parts.append(f"Career Goal - {' | '.join(target_goal_parts)}")

        # Skip identity placeholders so LLM never sees a fake "name" line
        _rn = profile_data.get("resume_full_name")
        if _rn and _rn not in ("[CANDIDATE]", "[EMAIL]"):
            summary_parts.append(f"Name: {_rn}")
        if profile_data.get("target_location"):
            summary_parts.append(f"Preferred Location: {profile_data['target_location']}")
        if profile_data.get("current_role"):
            summary_parts.append(f"Current Role: {profile_data['current_role']}")
        if profile_data.get("years_experience"):
            summary_parts.append(f"Years of Experience: {profile_data['years_experience']}")

        if profile_data.get("resume_skills"):
            skills = profile_data["resume_skills"]
            if isinstance(skills, list):
                skills = ", ".join(str(s) for s in skills if s)
            if skills:
                summary_parts.append(f"Skills: {skills}")

        if profile_data.get("resume_work_experience"):
            work_exp = profile_data["resume_work_experience"]
            if isinstance(work_exp, list) and len(work_exp) > 0:
                lines: List[str] = []
                for w in work_exp[:8]:
                    if not isinstance(w, dict):
                        continue
                    bits: List[str] = []
                    t = (w.get("title") or w.get("role") or "").strip()
                    c = (w.get("company") or "").strip()
                    if t and c:
                        bits.append(f"{t} at {c}")
                    elif t:
                        bits.append(t)
                    elif c:
                        bits.append(c)
                    sy = _parse_year(w.get("startYear") or w.get("start_year"))
                    ey = _parse_year(w.get("endYear") or w.get("end_year"))
                    if sy:
                        ey_disp = ey if ey else "present"
                        bits.append(f"({sy}–{ey_disp})")
                    _desc = w.get("description") or ""
                    desc = (" ".join(_desc) if isinstance(_desc, list) else _desc).strip()
                    if desc and len(desc) < 400:
                        m = _TEAM_SIZE_RE.search(desc)
                        if m:
                            for g in m.groups():
                                if g:
                                    bits.append(f"~{g}-person team context")
                                    break
                    if bits:
                        lines.append(" ".join(bits))
                if lines:
                    summary_parts.append("Work history:\n- " + "\n- ".join(lines))

        if profile_data.get("resume_education"):
            education = profile_data["resume_education"]
            if isinstance(education, list) and len(education) > 0:
                edu_parts = []
                for edu in education[:4]:
                    if isinstance(edu, dict):
                        if edu.get("degree"):
                            edu_parts.append(edu["degree"])
                        elif edu.get("field"):
                            edu_parts.append(edu["field"])
                if edu_parts:
                    summary_parts.append(f"Education: {', '.join(edu_parts)}")

        certs = _collect_certification_snippets(profile_data)
        if certs:
            summary_parts.append("Certifications / credentials: " + "; ".join(certs))

        if profile_data.get("quantified_achievements"):
            qa = profile_data["quantified_achievements"]
            if isinstance(qa, list) and len(qa) > 0:
                texts = [(a.get("enriched_text") or a.get("text") or "").strip() if isinstance(a, dict) else str(a).strip() for a in qa[:5]]
                texts = [t for t in texts if t]
                if texts:
                    summary_parts.append(f"Achievements: {', '.join(texts)}")

        if profile_data.get("working_language_pref"):
            summary_parts.append(f"Languages: {profile_data['working_language_pref']}")

        cp = (profile_data.get("career_priority") or "").strip().lower()
        if cp in ("growth", "stability", "balanced"):
            summary_parts.append(f"Career priority: {cp.capitalize()}")

        if profile_data.get("professional_summary"):
            summary_parts.append(f"Summary: {profile_data['professional_summary']}")
        if profile_data.get("remote_preference"):
            summary_parts.append(f"Remote Preference: {profile_data['remote_preference']}")
        dbs = profile_data.get("deal_breakers")
        if dbs and isinstance(dbs, list) and len(dbs) > 0:
            summary_parts.append(f"Deal-Breakers: {', '.join(str(d) for d in dbs)}")

        return "\n".join(summary_parts) if summary_parts else "Professional seeking new opportunities"

    def _calculate_completion(self, profile_data: Dict[str, Any]) -> float:
        """Calculate profile completion percentage."""
        try:
            from utils.db_auth import calculate_profile_completion
            return calculate_profile_completion(profile_data)
        except ImportError:
            total_fields = len(FIELD_DISPLAY_MAP)
            filled_fields = sum(1 for k in FIELD_DISPLAY_MAP.keys() if profile_data.get(k))
            return round((filled_fields / total_fields) * 100, 1)


# Singleton instance
portfolio_service = PortfolioGeneratorService()
