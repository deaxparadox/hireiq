# backend/services/turn_classification_service.py
"""
Turn Classification Service - Wrapper for turn_classification.py logic

MIGRATION STATUS: ✅ MIGRATED (Wrapper Pattern)
- Logic remains in: domains/conversation/turn_classification.py
- This service: provides typed interface and delegates to domain

Pattern: Service wraps domain functions, returns typed results.
Domain keeps patterns, constants, and helper functions.

This is intentionally a thin wrapper because:
1. turn_classification.py is 1700+ lines of critical multi-turn logic
2. 45+ tests depend on exact behavior
3. Moving all logic risks regressions in multi-turn conversations
"""

from dataclasses import dataclass, field
from typing import Dict, Any, List, Optional
import logging

logger = logging.getLogger(__name__)


@dataclass
class TurnClassificationResult:
    """Typed result from turn classification."""
    success: bool
    turn_type: str = "other"
    preserve_context: bool = False
    preserve_shown: bool = False
    reasoning: str = ""
    signals: Dict[str, Any] = field(default_factory=dict)
    target_company_id: Optional[str] = None
    target_company_name: Optional[str] = None
    positional_resolved: bool = False
    llm_fallback_used: bool = False
    ambiguous: bool = False
    processing_time: float = 0.0
    error_id: Optional[str] = None


