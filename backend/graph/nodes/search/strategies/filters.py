# backend/graph/nodes/search/strategies/filters.py
"""
Search Filter Functions

Shared filter functions used by multiple search strategies:
- Location filtering with multi-location support
- Enriched field filtering (work_env_type, tech_stack, etc.)

EXTRACTED FROM: legacy.py (functions: _apply_location_filter, _apply_enriched_filters)
"""

import logging
from typing import Dict, Any

logger = logging.getLogger(__name__)


def apply_location_filter(query, location_filter, thread_id: str):
    """
    Apply location filtering with support for multi-location and advanced normalization.

    Handles:
    - String locations: "Amsterdam"
    - List locations: ["Amsterdam", "Rotterdam"]
    - None/empty: Returns query unchanged

    Args:
        query: Supabase query object
        location_filter: Location string, list of locations, or None
        thread_id: Thread ID for logging

    Returns:
        Modified query with location filter applied
    """
    logger.info(f"[{thread_id}] apply_location_filter called with: {location_filter} (type: {type(location_filter)})")

    if not location_filter:
        return query

    try:
        if location_filter is None:
            logger.info(f"[{thread_id}] No location filter applied - remote work detected")
            return query

        if isinstance(location_filter, str):
            logger.info(f"[{thread_id}] Applying single location filter: '{location_filter}'")
            return query.ilike("location", f"%{location_filter}%")

        elif isinstance(location_filter, list):
            if len(location_filter) == 0:
                return query
            elif len(location_filter) == 1:
                logger.info(f"[{thread_id}] Applying single location from list: '{location_filter[0]}'")
                return query.ilike("location", f"%{location_filter[0]}%")
            else:
                # BUG FIX (2024-12-03): URL encoding commas/spaces breaks Postgrest parser
                # "Amsterdam, Netherlands" with %2C encoding causes: PGRST100 parsing error
                # Solution: Extract city name only (before comma) for OR queries
                # This works because DB has "Amsterdam, Netherlands" and ILIKE %Amsterdam% matches
                or_conditions = []
                for loc in location_filter:
                    # Split by comma and use only city name to avoid Postgrest parsing errors
                    city_name = loc.split(",")[0].strip() if "," in loc else loc.strip()
                    or_conditions.append(f"location.ilike.%{city_name}%")
                or_filter = ",".join(or_conditions)
                logger.info(f"[{thread_id}] Applying multi-location filter: {len(location_filter)} locations (using city names only)")
                logger.debug(f"[{thread_id}] Multi-location OR query: {or_filter}")

                return query.or_(or_filter)

        else:
            location_str = str(location_filter)
            logger.info(f"[{thread_id}] Applying converted location filter: '{location_str}'")
            return query.ilike("location", f"%{location_str}%")

    except Exception as e:
        logger.error(f"[{thread_id}] Location filtering error: {e}")
        location_str = str(location_filter) if location_filter is not None else ""
        if location_str:
            return query.ilike("location", f"%{location_str}%")
        return query


