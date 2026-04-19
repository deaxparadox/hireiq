# backend/graph/nodes/search/context.py
"""
Search Context Management

REFACTOR PHASE 8: Moved from legacy.py

Functions for gathering and building search context from conversation state:
- _gather_search_context: Gather comprehensive search context
- _build_search_parameters: Build search parameters with multi-strategy enabled
- _extract_cross_industry_enrichments: Extract cross-industry enrichments
- _apply_cross_industry_filter_enrichment: Apply cross-industry filter enrichment
PUBLIC API (called by companies.py):
- _gather_search_context(state) -> Dict
- _build_search_parameters(context, state, thread_id) -> Dict
"""

from typing import Dict, Any
from datetime import datetime
import logging

from graph.state import ConversationState
from graph.components.search.utils import safe_lower as _safe_lower
from core.search_context import get_search_context
from graph.components.search.config import MAX_COMPANIES_PER_SEARCH

logger = logging.getLogger(__name__)

__all__ = [
    "gather_search_context",
    "build_search_parameters",
    "extract_cross_industry_enrichments",
    "apply_cross_industry_filter_enrichment",
    # Backward compatibility aliases (underscore-prefixed)
    "_gather_search_context",
    "_build_search_parameters",
    "_extract_cross_industry_enrichments",
    "_apply_cross_industry_filter_enrichment",
]


# ============================================
# CROSS-INDUSTRY ENRICHMENT
# ============================================

def extract_cross_industry_enrichments(state: ConversationState, thread_id: str) -> Dict[str, Any]:
    """Extract cross-industry enrichments from normalization metadata for search expansion

    Implements smart enrichment logic:
    - If user explicitly specified target_industry → Skip enrichments (respect user intent)
    - If user only described current_role/education → Apply enrichments (discovery mode)
    """

    enrichments = {
        "industries_to_search": [],
        "primary_industries": [],
        "secondary_industries": [],
        "source_fields": []
    }

    # INTENT-BASED DECISION LOGIC: Check if user explicitly specified what they want
    extracted_fields = state.get("extracted_fields", {})
    normalized_fields = state.get("normalized_fields", {})

    # If user explicitly specified target_industry, respect their intent
    has_explicit_target = (
        extracted_fields.get("target_industry") is not None or
        normalized_fields.get("target_industry") is not None
    )

    if has_explicit_target:
        target_industry = extracted_fields.get("target_industry") or normalized_fields.get("target_industry")
        logger.info(f"[{thread_id}] 🎯 EXPLICIT TARGET: User specified '{target_industry}' - skipping cross-industry enrichments to respect user intent")
        enrichments["skip_reason"] = "explicit_target_industry"
        enrichments["explicit_target"] = target_industry
        return enrichments

    # User only described who they are - help with discovery
    logger.info(f"[{thread_id}] 🔍 DISCOVERY MODE: No explicit target industry - applying cross-industry enrichments for discovery")

    normalization_metadata = state.get("normalization_metadata", {})
    field_results = normalization_metadata.get("field_results", {})

    # Check for cross-industry enrichments in discovery fields (current_role, education)
    # Note: target_industry is excluded since we're in discovery mode
    for field_name in ["current_role", "education"]:
        field_result = field_results.get(field_name, {})
        field_enrichments = field_result.get("enrichments", {})

        if field_enrichments and isinstance(field_enrichments, dict):
            # Extract industries from the enrichment structure
            industries_list = field_enrichments.get("industries_to_search", [])
            primary_industries = field_enrichments.get("primary_industries", [])
            secondary_industries = field_enrichments.get("secondary_industries", [])

            if industries_list:
                enrichments["industries_to_search"].extend(industries_list)
                enrichments["source_fields"].append(field_name)
                logger.info(f"[{thread_id}] 🎯 Found {len(industries_list)} cross-industry enrichments from {field_name}: {industries_list[:3]}{'...' if len(industries_list) > 3 else ''}")

            if primary_industries:
                enrichments["primary_industries"].extend(primary_industries)

            if secondary_industries:
                enrichments["secondary_industries"].extend(secondary_industries)

    # Remove duplicates while preserving order
    enrichments["industries_to_search"] = list(dict.fromkeys(enrichments["industries_to_search"]))
    enrichments["primary_industries"] = list(dict.fromkeys(enrichments["primary_industries"]))
    enrichments["secondary_industries"] = list(dict.fromkeys(enrichments["secondary_industries"]))

    total_industries = len(enrichments["industries_to_search"])
    if total_industries > 0:
        logger.info(f"[{thread_id}] ✅ DISCOVERY SUCCESS: Extracted {total_industries} industries from {enrichments['source_fields']} → Cross-industry discovery enabled")
    else:
        logger.info(f"[{thread_id}] ❌ CROSS-INDUSTRY EXTRACTION: No enrichments found")

    return enrichments


def apply_cross_industry_filter_enrichment(filters: Dict[str, Any], context: Dict[str, Any], thread_id: str) -> None:
    """Apply cross-industry enrichments to filters, modifying the single industry to multiple industries"""

    cross_industry_enrichments = context.get("cross_industry_enrichments", {})
    enriched_industries = cross_industry_enrichments.get("industries_to_search", [])

    if enriched_industries:
        # Get the current industry (if any) to preserve as primary
        current_industry = filters.get("industry")

        # Use multiple industries instead of single industry
        filters["industries"] = enriched_industries  # Use plural 'industries' for multiple

        # Keep track of the original single industry for backward compatibility
        if current_industry:
            filters["primary_industry"] = current_industry
            # Ensure primary industry is first in the list
            if current_industry in enriched_industries:
                enriched_industries.remove(current_industry)
            filters["industries"] = [current_industry] + enriched_industries

        # Remove the single industry field since we're using multiple now
        if "industry" in filters:
            del filters["industry"]

        logger.info(f"[{thread_id}] ✅ CROSS-INDUSTRY FILTER: Expanded search to {len(filters['industries'])} industries: {filters['industries'][:3]}{'...' if len(filters['industries']) > 3 else ''}")
    else:
        logger.info(f"[{thread_id}] ❌ CROSS-INDUSTRY FILTER: No enrichments available, using single industry")


