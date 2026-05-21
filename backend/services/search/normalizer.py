"""
Layer 1 Normalizer — single entry point for search context assembly.

Absorbs:
- gather_search_context()       (context.py)
- build_search_parameters()     (context.py)
- resolve_target_role()         (context.py)
- build_soft_preferences()      (context.py)
- Profile fallback merge        (core_search_service.py STEP 2.5)
- KG transferable industries    (core_search_service.py STEP 2.55)
- Industry hierarchy expansion  (core_search_service.py STEP 2.6)
- Raw user term extraction      (_apply_post_processing)
"""

import logging
import re
from typing import Any, Dict, List, Literal, Optional, Set

from services.search.normalized_context import (
    FieldSource,
    NormalizedContext,
    TaggedField,
    _tagged,
)

logger = logging.getLogger(__name__)

# Profile key -> filter key for soft preferences
_SOFT_PREFERENCE_MAPPINGS = {
    "target_industry": "industry",
    "target_location": "location",
    "target_company_type": "company_type",
    "career_priority": "career_priority",
    "visa_sponsorship_required": "visa_sponsorship",
    "min_salary_fulltime": "min_salary",
    "target_salary": "target_salary",
    "working_language_pref": "working_language",
}


# ── helpers ──────────────────────────────────────────────────────


def _get_raw_input(nm: Dict, field_name: str) -> Optional[str]:
    fr = nm.get("field_results", {})
    r = fr.get(field_name, {})
    return r.get("raw_input") if isinstance(r, dict) else None


def _extract_raw_user_term(
    nm: Dict,
    raw_extractions: Optional[List] = None,
) -> Optional[str]:
    if raw_extractions and isinstance(raw_extractions, list):
        for raw in raw_extractions:
            if isinstance(raw, dict):
                fh = raw.get("field_hint", "")
                th = raw.get("type_hint", "")
                if "industry" in fh.lower() or th == "industry":
                    term = raw.get("term")
                    if term:
                        return term
    fr = nm.get("field_results", {})
    ind = fr.get("target_industry", {})
    if isinstance(ind, dict):
        return ind.get("raw_input")
    return None


def _source_for(
    field_name: str,
    explicit_fields: Set[str],
    mode: str = "chat",
) -> FieldSource:
    if field_name in explicit_fields:
        return FieldSource.EXPLICIT
    return FieldSource.PROFILE


_SEPARATOR_RE = re.compile(r"\s+or\s+|\s*/\s*|\s+and\s+", re.IGNORECASE)

# LinkedIn industry names that are single categories containing " and " — never split these.
_LINKEDIN_COMPOUND_INDUSTRIES = frozenset({
    "staffing and recruiting",
    "sports and recreation",
    "food and beverages",
    "banking and mortgage",
    "cosmetics and beauty supply",
    "arts and crafts",
    "arts and entertainment",
    "arts and humanities",
    "music and audio",
    "publishing and printing",
    "oil and energy",
    "oil and gas",
    "legal and paralegal",
    "law and legal services",
    "health and fitness",
    "health and wellness",
    "accounting and auditing",
    "building and construction",
    "research and development",
    "media and entertainment",
    "logistics and supply chain",
    "travel and hospitality",
    "engineering and technology",
    "science and engineering",
    "retail and consumer goods",
    "professional and business services",
    "environment and sustainability",
    "design and creative",
})


def _normalize_separators(value: str) -> str:
    """Convert 'or' / '/' / 'and' separators to commas for multi-value fields.

    Short-circuits when commas already present (e.g. "Amsterdam, Netherlands").
    Does NOT split on '&' to preserve compound terms like "Finance & Insurance".
    Does NOT split known LinkedIn compound industry names like "Staffing and Recruiting".
    """
    if not value or "," in value:
        return value
    if value.strip().lower() in _LINKEDIN_COMPOUND_INDUSTRIES:
        return value
    parts = _SEPARATOR_RE.split(value)
    if len(parts) <= 1:
        return value
    return ", ".join(p.strip() for p in parts if p.strip())


# ── field resolvers ──────────────────────────────────────────────


