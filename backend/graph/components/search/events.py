# backend/graph/nodes/search/events.py
"""
Events Search Module

Uses Google Grounded Search to find real-time career events:
- Career fairs
- Industry conferences
- Networking meetups
- Job fairs
- Professional workshops

Events are time-sensitive and not stored in database, so we use
real-time web search with structured extraction.
"""

import logging
import asyncio
from typing import Dict, Any, List
from datetime import datetime

import httpx
from graph.state import ConversationState

logger = logging.getLogger(__name__)

# Try to import grounded search
try:
    from core.llm import grounded_search_model
    GROUNDED_SEARCH_AVAILABLE = True
except ImportError:
    GROUNDED_SEARCH_AVAILABLE = False
    logger.warning("Grounded search model not available for events search")


async def search_events(
    state: ConversationState,
    search_context: Dict[str, Any],
    thread_id: str,
    limit: int = 5
) -> List[Dict[str, Any]]:
    """
    Search for career events using Google Grounded Search.

    Args:
        state: Current conversation state
        search_context: Search context with industry/location
        thread_id: Thread ID for logging
        limit: Maximum number of events to return

    Returns:
        List of event dictionaries with name, date, location, url, description
    """
    logger.info(f"[{thread_id}] Searching for career events")

    if not GROUNDED_SEARCH_AVAILABLE:
        logger.warning(f"[{thread_id}] Grounded search not available, skipping events")
        return []

    try:
        # Build search query from context
        industry = search_context.get("target_industry", "")
        location = search_context.get("location", "Netherlands")

        # Get current date for relevance
        current_date = datetime.now().strftime("%B %Y")

        search_query = _build_events_search_query(industry, location, current_date)

        logger.info(f"[{thread_id}] Events search query: {search_query}")

        # Execute grounded search with timeout
        events = await asyncio.wait_for(
            _execute_grounded_events_search(search_query, limit, thread_id),
            timeout=30.0  # 30 second timeout for events search
        )

        logger.info(f"[{thread_id}] Found {len(events)} events")
        return events

    except asyncio.TimeoutError:
        logger.warning(f"[{thread_id}] Events search timed out")
        return []
    except (httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; events search should degrade on expected transport/state issues.
        logger.error(f"[{thread_id}] Events search error: {e}", exc_info=True)
        return []


def _build_events_search_query(industry: str, location: str, date: str) -> str:
    """Build optimized search query for career events."""

    parts = []

    if industry:
        parts.append(f"{industry} industry")

    parts.append("career events conferences job fairs networking")

    if location:
        parts.append(f"in {location}")

    parts.append(f"{date} upcoming")

    return " ".join(parts)


async def _execute_grounded_events_search(
    query: str,
    limit: int,
    thread_id: str
) -> List[Dict[str, Any]]:
    """
    Execute the actual grounded search and parse results.

    Returns structured event data extracted from search results.
    """
    if not GROUNDED_SEARCH_AVAILABLE:
        return []

    try:
        # Create prompt for structured event extraction
        prompt = f"""Search for: {query}

Find upcoming career events, conferences, job fairs, and networking events.

For each event found, extract:
1. Event name
2. Date (if available)
3. Location (city/venue)
4. Brief description
5. Registration URL (if available)

Return up to {limit} relevant events in this exact JSON format:
[
  {{
    "name": "Event Name",
    "date": "Date or date range",
    "location": "City, Country or Virtual",
    "description": "Brief description of the event",
    "url": "Registration or info URL",
    "type": "conference|job_fair|networking|workshop|webinar"
  }}
]

Only return events that are upcoming or currently accepting registrations.
If no events found, return an empty array: []
"""

        # Execute grounded search
        response = grounded_search_model.generate_content(prompt)

        if not response or not response.text:
            logger.warning(f"[{thread_id}] Empty response from grounded search")
            return []

        # Parse the response
        events = _parse_events_response(response.text, thread_id)

        return events[:limit]

    except (httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; grounded search execution is best-effort.
        logger.error(f"[{thread_id}] Grounded search execution error: {e}")
        return []


def _parse_events_response(response_text: str, thread_id: str) -> List[Dict[str, Any]]:
    """Parse the grounded search response into structured events."""
    import json
    import re

    try:
        # Try to find JSON array in response
        json_match = re.search(r'\[[\s\S]*\]', response_text)

        if json_match:
            events_json = json_match.group()
            events = json.loads(events_json)

            # Validate and clean events
            valid_events = []
            for event in events:
                if isinstance(event, dict) and event.get("name"):
                    valid_events.append({
                        "name": event.get("name", "Unknown Event"),
                        "date": event.get("date", "TBD"),
                        "location": event.get("location", "TBD"),
                        "description": event.get("description", ""),
                        "url": event.get("url", ""),
                        "type": event.get("type", "event"),
                        "source": "grounded_search"
                    })

            return valid_events

        logger.warning(f"[{thread_id}] Could not find JSON in events response")
        return []

    except json.JSONDecodeError as e:
        logger.warning(f"[{thread_id}] Failed to parse events JSON: {e}")
        return []
    except (ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; parsing should degrade on expected JSON/shape errors.
        logger.error(f"[{thread_id}] Error parsing events response: {e}")
        return []


__all__ = [
    "search_events",
]