# ============================================
# MAIN CONTEXT GATHERING
# ============================================

def gather_search_context(state: ConversationState) -> Dict[str, Any]:
    """Gather comprehensive search context including accumulated dimensions and cross-industry enrichments"""

    normalized = state.get("normalized_fields", {})
    extracted = state.get("extracted_fields", {})
    context = state.get("conversation_context", {})
    metadata = state.get("extraction_metadata", {})
    dimensions = state.get("dimensions", {})
    thread_id = state.get("thread_id", "unknown")
    user_profile = state.get("profile", {})  # FIX (2024-12-04): Missing variable causing NameError on lines 2354 and 2533

    # PHASE 3 (2025-12): Include normalization_metadata for ontology-powered scoring
    normalization_metadata = state.get("normalization_metadata", {})

    def get_raw_input(field_name):
        field_results = normalization_metadata.get("field_results", {})
        result = field_results.get(field_name, {})
        return result.get("raw_input") if isinstance(result, dict) else None

    # NEW: Read cross-industry enrichments from normalization state
    cross_industry_enrichments = extract_cross_industry_enrichments(state, thread_id)

    conversation_context = state.get("conversation_context", {})
    current_search = conversation_context.get("current_search")
    current_exploration = conversation_context.get("current_exploration")
    shown_companies = conversation_context.get("shown_companies", [])
    shown_company_names = conversation_context.get("shown_company_names", set())

    # MIGRATION (Phase 2): Use SearchContext as unified source
    search_ctx = get_search_context(state)
    logger.info(f"[{thread_id}] 🔍 SEARCH_CTX in gather: {search_ctx}")

    normalized_company_type = normalized.get("target_company_type")
    extracted_company_type = extracted.get("target_company_type")
    final_company_type = normalized_company_type or extracted_company_type

    logger.info(f"🔍 CONTEXT [{thread_id}]: shown_companies={len(shown_companies)}")
    logger.info(f"🔍 COMPANY_TYPE FLOW [{thread_id}]: normalized='{normalized_company_type}', extracted='{extracted_company_type}', final='{final_company_type}'")

    intent = metadata.get("intent", "search_companies")
    is_continuation = intent == "get_more_results"

    # PHASE 2: Read turn_classification for ChatGPT-style context handling
    turn_classification = metadata.get("turn_classification", {})
    turn_type = turn_classification.get("turn_type", "other")
    preserve_context = turn_classification.get("preserve_context", False)
    preserve_shown = turn_classification.get("preserve_shown", False)

    # Use turn_classification to enhance continuation/refinement detection
    if turn_type == "continuation":
        is_continuation = True
    elif turn_type == "refinement":
        is_continuation = False  # Not a simple continuation, but should preserve context

    logger.info(f"🔄 TURN_CLASS [{thread_id}]: type={turn_type}, preserve_context={preserve_context}, preserve_shown={preserve_shown}")

    # MIGRATION (Phase 2): Use search_ctx instead of current_search for continuation
    if is_continuation and (current_search or not search_ctx.is_empty()):
        logger.info(f"🔧 CONTINUATION FIX [{thread_id}]: Using SearchContext as base: {search_ctx}")

        # MIGRATION: Use SearchContext fields instead of current_search.get()
        search_context = {
            "intent": intent,
            "confidence": metadata.get("confidence", 0.5),
            "target_industry": search_ctx.industry,
            "location": search_ctx.location,
            "company_type": search_ctx.company_type,
            "company": search_ctx.company_name,
            # SCHEMA: user_profiles.resume_skills contains user's skills (NOT "skills")
            "skills": search_ctx.skills or (user_profile.get("resume_skills") if user_profile else None),
            "education": current_search.get("education") if current_search else None,  # Keep legacy - not in SearchContext
            "current_role": normalized.get("current_role") or extracted.get("current_role") or (user_profile.get("current_role") if user_profile else None),
            "target_role": normalized.get("target_role") or extracted.get("target_role"),
            "original_target_industry": get_raw_input("target_industry") or (current_search.get("original_target_industry") if current_search else None) or extracted.get("target_industry"),
            "original_location": get_raw_input("location") or (current_search.get("original_location") if current_search else None) or extracted.get("location"),
            "original_education": current_search.get("original_education") if current_search else None,
            "current_search": current_search,  # Keep for backwards compatibility
            "shown_companies": shown_companies,
            "shown_company_names": shown_company_names,
            "conversation_phase": context.get("conversation_phase"),
            "turn_count": context.get("turn_count", 0),
            "is_continuation": True,
            "is_refinement": metadata.get("intent") == "refine_search" or turn_type == "refinement",
            "is_company_exploration": metadata.get("intent") == "explore_company",
            "user_profile": state.get("profile", {}),
            "thread_id": state.get("thread_id"),
            "timestamp": datetime.now().isoformat(),
            "cross_industry_enrichments": cross_industry_enrichments,
            # PHASE 3 (2025-12): Normalization metadata for ontology-powered scoring
            "normalization_metadata": normalization_metadata,
            # PHASE 2: Add turn classification for downstream decisions
            "turn_classification": turn_classification,
            "turn_type": turn_type,
            "preserve_context": preserve_context,
            "preserve_shown": preserve_shown,

            # ════════════════════════════════════════════════════════════
            # NEW PREFERENCE FIELDS (2024-12-04) - CRITICAL FIX
            # These fields are extracted by LLM and normalized, must be
            # passed to _build_search_parameters for profile fallback
            # ════════════════════════════════════════════════════════════
            "visa_sponsorship": normalized.get("visa_sponsorship") or extracted.get("visa_sponsorship"),
            "min_salary": normalized.get("min_salary") or extracted.get("min_salary"),
            "working_language": normalized.get("working_language") or extracted.get("working_language"),

            # Priority fields for job verification (NOT hard filters)
            "culture_priority": normalized.get("culture_priority") or extracted.get("culture_priority"),
            "diversity_priority": normalized.get("diversity_priority") or extracted.get("diversity_priority"),
            "work_life_priority": normalized.get("work_life_priority") or extracted.get("work_life_priority"),
        }

        refinements_applied = []
        if normalized.get("location") or extracted.get("location"):
            new_location = normalized.get("location") or extracted.get("location")
            if new_location != search_context.get("location"):
                search_context["location"] = new_location
                refinements_applied.append(f"location: {new_location}")

        if normalized.get("target_company_type") or extracted.get("target_company_type"):
            new_company_type = normalized.get("target_company_type") or extracted.get("target_company_type")
            if new_company_type != search_context.get("company_type"):
                search_context["company_type"] = new_company_type
                refinements_applied.append(f"company_type: {new_company_type}")

        if refinements_applied:
            logger.info(f"🔧 CONTINUATION REFINEMENTS [{thread_id}]: {refinements_applied}")
    else:
        conversation_context = state.get("conversation_context", {})
        force_fresh_search = conversation_context.get("force_fresh_search", False)

        # MIGRATION (Phase 2): Use search_ctx for refinement context
        if (current_search or not search_ctx.is_empty()) and not force_fresh_search:
            logger.info(f"🔧 SEARCH CONTEXT FIX [{thread_id}]: Using SearchContext as primary source (search refinement context): {search_ctx}")

            # Check if industry was gated by ontology
            industry_gated = normalization_metadata.get("field_results", {}).get("target_industry", {}).get("ontology_gated", False)
            refinement_industry = search_ctx.industry or normalized.get("target_industry")
            if not refinement_industry and not industry_gated:
                refinement_industry = extracted.get("target_industry")  # Only fallback if not gated

            search_context = {
                "intent": intent,
                "confidence": metadata.get("confidence", 0.5),
                "target_industry": refinement_industry,
                "location": search_ctx.location or normalized.get("location") or extracted.get("location"),
                "company_type": search_ctx.company_type or final_company_type,
                "company": search_ctx.company_name or normalized.get("company") or extracted.get("company"),
                # SCHEMA: user_profiles.resume_skills contains user's skills (NOT "skills")
                "skills": search_ctx.skills or normalized.get("skills") or extracted.get("skills") or (user_profile.get("resume_skills") if user_profile else None),
                "education": (current_search.get("education") if current_search else None) or normalized.get("education") or extracted.get("education"),
                "current_role": normalized.get("current_role") or extracted.get("current_role") or (user_profile.get("current_role") if user_profile else None),
                "target_role": normalized.get("target_role") or extracted.get("target_role"),
                "original_target_industry": get_raw_input("target_industry") or extracted.get("target_industry"),
                "original_location": get_raw_input("location") or extracted.get("location"),
                "original_education": get_raw_input("education") or extracted.get("education"),
                "current_search": current_search,
                "shown_companies": shown_companies,
                "shown_company_names": shown_company_names,
                "conversation_phase": context.get("conversation_phase"),
                "turn_count": context.get("turn_count", 0),
                "is_continuation": False,
                "is_refinement": metadata.get("intent") == "refine_search" or turn_type == "refinement",
                "is_company_exploration": metadata.get("intent") == "explore_company",
                "user_profile": state.get("profile", {}),
                "dimensions": dimensions,
                "thread_id": state.get("thread_id"),
                "timestamp": datetime.now().isoformat(),
                "cross_industry_enrichments": cross_industry_enrichments,
                # PHASE 3 (2025-12): Normalization metadata for ontology-powered scoring
                "normalization_metadata": normalization_metadata,
                # PHASE 2: Turn classification
                "turn_classification": turn_classification,
                "turn_type": turn_type,
                "preserve_context": preserve_context,
                "preserve_shown": preserve_shown
            }
            logger.info(f"🔧 SEARCH CONTEXT FIX [{thread_id}]: Using merged context - industry='{search_context.get('target_industry')}', location='{search_context.get('location')}'")
        elif force_fresh_search:
            logger.info(f"🚨 FORCED FRESH SEARCH [{thread_id}]: Context change detected, using fresh extraction")

            # Check if industry was gated by ontology - if so, do NOT fall back to extracted
            industry_gated = normalization_metadata.get("field_results", {}).get("target_industry", {}).get("ontology_gated", False)
            if industry_gated:
                final_target_industry = None  # Ontology rejected this term - don't use it
                logger.info(f"🚫 INDUSTRY GATED [{thread_id}]: '{extracted.get('target_industry')}' rejected by ontology, using None")
            else:
                final_target_industry = normalized.get("target_industry") or extracted.get("target_industry")
            logger.info(f"🔍 FRESH SEARCH INDUSTRY [{thread_id}]: final='{final_target_industry}' (normalized='{normalized.get('target_industry')}', extracted='{extracted.get('target_industry')}', gated={industry_gated})")

            search_context = {
                "intent": intent,
                "confidence": metadata.get("confidence", 0.5),
                "target_industry": final_target_industry,
                "location": normalized.get("location") or extracted.get("location"),
                "company_type": final_company_type,
                "company": normalized.get("company") or extracted.get("company"),
                # SCHEMA: user_profiles.resume_skills contains user's skills (NOT "skills")
                "skills": normalized.get("skills") or extracted.get("skills") or (user_profile.get("resume_skills") if user_profile else None),
                "education": normalized.get("education") or extracted.get("education"),
                "current_role": normalized.get("current_role") or extracted.get("current_role") or (user_profile.get("current_role") if user_profile else None),
                "target_role": normalized.get("target_role") or extracted.get("target_role"),
                "original_target_industry": get_raw_input("target_industry") or extracted.get("target_industry"),
                "original_location": get_raw_input("location") or extracted.get("location"),
                "original_education": get_raw_input("education") or extracted.get("education"),
                "current_search": None,
                "current_exploration": None,
                "shown_companies": [],
                "shown_company_names": set(),
                "conversation_phase": context.get("conversation_phase"),
                "turn_count": context.get("turn_count", 0),
                "is_continuation": False,
                "is_refinement": False,
                "is_company_exploration": False,
                "is_fresh_search": True,
                "previous_industry": search_ctx.industry,  # MIGRATION: Use SearchContext
                "user_profile": state.get("profile", {}),
                "dimensions": dimensions,
                "thread_id": state.get("thread_id"),
                "timestamp": datetime.now().isoformat(),
                "cross_industry_enrichments": cross_industry_enrichments,
                # PHASE 3 (2025-12): Normalization metadata for ontology-powered scoring
                "normalization_metadata": normalization_metadata,
                # PHASE 2: Turn classification (fresh search resets context)
                "turn_classification": turn_classification,
                "turn_type": "new_search",  # Override - fresh search is always new
                "preserve_context": False,
                "preserve_shown": False
            }

            logger.info(f"🚨 FRESH SEARCH CONTEXT [{thread_id}]: industry='{search_context.get('target_industry')}', previous='{search_context.get('previous_industry')}'")
        else:
            logger.info(f"🔧 SEARCH CONTEXT FIX [{thread_id}]: No current_search context, using direct extraction")

            # Check if industry was gated by ontology - if so, do NOT fall back to extracted
            industry_gated = normalization_metadata.get("field_results", {}).get("target_industry", {}).get("ontology_gated", False)
            if industry_gated:
                final_target_industry = None  # Ontology rejected this term - don't use it
                logger.info(f"🚫 INDUSTRY GATED [{thread_id}]: '{extracted.get('target_industry')}' rejected by ontology, using None")
            else:
                final_target_industry = normalized.get("target_industry") or extracted.get("target_industry")
            logger.info(f"🔍 TARGET INDUSTRY SELECTION [{thread_id}]: final='{final_target_industry}' (normalized='{normalized.get('target_industry')}', extracted='{extracted.get('target_industry')}', gated={industry_gated})")

            # ═══════════════════════════════════════════════════════════════
            # DUAL-TERM SEARCH FIX: Extract raw_input from normalization_metadata
            # This ensures ALL search strategies (database + grounded) get BOTH:
            # 1. Canonical terms (from ontology normalization)
            # 2. Raw user terms (what they actually typed)
            # ═══════════════════════════════════════════════════════════════

            # Extract raw terms for ALL key fields
            raw_target_industry = get_raw_input("target_industry")
            raw_location = get_raw_input("location")
            raw_education = get_raw_input("education")
            raw_current_role = get_raw_input("current_role")
            raw_company_type = get_raw_input("company_type")
            raw_company = get_raw_input("company")
            raw_skills = get_raw_input("skills")

            logger.info(f"[{thread_id}] 🔍 DUAL-TERM SEARCH CONTEXT:")
            logger.info(f"[{thread_id}]   Industry: canonical='{final_target_industry}', raw='{raw_target_industry}'")
            logger.info(f"[{thread_id}]   Location: canonical='{normalized.get('location')}', raw='{raw_location}'")
            logger.info(f"[{thread_id}]   Role: canonical='{normalized.get('current_role')}', raw='{raw_current_role}'")

            search_context = {
                "intent": intent,
                "confidence": metadata.get("confidence", 0.5),
                "target_industry": final_target_industry,
                "location": normalized.get("location") or extracted.get("location"),
                "company_type": final_company_type,
                "company": normalized.get("company") or extracted.get("company"),
                # SCHEMA: user_profiles.resume_skills contains user's skills (NOT "skills")
                "skills": normalized.get("skills") or extracted.get("skills") or (user_profile.get("resume_skills") if user_profile else None),
                "education": normalized.get("education") or extracted.get("education"),
                "current_role": normalized.get("current_role") or extracted.get("current_role") or (user_profile.get("current_role") if user_profile else None),
                "target_role": normalized.get("target_role") or extracted.get("target_role"),
                # RAW TERMS: Fallback to extracted if normalization_metadata doesn't have it
                "original_target_industry": raw_target_industry or extracted.get("target_industry"),
                "original_location": raw_location or extracted.get("location"),
                "original_education": raw_education or extracted.get("education"),
                "original_current_role": raw_current_role or extracted.get("current_role"),
                "original_company_type": raw_company_type or extracted.get("company_type"),
                "original_company": raw_company or extracted.get("company"),
                "original_skills": raw_skills or extracted.get("skills"),
                "current_search": current_search or current_exploration,
                "shown_companies": shown_companies,
                "shown_company_names": shown_company_names,
                "conversation_phase": context.get("conversation_phase"),
                "turn_count": context.get("turn_count", 0),
                "is_continuation": False,
                "is_refinement": metadata.get("intent") == "refine_search" or turn_type == "refinement",
                "is_company_exploration": metadata.get("intent") == "explore_company",
                "user_profile": state.get("profile", {}),
                "dimensions": dimensions,
                "thread_id": state.get("thread_id"),
                "timestamp": datetime.now().isoformat(),
                "cross_industry_enrichments": cross_industry_enrichments,
                # PHASE 3 (2025-12): Normalization metadata for ontology-powered scoring
                "normalization_metadata": normalization_metadata,
                # PHASE 2: Turn classification
                "turn_classification": turn_classification,
                "turn_type": turn_type,
                "preserve_context": preserve_context,
                "preserve_shown": preserve_shown,

                # ════════════════════════════════════════════════════════════
                # NEW PREFERENCE FIELDS (2024-12-04) - CRITICAL FIX
                # These fields are extracted by LLM and normalized, must be
                # passed to _build_search_parameters for profile fallback
                # ════════════════════════════════════════════════════════════
                "visa_sponsorship": normalized.get("visa_sponsorship") or extracted.get("visa_sponsorship"),
                "min_salary": normalized.get("min_salary") or extracted.get("min_salary"),
                "working_language": normalized.get("working_language") or extracted.get("working_language"),

                # Priority fields for job verification (NOT hard filters)
                "culture_priority": normalized.get("culture_priority") or extracted.get("culture_priority"),
                "diversity_priority": normalized.get("diversity_priority") or extracted.get("diversity_priority"),
                "work_life_priority": normalized.get("work_life_priority") or extracted.get("work_life_priority"),
            }

    logger.info(f"🔍 SEARCH_CONTEXT [{thread_id}]: company_type='{search_context.get('company_type')}', location='{search_context.get('location')}', turn_type='{turn_type}'")

    return search_context