def _resolve_industry(
    nf: Dict, ef: Dict, nm: Dict,
    profile: Dict, mode: str,
    explicit_fields: Set[str],
    profile_fallback_fields: List[str],
    thread_id: str,
    use_profile_fallback: bool = True,
) -> TaggedField:
    gated = (
        nm.get("field_results", {})
        .get("target_industry", {})
        .get("ontology_gated", False)
    )

    if nf.get("target_industry"):
        return _tagged(
            nf["target_industry"],
            _source_for("target_industry", explicit_fields, mode),
        )

    if not gated and ef.get("target_industry"):
        return _tagged(
            ef["target_industry"],
            _source_for("target_industry", explicit_fields, mode),
        )

    if nf.get("education"):
        return _tagged(nf["education"], FieldSource.INFERRED)

    if use_profile_fallback and profile.get("target_industry"):
        profile_fallback_fields.append("industry")
        return _tagged(profile["target_industry"], FieldSource.PROFILE)

    return TaggedField()


def _resolve_role(
    nf: Dict, ef: Dict,
    profile: Dict, mode: str,
    explicit_fields: Set[str],
    profile_fallback_fields: List[str],
    thread_id: str,
    use_profile_fallback: bool = True,
) -> TaggedField:
    if nf.get("target_role"):
        return _tagged(nf["target_role"], _source_for("target_role", explicit_fields, mode))
    if ef.get("target_role"):
        return _tagged(ef["target_role"], _source_for("target_role", explicit_fields, mode))

    if nf.get("current_role"):
        return _tagged(nf["current_role"], _source_for("current_role", explicit_fields, mode))
    if ef.get("current_role"):
        return _tagged(ef["current_role"], _source_for("current_role", explicit_fields, mode))

    if use_profile_fallback and profile:
        role = profile.get("target_role") or profile.get("current_role")
        if role:
            profile_fallback_fields.append("role")
            logger.info("[%s] ROLE FALLBACK: %s", thread_id, role)
            return _tagged(role, FieldSource.PROFILE)

    return TaggedField()


def _resolve_location(
    nf: Dict, ef: Dict,
    profile: Dict, mode: str,
    explicit_fields: Set[str],
    profile_fallback_fields: List[str],
    thread_id: str,
    nm: Optional[Dict] = None,
) -> TaggedField:
    raw_value = nf.get("location")
    if isinstance(raw_value, list):
        raw_location = _get_raw_input(nm or {}, "location")
        if raw_location:
            raw_value = raw_location
        elif raw_value:
            raw_value = ", ".join(str(v).strip() for v in raw_value if str(v).strip())
        else:
            raw_value = None
        if raw_value:
            nf["location"] = raw_value

    if nf.get("location"):
        return _tagged(nf["location"], _source_for("location", explicit_fields, mode))
    if ef.get("location"):
        return _tagged(ef["location"], _source_for("location", explicit_fields, mode))

    if profile.get("target_location"):
        profile_fallback_fields.append("location")
        logger.info("[%s] LOCATION FALLBACK: %s", thread_id, profile["target_location"])
        return _tagged(profile["target_location"], FieldSource.PROFILE)

    return TaggedField()


def _resolve_skills(
    nf: Dict, ef: Dict,
    profile: Dict,
    explicit_fields: Set[str],
    mode: str,
    profile_fallback_fields: List[str],
) -> TaggedField:
    skills = nf.get("skills") or ef.get("skills")
    if skills:
        return _tagged(skills, _source_for("skills", explicit_fields, mode))
    profile_skills = profile.get("resume_skills") or []
    if profile_skills:
        profile_fallback_fields.append("skills")
        return _tagged(profile_skills, FieldSource.PROFILE)
    return TaggedField()


def _build_soft_preferences(
    hard_filter_keys: Set[str],
    profile: Dict,
) -> Dict[str, Any]:
    soft: Dict[str, Any] = {}
    for profile_key, filter_key in _SOFT_PREFERENCE_MAPPINGS.items():
        if filter_key not in hard_filter_keys and profile.get(profile_key):
            soft[filter_key] = profile[profile_key]
    return soft


