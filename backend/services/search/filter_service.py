# backend/services/filter_service.py
"""
Filter Service - Stateless Context Filtering

Provides a clean stateless interface for filtering previously shown
companies based on user criteria. Designed to be called by workflow nodes.

Architecture:
- Service: Takes explicit inputs, returns typed results (stateless)
- Node: Handles state mutation using service results

Logic migrated from: domains/conversation/context_filter.py

Usage:
    service = get_filter_service()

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
import re

logger = logging.getLogger(__name__)


# =============================================================================
# TYPED RESULT DATACLASS
# =============================================================================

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


# =============================================================================
# SERVICE CLASS
# =============================================================================

class FilterService:
    """
    Stateless filter service.

    Provides context filtering for multi-turn refinement queries
    without mutating any external state. All inputs are explicit parameters,
    and results are typed dataclass objects.

    Logic migrated from: domains/conversation/context_filter.py
    """

    async def filter_shown_companies(
        self,
        shown_companies: List[Dict[str, Any]],
        current_message: str,
        extracted_fields: Dict[str, Any],
        normalized_fields: Dict[str, Any],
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
            thread_id: Thread ID for logging

        Returns:
            FilterResult with filtered companies and metadata
        """
        logger.info(f"[{thread_id}] FilterService.filter_shown_companies called")

        try:
            # Check if we have companies to filter
            if not shown_companies:
                logger.warning(f"[{thread_id}] FilterService: No shown companies to filter")
                return FilterResult(
                    success=True,
                    filtered_companies=[],
                    filter_applied=False,
                    original_count=0,
                    filtered_count=0,
                    fallback_to_search=True,
                )

            logger.info(f"[{thread_id}] FilterService: Filtering {len(shown_companies)} previously shown companies")

            # Extract filter criteria from the message and extracted fields
            filter_criteria = self._extract_filter_criteria(
                current_message=current_message,
                extracted_fields=extracted_fields,
                normalized_fields=normalized_fields,
                thread_id=thread_id
            )

            if not filter_criteria:
                logger.info(f"[{thread_id}] FilterService: No filter criteria detected - returning all shown companies")
                return FilterResult(
                    success=True,
                    filtered_companies=shown_companies,
                    filter_applied=False,
                    filter_criteria={},
                    original_count=len(shown_companies),
                    filtered_count=len(shown_companies),
                    fallback_to_search=False,
                )

            logger.info(f"[{thread_id}] FilterService: Filter criteria: {filter_criteria}")

            # Apply filters
            filtered_companies = self._apply_filters(shown_companies, filter_criteria, thread_id)

            logger.info(
                f"[{thread_id}] FilterService: Filtered from {len(shown_companies)} "
                f"to {len(filtered_companies)} companies"
            )

            return FilterResult(
                success=True,
                filtered_companies=filtered_companies,
                filter_applied=True,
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
                original_count=len(shown_companies) if shown_companies else 0,
                filtered_count=len(shown_companies) if shown_companies else 0,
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

    # =========================================================================
    # PRIVATE HELPER METHODS
    # =========================================================================

    def _extract_filter_criteria(
        self,
        current_message: str,
        extracted_fields: Dict[str, Any],
        normalized_fields: Dict[str, Any],
        thread_id: str
    ) -> Dict[str, Any]:
        """
        Extract filter criteria from the current message and extracted fields.

        Looks for:
        - Location: "in Amsterdam", "in Germany", "based in Europe"
        - Industry: "in fintech", "in healthcare", "tech companies"
        - Company type: "startups", "enterprises", "remote"
        """
        criteria = {}
        current_message_lower = (current_message or "").lower()

        # Check extracted/normalized fields first (most reliable)
        if extracted_fields.get("location") or normalized_fields.get("location"):
            criteria["location"] = normalized_fields.get("location") or extracted_fields.get("location")
            logger.debug(f"[{thread_id}] Filter location from extraction: {criteria['location']}")

        if extracted_fields.get("target_industry") or normalized_fields.get("target_industry"):
            criteria["industry"] = normalized_fields.get("target_industry") or extracted_fields.get("target_industry")
            logger.debug(f"[{thread_id}] Filter industry from extraction: {criteria['industry']}")

        # Pattern-based extraction from message for additional criteria
        location_patterns = [
            r'\b(?:in|from|based\s+in|located\s+in)\s+([A-Z][a-zA-Z\s]+?)(?:\?|$|,|\s+(?:that|which|and))',
            r'\b([A-Z][a-zA-Z]+)\s+(?:based|companies|ones)\b'
        ]

        if "location" not in criteria:
            for pattern in location_patterns:
                match = re.search(pattern, current_message or "", re.IGNORECASE)
                if match:
                    potential_location = match.group(1).strip()
                    # Validate it looks like a location (not common words)
                    common_non_locations = {"the", "these", "those", "which", "any", "some", "more", "all"}
                    if potential_location.lower() not in common_non_locations:
                        criteria["location"] = potential_location
                        logger.debug(f"[{thread_id}] Filter location from pattern: {criteria['location']}")
                        break

        # Check for remote/hybrid filter
        if re.search(r'\b(remote|hybrid|work\s+from\s+home|wfh)\b', current_message_lower):
            criteria["work_type"] = "remote"

        # Check for company type filter
        if re.search(r'\b(startup|startups)\b', current_message_lower):
            criteria["company_type"] = "startup"
        elif re.search(r'\b(enterprise|enterprises|large|big)\b', current_message_lower):
            criteria["company_type"] = "enterprise"

        return criteria

    def _apply_filters(
        self,
        companies: List[Dict],
        criteria: Dict[str, Any],
        thread_id: str
    ) -> List[Dict]:
        """
        Apply filter criteria to the list of companies.
        """
        if not criteria:
            return companies

        filtered = companies

        # Apply location filter
        if "location" in criteria:
            location_filter = criteria["location"].lower()
            filtered = [
                c for c in filtered
                if self._matches_location(c, location_filter)
            ]
            logger.debug(f"[{thread_id}] After location filter ({location_filter}): {len(filtered)} companies")

        # Apply industry filter
        if "industry" in criteria:
            industry_filter = criteria["industry"].lower()
            filtered = [
                c for c in filtered
                if self._matches_industry(c, industry_filter)
            ]
            logger.debug(f"[{thread_id}] After industry filter ({industry_filter}): {len(filtered)} companies")

        # Apply work type filter
        if "work_type" in criteria:
            work_type_filter = criteria["work_type"].lower()
            filtered = [
                c for c in filtered
                if self._matches_work_type(c, work_type_filter)
            ]
            logger.debug(f"[{thread_id}] After work_type filter ({work_type_filter}): {len(filtered)} companies")

        # Apply company type filter
        if "company_type" in criteria:
            company_type_filter = criteria["company_type"].lower()
            filtered = [
                c for c in filtered
                if self._matches_company_type(c, company_type_filter)
            ]
            logger.debug(f"[{thread_id}] After company_type filter ({company_type_filter}): {len(filtered)} companies")

        return filtered

    def _matches_location(self, company: Dict, location_filter: str) -> bool:
        """Check if company matches location filter."""
        # Check multiple location-related fields
        location_fields = ["location", "headquarters", "city", "country", "region"]

        for field in location_fields:
            value = company.get(field, "")
            if value and location_filter in value.lower():
                return True

        # Also check address if available
        address = company.get("address", "")
        if address and location_filter in address.lower():
            return True

        return False

    def _matches_industry(self, company: Dict, industry_filter: str) -> bool:
        """Check if company matches industry filter."""
        industry_fields = ["industry", "sector", "category", "type"]

        for field in industry_fields:
            value = company.get(field, "")
            if value and industry_filter in value.lower():
                return True

        # Also check description
        description = company.get("description", "")
        if description and industry_filter in description.lower():
            return True

        return False

    def _matches_work_type(self, company: Dict, work_type_filter: str) -> bool:
        """Check if company matches work type filter (remote, hybrid, etc.)."""
        work_fields = ["work_type", "remote", "work_arrangement", "flexibility"]

        for field in work_fields:
            value = str(company.get(field, "")).lower()
            if work_type_filter in value:
                return True

        # Check description for remote mentions
        if work_type_filter == "remote":
            description = company.get("description", "").lower()
            if any(kw in description for kw in ["remote", "work from home", "distributed", "wfh"]):
                return True

        return False

    def _matches_company_type(self, company: Dict, company_type_filter: str) -> bool:
        """Check if company matches company type filter (startup, enterprise, etc.)."""
        type_fields = ["company_type", "type", "stage", "size"]

        for field in type_fields:
            value = str(company.get(field, "")).lower()
            if company_type_filter in value:
                return True

        # Infer from employee count if available
        employee_count = company.get("employee_count", 0)
        if isinstance(employee_count, int):
            if company_type_filter == "startup" and employee_count < 100:
                return True
            elif company_type_filter == "enterprise" and employee_count > 1000:
                return True

        return False


# =============================================================================
# SINGLETON INSTANCE
# =============================================================================

_filter_service: Optional[FilterService] = None


def get_filter_service() -> FilterService:
    """Get or create the filter service singleton."""
    global _filter_service
    if _filter_service is None:
        _filter_service = FilterService()
    return _filter_service