# ============================================
# SHARED HELPER FUNCTIONS (extracted from branches)
# ============================================

# Profile -> filter key mapping for soft preferences
_PREFERENCE_FIELD_MAPPINGS = {
    "target_industry": "industry",
    "target_location": "location",
    "target_company_type": "company_type",
    "visa_sponsorship_required": "visa_sponsorship",
    "min_salary_fulltime": "min_salary",
    "working_language_pref": "working_language",
}


def resolve_target_role(
    context: Dict[str, Any],
    user_profile: Dict[str, Any],
    mode: str,
    thread_id: str,
) -> str | None:
    """Single decision point for target_role resolution.

    Priority: context target_role > context current_role > profile (browse only).
    Profile fallback is restricted to browse mode to prevent stale role contamination.
    """
    role = context.get("target_role") or context.get("current_role")
    if role:
        return role

    if mode == "browse" and user_profile:
        role = user_profile.get("target_role") or user_profile.get("current_role")
        if role:
            logger.info(f"[{thread_id}] ROLE FALLBACK (browse): Using profile role: '{role}'")
            return role

    return None


def build_soft_preferences(
    filters: Dict[str, Any],
    user_profile: Dict[str, Any],
    thread_id: str,
) -> Dict[str, Any]:
    """Build soft preferences from profile fields not already in hard filters."""
    soft_preferences = {}
    for profile_key, filter_key in _PREFERENCE_FIELD_MAPPINGS.items():
        if filter_key not in filters and user_profile.get(profile_key):
            soft_preferences[filter_key] = user_profile[profile_key]

    if soft_preferences:
        logger.info(f"[{thread_id}] SOFT PREFERENCES (scoring only): {list(soft_preferences.keys())}")

    return soft_preferences