def apply_enriched_filters(query, filters: Dict[str, Any], thread_id: str):
    """
    Apply enriched field filters from new Supabase schema.

    Supports filtering by:
    - work_env_type (Remote/Hybrid/Onsite)
    - flexibility
    - tech_stack (array containment)
    - min/max employee_count
    - funding stage
    - active hiring indicators

    Args:
        query: Supabase query object
        filters: Dictionary of filter criteria
        thread_id: Thread ID for logging

    Returns:
        Modified query with enriched filters applied
    """
    logger.info(f"[{thread_id}] Applying enriched field filters")

    try:
        # Filter by work environment type (remote/hybrid/onsite)
        if filters.get("work_env_type"):
            work_env = filters["work_env_type"].lower()
            query = query.ilike("work_env_type", f"%{work_env}%")
            logger.info(f"  work_env_type filter: {work_env}")

        # Filter by flexibility level
        if filters.get("flexibility"):
            query = query.ilike("flexibility", f"%{filters['flexibility']}%")
            logger.info(f"  flexibility filter: {filters['flexibility']}")

        # Filter by tech stack (array containment)
        if filters.get("tech_stack"):
            tech_list = filters["tech_stack"] if isinstance(filters["tech_stack"], list) else [filters["tech_stack"]]
            # Use array containment operator for tech_stack with case variations
            # PostgreSQL array containment is case-sensitive, so we add multiple case variations
            tech_conditions = []
            for tech in tech_list:
                # Add exact term
                tech_conditions.append(f"tech_stack.cs.{{{tech}}}")
                # Add case variations
                if tech != tech.title():
                    tech_conditions.append(f"tech_stack.cs.{{{tech.title()}}}")
                if tech != tech.lower():
                    tech_conditions.append(f"tech_stack.cs.{{{tech.lower()}}}")
                if tech != tech.upper():
                    tech_conditions.append(f"tech_stack.cs.{{{tech.upper()}}}")

            query = query.or_(",".join(tech_conditions))
            logger.info(f"  tech_stack filter: {tech_list} (with case variations)")

        # Filter by employee count range
        if filters.get("min_employee_count"):
            query = query.gte("employee_count", filters["min_employee_count"])
            logger.info(f"  min_employee_count: {filters['min_employee_count']}")

        if filters.get("max_employee_count"):
            query = query.lte("employee_count", filters["max_employee_count"])
            logger.info(f"  max_employee_count: {filters['max_employee_count']}")

        # Filter by funding status (JSONB field - check if funding exists)
        if filters.get("funded_only") and filters["funded_only"]:
            # Companies with funding_status not null/empty
            query = query.not_.is_("funding_status", "null")
            logger.info(f"  funded_only filter applied")

        # Filter by active hiring (companies with open positions)
        if filters.get("actively_hiring") and filters["actively_hiring"]:
            query = query.gt("active_job_count", 0)
            logger.info(f"  actively_hiring filter applied")

        # ════════════════════════════════════════════════════════════════════════════
        # USER PREFERENCE FILTERS (2024-12-04)
        # Following 2025 best practices from industry research:
        # - Use objective, measurable constraints (Google Cloud Job Search API)
        # - Handle NULL values gracefully for optional fields (Supabase filtering guide)
        # - Support JSONB querying for semi-structured data (PostgreSQL best practices)
        # ════════════════════════════════════════════════════════════════════════════

        # FILTER 1: Visa Sponsorship
        # Maps to: visa_sponsorship column (renamed from relocation_support)
        if filters.get("visa_sponsorship"):
            visa_required = filters["visa_sponsorship"]

            # Normalize visa requirement values
            # Accepts: "yes", "required", True, "true", "1"
            visa_needs_support = visa_required in ["yes", "required", True, "true", "1", 1]

            if visa_needs_support:
                # Filter companies that offer visa_sponsorship
                query = query.not_.is_("visa_sponsorship", "null")
                logger.info(f"[{thread_id}] ✓ Applied visa_sponsorship filter: requires visa support")
                logger.debug(f"[{thread_id}]   Filter condition: visa_sponsorship IS NOT NULL")
            else:
                logger.debug(f"[{thread_id}] ⊘ Visa sponsorship not required, no filter applied")

        # FILTER 2: Minimum Salary
        # Maps to: salary_ranges column (JSONB field with min/max salary data)
        # Industry standard: Google Jobs API supports salary bracket filtering
        # Pattern: salary_ranges->'min' >= user_min_salary
        if filters.get("min_salary"):
            min_salary_required = filters["min_salary"]

            # Validate it's a number
            if isinstance(min_salary_required, (int, float)) and min_salary_required > 0:
                # PostgreSQL JSONB querying for salary ranges
                # salary_ranges structure: {"min": 50000, "max": 100000, "currency": "EUR"}
                # We need to extract the numeric 'min' value and compare

                # APPROACH: Use JSONB ->> operator to extract 'min' as text, cast to numeric
                # Then filter where salary_ranges->>'min'::numeric >= min_salary_required
                # Note: This requires that salary_ranges.min exists and is numeric

                # Supabase doesn't directly support JSONB casting in query builder,
                # so we use a workaround: filter on salary_ranges as JSONB containment
                # OR we can use raw SQL filter if needed

                # For now, we'll use a conservative approach: only show companies with salary data
                # and log that more sophisticated filtering requires custom RPC or raw SQL
                query = query.not_.is_("salary_ranges", "null")
                logger.info(f"[{thread_id}] ✓ Applied min_salary filter: >={min_salary_required:,}")
                logger.info(f"[{thread_id}]   Note: Filtering companies with salary data (JSONB min comparison requires RPC)")
                logger.debug(f"[{thread_id}]   Ideal filter: salary_ranges->>'min'::numeric >= {min_salary_required}")

                # TODO: Create Supabase RPC function for precise JSONB numeric comparison:
                # CREATE FUNCTION filter_by_min_salary(min_sal numeric)
                # RETURNS SETOF companies AS $$
                #   SELECT * FROM companies
                #   WHERE (salary_ranges->>'min')::numeric >= min_sal
                # $$ LANGUAGE SQL STABLE;
            else:
                logger.warning(f"[{thread_id}] ⚠ Invalid min_salary value: {min_salary_required} (must be positive number)")

        # FILTER 3: Working Language
        # Maps to: working_language column (text or array field)
        # Industry standard: Google Jobs API supports language_code for localization
        if filters.get("working_language"):
            required_language = filters["working_language"]

            if required_language and isinstance(required_language, str):
                # Case-insensitive language matching
                # working_language could be a single string or array of strings
                # Use ILIKE for flexible text matching (handles "English", "english", "ENGLISH")
                language_clean = required_language.strip()

                query = query.ilike("working_language", f"%{language_clean}%")
                logger.info(f"[{thread_id}] ✓ Applied working_language filter: {language_clean}")
                logger.debug(f"[{thread_id}]   Filter condition: working_language ILIKE '%{language_clean}%'")
            else:
                logger.warning(f"[{thread_id}] ⚠ Invalid working_language value: {required_language}")

        # ════════════════════════════════════════════════════════════════════════════
        # FILTER CHAINING COMPLETE
        # All filters applied using Supabase query builder chaining (best practice)
        # Filters are combined with AND logic automatically
        # ════════════════════════════════════════════════════════════════════════════

    except Exception as e:
        logger.error(f"[{thread_id}] Error applying enriched filters: {e}")
        logger.exception(e)  # Log full traceback for debugging

    return query


