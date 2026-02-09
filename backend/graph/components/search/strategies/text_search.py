# backend/graph/nodes/search/strategies/text_search.py
"""
Text Search Strategy

PRIMARY search strategy using data-aware filtering and ontology-based text matching.

Field weights (BM25F pattern):
- name = 100%
- industries = 80%
- description + producer = 60%
- description = 30%

MOVED FROM legacy.py - Phase 4 refactor
"""

from typing import Dict, List, Any
from supabase import Client
import logging

from core.field_coverage import can_hard_filter
from graph.components.search.utils import (
    get_ontology_fallback_terms,
    build_text_fallback_conditions,
)

logger = logging.getLogger(__name__)

__all__ = ["supabase_text_search"]


async def supabase_text_search(
    client: Client,
    filters: Dict,
    limit: int,
    offset: int,
    thread_id: str
) -> List[Dict]:
    """
    Primary text-based search with DATA-AWARE FILTERING.

    Hard filters applied based on field coverage:
    1. Always-safe: location_key, company_name, company_type, working_language
    2. Dynamic: work_env_type, visa_sponsorship (when can_hard_filter() = True)

    Soft filters (scoring boosts):
    - Industry: ontology text search (catches mismatched keys)
    - Other sparse fields: handled in scoring layer

    Example: "AI companies in London" finds companies tagged 'computer_systems'
    that mention 'AI' or 'machine learning' in their text fields.
    """
    logger.info(f"🔍 [{thread_id}] PRIMARY TEXT SEARCH with data-aware filtering")

    try:
        normalized_keys = filters.get("_normalized_keys", {})
        explicit_fields = filters.get("_explicit_fields", {})

        # Build base query
        query = client.table("companies").select("*")
        applied_filters = []

        # ═══════════════════════════════════════════════════════════════
        # ALWAYS-SAFE HARD FILTERS (high coverage, tested)
        # ═══════════════════════════════════════════════════════════════

        # Location (always hard, ~100% populated)
        location_key = normalized_keys.get("location")
        if location_key:
            query = query.eq("location_key", location_key)
            applied_filters.append(f"location_key={location_key}")

        # Company name (always hard when specified)
        company_name = filters.get("company_name")
        if company_name:
            query = query.ilike("name", f"%{company_name}%")
            applied_filters.append(f"name~={company_name}")

        # Company type (91% coverage, always safe)
        company_type = normalized_keys.get("company_type") or filters.get("company_type")
        if company_type:
            query = query.eq("company_type", company_type)
            applied_filters.append(f"company_type={company_type}")

        # Working language (96.8% coverage, critical for Europe)
        working_language = normalized_keys.get("working_language") or filters.get("working_language")
        if working_language:
            # working_languages is an array column
            query = query.contains("working_languages", [working_language])
            applied_filters.append(f"working_language={working_language}")

        # ═══════════════════════════════════════════════════════════════
        # DYNAMIC HARD FILTERS (coverage-based)
        # Only apply if field has >50% coverage, else soft boost in scoring
        # ═══════════════════════════════════════════════════════════════

        # Work environment type (remote/hybrid/onsite)
        work_env_type = filters.get("work_env_type") or normalized_keys.get("work_env_type")
        if work_env_type:
            if can_hard_filter("work_env_type"):
                query = query.eq("work_env_type", work_env_type)
                applied_filters.append(f"work_env_type={work_env_type} (hard)")
            else:
                logger.info(f"📊 [{thread_id}] work_env_type={work_env_type} → soft boost (sparse)")

        # Visa sponsorship
        visa_sponsorship = filters.get("visa_sponsorship") or normalized_keys.get("visa_sponsorship")
        if visa_sponsorship:
            if can_hard_filter("visa_sponsorship"):
                query = query.eq("visa_sponsorship", visa_sponsorship)
                applied_filters.append(f"visa_sponsorship={visa_sponsorship} (hard)")
            else:
                logger.info(f"📊 [{thread_id}] visa_sponsorship={visa_sponsorship} → soft boost (sparse)")

        # ═══════════════════════════════════════════════════════════════
        # INDUSTRY FILTERING (three-path strategy with hierarchy expansion)
        # Path 1: Try expanded industry terms FIRST (Week 2 feature)
        # Path 2: Fall back to single industry_key hard filter
        # Path 3: Fall back to synonym text expansion if keys return 0 results
        # ═══════════════════════════════════════════════════════════════

        industry_key = normalized_keys.get("target_industry")
        # Check for expanded industry terms from hierarchy expansion (Week 2 feature)
        industry_expanded = (
            filters.get("target_industry_expanded") or
            normalized_keys.get("target_industry_expanded")
        )
        is_industry_explicit = explicit_fields.get("target_industry", False) if isinstance(explicit_fields, dict) else "target_industry" in explicit_fields
        use_industry_hard_filter = False

        # Path 1: Use expanded industry terms if available (hierarchy expansion)
        if industry_expanded and isinstance(industry_expanded, list) and len(industry_expanded) > 1:
            # Use .in_() operator for multiple industry keys
            # Example: Healthcare → [Healthcare, Biotechnology, Medical Devices, Pharmaceuticals]
            query = query.in_("industry_key", industry_expanded)
            applied_filters.append(f"industry_key IN ({len(industry_expanded)} terms)")
            use_industry_hard_filter = True
            logger.info(
                f"🔑 [{thread_id}] INDUSTRY HIERARCHY EXPANSION: industry_key IN {industry_expanded[:5]}"
                f"{'...' if len(industry_expanded) > 5 else ''} ({len(industry_expanded)} total terms)"
            )

        elif industry_key and is_industry_explicit:
            # Path 2: Try hard filter on single industry_key
            # This ensures "AI companies" returns only companies with AI industry_key
            test_query = client.table("companies").select("id").eq("industry_key", industry_key).limit(1)
            test_result = test_query.execute()

            if test_result.data:
                # industry_key has data - use hard filter
                query = query.eq("industry_key", industry_key)
                applied_filters.append(f"industry_key={industry_key}")
                use_industry_hard_filter = True
                logger.info(f"🔑 [{thread_id}] INDUSTRY HARD FILTER: industry_key={industry_key} (explicit constraint)")
            else:
                # industry_key returns 0 - fall back to synonym expansion
                logger.warning(
                    f"⚠️ [{thread_id}] INDUSTRY FALLBACK: industry_key={industry_key} has 0 matches, "
                    f"using synonym expansion. DATA QUALITY ISSUE - consider fixing industry_key mappings."
                )

        if industry_key and not use_industry_hard_filter:
            # Path 3: Synonym expansion fallback
            # Used when: (a) industry not explicit, or (b) industry_key has no data
            ontology_terms = get_ontology_fallback_terms(industry_key)
            if ontology_terms:
                text_conditions = build_text_fallback_conditions(ontology_terms, thread_id)
                if text_conditions:
                    combined_conditions = ",".join(text_conditions)
                    query = query.or_(combined_conditions)
                    logger.info(f"📋 [{thread_id}] TEXT SEARCH: Using {len(ontology_terms)} ontology terms for industry (fallback)")

        logger.info(f"🔍 [{thread_id}] TEXT SEARCH hard filters: {applied_filters}")

        # Fetch MORE candidates for scoring pool
        # Why: With 357+ companies matching 'ai', 50 is too few
        # The scoring/tiering layer will rank by actual job matches, not just count
        # This applies to both /chat and /browse endpoints (unified pipeline)
        # Fixed: Use max(limit * 5, 150) to ensure at least 150 candidates
        retrieval_limit = max(limit * 5, 150)

        # ORDER BY active_job_count DESC ensures companies with jobs are retrieved first
        # This maximizes the chance of finding companies with matching jobs for tiering
        # The tiering layer will then rank by actual job matches, not just count
        query = query.order("active_job_count", desc=True, nullsfirst=False)
        query = query.range(offset, offset + retrieval_limit - 1)

        result = query.execute()
        companies = result.data or []

        logger.info(f"✅ [{thread_id}] TEXT SEARCH: {len(companies)} companies found")
        return companies

    except Exception as e:
        logger.error(f"❌ [{thread_id}] Text search failed: {e}")
        return []


# Backward compatibility alias
_supabase_text_search = supabase_text_search