def _resolve_industry(
    context: Dict[str, Any],
    search_ctx,
    user_profile: Dict[str, Any],
    mode: str,
    strict_industry_mode: bool,
    thread_id: str,
) -> Dict[str, Any]:
    """Resolve industry + original_industry for filters. Returns partial filter dict."""
    result = {}

    if context.get("target_industry"):
        result["industry"] = context["target_industry"]
        if context.get("original_target_industry") and context["original_target_industry"] != context["target_industry"]:
            result["original_industry"] = context["original_target_industry"]
        logger.info(f"[{thread_id}] QUERY PRIORITY: Using explicit industry: '{context['target_industry']}'")
    elif context.get("education"):
        result["industry"] = context["education"]
        if context.get("original_education") and context["original_education"] != context["education"]:
            result["original_industry"] = context["original_education"]
        logger.info(f"[{thread_id}] Using education as industry: '{context['education']}'")
    elif search_ctx and search_ctx.industry:
        result["industry"] = search_ctx.industry
        logger.info(f"[{thread_id}] SEARCH_CTX: Using preserved industry: '{search_ctx.industry}'")
    else:
        profile_industry = user_profile.get("target_industry") if user_profile else None
        if mode == "browse" and profile_industry:
            result["industry"] = profile_industry
            logger.info(f"[{thread_id}] PROFILE FALLBACK (browse): Using profile industry: '{profile_industry}'")
        elif mode == "chat" and (context.get("location") or context.get("company_type")):
            if not strict_industry_mode:
                result["industry"] = "Technology"
                logger.warning(f"[{thread_id}] BROADENING: No industry, defaulting to Technology")
        if context.get("current_role") and "industry" not in result:
            logger.warning(f"[{thread_id}] current_role present but no target_industry")

    return result