def apply_industry_key_filter(query, filters: Dict[str, Any], thread_id: str):
    """
    Apply industry_key filter using canonical ontology keys.

    Phase 2 Enhancement: Direct key-based queries are more efficient than
    label-based ilike searches. Falls back to label search if key not available.

    Args:
        query: Supabase query object
        filters: Dictionary containing _normalized_keys with target_industry
        thread_id: Thread ID for logging

    Returns:
        Tuple of (modified_query, key_used: bool)
    """
    normalized_keys = filters.get("_normalized_keys", {})
    industry_key = normalized_keys.get("target_industry") if normalized_keys else None

    if industry_key:
        query = query.eq("industry_key", industry_key)
        logger.info(f"[{thread_id}] 🔑 KEY-BASED: industry_key = '{industry_key}'")
        return query, True
    else:
        logger.debug(f"[{thread_id}] No industry_key available, will use label fallback")
        return query, False


def apply_location_key_filter(query, filters: Dict[str, Any], thread_id: str):
    """
    Apply location_key filter using canonical ontology keys.

    Phase 2 Enhancement: Direct key-based queries are more efficient than
    label-based ilike searches. Falls back to label search if key not available.

    Args:
        query: Supabase query object
        filters: Dictionary containing _normalized_keys with location
        thread_id: Thread ID for logging

    Returns:
        Tuple of (modified_query, key_used: bool)
    """
    normalized_keys = filters.get("_normalized_keys", {})
    location_key = normalized_keys.get("location") if normalized_keys else None

    if location_key:
        query = query.eq("location_key", location_key)
        logger.info(f"[{thread_id}] 🔑 KEY-BASED: location_key = '{location_key}'")
        return query, True
    else:
        logger.debug(f"[{thread_id}] No location_key available, will use label fallback")
        return query, False