def _extract_cross_industry_enrichments(
    nf: Dict, ef: Dict, nm: Dict, thread_id: str,
) -> Dict[str, Any]:
    has_explicit_target = (
        ef.get("target_industry") is not None
        or nf.get("target_industry") is not None
    )
    if has_explicit_target:
        target = ef.get("target_industry") or nf.get("target_industry")
        return {"skip_reason": "explicit_target_industry", "explicit_target": target}

    enrichments: Dict[str, Any] = {
        "industries_to_search": [],
        "primary_industries": [],
        "secondary_industries": [],
        "source_fields": [],
    }
    field_results = nm.get("field_results", {})
    for field_name in ("current_role", "education"):
        fr = field_results.get(field_name, {})
        fe = fr.get("enrichments", {}) if isinstance(fr, dict) else {}
        if not isinstance(fe, dict):
            continue
        its = fe.get("industries_to_search", [])
        if its:
            enrichments["industries_to_search"].extend(its)
            enrichments["source_fields"].append(field_name)
        enrichments["primary_industries"].extend(fe.get("primary_industries", []))
        enrichments["secondary_industries"].extend(fe.get("secondary_industries", []))

    for key in ("industries_to_search", "primary_industries", "secondary_industries"):
        enrichments[key] = list(dict.fromkeys(enrichments[key]))

    return enrichments


async def _resolve_transferable_industries(
    role: Optional[str], profile: Dict, thread_id: str,
) -> List[str]:
    if not role:
        return []
    try:
        from services.user.portfolio_service import portfolio_service

        profile_data = {**profile, "target_role": role}
        ti = await portfolio_service._build_transferable_industries(profile_data)
        if ti and ti.primary:
            names = [fit.industry for fit in ti.primary[:3] if fit.industry]
            if names:
                logger.info("[%s] KG transferable industries: %s", thread_id, names)
            return names
    except (ImportError, AttributeError, KeyError, TypeError, ValueError) as e:
        logger.warning("[%s] KG transferable industries failed: %s", thread_id, e)
    return []


def _resolve_industry_expansion(
    industry_value: Optional[str],
    normalized_keys: Dict[str, str],
) -> List[str]:
    from config.settings import settings

    if not settings.industry_hierarchy_expansion_enabled:
        return []
    key = normalized_keys.get("target_industry")
    target = key or industry_value
    if not target:
        return []
    try:
        from services.search.industry_expansion import expand_industries_for_search

        inputs = [target] if isinstance(target, str) else target
        expanded = expand_industries_for_search(inputs)
        return expanded if expanded and len(expanded) > 1 else []
    except (ImportError, RuntimeError, ValueError, TypeError) as e:
        logger.warning("Industry expansion failed: %s", e)
        return []


# ── main entry point ─────────────────────────────────────────────