class TurnClassificationService:
    """
    Service for turn classification in multi-turn conversations.

    Wraps the turn classification logic from domains/conversation/turn_classification.py.
    Provides typed results and consistent logging.

    Core responsibilities:
    - Classify turns as new_search, refinement, continuation, etc.
    - Determine preserve flags for context and shown companies
    - Resolve positional references ("the second one")
    - Handle LLM fallback for ambiguous cases
    """

    def __init__(self):
        self._initialized = True

    async def classify_turn(
        self,
        message: str,
        intent: str,
        extracted_fields: Dict[str, Any],
        conversation_context: Dict[str, Any],
        pending_clarifications: List[Dict],
        shown_companies: List[Dict],
        thread_id: str = "unknown"
    ) -> TurnClassificationResult:
        """
        Classify the conversation turn using hybrid structural/LLM approach.

        Delegates to classify_turn_with_fallback from domain for actual logic.

        Args:
            message: User's raw message
            intent: Extracted intent from LLM
            extracted_fields: Extracted entities
            conversation_context: Current conversation state
            pending_clarifications: Open/answered clarifications
            shown_companies: Companies currently displayed
            thread_id: Thread ID for logging

        Returns:
            TurnClassificationResult with turn_type, preserve flags, and signals
        """
        from datetime import datetime
        from domains.conversation.turn_classification import classify_turn_with_fallback

        logger.info(f"[{thread_id}] TurnClassificationService.classify_turn called")
        start_time = datetime.now()

        try:
            # Delegate to domain function
            result = await classify_turn_with_fallback(
                message=message,
                intent=intent,
                extracted_fields=extracted_fields,
                conversation_context=conversation_context,
                pending_clarifications=pending_clarifications,
                shown_companies=shown_companies,
                thread_id=thread_id
            )

            processing_time = (datetime.now() - start_time).total_seconds()

            logger.info(f"[{thread_id}] TurnClassificationService: turn_type={result.get('turn_type')}, "
                       f"preserve_context={result.get('preserve_context')}, "
                       f"preserve_shown={result.get('preserve_shown')}")

            return TurnClassificationResult(
                success=True,
                turn_type=result.get("turn_type", "other"),
                preserve_context=result.get("preserve_context", False),
                preserve_shown=result.get("preserve_shown", False),
                reasoning=result.get("reasoning", ""),
                signals=result.get("signals", {}),
                target_company_id=result.get("target_company_id"),
                target_company_name=result.get("target_company_name"),
                positional_resolved=result.get("positional_resolved", False),
                llm_fallback_used=result.get("llm_fallback_used", False),
                ambiguous=result.get("ambiguous", False),
                processing_time=processing_time
            )

        except Exception as e:
            logger.error(f"[{thread_id}] TurnClassificationService.classify_turn failed: {e}")
            return TurnClassificationResult(
                success=False,
                turn_type="other",
                preserve_context=True,  # Safe default
                preserve_shown=True,    # Safe default
                reasoning=f"Classification failed: {e}",
                error_id=str(e)
            )

    def classify_turn_structural(
        self,
        message: str,
        intent: str,
        extracted_fields: Dict[str, Any],
        conversation_context: Dict[str, Any],
        pending_clarifications: List[Dict],
        shown_companies: List[Dict],
        thread_id: str = "unknown"
    ) -> TurnClassificationResult:
        """
        Classify turn using ONLY structural signals (no LLM).

        Useful for testing or when LLM should be avoided.

        Args:
            Same as classify_turn()

        Returns:
            TurnClassificationResult (synchronous, no LLM)
        """
        from datetime import datetime
        from domains.conversation.turn_classification import classify_turn_structural

        logger.info(f"[{thread_id}] TurnClassificationService.classify_turn_structural called")
        start_time = datetime.now()

        try:
            result = classify_turn_structural(
                message=message,
                intent=intent,
                extracted_fields=extracted_fields,
                conversation_context=conversation_context,
                pending_clarifications=pending_clarifications,
                shown_companies=shown_companies,
                thread_id=thread_id
            )

            processing_time = (datetime.now() - start_time).total_seconds()

            return TurnClassificationResult(
                success=True,
                turn_type=result.get("turn_type", "other"),
                preserve_context=result.get("preserve_context", False),
                preserve_shown=result.get("preserve_shown", False),
                reasoning=result.get("reasoning", ""),
                signals=result.get("signals", {}),
                target_company_id=result.get("target_company_id"),
                target_company_name=result.get("target_company_name"),
                positional_resolved=result.get("positional_resolved", False),
                llm_fallback_used=False,
                ambiguous=False,
                processing_time=processing_time
            )

        except Exception as e:
            logger.error(f"[{thread_id}] TurnClassificationService.classify_turn_structural failed: {e}")
            return TurnClassificationResult(
                success=False,
                turn_type="other",
                preserve_context=True,
                preserve_shown=True,
                reasoning=f"Structural classification failed: {e}",
                error_id=str(e)
            )

    def compute_state_diff(
        self,
        previous_search: Dict[str, Any],
        extracted_fields: Dict[str, Any],
        thread_id: str = ""
    ) -> Dict[str, Any]:
        """
        Compute search field differences between previous and current.

        Delegates to compute_search_field_diff from domain.

        Returns:
            Dict with has_previous, added_fields, changed_fields, is_additive, etc.
        """
        from domains.conversation.turn_classification import compute_search_field_diff

        return compute_search_field_diff(
            previous_search=previous_search,
            extracted_fields=extracted_fields,
            thread_id=thread_id
        )

    def detect_patterns(self, message: str, thread_id: str = "") -> Dict[str, Any]:
        """
        Detect reference patterns in user message.

        Delegates to detect_reference_patterns from domain.

        Returns:
            Dict with has_filter_reference, has_continuation_reference, etc.
        """
        from domains.conversation.turn_classification import detect_reference_patterns

        return detect_reference_patterns(message, thread_id)

    def resolve_positional(
        self,
        message: str,
        shown_companies: List[Dict],
        thread_id: str = ""
    ) -> Optional[Dict[str, Any]]:
        """
        Resolve positional references like "the second one".

        Delegates to resolve_positional_reference from domain.

        Returns:
            Dict with resolved, index, target_company, etc. or None
        """
        from domains.conversation.turn_classification import resolve_positional_reference

        return resolve_positional_reference(message, shown_companies, thread_id)


# Singleton instance
_turn_classification_service: Optional[TurnClassificationService] = None


def get_turn_classification_service() -> TurnClassificationService:
    """Get or create the singleton TurnClassificationService instance."""
    global _turn_classification_service
    if _turn_classification_service is None:
        _turn_classification_service = TurnClassificationService()
    return _turn_classification_service
