# backend/graph/nodes/search/context.py
"""
Search Context Management

REFACTOR PHASE 8: Moved from legacy.py

Functions for gathering and building search context from conversation state:
- _gather_search_context: Gather comprehensive search context
- _build_search_parameters: Build search parameters with multi-strategy enabled
- _extract_cross_industry_enrichments: Extract cross-industry enrichments
- _apply_cross_industry_filter_enrichment: Apply cross-industry filter enrichment
- build_priority_context: Build priority metadata for job verification
- is_high_priority: Check if priority field indicates high importance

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
    "build_priority_context",
    "is_high_priority",
    "PRIORITY_TO_COMPANY_FIELD",
    # Backward compatibility aliases (underscore-prefixed)
    "_gather_search_context",
    "_build_search_parameters",
    "_extract_cross_industry_enrichments",
    "_apply_cross_industry_filter_enrichment",
]


# ============================================
# PRIORITY FIELD MAPPING
# ============================================

# Maps user priority fields to company fields for ranking
PRIORITY_TO_COMPANY_FIELD = {
    # Profile field → (company field, check type)
    'purpose_culture_priority': ('culture_keywords', 'has_data'),
    'diversity_inclusion_priority': ('diversity_inclusion', 'has_data'),
    'work_life_balance_priority': ('work_life_balance_score', 'has_value'),
    'career_growth_priority': ('learning_development_programs', 'has_data'),
    'tech_stack_priority': ('tech_stack', 'has_data'),
    'location_flexibility_priority': ('remote_friendly', 'is_true')
}


# ============================================
# PRIORITY CONTEXT HELPERS
# ============================================

def is_high_priority(value):
    """
    Check if priority field indicates high importance.

    Args:
        value: Priority value (int 1-5 or string "Important"/"Very important")

    Returns:
        bool: True if priority is high (4-5 or Important/Very important)
    """
    if isinstance(value, int):
        return value >= 4
    if isinstance(value, str):
        return value in ["Important", "Very important"]
    return False


def build_priority_context(user_profile, logger, thread_id):
    """
    Build metadata context for high-priority preferences.

    These are NOT hard filters (we don't exclude companies).
    Instead, they're passed to job verification for semantic scoring.

    Args:
        user_profile: User's profile dictionary
        logger: Logger instance
        thread_id: Thread ID for logging

    Returns:
        Dict: Priority context with mappings to company fields

    Example:
        {
            "purpose_culture_priority": {
                "value": "Important",
                "target_field": "culture_keywords",
                "check_type": "has_data"
            }
        }
    """
    priority_context = {}

    for profile_key, (company_field, check_type) in PRIORITY_TO_COMPANY_FIELD.items():
        priority_value = user_profile.get(profile_key)

        if is_high_priority(priority_value):
            priority_context[profile_key] = {
                'value': priority_value,
                'target_field': company_field,
                'check_type': check_type
            }
            logger.info(f"🎯 [{thread_id}] High priority detected: {profile_key} = {priority_value} → checking {company_field}")

    return priority_context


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
            "target_role": normalized.get("target_role") or extracted.get("target_role") or (user_profile.get("current_role") if user_profile else None),
            "original_target_industry": current_search.get("original_target_industry") if current_search else None,
            "original_location": current_search.get("original_location") if current_search else None,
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
                "target_role": normalized.get("target_role") or extracted.get("target_role") or (user_profile.get("current_role") if user_profile else None),  # FIX (2024-12-05): Fallback to current_role if no target_role
                "original_target_industry": extracted.get("target_industry"),
                "original_location": extracted.get("location"),
                "original_education": extracted.get("education"),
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
                "target_role": normalized.get("target_role") or extracted.get("target_role") or (user_profile.get("current_role") if user_profile else None),  # FIX (2024-12-05): Fallback to current_role if no target_role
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

            normalization_metadata = state.get("normalization_metadata", {})

            # Helper function to extract raw_input safely
            def get_raw_input(field_name):
                if normalization_metadata.get(field_name):
                    return normalization_metadata[field_name].get("raw_input")
                return None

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
                "target_role": normalized.get("target_role") or extracted.get("target_role") or (user_profile.get("current_role") if user_profile else None),  # FIX (2024-12-05): Fallback to current_role if no target_role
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
# BUILD SEARCH PARAMETERS
# ============================================

def build_search_parameters(
    context: Dict[str, Any],
    state: ConversationState,
    thread_id: str,
    mode: str = "chat"  # "chat" or "browse" - controls profile fallback behavior
) -> Dict[str, Any]:
    """
    REFACTORED: Build search parameters with multi-strategy enabled

    STEP 1.1 FIX: Added sticky_context as fallback for industry/location
    sticky_context preserves values across multi-turn conversations when
    user refines search (e.g., "startup only please" after "travel in netherlands")

    EXPLICIT vs PROFILE FIX (2025-01-06):
    - /chat: Hard filters come ONLY from context fields (explicit in query)
    - /browse: Industry+location from profile are hard (defines search space)
    - Other profile fields (company_type, visa, etc.) are SOFT preferences (scoring only)
    """

    logger.info(f"[{thread_id}] Building search parameters (mode={mode})")

    conversation_context = state.get("conversation_context", {})
    force_fresh_search = conversation_context.get("force_fresh_search", False)
    current_search = conversation_context.get("current_search")

    # FIX (2024-12-06): Load user_profile at function start to avoid NameError
    # Previously defined only in nested if/else blocks (lines 2855, 2877)
    # Caused NameError when industry specified but location not specified
    user_profile = state.get("profile", {})

    # STEP 1.1: Get sticky_context for multi-turn fallback
    active_context = state.get("active_context", {})
    sticky_context = active_context.get("sticky_context", {})

    # MIGRATION (Phase 2): Use SearchContext as unified read point
    # SearchContext consolidates current_search + sticky_context + normalized_fields
    search_ctx = get_search_context(state)
    logger.info(f"[{thread_id}] 🔍 SEARCH_CONTEXT: {search_ctx}")

    logger.info(f"[{thread_id}] 🔍 FORCE_FRESH_SEARCH: {force_fresh_search}")
    logger.info(f"[{thread_id}] 🔍 HAS_CURRENT_SEARCH: {bool(current_search)}")
    logger.info(f"[{thread_id}] 🔍 STICKY_CONTEXT: industry='{sticky_context.get('industry')}', location='{sticky_context.get('location')}'")

    intent = context["intent"]

    params = {
        "limit": MAX_COMPANIES_PER_SEARCH,
        "offset": 0,
        "filters": {},
        # REFACTORED (2024-12-30): text_search is PRIMARY, semantic_search removed
        "search_strategies": ["text_search", "exact_match", "fuzzy_match"],
        "ranking_factors": {
            "relevance_weight": 0.4,
            "recency_weight": 0.2,
            "completeness_weight": 0.2,
            "user_preference_weight": 0.2
        },
        "exclusions": []
    }

    # STRICT MODE: Enabled only when USER explicitly provided industry (target_industry)
    # NOT when industry is derived/defaulted from profile/normalization
    target_industry = context.get("target_industry")  # User-provided only
    strict_industry_mode = context.get("strict_industry", bool(target_industry))
    params["strict_industry"] = strict_industry_mode
    params["original_industry"] = target_industry  # For logging/message (None if not user-provided)

    # CRITICAL: Ensure filters["industry"] is set when strict mode is on
    # Otherwise _supabase_broad_search will return empty by guard
    if target_industry:
        params["filters"]["industry"] = target_industry

    if strict_industry_mode:
        logger.info(f"[{thread_id}] STRICT_INDUSTRY_MODE: enabled for '{target_industry}'")

    if intent == "get_more_results":
        current_search = conversation_context.get("current_search")

        if current_search:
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

            shown_names = []
            for company in context.get("shown_companies", []):
                if company.get("name"):
                    shown_names.append(company["name"])

            params["exclusions"] = shown_names

            logger.info(f"[{thread_id}] Continuation with {len(params['exclusions'])} exclusions")
        else:
            # REFACTORED: Use SearchContext single source of truth (eliminates 3-level fallback chain)
            search_ctx = get_search_context(state)

            if not search_ctx.is_empty():
                params["filters"] = {}
                if search_ctx.industry:
                    params["filters"]["industry"] = search_ctx.industry
                    logger.info(f"✅ SEARCHCONTEXT [{thread_id}]: get_more_results using industry: '{search_ctx.industry}'")
                if search_ctx.location:
                    params["filters"]["location"] = search_ctx.location
                    logger.info(f"✅ SEARCHCONTEXT [{thread_id}]: get_more_results using location: '{search_ctx.location}'")
                if search_ctx.role:
                    params["filters"]["role"] = search_ctx.role
                if search_ctx.company_type:
                    params["filters"]["company_type"] = search_ctx.company_type
            else:
                # Last resort: SearchContext is empty
                if not strict_industry_mode:
                    params["filters"] = {"industry": "Technology"}
                    logger.warning(f"[{thread_id}] ⚠️ BROADENING: SearchContext empty ({search_ctx}), using Technology default")
                # STRICT: Leave filters empty - return fewer results

    elif intent in ["search_companies", "new_search"]:
        if current_search and not force_fresh_search:
            logger.info(f"🔧 FILTER FIX [{thread_id}]: Using current_search context for search filters")
            logger.info(f"🔍 DEBUG [{thread_id}]: context keys = {list(context.keys())}")
            logger.info(f"🔍 DEBUG [{thread_id}]: current_role = {context.get('current_role')}")
            logger.info(f"🔍 DEBUG [{thread_id}]: target_industry = {context.get('target_industry')}")
            logger.info(f"🔍 DEBUG [{thread_id}]: education = {context.get('education')}")

            filters = {}

            # MIGRATION (Phase 2): Use SearchContext for industry (consolidates current_search + sticky_context)
            if search_ctx.industry:
                filters["industry"] = search_ctx.industry
                logger.info(f"✅ SEARCH_CTX [{thread_id}]: Using industry: '{search_ctx.industry}'")
            elif context.get("target_industry"):
                # Fallback: raw context field (shouldn't happen if SearchContext working)
                filters["industry"] = context["target_industry"]
                logger.info(f"[{thread_id}] Fallback to context target_industry: '{context['target_industry']}'")
            elif context.get("education"):
                filters["industry"] = context["education"]
                logger.info(f"[{thread_id}] Using education as industry: '{context['education']}'")
            elif context.get("current_role"):
                # Phase 3: Trust normalized target_industry from normalization node
                # Normalization already mapped profession → industry via ontology
                if not filters.get("industry"):
                    logger.warning(f"🔧 FILTER FIX [{thread_id}]: ⚠️ current_role present but no target_industry in normalized context - normalization should have filled this from profession '{context['current_role']}'")

            # MIGRATION (Phase 2): Use SearchContext for location (consolidates current_search + sticky_context)
            if search_ctx.location:
                filters["location"] = search_ctx.location
                logger.info(f"✅ SEARCH_CTX [{thread_id}]: Using location: '{search_ctx.location}'")
            elif context.get("location"):
                # Fallback: raw context field
                filters["location"] = context["location"]
                logger.info(f"[{thread_id}] Fallback to context location: '{context['location']}'")

            # MIGRATION (Phase 2): Use SearchContext for company_type
            if search_ctx.company_type:
                filters["company_type"] = search_ctx.company_type
                logger.info(f"✅ SEARCH_CTX [{thread_id}]: Using company_type: '{search_ctx.company_type}'")
            elif context.get("company_type"):
                filters["company_type"] = context["company_type"]
                logger.info(f"[{thread_id}] Fallback to context company_type: '{context['company_type']}'")

            # MIGRATION (Phase 2): Use SearchContext for company_name
            if search_ctx.company_name:
                filters["company_name"] = search_ctx.company_name
            elif context.get("company"):
                filters["company_name"] = context["company"]

            if context.get("original_target_industry") and context["original_target_industry"] != filters.get("industry"):
                filters["original_industry"] = context["original_target_industry"]
                logger.info(f"[{thread_id}] Dual industry search: merged='{filters.get('industry')}', original='{context['original_target_industry']}'")

            # Apply cross-industry enrichments to expand search
            apply_cross_industry_filter_enrichment(filters, context, thread_id)

            params["filters"] = filters
        elif force_fresh_search:
            logger.info(f"🚨 FORCED FRESH FILTER [{thread_id}]: Context change detected, building filters from fresh context")

            filters = {}

            # MIGRATION NOTE: In force_fresh_search, we prioritize fresh context over search_ctx
            # because search_ctx may contain stale current_search values we want to replace.
            # Fallback to search_ctx (which includes sticky_context) for multi-turn preservation.
            if context.get("target_industry"):
                filters["industry"] = context["target_industry"]
                logger.info(f"🚨 FRESH FILTER [{thread_id}]: Using NEW industry: '{context['target_industry']}'")
                # Log previous industry for debugging (from SearchContext)
                if search_ctx.industry and search_ctx.industry != context["target_industry"]:
                    logger.info(f"🚨 FRESH FILTER [{thread_id}]: Previous industry was: '{search_ctx.industry}'")
            elif context.get("education"):
                filters["industry"] = context["education"]
                logger.info(f"🚨 FRESH FILTER [{thread_id}]: Using education as industry: {context['education']}")
            elif search_ctx.industry:
                # MIGRATION (Phase 2): Fallback to SearchContext (includes sticky_context)
                filters["industry"] = search_ctx.industry
                logger.info(f"✅ SEARCH_CTX [{thread_id}]: force_fresh fallback to preserved industry: '{search_ctx.industry}'")
            elif context.get("current_role"):
                # Phase 3: Trust normalized target_industry from normalization node
                if not filters.get("industry"):
                    logger.warning(f"🚨 FRESH FILTER [{thread_id}]: ⚠️ current_role present but no target_industry in normalized context - normalization should have filled this from profession '{context['current_role']}'")

            # MIGRATION (Phase 2): Location with SearchContext fallback
            if context.get("location"):
                filters["location"] = context["location"]
                logger.info(f"🚨 FRESH FILTER [{thread_id}]: Using NEW location: '{context['location']}'")
            elif search_ctx.location:
                # Fallback to SearchContext (includes sticky_context)
                filters["location"] = search_ctx.location
                logger.info(f"✅ SEARCH_CTX [{thread_id}]: force_fresh fallback to preserved location: '{search_ctx.location}'")

            if context.get("company_type"):
                filters["company_type"] = context["company_type"]
                logger.info(f"🚨 FRESH FILTER [{thread_id}]: Using NEW company_type: '{context['company_type']}'")

            if context.get("company"):
                filters["company_name"] = context["company"]

            if context.get("original_target_industry") and context["original_target_industry"] != filters.get("industry"):
                filters["original_industry"] = context["original_target_industry"]
                logger.info(f"🚨 FRESH FILTER [{thread_id}]: Dual industry search: normalized='{filters.get('industry')}', original='{context['original_target_industry']}'")

            # Apply cross-industry enrichments to expand search
            apply_cross_industry_filter_enrichment(filters, context, thread_id)

            params["filters"] = filters
        else:
            logger.info(f"🔧 FILTER FIX [{thread_id}]: No current_search context, using direct extraction")

            filters = {}

            # 🎯 QUERY PRIORITY FIX: Explicit user query ALWAYS takes precedence over profile
            # Priority order: 1) Query extraction 2) User profile 3) Fallback defaults

            # Track if we're overriding profile with query (for response generation)
            query_override_info = {}

            if context.get("target_industry"):
                # User explicitly specified industry in their query - USE IT!
                filters["industry"] = context["target_industry"]
                if context.get("original_target_industry") and context["original_target_industry"] != context["target_industry"]:
                    filters["original_industry"] = context["original_target_industry"]
                logger.info(f"✅ [{thread_id}] QUERY PRIORITY: Using explicit industry from query: '{context['target_industry']}'")

                # Check if this overrides profile (user_profile already loaded at function start)
                profile_industry = user_profile.get("target_industry") or user_profile.get("current_industry")
                if profile_industry and profile_industry != context["target_industry"]:
                    query_override_info["industry"] = {
                        "query_value": context["target_industry"],
                        "profile_value": profile_industry
                    }
                    logger.info(f"🔀 [{thread_id}] OVERRIDE DETECTED: Query industry '{context['target_industry']}' overrides profile industry '{profile_industry}'")

            elif context.get("education"):
                # User specified education field
                filters["industry"] = context["education"]
                if context.get("original_education") and context["original_education"] != context["education"]:
                    filters["original_industry"] = context["original_education"]
                logger.info(f"✅ [{thread_id}] QUERY PRIORITY: Using education as industry: {context['education']}")
            else:
                # No explicit industry in query - check SearchContext first, then profile as fallback
                # MIGRATION (Phase 2): Use SearchContext (includes sticky_context)
                if search_ctx.industry:
                    filters["industry"] = search_ctx.industry
                    logger.info(f"✅ SEARCH_CTX [{thread_id}]: Using preserved industry: '{search_ctx.industry}'")
                else:
                    # user_profile already loaded at function start
                    profile_industry = user_profile.get("target_industry") or user_profile.get("current_industry")

                    # FIX (2025-01-06): Profile fallback ONLY for /browse mode
                    if mode == "browse" and profile_industry:
                        # /browse ONLY: profile industry is hard (defines search space)
                        filters["industry"] = profile_industry
                        logger.info(f"📊 [{thread_id}] PROFILE FALLBACK (browse): Using profile industry: '{profile_industry}'")
                    # /chat mode: Don't add profile industry to hard filters
                    # Profile industry will be used for scoring boost via soft_preferences

                    # Log warnings for edge cases (both modes)
                    if context.get("current_role") and "industry" not in filters:
                        # current_role present but no target_industry - normalization may have failed
                        logger.warning(f"⚠️ [{thread_id}] current_role present but no target_industry - normalization may have failed")

                    # Legacy default to Technology (only for /chat when no industry)
                    # FIX (2025-01-06): Only apply this default for /chat mode, NOT /browse
                    if mode == "chat" and "industry" not in filters and (context.get("location") or context.get("company_type")):
                        # Only location/company_type specified
                        if not strict_industry_mode:
                            # LEGACY: Only default to Technology when no industry was specified
                            filters["industry"] = "Technology"
                            logger.warning(f"[{thread_id}] ⚠️ BROADENING: No industry, defaulting to Technology")
                        # STRICT: Leave industry empty - return fewer results

            # MIGRATION (Phase 2): Location with SearchContext fallback
            # FIX (2025-01-06): Profile fallback ONLY for /browse mode
            if context.get("location"):
                filters["location"] = context["location"]
            elif search_ctx.location:
                filters["location"] = search_ctx.location
                logger.info(f"✅ SEARCH_CTX [{thread_id}]: Using preserved location: '{search_ctx.location}'")
            elif mode == "browse" and user_profile.get("target_location"):
                # /browse ONLY: profile location is hard (defines search space)
                filters["location"] = user_profile["target_location"]
                logger.info(f"📊 [{thread_id}] PROFILE FALLBACK (browse): Using profile target_location: '{user_profile['target_location']}'")
            # /chat: If not in context, don't add to hard filters (scoring will handle)

            # MIGRATION (Phase 2): Company type with SearchContext fallback
            # FIX (2025-01-06): REMOVED profile fallback - company_type is SOFT preference
            if context.get("company_type"):
                filters["company_type"] = context["company_type"]
                logger.info(f"[{thread_id}] ✅ Added company_type filter: '{context['company_type']}'")
            elif search_ctx.company_type:
                filters["company_type"] = search_ctx.company_type
                logger.info(f"✅ SEARCH_CTX [{thread_id}]: Using preserved company_type: '{search_ctx.company_type}'")
            # REMOVED: Profile fallback for company_type - now SOFT preference only
            # Profile company_type will be used for scoring boost, not hard filter

            # NOTE: role and skills removed from company search filters (2024-12-04)
            # Companies hire for MANY roles and have MANY departments
            # Role/skills filtering moved to job search for better coverage
            # See PARAMETER_FLOW_ANALYSIS.md for updated hierarchy

            # ============================================
            # PREFERENCE FIELDS - FIX (2025-01-06): NO PROFILE FALLBACK
            # These are SOFT preferences (scoring boost only), not hard filters
            # Profile values will be used for ranking, not exclusion
            # ============================================

            # Visa sponsorship requirement - Hard ONLY if explicit in context
            if context.get("visa_sponsorship"):
                filters["visa_sponsorship"] = context["visa_sponsorship"]
                logger.info(f"[{thread_id}] ✅ Added visa filter (explicit): '{context['visa_sponsorship']}'")
            # REMOVED: Profile fallback for visa - now SOFT preference only

            # Minimum salary requirement - Hard ONLY if explicit in context
            if context.get("min_salary"):
                filters["min_salary"] = context["min_salary"]
                logger.info(f"[{thread_id}] ✅ Added min_salary filter (explicit): {context['min_salary']}")
            # REMOVED: Profile fallback for min_salary - now SOFT preference only

            # Working language preference - Hard ONLY if explicit in context
            if context.get("working_language"):
                filters["working_language"] = context["working_language"]
                logger.info(f"[{thread_id}] ✅ Added working_language filter (explicit): '{context['working_language']}'")
            # REMOVED: Profile fallback for working_language - now SOFT preference only

            # ============================================
            # BUILD SOFT PREFERENCES FOR SCORING (2025-01-06)
            # Profile fields not in hard_filters go here for ranking boost
            # ============================================
            soft_preferences = {}
            PREFERENCE_FIELD_MAPPINGS = {
                "target_industry": "industry",
                "target_location": "location",
                "target_company_type": "company_type",
                "visa_sponsorship_required": "visa_sponsorship",
                "min_salary_fulltime": "min_salary",
                "working_language_pref": "working_language",
            }

            for profile_key, filter_key in PREFERENCE_FIELD_MAPPINGS.items():
                if filter_key not in filters and user_profile.get(profile_key):
                    soft_preferences[filter_key] = user_profile[profile_key]

            if soft_preferences:
                # Store as SEPARATE top-level key, NOT inside filters
                params["soft_preferences"] = soft_preferences
                logger.info(f"📊 [{thread_id}] SOFT PREFERENCES (scoring only): {list(soft_preferences.keys())}")

            # Track hard filter fields for debugging/testing
            params["hard_filter_fields"] = list(filters.keys())
            logger.info(f"🔒 [{thread_id}] HARD FILTERS: {params['hard_filter_fields']}")

            # ============================================
            # PRIORITY CONTEXT (metadata for job verification, not filters)
            # ============================================
            priority_context = build_priority_context(user_profile, logger, thread_id)
            if priority_context:
                params["priority_context"] = priority_context
                logger.info(f"🎯 [{thread_id}] Built priority context with {len(priority_context)} high priorities")

            # Apply cross-industry enrichments to expand search
            apply_cross_industry_filter_enrichment(filters, context, thread_id)

            params["filters"] = filters

            # Store query override info for response generation
            if query_override_info:
                params["query_override_info"] = query_override_info

    # EXCLUSION LOGIC: Only exclude shown companies when user wants MORE/DIFFERENT results
    # Do NOT exclude for preference refinements (e.g., "prefer backend engineers") - user wants to re-see relevant ones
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

    params["filters"] = {k: v for k, v in params["filters"].items() if v}

    # ═══════════════════════════════════════════════════════════════
    # PHASE 1A: Pass normalized_keys to search strategies for key-first lookup
    # Keys come from normalization node and enable consistent ontology-based search
    # ═══════════════════════════════════════════════════════════════
    normalized_keys = state.get("normalized_keys", {})
    if normalized_keys:
        params["filters"]["_normalized_keys"] = normalized_keys
        logger.info(f"[{thread_id}] 🔑 PHASE1A: Added normalized_keys to filters: {normalized_keys}")

    # ═══════════════════════════════════════════════════════════════
    # SIMPLIFIED (2024-12-30): Pass explicit_fields instead of constraint_strength
    # - constraint_strength REMOVED - using data-aware filtering
    # - explicit_fields used for scoring boosts (explicit mention = higher weight)
    # ═══════════════════════════════════════════════════════════════
    normalization_metadata = state.get("normalization_metadata", {})

    # Pass explicit_fields for scoring boosts
    explicit_fields = normalization_metadata.get("explicit_fields", {})
    if explicit_fields:
        params["filters"]["_explicit_fields"] = explicit_fields
        logger.info(f"[{thread_id}] 🔑 EXPLICIT FIELDS: {list(explicit_fields.keys())}")

    # Legacy constraint_modifiers - kept for backward compat with older code paths
    constraint_modifiers = normalization_metadata.get("constraint_modifiers", {})
    if constraint_modifiers:
        params["filters"]["constraint_modifiers"] = constraint_modifiers
        logger.debug(f"[{thread_id}] Legacy constraint_modifiers: {constraint_modifiers}")

    # P0 Anchor Fix: Pass refinement_keywords for scoring bonus
    refinement_keywords = state.get("refinement_keywords", [])
    if refinement_keywords:
        params["filters"]["_refinement_keywords"] = refinement_keywords
        logger.info(f"[{thread_id}] 🔑 P0: Added refinement_keywords to filters: {refinement_keywords}")

    # ═══════════════════════════════════════════════════════════════
    # PHASE 1B: P→I Graph Walk - Profession-based industry expansion
    # When user mentions profession but NO industry, suggest relevant industries
    # Uses existing profession_to_industries.json edges
    # ═══════════════════════════════════════════════════════════════
    industry_key = normalized_keys.get("target_industry") if normalized_keys else None
    profession_key = normalized_keys.get("target_role") or normalized_keys.get("current_role") if normalized_keys else None

    # Only expand if: profession exists, no industry specified, and no industry in filters
    # Check BOTH singular and plural forms to respect user's explicit industry intent
    has_industry_filter = params["filters"].get("industry") or params["filters"].get("industries")
    if profession_key and not industry_key and not has_industry_filter:
        try:
            from services.intelligence.career_graph_service import CareerGraphService
            service = CareerGraphService()
            industry_matches = service.get_industries(profession_key, limit=3)

            if industry_matches:
                # Get canonical names for string search compatibility
                suggested_industries = [ind.to_name for ind in industry_matches]
                params["filters"]["industries"] = suggested_industries
                logger.info(
                    f"[{thread_id}] 🔑 PHASE1B: P→I expansion: "
                    f"profession='{profession_key}' → industries={suggested_industries}"
                )
        except Exception as e:
            # Non-blocking: if P→I lookup fails, continue without expansion
            logger.warning(f"[{thread_id}] PHASE1B: P→I expansion failed: {e}")

    # ═══════════════════════════════════════════════════════════════
    # INTENT-AWARE SEARCH: Extract raw_user_term for post-retrieval filtering
    # The raw term (e.g., "semiconductor") is needed to verify that results
    # match the user's actual intent, not just the canonical form (e.g., "Computer & Electronic Product Manufacturing")
    # ═══════════════════════════════════════════════════════════════
    raw_user_term = None

    # Method 1: Get from raw_extractions list
    raw_extractions = state.get("raw_extractions", [])
    if raw_extractions and isinstance(raw_extractions, list):
        for raw in raw_extractions:
            if isinstance(raw, dict):
                field_hint = raw.get("field_hint", "")
                type_hint = raw.get("type_hint", "")
                if "industry" in field_hint.lower() or type_hint == "industry":
                    raw_user_term = raw.get("term")
                    if raw_user_term:
                        logger.info(f"[{thread_id}] 🎯 Found raw_user_term from raw_extractions: '{raw_user_term}'")
                    break

    # Method 2: Fallback to normalization_metadata
    if not raw_user_term:
        normalization_metadata = state.get("normalization_metadata", {})
        field_results = normalization_metadata.get("field_results", {})
        industry_result = field_results.get("target_industry", {})
        if isinstance(industry_result, dict):
            raw_user_term = industry_result.get("raw_input")
            if raw_user_term:
                logger.info(f"[{thread_id}] 🎯 Found raw_user_term from normalization_metadata: '{raw_user_term}'")

    params["raw_user_term"] = raw_user_term

    logger.info(f"[{thread_id}] Parameters built: filters={params['filters']}, offset={params['offset']}, raw_user_term='{raw_user_term}'")

    return params


# ============================================
# BACKWARD COMPATIBILITY ALIASES
# ============================================
_gather_search_context = gather_search_context
_build_search_parameters = build_search_parameters
_extract_cross_industry_enrichments = extract_cross_industry_enrichments
_apply_cross_industry_filter_enrichment = apply_cross_industry_filter_enrichment