def _resolve_location(
    context: Dict[str, Any],
    search_ctx,
    user_profile: Dict[str, Any],
    mode: str,
    thread_id: str,
) -> str | None:
    """Resolve location with SearchContext and profile fallback."""
    if context.get("location"):
        return context["location"]
    if search_ctx and search_ctx.location:
        logger.info(f"[{thread_id}] SEARCH_CTX: Using preserved location: '{search_ctx.location}'")
        return search_ctx.location
    if mode == "browse" and user_profile and user_profile.get("target_location"):
        logger.info(f"[{thread_id}] PROFILE FALLBACK (browse): Using profile location: '{user_profile['target_location']}'")
        return user_profile["target_location"]
    return None


def _resolve_company_type(context: Dict[str, Any], search_ctx) -> str | None:
    """Resolve company_type with SearchContext fallback."""
    return context.get("company_type") or (search_ctx.company_type if search_ctx else None)


def _resolve_company_name(context: Dict[str, Any], search_ctx) -> str | None:
    """Resolve company_name with SearchContext fallback."""
    return context.get("company") or (search_ctx.company_name if search_ctx else None)


def _add_explicit_preference_filters(context: Dict[str, Any], filters: Dict[str, Any]) -> None:
    """Add visa/salary/language to hard filters ONLY if explicit in context."""
    for ctx_key in ("visa_sponsorship", "min_salary", "working_language"):
        val = context.get(ctx_key)
        if val:
            filters[ctx_key] = val


