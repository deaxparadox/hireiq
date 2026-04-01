# backend/services/normalization_service.py
"""
Normalization Service - Stateless Ontology Normalization

Provides a clean stateless interface for normalizing extracted fields
using the ontology cache. Designed to be called by workflow nodes.

Architecture:
- Service: Takes explicit inputs, returns typed results (stateless)
- Node: Handles state mutation using service results

Current Implementation:
- Delegates to graph/nodes/normalization for actual normalization logic
- Future: Refactor normalization logic to be fully stateless

CRITICAL INVARIANTS (must preserve):
- Anchor management for multi-turn context (industry/location preservation)
- Phase completion (raw extraction → normalization → completion → sticky context)
- Keys for graph joins (normalized_keys)

Usage:
    service = NormalizationService()
    result = await service.normalize(
        extracted_fields={"target_industry": "AI"},
        raw_extractions=[{"field": "target_industry", "value": "AI"}],
        conversation_context={"turn_count": 1},
        active_context={"sticky_context": {}},
        extraction_metadata={},
        thread_id="abc123"
    )
    # result.success, result.normalized_fields, result.normalized_keys, etc.
"""

from dataclasses import dataclass, field
from typing import Dict, Any, List, Optional
import logging

import httpx
from postgrest.exceptions import APIError as PostgrestAPIError
logger = logging.getLogger(__name__)


@dataclass
class NormalizationResult:
    """
    Typed result from normalization service.

    Provides a clean contract for normalization output that workflow nodes
    can use to update state.
    """
    success: bool
    normalized_fields: Dict[str, Any] = field(default_factory=dict)
    normalized_keys: Dict[str, Optional[str]] = field(default_factory=dict)

    # Processing metadata
    fields_processed: int = 0
    strategies_used: List[str] = field(default_factory=list)
    processing_time: float = 0.0

    # Field-level results
    field_results: Dict[str, Any] = field(default_factory=dict)
    field_sources: Dict[str, str] = field(default_factory=dict)

    # Anchor management (CRITICAL for multi-turn)
    anchor_decisions: Dict[str, Any] = field(default_factory=dict)
    anchor_locks: Dict[str, Any] = field(default_factory=dict)

    # Phase completion tracking
    phase2_filled_fields: List[str] = field(default_factory=list)
    phase3_inherited_fields: List[str] = field(default_factory=list)
    phase4_inherited_keys: List[str] = field(default_factory=list)

    # Constraint handling
    constraint_modifiers: Dict[str, str] = field(default_factory=dict)

    # Enrichments
    enhancements_applied: List[str] = field(default_factory=list)
    cross_industry_enrichments: Dict[str, Any] = field(default_factory=dict)

    # Validation
    validation_errors: List[str] = field(default_factory=list)
    fallback_used: bool = False
    fields_using_fallback: List[str] = field(default_factory=list)

    # Sticky context for multi-turn (output to persist)
    updated_sticky_context: Dict[str, Any] = field(default_factory=dict)
    updated_active_context: Dict[str, Any] = field(default_factory=dict)

    # Error handling
    error_id: Optional[str] = None


