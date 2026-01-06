# backend/graph/nodes/search/filters.py
"""
Search Filters

REFACTOR PHASE 3: Contains filter functions for search queries.
- _apply_location_filter: Location-based filtering with multi-location support
- _apply_enriched_filters: Advanced field filters (work_env, tech_stack, etc.)

These functions apply filters to Supabase queries based on search context.
"""

from typing import Dict, Any
import logging

logger = logging.getLogger(__name__)

__all__ = [
    "apply_location_filter",
    "apply_enriched_filters",
]


def apply_location_filter(query, location_filter, thread_id: str):
    """
    Apply location filtering with support for multi-location and advanced normalization.

    Handles:
    - Single string location
    - List of locations (OR query)
    - None (remote work / no filter)

    BUG FIX (2024-12-03): URL encoding commas/spaces breaks Postgrest parser
    Solution: Extract city name only (before comma) for OR queries
    """

    logger.info(f"📍 [{thread_id}] apply_location_filter called with: {location_filter} (type: {type(location_filter)})")

    if not location_filter:
        return query

    try:
        if location_filter is None:
            logger.info(f"[{thread_id}] 🌍 No location filter applied - remote work detected")
            return query

        if isinstance(location_filter, str):
            logger.info(f"[{thread_id}] 🗺️ Applying single location filter: '{location_filter}'")
            return query.ilike("location", f"%{location_filter}%")

        elif isinstance(location_filter, list):
            if len(location_filter) == 0:
                return query
            elif len(location_filter) == 1:
                logger.info(f"[{thread_id}] 🗺️ Applying single location from list: '{location_filter[0]}'")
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
                logger.info(f"[{thread_id}] 🗺️ Applying multi-location filter: {len(location_filter)} locations (using city names only)")
                logger.debug(f"[{thread_id}] Multi-location OR query: {or_filter}")

                return query.or_(or_filter)

        else:
            location_str = str(location_filter)
            logger.info(f"[{thread_id}] 🗺️ Applying converted location filter: '{location_str}'")
            return query.ilike("location", f"%{location_str}%")

    except Exception as e:
        logger.error(f"❌ [{thread_id}] Location filtering error: {e}")
        location_str = str(location_filter) if location_filter is not None else ""
        if location_str:
            return query.ilike("location", f"%{location_str}%")
        return query


def apply_enriched_filters(query, filters: Dict[str, Any], thread_id: str):
    """
    Apply enriched field filters from Supabase schema.

    Supports filtering by:
    - work_env_type (Remote/Hybrid/Onsite)
    - flexibility
    - tech_stack (array containment)
    - min/max employee_count
    - funding stage
    - active hiring indicators
    - diversity metrics presence
    """

    logger.info(f"🔍 [{thread_id}] Applying enriched field filters")

    try:
        # Filter by work environment type (remote/hybrid/onsite)
        if filters.get("work_env_type"):
            work_env = filters["work_env_type"].lower()
            query = query.ilike("work_env_type", f"%{work_env}%")
            logger.info(f"  ✓ work_env_type filter: {work_env}")

        # Filter by flexibility level
        if filters.get("flexibility"):
            query = query.ilike("flexibility", f"%{filters['flexibility']}%")
            logger.info(f"  ✓ flexibility filter: {filters['flexibility']}")

        # Filter by tech stack (array containment)
        if filters.get("tech_stack"):
            tech_list = filters["tech_stack"] if isinstance(filters["tech_stack"], list) else [filters["tech_stack"]]
            # Use array containment operator for tech_stack
            tech_conditions = [f"tech_stack.cs.{{{tech}}}" for tech in tech_list]
            query = query.or_(",".join(tech_conditions))
            logger.info(f"  ✓ tech_stack filter: {tech_list}")

        # Filter by employee count range
        if filters.get("min_employee_count"):
            query = query.gte("employee_count", filters["min_employee_count"])
            logger.info(f"  ✓ min_employee_count: {filters['min_employee_count']}")

        if filters.get("max_employee_count"):
            query = query.lte("employee_count", filters["max_employee_count"])
            logger.info(f"  ✓ max_employee_count: {filters['max_employee_count']}")

        # Filter by funding status (JSONB field - check if funding exists)
        if filters.get("funded_only") and filters["funded_only"]:
            # Companies with funding_status not null/empty
            query = query.not_.is_("funding_status", "null")
            logger.info(f"  ✓ funded_only filter applied")

        # Filter by active hiring (companies with open positions)
        if filters.get("actively_hiring") and filters["actively_hiring"]:
            query = query.gt("active_job_count", 0)
            logger.info(f"  ✓ actively_hiring filter applied")

        # Filter by diversity & inclusion presence
        if filters.get("has_diversity_metrics") and filters["has_diversity_metrics"]:
            query = query.not_.is_("diversity_inclusion", "null")
            logger.info(f"  ✓ has_diversity_metrics filter applied")

        return query

    except Exception as e:
        logger.error(f"❌ [{thread_id}] Error applying enriched filters: {e}")
        return query