def _apply_post_processing(
    params: Dict[str, Any],
    state: ConversationState,
    context: Dict[str, Any],
    thread_id: str,
) -> None:
    """Post-processing applied to ALL branches: exclusions, metadata pass-through, raw_user_term."""
    intent = context["intent"]

    # Exclusion logic
    turn_type = context.get("turn_type", "")
    should_exclude = intent in ["get_more_results", "new_search"] or (
        intent == "search_companies" and turn_type not in ["refinement"]
    )
    if should_exclude and not params.get("exclusions"):
        shown_companies = context.get("shown_companies", [])
        if shown_companies:
            shown_names = [c.get("name") for c in shown_companies if c.get("name")]
            if shown_names:
                params["exclusions"] = shown_names
                logger.info(f"[{thread_id}] Added {len(shown_names)} exclusions (intent={intent}, turn_type={turn_type})")
    else:
        logger.info(f"[{thread_id}] Skipping exclusions for refinement (intent={intent}, turn_type={turn_type})")

    # Strip empty filter values
    params["filters"] = {k: v for k, v in params["filters"].items() if v}

    # Normalized keys
    normalized_keys = state.get("normalized_keys", {})
    if normalized_keys:
        params["filters"]["_normalized_keys"] = normalized_keys
        logger.info(f"[{thread_id}] PHASE1A: Added normalized_keys to filters: {normalized_keys}")

    # Explicit fields
    normalization_metadata = state.get("normalization_metadata", {})
    explicit_fields = normalization_metadata.get("explicit_fields", {})
    if explicit_fields:
        params["filters"]["_explicit_fields"] = explicit_fields
        logger.info(f"[{thread_id}] EXPLICIT FIELDS: {list(explicit_fields.keys())}")

    # Legacy constraint_modifiers
    constraint_modifiers = normalization_metadata.get("constraint_modifiers", {})
    if constraint_modifiers:
        params["filters"]["constraint_modifiers"] = constraint_modifiers
        logger.debug(f"[{thread_id}] Legacy constraint_modifiers: {constraint_modifiers}")

    # Refinement keywords
    refinement_keywords = state.get("refinement_keywords", [])
    if refinement_keywords:
        params["filters"]["_refinement_keywords"] = refinement_keywords
        logger.info(f"[{thread_id}] P0: Added refinement_keywords to filters: {refinement_keywords}")

    # P->I Graph Walk
    industry_key = normalized_keys.get("target_industry") if normalized_keys else None
    profession_key = normalized_keys.get("target_role") or normalized_keys.get("current_role") if normalized_keys else None
    has_industry_filter = params["filters"].get("industry") or params["filters"].get("industries")
    if profession_key and not industry_key and not has_industry_filter:
        try:
            from services.intelligence.career_graph_service import CareerGraphService
            service = CareerGraphService()
            industry_matches = service.get_industries(profession_key, limit=3)
            if industry_matches:
                suggested_industries = [ind.to_name for ind in industry_matches]
                params["filters"]["industries"] = suggested_industries
                logger.info(f"[{thread_id}] PHASE1B: P->I expansion: profession='{profession_key}' -> industries={suggested_industries}")
        except (ImportError, AttributeError, RuntimeError, ValueError, TypeError, KeyError) as e:
            logger.warning(f"[{thread_id}] PHASE1B: P->I expansion failed: {e}")

    # Raw user term extraction
    raw_user_term = None
    raw_extractions = state.get("raw_extractions", [])
    logger.info(f"[{thread_id}] DEBUG raw_extractions type={type(raw_extractions).__name__}, len={len(raw_extractions) if isinstance(raw_extractions, list) else 'N/A'}")
    if raw_extractions and isinstance(raw_extractions, list):
        for raw in raw_extractions:
            if isinstance(raw, dict):
                field_hint = raw.get("field_hint", "")
                type_hint = raw.get("type_hint", "")
                logger.info(f"[{thread_id}] DEBUG raw_extraction entry: field_hint='{field_hint}', type_hint='{type_hint}', term='{raw.get('term')}'")
                if "industry" in field_hint.lower() or type_hint == "industry":
                    raw_user_term = raw.get("term")
                    if raw_user_term:
                        logger.info(f"[{thread_id}] Found raw_user_term from raw_extractions: '{raw_user_term}'")
                    break

    if not raw_user_term:
        field_results = normalization_metadata.get("field_results", {})
        industry_result = field_results.get("target_industry", {})
        logger.info(f"[{thread_id}] DEBUG field_results keys={list(field_results.keys())}, industry_result type={type(industry_result).__name__}, raw_input={industry_result.get('raw_input') if isinstance(industry_result, dict) else 'N/A'}")
        if isinstance(industry_result, dict):
            raw_user_term = industry_result.get("raw_input")
            if raw_user_term:
                logger.info(f"[{thread_id}] Found raw_user_term from normalization_metadata: '{raw_user_term}'")

    params["raw_user_term"] = raw_user_term
    if raw_user_term:
        params["filters"]["_raw_user_term"] = raw_user_term