class NormalizationService:
    """
    Stateless normalization service.

    Normalizes extracted fields using the ontology cache without mutating
    any external state. All inputs are explicit parameters, and the
    result is a typed NormalizationResult object.

    Current Implementation Note:
    Currently delegates to the existing normalize_fields function
    which still operates on state. This service wraps that to provide
    a cleaner interface. Future refactoring will make the underlying
    implementation fully stateless.

    CRITICAL: This service preserves all anchor management invariants
    required for multi-turn conversation context preservation.
    """

    async def normalize(
        self,
        extracted_fields: Dict[str, Any],
        raw_extractions: List[Dict[str, Any]],
        conversation_context: Dict[str, Any],
        active_context: Dict[str, Any],
        extraction_metadata: Dict[str, Any],
        profile: Dict[str, Any] = None,
        normalized_keys: Dict[str, Optional[str]] = None,
        turn_count: int = 0,
        thread_id: str = "unknown",
        query_rewrite_metadata: Optional[Dict[str, Any]] = None  # PR1: For field switch detection
    ) -> NormalizationResult:
        """
        Normalize extracted fields using ontology cache.

        Args:
            extracted_fields: Fields extracted from user message
            raw_extractions: Raw extraction list from extraction phase
            conversation_context: Conversation context (turn_count, current_search, etc.)
            active_context: Active context with sticky_context for anchors
            extraction_metadata: Metadata from extraction (intent, explicit_fields, etc.)
            profile: User's profile data
            normalized_keys: Previous normalized keys (for anchor comparison)
            turn_count: Current turn count
            thread_id: Thread ID for logging

        Returns:
            NormalizationResult with normalized fields, keys, and metadata
        """
        logger.info(f"[{thread_id}] NormalizationService.normalize called")

        # Import here to avoid circular dependency
        from graph.components.normalization import normalize_fields

        # Build temporary state dict for existing normalization function
        # This is a bridge until normalize_fields is refactored to be stateless
        temp_state = {
            "extracted_fields": extracted_fields,
            "raw_extractions": raw_extractions,
            "conversation_context": conversation_context,
            "active_context": active_context or {},
            "extraction_metadata": extraction_metadata,
            "profile": profile or {},
            "normalized_keys": normalized_keys or {},
            "turn_count": turn_count,
            "thread_id": thread_id,
            "query_rewrite_metadata": query_rewrite_metadata or {},  # PR1: For field switch detection
        }

        try:
            # Call existing normalization (mutates temp_state)
            result_state = await normalize_fields(temp_state)

            # Extract results from mutated state
            normalized_fields_out = result_state.get("normalized_fields", {})
            normalized_keys_out = result_state.get("normalized_keys", {})
            metadata = result_state.get("normalization_metadata", {})
            active_context_out = result_state.get("active_context", {})

            return NormalizationResult(
                success=metadata.get("success", False),
                normalized_fields=normalized_fields_out,
                normalized_keys=normalized_keys_out,

                # Processing metadata
                fields_processed=metadata.get("fields_processed", 0),
                strategies_used=metadata.get("strategies_used", []),
                processing_time=metadata.get("processing_time", 0.0),

                # Field-level results
                field_results=metadata.get("field_results", {}),
                field_sources=metadata.get("field_sources", {}),

                # Anchor management (CRITICAL)
                anchor_decisions=metadata.get("anchor_decisions", {}),
                anchor_locks=metadata.get("anchor_locks", {}),

                # Phase completion
                phase2_filled_fields=metadata.get("phase2_filled_fields", []),
                phase3_inherited_fields=metadata.get("phase3_inherited_fields", []),
                phase4_inherited_keys=metadata.get("phase4_inherited_keys", []),

                # Constraint handling
                constraint_modifiers=metadata.get("constraint_modifiers", {}),

                # Enrichments
                enhancements_applied=metadata.get("enhancements_applied", []),
                cross_industry_enrichments=metadata.get("cross_industry_enrichments", {}),

                # Validation
                validation_errors=metadata.get("validation_errors", []),
                fallback_used=metadata.get("fallback_used", False),
                fields_using_fallback=metadata.get("fields_using_fallback", []),

                # Updated contexts for state persistence
                updated_sticky_context=active_context_out.get("sticky_context", {}),
                updated_active_context=active_context_out,
            )

        except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
            # TD1-2: Avoid blind exception handling; normalization should degrade on expected transport/state errors.
            logger.error(f"[{thread_id}] NormalizationService.normalize failed: {e}")
            return NormalizationResult(
                success=False,
                normalized_fields=extracted_fields,  # Fallback to input
                normalized_keys={},
                error_id=str(e),
                validation_errors=[str(e)],
                fallback_used=True,
            )


# Singleton instance for convenience
_normalization_service: Optional[NormalizationService] = None


def get_normalization_service() -> NormalizationService:
    """Get or create the normalization service singleton."""
    global _normalization_service
    if _normalization_service is None:
        _normalization_service = NormalizationService()
    return _normalization_service