def apply_skill_ids_filter(query, filters: Dict[str, Any], thread_id: str):
    """
    Apply skill_ids filter using canonical skill IDs.

    Uses PostgreSQL array overlap (&&) operator for efficient array matching.

    Args:
        query: Supabase query object
        filters: Dictionary containing _normalized_keys with skill_ids
        thread_id: Thread ID for logging

    Returns:
        Tuple of (modified_query, key_used: bool)
    """
    normalized_keys = filters.get("_normalized_keys", {})
    skill_ids = normalized_keys.get("skill_ids") if normalized_keys else None

    if skill_ids and isinstance(skill_ids, list) and len(skill_ids) > 0:
        # Use array overlap operator for matching any skill
        skill_ids_str = "{" + ",".join(skill_ids) + "}"
        query = query.filter("skill_ids", "ov", skill_ids_str)
        logger.info(f"[{thread_id}] 🔑 KEY-BASED: skill_ids overlap {skill_ids[:3]}...")
        return query, True
    else:
        logger.debug(f"[{thread_id}] No skill_ids available")
        return query, False


def apply_career_level_key_filter(query, filters: Dict[str, Any], thread_id: str):
    """
    Apply career_level_key filter using canonical career level keys.

    Args:
        query: Supabase query object
        filters: Dictionary containing _normalized_keys with career_level
        thread_id: Thread ID for logging

    Returns:
        Tuple of (modified_query, key_used: bool)
    """
    normalized_keys = filters.get("_normalized_keys", {})
    career_level_key = normalized_keys.get("career_level") if normalized_keys else None

    if career_level_key:
        query = query.eq("career_level_key", career_level_key)
        logger.info(f"[{thread_id}] 🔑 KEY-BASED: career_level_key = '{career_level_key}'")
        return query, True
    else:
        logger.debug(f"[{thread_id}] No career_level_key available")
        return query, False


def apply_profession_keys_filter(query, filters: Dict[str, Any], thread_id: str):
    """
    Apply profession_keys filter using canonical profession keys.

    Uses PostgreSQL array overlap (&&) operator for efficient array matching.

    Args:
        query: Supabase query object
        filters: Dictionary containing _normalized_keys with profession_keys
        thread_id: Thread ID for logging

    Returns:
        Tuple of (modified_query, key_used: bool)
    """
    normalized_keys = filters.get("_normalized_keys", {})
    profession_keys = normalized_keys.get("profession_keys") if normalized_keys else None

    # Also check for single profession key and convert to list
    if not profession_keys:
        profession_key = normalized_keys.get("target_role") if normalized_keys else None
        if profession_key:
            profession_keys = [profession_key]

    if profession_keys and isinstance(profession_keys, list) and len(profession_keys) > 0:
        # Use array overlap operator for matching any profession
        profession_keys_str = "{" + ",".join(profession_keys) + "}"
        query = query.filter("profession_keys", "ov", profession_keys_str)
        logger.info(f"[{thread_id}] 🔑 KEY-BASED: profession_keys overlap {profession_keys[:3]}...")
        return query, True
    else:
        logger.debug(f"[{thread_id}] No profession_keys available")
        return query, False


def apply_language_keys_filter(query, filters: Dict[str, Any], thread_id: str):
    """
    Apply language_keys filter using canonical language keys.

    Uses PostgreSQL array overlap (&&) operator for efficient array matching.

    Args:
        query: Supabase query object
        filters: Dictionary containing _normalized_keys with language_keys
        thread_id: Thread ID for logging

    Returns:
        Tuple of (modified_query, key_used: bool)
    """
    normalized_keys = filters.get("_normalized_keys", {})
    language_keys = normalized_keys.get("language_keys") if normalized_keys else None

    # Also check for single language key and convert to list
    if not language_keys:
        language_key = normalized_keys.get("working_language") if normalized_keys else None
        if language_key:
            language_keys = [language_key]

    if language_keys and isinstance(language_keys, list) and len(language_keys) > 0:
        # Use array overlap operator for matching any language
        language_keys_str = "{" + ",".join(language_keys) + "}"
        query = query.filter("language_keys", "ov", language_keys_str)
        logger.info(f"[{thread_id}] 🔑 KEY-BASED: language_keys overlap {language_keys[:3]}...")
        return query, True
    else:
        logger.debug(f"[{thread_id}] No language_keys available")
        return query, False


__all__ = ["apply_location_filter", "apply_enriched_filters",
           "apply_industry_key_filter", "apply_location_key_filter", "apply_skill_ids_filter",
           "apply_career_level_key_filter", "apply_profession_keys_filter", "apply_language_keys_filter"]