# ============================================
# BUILD SEARCH PARAMETERS
# ============================================

def build_search_parameters(
    context: Dict[str, Any],
    state: ConversationState,
    thread_id: str,
    mode: str = "chat"
) -> Dict[str, Any]:
    """Build search parameters with multi-strategy enabled.

    Branches:
      1A: get_more_results + current_search
      1B: get_more_results + SearchContext fallback
      2:  search_companies + current_search (not force_fresh)
      3:  search_companies + force_fresh_search
      4:  search_companies (default)
    """
    conversation_context = state.get("conversation_context", {})
    force_fresh_search = conversation_context.get("force_fresh_search", False)
    current_search = conversation_context.get("current_search")
    user_profile = state.get("profile", {})
    search_ctx = get_search_context(state)
    intent = context["intent"]

    logger.info(f"[{thread_id}] Building search parameters (mode={mode}, intent={intent})")

    params = {
        "limit": MAX_COMPANIES_PER_SEARCH,
        "offset": 0,
        "filters": {},
        "search_strategies": ["text_search", "exact_match", "fuzzy_match"],
        "ranking_factors": {
            "relevance_weight": 0.4,
            "recency_weight": 0.2,
            "completeness_weight": 0.2,
            "user_preference_weight": 0.2
        },
        "exclusions": []
    }

    # Strict mode: only when user explicitly provided target_industry
    target_industry = context.get("target_industry")
    strict_industry_mode = context.get("strict_industry", bool(target_industry))
    params["strict_industry"] = strict_industry_mode
    params["original_industry"] = target_industry
    if target_industry:
        params["filters"]["industry"] = target_industry
    if strict_industry_mode:
        logger.info(f"[{thread_id}] STRICT_INDUSTRY_MODE: enabled for '{target_industry}'")

    # ── BRANCH 1: get_more_results ──
    if intent == "get_more_results":
        current_search = conversation_context.get("current_search")

        if current_search:
            # Branch 1A: copy current_search + apply refinements
            logger.info(f"[{thread_id}] BRANCH 1A: get_more + current_search")
            params["filters"] = {
                k: v for k, v in current_search.items()
                if k not in ["created_at", "timestamp", "intent", "confidence"]
            }

            normalized = state.get("normalized_fields", {})
            extracted = state.get("extracted_fields", {})
            refinements_added = []
            for field in ["target_company_type", "location", "skills", "work_preferences"]:
                new_value = normalized.get(field) or extracted.get(field)
                if new_value and new_value != params["filters"].get(field.replace("target_", "")):
                    if field == "target_company_type":
                        params["filters"]["company_type"] = new_value
                    elif field == "work_preferences":
                        params["filters"]["remote_friendly"] = "remote" in _safe_lower(new_value)
                    else:
                        params["filters"][field.replace("target_", "")] = new_value
                    refinements_added.append(f"{field}: {new_value}")
            if refinements_added:
                logger.info(f"[{thread_id}] Continuation with refinements: {refinements_added}")

            params["offset"] = 0
            shown_names = [c["name"] for c in context.get("shown_companies", []) if c.get("name")]
            params["exclusions"] = shown_names
            logger.info(f"[{thread_id}] Continuation with {len(params['exclusions'])} exclusions")

            # Cross-industry enrichment
            apply_cross_industry_filter_enrichment(params["filters"], context, thread_id)
        else:
            # Branch 1B: SearchContext fallback
            logger.info(f"[{thread_id}] BRANCH 1B: get_more + SearchContext fallback")
            if not search_ctx.is_empty():
                params["filters"] = {}
                if search_ctx.industry:
                    params["filters"]["industry"] = search_ctx.industry
                if search_ctx.location:
                    params["filters"]["location"] = search_ctx.location
                if search_ctx.role:
                    params["filters"]["role"] = search_ctx.role
                if search_ctx.company_type:
                    params["filters"]["company_type"] = search_ctx.company_type
            else:
                if not strict_industry_mode:
                    params["filters"] = {"industry": "Technology"}
                    logger.warning(f"[{thread_id}] BROADENING: SearchContext empty, using Technology default")

            # Cross-industry enrichment
            apply_cross_industry_filter_enrichment(params["filters"], context, thread_id)

        # Soft preferences for ALL get_more branches
        soft_prefs = build_soft_preferences(params["filters"], user_profile, thread_id)
        if soft_prefs:
            params["soft_preferences"] = soft_prefs

    # ── BRANCH 2/3/4: search_companies / new_search ──
    elif intent in ["search_companies", "new_search"]:
        if current_search and not force_fresh_search:
            # Branch 2: existing current_search
            logger.info(f"[{thread_id}] BRANCH 2: search + current_search")
            filters = {}

            # Industry resolution: search_ctx > context > education > current_role warning
            if search_ctx.industry:
                filters["industry"] = search_ctx.industry
            elif context.get("target_industry"):
                filters["industry"] = context["target_industry"]
            elif context.get("education"):
                filters["industry"] = context["education"]
            elif context.get("current_role") and not filters.get("industry"):
                logger.warning(f"[{thread_id}] current_role present but no target_industry")

            # Location
            if search_ctx.location:
                filters["location"] = search_ctx.location
            elif context.get("location"):
                filters["location"] = context["location"]

            # Company type & name
            ct = _resolve_company_type(context, search_ctx)
            if ct:
                filters["company_type"] = ct
            cn = _resolve_company_name(context, search_ctx)
            if cn:
                filters["company_name"] = cn

            # Dual industry
            if context.get("original_target_industry") and context["original_target_industry"] != filters.get("industry"):
                filters["original_industry"] = context["original_target_industry"]

            # Role
            role = resolve_target_role(context, user_profile, mode, thread_id)
            if role:
                filters["target_role"] = role

            apply_cross_industry_filter_enrichment(filters, context, thread_id)
            params["filters"] = filters

            # Soft preferences
            soft_prefs = build_soft_preferences(filters, user_profile, thread_id)
            if soft_prefs:
                params["soft_preferences"] = soft_prefs

        elif force_fresh_search:
            # Branch 3: force fresh
            logger.info(f"[{thread_id}] BRANCH 3: force_fresh_search")
            filters = {}

            # Industry: fresh context > education > search_ctx > current_role warning
            if context.get("target_industry"):
                filters["industry"] = context["target_industry"]
                if search_ctx.industry and search_ctx.industry != context["target_industry"]:
                    logger.info(f"[{thread_id}] Previous industry was: '{search_ctx.industry}'")
            elif context.get("education"):
                filters["industry"] = context["education"]
            elif search_ctx.industry:
                filters["industry"] = search_ctx.industry
            elif context.get("current_role") and not filters.get("industry"):
                logger.warning(f"[{thread_id}] current_role present but no target_industry")

            # Location
            if context.get("location"):
                filters["location"] = context["location"]
            elif search_ctx.location:
                filters["location"] = search_ctx.location

            # Company type & name
            if context.get("company_type"):
                filters["company_type"] = context["company_type"]
            if context.get("company"):
                filters["company_name"] = context["company"]

            # Dual industry
            if context.get("original_target_industry") and context["original_target_industry"] != filters.get("industry"):
                filters["original_industry"] = context["original_target_industry"]

            # Role
            role = resolve_target_role(context, user_profile, mode, thread_id)
            if role:
                filters["target_role"] = role

            apply_cross_industry_filter_enrichment(filters, context, thread_id)
            params["filters"] = filters

            # Soft preferences
            soft_prefs = build_soft_preferences(filters, user_profile, thread_id)
            if soft_prefs:
                params["soft_preferences"] = soft_prefs

        else:
            # Branch 4: default (no current_search, no force_fresh)
            logger.info(f"[{thread_id}] BRANCH 4: default (direct extraction)")
            filters = {}
            query_override_info = {}

            # Industry resolution with profile override tracking
            industry_info = _resolve_industry(context, search_ctx, user_profile, mode, strict_industry_mode, thread_id)
            filters.update(industry_info)
            if context.get("target_industry"):
                profile_industry = user_profile.get("target_industry")
                if profile_industry and profile_industry != context["target_industry"]:
                    query_override_info["industry"] = {
                        "query_value": context["target_industry"],
                        "profile_value": profile_industry
                    }

            # Location
            loc = _resolve_location(context, search_ctx, user_profile, mode, thread_id)
            if loc:
                filters["location"] = loc

            # Company type & name
            ct = _resolve_company_type(context, search_ctx)
            if ct:
                filters["company_type"] = ct

            # Explicit preference filters (visa, salary, language)
            _add_explicit_preference_filters(context, filters)

            # Soft preferences
            soft_prefs = build_soft_preferences(filters, user_profile, thread_id)
            if soft_prefs:
                params["soft_preferences"] = soft_prefs

            # Role
            role = resolve_target_role(context, user_profile, mode, thread_id)
            if role:
                filters["target_role"] = role

            params["hard_filter_fields"] = list(filters.keys())
            logger.info(f"[{thread_id}] HARD FILTERS: {params['hard_filter_fields']}")

            apply_cross_industry_filter_enrichment(filters, context, thread_id)
            params["filters"] = filters

            if query_override_info:
                params["query_override_info"] = query_override_info

    # ── POST-PROCESSING (all branches) ──
    _apply_post_processing(params, state, context, thread_id)

    logger.info(f"[{thread_id}] Parameters built: filters={params['filters']}, offset={params['offset']}, raw_user_term='{params.get('raw_user_term')}'")
    return params


# ============================================
# BACKWARD COMPATIBILITY ALIASES
# ============================================
_gather_search_context = gather_search_context
_build_search_parameters = build_search_parameters
_extract_cross_industry_enrichments = extract_cross_industry_enrichments
_apply_cross_industry_filter_enrichment = apply_cross_industry_filter_enrichment
