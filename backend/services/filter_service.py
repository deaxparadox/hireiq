# backend/services/filter_service.py
"""
Filter Service - Stateless Context Filtering

Provides a clean stateless interface for filtering previously shown
companies based on user criteria. Designed to be called by workflow nodes.

Architecture:
- Service: Takes explicit inputs, returns typed results (stateless)
- Node: Handles state mutation using service results

Current Implementation:
- Delegates to domains/conversation for actual logic (bridge pattern)
- Future: Refactor filter logic to be fully stateless

Usage:
    service = FilterService()

    # Filter shown companies
    result = await service.filter_shown_companies(
        shown_companies=[...],
        current_message="Which ones are in Amsterdam?",
        extracted_fields={},
        normalized_fields={},
        thread_id="abc123"
    )

    # Check if filtering is possible
    can_filter = service.has_filterable_context(shown_companies=[...])
"""

from dataclasses import dataclass, field
from typing import Dict, Any, List, Optional
import logging

logger = logging.getLogger(__name__)


@dataclass
class FilterResult:
    """Typed result from filter service."""
    success: bool
    filtered_companies: List[Dict[str, Any]] = field(default_factory=list)
    filter_applied: bool = False
    filter_criteria: Dict[str, Any] = field(default_factory=dict)
    original_count: int = 0
    filtered_count: int = 0
    fallback_to_search: bool = False
    error_id: Optional[str] = None


class FilterService:
    """
    Stateless filter service.

    Provides context filtering for multi-turn refinement queries
    without mutating any external state. All inputs are explicit parameters,
    and results are typed dataclass objects.

    Current Implementation Note:
    Currently delegates to existing functions in domains/conversation which
    still operate on state. This service wraps them to provide a cleaner
    interface. Future refactoring will make the underlying implementation
    fully stateless.
    """

    async def filter_shown_companies(
        self,
        shown_companies: List[Dict[str, Any]],
        current_message: str,
        extracted_fields: Dict[str, Any],
        normalized_fields: Dict[str, Any],
        conversation_context: Dict[str, Any],
        thread_id: str = "unknown"
    ) -> FilterResult:
        """
        Filter previously shown companies based on user criteria.

        This handles multi-turn refinement queries like:
        - "Which ones are in Amsterdam?"
        - "Any of those in fintech?"
        - "Show only the remote ones"

        Args:
            shown_companies: Companies shown to user previously
            current_message: User's current message
            extracted_fields: Extracted fields from message
            normalized_fields: Normalized fields
            conversation_context: Full conversation context
            thread_id: Thread ID for logging

        Returns:
            FilterResult with filtered companies and metadata
        """
        logger.info(f"[{thread_id}] FilterService.filter_shown_companies called")

        # Import here to avoid circular dependency
        from domains.conversation import filter_shown_companies

        # Check if we have companies to filter
        if not shown_companies:
            logger.warning(f"[{thread_id}] No shown companies to filter")
            return FilterResult(
                success=True,
                filtered_companies=[],
                filter_applied=False,
                original_count=0,
                filtered_count=0,
                fallback_to_search=True,
            )

        # Build temporary state dict for existing function
        temp_state = {
            "current_message": current_message or "",
            "extracted_fields": extracted_fields or {},
            "normalized_fields": normalized_fields or {},
            "conversation_context": {
                **(conversation_context or {}),
                "shown_companies": shown_companies,
            },
            "thread_id": thread_id,
        }

        try:
            result_state = await filter_shown_companies(temp_state)

            # Check if filtering fell back to search
            if result_state.get("context_filter_fallback"):
                return FilterResult(
                    success=True,
                    filtered_companies=[],
                    filter_applied=False,
                    original_count=len(shown_companies),
                    filtered_count=0,
                    fallback_to_search=True,
                )

            # Extract results from state
            panel_data = result_state.get("panel_data", {})
            filtered_companies = panel_data.get("companies", [])
            filter_criteria = panel_data.get("filter_criteria", {})
            filter_applied = panel_data.get("filter_applied", False)

            return FilterResult(
                success=True,
                filtered_companies=filtered_companies,
                filter_applied=filter_applied,
                filter_criteria=filter_criteria,
                original_count=len(shown_companies),
                filtered_count=len(filtered_companies),
                fallback_to_search=False,
            )

        except Exception as e:
            logger.error(f"[{thread_id}] FilterService.filter_shown_companies failed: {e}")
            return FilterResult(
                success=False,
                filtered_companies=shown_companies,  # Fallback to original
                filter_applied=False,
                original_count=len(shown_companies),
                filtered_count=len(shown_companies),
                fallback_to_search=True,
                error_id=str(e),
            )

    def has_filterable_context(
        self,
        shown_companies: List[Dict[str, Any]]
    ) -> bool:
        """
        Check if filtering is possible.

        Args:
            shown_companies: Companies shown to user previously

        Returns:
            True if there are companies that can be filtered
        """
        return len(shown_companies) > 0


# Singleton instance for convenience
_filter_service: Optional[FilterService] = None


def get_filter_service() -> FilterService:
    """Get or create the filter service singleton."""
    global _filter_service
    if _filter_service is None:
        _filter_service = FilterService()
    return _filter_service