async def normalize(
    *,
    mode: Literal["chat", "browse"],
    # Chat inputs (pre-normalized from extract_and_normalize)
    normalized_fields: Optional[Dict[str, Any]] = None,
    normalized_keys: Optional[Dict[str, str]] = None,
    extracted_fields: Optional[Dict[str, Any]] = None,
    extraction_metadata: Optional[Dict[str, Any]] = None,
    normalization_metadata: Optional[Dict[str, Any]] = None,
    raw_extractions: Optional[List] = None,
    # Browse inputs (raw UI values; ontology normalization runs downstream)
    raw_fields: Optional[Dict[str, Any]] = None,
    # Shared
    user_profile: Optional[Dict[str, Any]] = None,
    explicit_fields: Optional[Set[str]] = None,
    thread_id: str = "unknown",
    use_profile_fallback: bool = True,
) -> NormalizedContext:
    """
    Layer 1: Assemble a single NormalizedContext from all input sources.

    Chat path: receives pre-normalized fields from extract_and_normalize.
    Browse path: receives raw UI values; ontology normalization happens
    downstream in core_search_service (unchanged for now).
    """
    # Coerce to dicts
    if normalized_fields is not None:
        nf = dict(normalized_fields)
    elif raw_fields is not None:
        nf = dict(raw_fields)
    else:
        nf = {}

    nk = dict(normalized_keys or {})
    ef = dict(extracted_fields or {})
    nm = dict(normalization_metadata or {})
    profile = dict(user_profile or {})
    expl = set(explicit_fields or set())
    pfb: List[str] = []

    # Snapshot raw values BEFORE separator normalization so raw_industry /
    # raw_location preserve the user's original phrasing for ILIKE matching.
    _pre_norm_nf_industry = nf.get("target_industry")
    _pre_norm_ef_industry = ef.get("target_industry")
    _pre_norm_nf_location = nf.get("location")
    _pre_norm_ef_location = ef.get("location")

    # Normalize multi-value separators ("or" / "/" / "and" → commas)
    _MULTI_VALUE_NF_EF = ("target_industry", "location", "target_company_type", "working_language")
    _MULTI_VALUE_PROFILE = ("target_industry", "target_location", "target_company_type", "working_language_pref")
    for key in _MULTI_VALUE_NF_EF:
        for d in (nf, ef):
            if isinstance(d.get(key), str):
                d[key] = _normalize_separators(d[key])
    for key in _MULTI_VALUE_PROFILE:
        if isinstance(profile.get(key), str):
            profile[key] = _normalize_separators(profile[key])

    logger.info("[%s] NORMALIZE (mode=%s): fields=%s", thread_id, mode, list(nf.keys()))

    # ── Resolve location (needed by industry broadening check) ───
    location = _resolve_location(nf, ef, profile, mode, expl, pfb, thread_id, nm=nm)

    # ── Company type ─────────────────────────────────────────────
    ct_val = nf.get("target_company_type") or ef.get("target_company_type")
    _raw_ct = (profile.get("target_company_type") or "").strip()
    if not ct_val and _raw_ct and not _raw_ct.startswith("["):
        ct_val = _raw_ct
        pfb.append("target_company_type")
        company_type = _tagged(ct_val, FieldSource.PROFILE)
    else:
        company_type = (
            _tagged(ct_val, _source_for("target_company_type", expl, mode))
            if ct_val
            else TaggedField()
        )

    # ── Career priority ───────────────────────────────────────────
    cp_val = nf.get("career_priority") or ef.get("career_priority")
    if not cp_val and profile.get("career_priority"):
        cp_val = profile["career_priority"]
        pfb.append("career_priority")
        career_priority = _tagged(str(cp_val), FieldSource.PROFILE)
    else:
        career_priority = (
            _tagged(str(cp_val), _source_for("career_priority", expl, mode))
            if cp_val
            else TaggedField()
        )

    # ── Industry ─────────────────────────────────────────────────
    industry = _resolve_industry(
        nf, ef, nm, profile, mode, expl,
        profile_fallback_fields=pfb,
        thread_id=thread_id,
        use_profile_fallback=use_profile_fallback,
    )

    # ── Role ─────────────────────────────────────────────────────
    role = _resolve_role(nf, ef, profile, mode, expl, pfb, thread_id, use_profile_fallback=use_profile_fallback)

    # ── Company name ─────────────────────────────────────────────
    cn_val = nf.get("company") or ef.get("company")
    company_name = (
        _tagged(cn_val, _source_for("company", expl, mode))
        if cn_val
        else TaggedField()
    )

    # ── Skills ───────────────────────────────────────────────────
    skills = _resolve_skills(nf, ef, profile, expl, mode, pfb)

    # ── Preference fields ────────────────────────────────────────
    visa_val = nf.get("visa_sponsorship") or ef.get("visa_sponsorship")
    if not visa_val and profile.get("visa_sponsorship_required"):
        visa_val = profile["visa_sponsorship_required"]
        pfb.append("visa_sponsorship")
    # Normalize to canonical "yes" or None — prevents bool("No") == True downstream
    if visa_val and str(visa_val).strip().lower() == "yes":
        visa_src = FieldSource.PROFILE if "visa_sponsorship" in pfb else _source_for("visa_sponsorship", expl, mode)
        visa = _tagged("yes", visa_src)
    else:
        visa = TaggedField()

    salary_val = nf.get("min_salary") or ef.get("min_salary")
    if not salary_val and profile.get("min_salary_fulltime"):
        salary_val = profile["min_salary_fulltime"]
        pfb.append("min_salary")
        min_salary = _tagged(salary_val, FieldSource.PROFILE)
    else:
        min_salary = _tagged(salary_val, _source_for("min_salary", expl, mode)) if salary_val else TaggedField()

    ts_val = nf.get("target_salary") or ef.get("target_salary")
    if not ts_val and profile.get("target_salary"):
        ts_val = profile["target_salary"]
        pfb.append("target_salary")
        target_salary = _tagged(ts_val, FieldSource.PROFILE)
    else:
        target_salary = _tagged(ts_val, _source_for("target_salary", expl, mode)) if ts_val else TaggedField()

    lang_val = nf.get("working_language") or ef.get("working_language")
    _raw_lang = (profile.get("working_language_pref") or "").strip()
    if not lang_val and _raw_lang and not _raw_lang.startswith("["):
        lang_val = _raw_lang
        pfb.append("working_language")
        working_lang = _tagged(lang_val, FieldSource.PROFILE)
    else:
        working_lang = _tagged(lang_val, _source_for("working_language", expl, mode)) if lang_val else TaggedField()

    wenv_val = nf.get("work_env_type") or ef.get("work_env_type")
    if not wenv_val and profile.get("remote_preference"):
        wenv_val = profile["remote_preference"]
        pfb.append("work_env_type")
        work_env = _tagged(wenv_val, FieldSource.PROFILE)
    else:
        work_env = _tagged(wenv_val, _source_for("work_env_type", expl, mode)) if wenv_val else TaggedField()

    cl_val = nf.get("career_level") or ef.get("career_level")
    if not cl_val and profile.get("experience_level"):
        cl_val = profile["experience_level"]
        pfb.append("career_level")
        career_level = _tagged(cl_val, FieldSource.PROFILE)
    else:
        career_level = _tagged(cl_val, _source_for("career_level", expl, mode)) if cl_val else TaggedField()

    db_val = nf.get("deal_breakers") or ef.get("deal_breakers")
    if not db_val and profile.get("deal_breakers"):
        db_val = profile["deal_breakers"]
        pfb.append("deal_breakers")
        deal_breakers = _tagged(db_val, FieldSource.PROFILE)
    else:
        deal_breakers = _tagged(db_val, _source_for("deal_breakers", expl, mode)) if db_val else TaggedField()

    # Profession profile fallback (used by tiering, not a filter)
    if not nf.get("profession") and profile.get("profession"):
        pfb.append("profession")

    # ── Raw user terms (NEVER translated) ────────────────────────
    # raw_* must NEVER be None when the user mentioned that field.
    # Priority: normalization_metadata.raw_input > extracted_fields > normalized_fields
    raw_industry = (
        _get_raw_input(nm, "target_industry")
        or _pre_norm_ef_industry
        or _pre_norm_nf_industry or nf.get("industry")
    )
    raw_role_val = (
        _get_raw_input(nm, "current_role")
        or _get_raw_input(nm, "target_role")
        or ef.get("current_role")
        or ef.get("target_role")
        or nf.get("target_role") or nf.get("current_role")
    )
    # Fallback: if role was resolved from profile but raw sources missed it
    if not raw_role_val and role.is_set:
        raw_role_val = str(role.value)

    raw_location_val = (
        _get_raw_input(nm, "location")
        or _pre_norm_ef_location
        or _pre_norm_nf_location
    )
    if not raw_location_val and location.is_set:
        raw_location_val = str(location.value)
    raw_user_term = _extract_raw_user_term(nm, raw_extractions)

    # ── Soft preferences ─────────────────────────────────────────
    hard_filter_keys: Set[str] = set()
    if industry.is_set:
        hard_filter_keys.add("industry")
    if location.is_set:
        hard_filter_keys.add("location")
    if company_type.is_set:
        hard_filter_keys.add("company_type")
    if visa.is_set:
        hard_filter_keys.add("visa_sponsorship")
    if min_salary.is_set:
        hard_filter_keys.add("min_salary")
    if target_salary.is_set:
        hard_filter_keys.add("target_salary")
    if working_lang.is_set:
        hard_filter_keys.add("working_language")
    soft_prefs = _build_soft_preferences(hard_filter_keys, profile)

    # ── Cross-industry enrichments ───────────────────────────────
    cross_ind = _extract_cross_industry_enrichments(nf, ef, nm, thread_id)

    # ── KG transferable industries ───────────────────────────────
    transferable: List[str] = []
    if not industry.is_set and role.is_set:
        transferable = await _resolve_transferable_industries(
            role.value, profile, thread_id,
        )

    # ── Finalize normalized_keys ─────────────────────────────────
    final_nk = dict(nk)

    # Ensure ontology keys exist when we have resolved values but no key.
    # Browse mode passes raw values without ontology normalization — this
    # fills the gap so Path A (category translation) has fuel.
    _extra_industry_terms: List[str] = []
    _all_industry_keys: List[str] = []
    if industry.is_set and not final_nk.get("target_industry"):
        try:
            from core.ontology_cache import get_ontology_cache
            cache = get_ontology_cache()
            _ind_str = str(industry.value)
            # Try the pre-normalization value first (handles compound names
            # like "staffing and recruiting" that _normalize_separators split)
            _pre_norm_ind = _pre_norm_nf_industry or _pre_norm_ef_industry
            if _pre_norm_ind and isinstance(_pre_norm_ind, str) and _pre_norm_ind != _ind_str:
                _, meta = cache.normalize_term(_pre_norm_ind, "industry")
                _full_key = meta.get("key")
                if _full_key:
                    final_nk["target_industry"] = _full_key
                    _all_industry_keys.append(_full_key)
                    logger.info("[%s] Ontology key for industry %r → %r", thread_id, _pre_norm_ind, _full_key)
            # Try the (possibly normalized) full string
            if not final_nk.get("target_industry"):
                _, meta = cache.normalize_term(_ind_str, "industry")
                _full_key = meta.get("key")
                if _full_key:
                    final_nk["target_industry"] = _full_key
                    _all_industry_keys.append(_full_key)
                    logger.info("[%s] Ontology key for industry %r → %r", thread_id, _ind_str, _full_key)
            # Full string didn't resolve — try each comma-separated part
            if not final_nk.get("target_industry"):
                _ind_parts = [p.strip() for p in _ind_str.split(",") if p.strip()]
                if len(_ind_parts) > 1:
                    for _ip in _ind_parts:
                        _, meta = cache.normalize_term(_ip, "industry")
                        key = meta.get("key")
                        if key:
                            if not final_nk.get("target_industry"):
                                final_nk["target_industry"] = key
                            if key not in _all_industry_keys:
                                _all_industry_keys.append(key)
                            logger.info("[%s] Ontology key for industry %r → %r", thread_id, _ip, key)
                        else:
                            _extra_industry_terms.append(_ip)
                            logger.info("[%s] Multi-value industry extra term: %r", thread_id, _ip)
            # First key resolved from full/pre-norm string — resolve remaining parts too
            elif final_nk.get("target_industry"):
                _ind_parts = [p.strip() for p in _ind_str.split(",") if p.strip()]
                if len(_ind_parts) > 1:
                    for _ip in _ind_parts:
                        _, meta = cache.normalize_term(_ip, "industry")
                        key = meta.get("key")
                        if key and key not in _all_industry_keys:
                            _all_industry_keys.append(key)
                            logger.info("[%s] Ontology key for industry part %r → %r", thread_id, _ip, key)
                        elif not key:
                            _extra_industry_terms.append(_ip)
                            logger.info("[%s] Multi-value industry extra term: %r", thread_id, _ip)
        except (ImportError, AttributeError, RuntimeError, ValueError, TypeError, KeyError) as e:
            logger.debug("[%s] Industry ontology key resolution failed: %s", thread_id, e)
    elif industry.is_set and final_nk.get("target_industry"):
        # Chat mode already set target_industry — resolve any additional parts
        _all_industry_keys.append(str(final_nk["target_industry"]))
        try:
            from core.ontology_cache import get_ontology_cache
            cache = get_ontology_cache()
            _ind_str = str(industry.value)
            _ind_parts = [p.strip() for p in _ind_str.split(",") if p.strip()]
            if len(_ind_parts) > 1:
                for _ip in _ind_parts:
                    _, meta = cache.normalize_term(_ip, "industry")
                    key = meta.get("key")
                    if key and key not in _all_industry_keys:
                        _all_industry_keys.append(key)
                        logger.info("[%s] Ontology key for industry part %r → %r", thread_id, _ip, key)
                    elif not key:
                        _extra_industry_terms.append(_ip)
                        logger.info("[%s] Multi-value industry extra term: %r", thread_id, _ip)
        except (ImportError, AttributeError, RuntimeError, ValueError, TypeError, KeyError) as e:
            logger.debug("[%s] Industry ontology key resolution (chat addl parts) failed: %s", thread_id, e)

    if len(_all_industry_keys) > 1:
        final_nk["target_industry_keys"] = _all_industry_keys
        logger.info("[%s] All industry keys: %s", thread_id, _all_industry_keys)

    # ── Industry hierarchy expansion (AFTER key resolution so both
    #    chat and browse use the resolved ontology key, not the raw value) ──
    if len(_all_industry_keys) > 1:
        expanded_terms: List[str] = []
        _seen_exp: set = set()
        for _ik in _all_industry_keys:
            _ik_nk = dict(final_nk)
            _ik_nk["target_industry"] = _ik
            _ik_terms = _resolve_industry_expansion(
                industry.value if industry.is_set else None, _ik_nk,
            )
            for _t in _ik_terms:
                if _t.lower() not in _seen_exp:
                    _seen_exp.add(_t.lower())
                    expanded_terms.append(_t)
    else:
        expanded_terms = _resolve_industry_expansion(
            industry.value if industry.is_set else None, final_nk,
        )
    # Merge extra terms from multi-value industry resolution
    if _extra_industry_terms:
        _seen_exp = {t.lower() for t in expanded_terms}
        for _et in _extra_industry_terms:
            if _et.lower() not in _seen_exp:
                expanded_terms.append(_et)
                _seen_exp.add(_et.lower())

    # ── LMR cached industries (pre-computed post-voice, supplement expansion) ──
    # Only used when no explicit industry was given, to avoid overriding user intent.
    if not industry.is_set:
        _cached_lmr = profile.get("cached_lmr_industries") or []
        if isinstance(_cached_lmr, list) and _cached_lmr:
            _lmr_seen = {t.lower() for t in expanded_terms if t}
            _lmr_new = [
                t for t in _cached_lmr
                if isinstance(t, str) and t.strip() and t.strip().lower() not in _lmr_seen
            ][:3]
            if _lmr_new:
                expanded_terms = list(expanded_terms) + _lmr_new
                logger.info("[%s] LMR industries added: %s", thread_id, _lmr_new)

    # Resolve canonical display name for industry so Path B can tokenize it
    if industry.is_set:
        try:
            from core.ontology_cache import get_ontology_cache
            cache = get_ontology_cache()
            _ind_str = str(industry.value)
            # Try full string first
            detected = cache.detect_and_map_single_term(_ind_str, "industry")
            if detected and detected.canonical:
                industry = TaggedField(value=detected.canonical, source=industry.source)
                logger.info("[%s] Industry canonical: %r → %r", thread_id, _ind_str, detected.canonical)
            else:
                # Full string didn't resolve — resolve each comma-separated part
                _can_parts = [p.strip() for p in _ind_str.split(",") if p.strip()]
                if len(_can_parts) > 1:
                    _resolved_canonicals: List[str] = []
                    for _cp in _can_parts:
                        detected = cache.detect_and_map_single_term(_cp, "industry")
                        if detected and detected.canonical:
                            _resolved_canonicals.append(detected.canonical)
                            logger.info("[%s] Industry canonical: %r → %r", thread_id, _cp, detected.canonical)
                        else:
                            _resolved_canonicals.append(_cp)
                    if _resolved_canonicals:
                        industry = TaggedField(value=", ".join(_resolved_canonicals), source=industry.source)
        except (ImportError, AttributeError, RuntimeError, ValueError, TypeError, KeyError) as e:
            logger.debug("[%s] Industry canonical resolution failed: %s", thread_id, e)

    if role.is_set and not final_nk.get("target_role"):
        try:
            from core.ontology_cache import get_ontology_cache
            cache = get_ontology_cache()
            professions = cache.profession_taxonomy.get("professions", {})
            from graph.components.normalization import fast_profession_lookup
            _role_parts = [p.strip() for p in str(role.value).split(",") if p.strip()]
            _all_role_keys: list = []
            for _rp in _role_parts:
                result = fast_profession_lookup(_rp.lower(), _rp, professions)
                key = result.get("normalized_key") if result else None
                if key and key not in _all_role_keys:
                    _all_role_keys.append(key)
                    logger.info("[%s] Ontology key for role part %r → %r", thread_id, _rp, key)
            if _all_role_keys:
                final_nk["target_role"] = _all_role_keys[0]
                if len(_all_role_keys) > 1:
                    final_nk["target_role_keys"] = _all_role_keys
                    logger.info("[%s] All role keys: %s", thread_id, _all_role_keys)
        except (ImportError, AttributeError, RuntimeError, ValueError, TypeError, KeyError) as e:
            logger.debug("[%s] Role ontology key resolution failed: %s", thread_id, e)

    if location.is_set and not final_nk.get("target_location"):
        try:
            from core.ontology_cache import get_ontology_cache
            cache = get_ontology_cache()
            if cache and cache.is_loaded():
                _loc_parts = [p.strip() for p in str(location.value).split(",") if p.strip()]
                _all_loc_keys: list = []
                for _lp in _loc_parts:
                    _, loc_meta = cache.normalize_term(_lp.lower(), "location")
                    loc_key = loc_meta.get("key")
                    if loc_key and loc_key not in _all_loc_keys:
                        _all_loc_keys.append(loc_key)
                        logger.info("[%s] Ontology key for location part %r -> %r", thread_id, _lp, loc_key)
                if _all_loc_keys:
                    final_nk["target_location"] = _all_loc_keys[0]
                    if len(_all_loc_keys) > 1:
                        final_nk["target_location_keys"] = _all_loc_keys
                        logger.info("[%s] All location keys: %s", thread_id, _all_loc_keys)
        except (ImportError, AttributeError, RuntimeError, ValueError, TypeError, KeyError) as e:
            logger.debug("[%s] Location ontology key resolution failed: %s", thread_id, e)

    if expanded_terms:
        final_nk["target_industry_expanded"] = expanded_terms

    logger.info(
        "[%s] NORMALIZE COMPLETE: industry=%s role=%s location=%s pfb=%s",
        thread_id,
        industry.value if industry.is_set else None,
        role.value if role.is_set else None,
        location.value if location.is_set else None,
        pfb,
    )

    # ── LMR / persona data for scoring boosts ───────────────────
    _lmr_industries = profile.get("cached_lmr_industries") or []
    if not isinstance(_lmr_industries, list):
        _lmr_industries = []
    _lmr_research = profile.get("labor_market_research") or {}
    if not isinstance(_lmr_research, dict):
        _lmr_research = {}

    return NormalizedContext(
        industry=industry,
        location=location,
        role=role,
        company_type=company_type,
        career_priority=career_priority,
        company_name=company_name,
        skills=skills,
        visa_sponsorship=visa,
        min_salary=min_salary,
        target_salary=target_salary,
        working_language=working_lang,
        work_env_type=work_env,
        career_level=career_level,
        deal_breakers=deal_breakers,
        raw_industry=raw_industry,
        raw_role=raw_role_val,
        raw_location=raw_location_val,
        raw_user_term=raw_user_term,
        soft_preferences=soft_prefs,
        normalized_keys=final_nk,
        mode=mode,
        explicit_fields=expl,
        cross_industry_enrichments=cross_ind,
        expanded_industry_terms=expanded_terms,
        transferable_industries=transferable,
        normalization_metadata=nm,
        profile_fallback_fields=pfb,
        thread_id=thread_id,
        user_id=profile.get("user_id", ""),
        cached_lmr_industries=_lmr_industries,
        labor_market_research=_lmr_research,
    )
