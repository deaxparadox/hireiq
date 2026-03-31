# backend/graph/nodes/search/filters.py
"""
Search Filters

REFACTOR PHASE 3: Contains filter functions for search queries.
- _apply_location_filter: Location-based filtering with multi-location support
- _apply_enriched_filters: Sprint 2b-safe filters (no dropped columns)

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
            loc = location_filter.strip()
            logger.info(f"[{thread_id}] 🗺️ Applying single location filter: '{loc}'")
            # Sprint 2b: prefer structured jsonb location_data, fallback to text location.
            return query.or_(
                f"location_data.cs.[{{\"city\":\"{loc}\"}}],"
                f"location_data.cs.[{{\"country\":\"{loc}\"}}],"
                f"location.ilike.%{loc}%"
            )

        elif isinstance(location_filter, list):
            if len(location_filter) == 0:
                return query
            elif len(location_filter) == 1:
                loc = str(location_filter[0]).strip()
                logger.info(f"[{thread_id}] 🗺️ Applying single location from list: '{loc}'")
                return query.or_(
                    f"location_data.cs.[{{\"city\":\"{loc}\"}}],"
                    f"location_data.cs.[{{\"country\":\"{loc}\"}}],"
                    f"location.ilike.%{loc}%"
                )
            else:
                # Sprint 2b: multi-location OR over structured location_data + text fallback.
                or_conditions = []
                for loc in location_filter:
                    term = str(loc).strip()
                    city_name = term.split(",")[0].strip() if "," in term else term
                    or_conditions.append(f"location_data.cs.[{{\"city\":\"{city_name}\"}}]")
                    or_conditions.append(f"location_data.cs.[{{\"country\":\"{city_name}\"}}]")
                    or_conditions.append(f"location.ilike.%{city_name}%")
                or_filter = ",".join(or_conditions)
                logger.info(f"[{thread_id}] 🗺️ Applying multi-location filter: {len(location_filter)} locations (using city names only)")
                logger.debug(f"[{thread_id}] Multi-location OR query: {or_filter}")

                return query.or_(or_filter)

        else:
            location_str = str(location_filter).strip()
            logger.info(f"[{thread_id}] 🗺️ Applying converted location filter: '{location_str}'")
            return query.or_(
                f"location_data.cs.[{{\"city\":\"{location_str}\"}}],"
                f"location_data.cs.[{{\"country\":\"{location_str}\"}}],"
                f"location.ilike.%{location_str}%"
            )

    except (ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; Postgrest query construction can fail on bad inputs.
        logger.error(f"❌ [{thread_id}] Location filtering error: {e}")
        location_str = str(location_filter) if location_filter is not None else ""
        if location_str:
            return query.ilike("location", f"%{location_str}%")
        return query


def apply_enriched_filters(query, filters: Dict[str, Any], thread_id: str):
    """
    Apply Sprint 2b-safe filters.

    NOTE (Sprint 2b): many old company columns were dropped (company_type,
    employee_count, work_env_type, tech_stack, funding_status, active_job_count,
    diversity_inclusion, etc.). Do NOT hard-filter on dropped columns.
    Keep this function intentionally minimal and schema-safe.
    """

    logger.info(f"🔍 [{thread_id}] Applying enriched field filters")

    try:
        # Company name is still valid on companies table.
        if filters.get("company_name"):
            query = query.ilike("name", f"%{filters['company_name']}%")
            logger.info(f"  ✓ company_name filter: {filters['company_name']}")

        # Language remains a valid company column in Sprint 2b schema.
        if filters.get("language"):
            query = query.ilike("language", f"%{filters['language']}%")
            logger.info(f"  ✓ language filter: {filters['language']}")

        return query

    except (ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; filter application can fail on bad inputs.
        logger.error(f"❌ [{thread_id}] Error applying enriched filters: {e}")
        return query
