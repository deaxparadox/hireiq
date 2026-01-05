# backend/services/response_service.py
"""
Response Service - Stateless Response Generation

Provides a clean stateless interface for enriching results, generating
responses, and processing feedback. Designed to be called by workflow nodes.

Architecture:
- Service: Takes explicit inputs, returns typed results (stateless)
- Node: Handles state mutation using service results

Current Implementation:
- Delegates to domains/response for actual logic (bridge pattern)
- Future: Refactor response logic to be fully stateless

Usage:
    service = ResponseService()

    # Enrich results
    enrich_result = await service.enrich_results(
        companies=[...],
        normalized_fields={},
        profile={},
        thread_id="abc123"
    )

    # Generate response
    response_result = await service.generate_response(
        enriched_results=[...],
        extraction_metadata={},
        conversation_context={},
        thread_id="abc123"
    )

    # Process feedback
    feedback_result = await service.process_feedback(
        response="...",
        conversation_context={},
        thread_id="abc123"
    )
"""

from dataclasses import dataclass, field
from typing import Dict, Any, List, Optional
from datetime import datetime
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
import logging

logger = logging.getLogger(__name__)

# =============================================================================
# MESSAGE SUMMARIZATION CONFIGURATION
# Migrated from: domains/response/feedback.py
# =============================================================================

MAX_MESSAGES_BEFORE_SUMMARIZATION = 20
MESSAGES_TO_KEEP_FULL = 6
MESSAGES_TO_SUMMARIZE = 10


@dataclass
class EnrichmentResult:
    """Typed result from enrichment service."""
    success: bool
    enriched_results: List[Dict[str, Any]] = field(default_factory=list)
    enrichment_metadata: Dict[str, Any] = field(default_factory=dict)
    processing_time: float = 0.0
    error_id: Optional[str] = None


@dataclass
class ResponseGenerationResult:
    """Typed result from response generation service."""
    success: bool
    response: str = ""
    response_type: str = "generated"
    panel_data: Dict[str, Any] = field(default_factory=dict)
    processing_time: float = 0.0
    llm_calls: int = 0
    error_id: Optional[str] = None


@dataclass
class FeedbackResult:
    """Typed result from feedback processing service."""
    success: bool
    interaction_data: Dict[str, Any] = field(default_factory=dict)
    messages_updated: List[Any] = field(default_factory=list)
    summarization_performed: bool = False
    summarization_metadata: Dict[str, Any] = field(default_factory=dict)
    profile_updates: Dict[str, Any] = field(default_factory=dict)
    fields_to_cleanup: List[str] = field(default_factory=list)
    processing_time: float = 0.0
    error_id: Optional[str] = None


@dataclass
class ClarificationResult:
    """Typed result from clarification service."""
    success: bool
    response: str = ""
    response_type: str = "clarification"
    clarification_metadata: Dict[str, Any] = field(default_factory=dict)
    processing_time: float = 0.0
    error_id: Optional[str] = None


class ResponseService:
    """
    Stateless response service.

    Provides enrichment, response generation, and feedback processing
    without mutating any external state. All inputs are explicit parameters,
    and results are typed dataclass objects.

    Current Implementation Note:
    Currently delegates to existing functions in domains/response which
    still operate on state. This service wraps them to provide a cleaner
    interface. Future refactoring will make the underlying implementation
    fully stateless.
    """

    async def enrich_results(
        self,
        companies: List[Dict[str, Any]],
        normalized_fields: Dict[str, Any],
        profile: Dict[str, Any],
        extraction_metadata: Dict[str, Any],
        conversation_context: Dict[str, Any],
        query_results: Dict[str, Any],
        thread_id: str = "unknown"
    ) -> EnrichmentResult:
        """
        Enrich company results with match reasons and scoring.

        Args:
            companies: List of companies from search
            normalized_fields: Normalized fields for matching
            profile: User profile data
            extraction_metadata: Extraction metadata
            conversation_context: Conversation context
            query_results: Full query results
            thread_id: Thread ID for logging

        Returns:
            EnrichmentResult with enriched companies
        """
        logger.info(f"[{thread_id}] ResponseService.enrich_results called")

        # Import here to avoid circular dependency
        from domains.response import enrich_results

        # Build temporary state dict for existing function
        temp_state = {
            "query_results": query_results or {"companies": companies},
            "normalized_fields": normalized_fields or {},
            "profile": profile or {},
            "extraction_metadata": extraction_metadata or {},
            "conversation_context": conversation_context or {},
            "thread_id": thread_id,
        }

        try:
            result_state = await enrich_results(temp_state)

            enriched = result_state.get("enriched_results", [])
            metadata = result_state.get("enrichment_metadata", {})

            return EnrichmentResult(
                success=True,
                enriched_results=enriched,
                enrichment_metadata=metadata,
                processing_time=metadata.get("processing_time", 0.0),
            )

        except Exception as e:
            logger.error(f"[{thread_id}] ResponseService.enrich_results failed: {e}")
            return EnrichmentResult(
                success=False,
                enriched_results=companies,  # Fallback to original
                error_id=str(e),
            )

    async def generate_response(
        self,
        enriched_results: List[Dict[str, Any]],
        extraction_metadata: Dict[str, Any],
        conversation_context: Dict[str, Any],
        normalized_fields: Dict[str, Any],
        profile: Dict[str, Any],
        current_message: str,
        messages: List[Any],
        query_results: Dict[str, Any],
        thread_id: str = "unknown"
    ) -> ResponseGenerationResult:
        """
        Generate contextual response with panel data.

        Args:
            enriched_results: Enriched company results
            extraction_metadata: Extraction metadata (intent, etc.)
            conversation_context: Conversation context
            normalized_fields: Normalized fields
            profile: User profile
            current_message: User's message
            messages: Conversation history
            query_results: Query results
            thread_id: Thread ID for logging

        Returns:
            ResponseGenerationResult with response and panel_data
        """
        logger.info(f"[{thread_id}] ResponseService.generate_response called")

        # Import here to avoid circular dependency
        from domains.response import generate_contextual_response

        # Build temporary state dict for existing function
        temp_state = {
            "enriched_results": enriched_results or [],
            "extraction_metadata": extraction_metadata or {},
            "conversation_context": conversation_context or {},
            "normalized_fields": normalized_fields or {},
            "profile": profile or {},
            "current_message": current_message or "",
            "messages": messages or [],
            "query_results": query_results or {},
            "thread_id": thread_id,
        }

        try:
            result_state = await generate_contextual_response(temp_state)

            response = result_state.get("response", "")
            response_type = result_state.get("response_type", "generated")
            panel_data = result_state.get("panel_data", {})
            response_metadata = result_state.get("response_metadata", {})

            return ResponseGenerationResult(
                success=True,
                response=response,
                response_type=response_type,
                panel_data=panel_data,
                processing_time=response_metadata.get("processing_time", 0.0),
                llm_calls=response_metadata.get("llm_calls", 1),
            )

        except Exception as e:
            logger.error(f"[{thread_id}] ResponseService.generate_response failed: {e}")
            return ResponseGenerationResult(
                success=False,
                response="I'm here to help you discover great companies and opportunities! What would you like to explore?",
                response_type="error_fallback",
                error_id=str(e),
            )

    async def process_feedback(
        self,
        response: str,
        response_type: str,
        messages: List[Any],
        profile: Dict[str, Any],
        conversation_context: Dict[str, Any],
        extraction_metadata: Dict[str, Any],
        query_results: Dict[str, Any],
        enriched_results: List[Dict[str, Any]],
        conversation_phase: str,
        routing_confidence: float,
        normalization_metadata: Dict[str, Any],
        thread_id: str = "unknown"
    ) -> FeedbackResult:
        """
        Process feedback, collect metrics, and manage message history.

        Stateless implementation - returns all data needed for state updates.
        Logic migrated from: domains/response/feedback.py

        Args:
            response: Generated response
            response_type: Type of response
            messages: Current messages list
            profile: User profile
            conversation_context: Conversation context
            extraction_metadata: Extraction metadata
            query_results: Query results
            enriched_results: Enriched company results
            conversation_phase: Current conversation phase
            routing_confidence: Routing confidence score
            normalization_metadata: Normalization metadata
            thread_id: Thread ID for logging

        Returns:
            FeedbackResult with interaction data, updated messages, and cleanup info
        """
        logger.info(f"[{thread_id}] ResponseService.process_feedback called")
        start_time = datetime.now()

        try:
            # 1. Gather interaction data
            interaction_data = self._gather_interaction_data(
                thread_id=thread_id,
                conversation_context=conversation_context,
                conversation_phase=conversation_phase,
                extraction_metadata=extraction_metadata,
                query_results=query_results,
                enriched_results=enriched_results,
                response_type=response_type,
                profile=profile,
                routing_confidence=routing_confidence,
                normalization_metadata=normalization_metadata
            )
            logger.info(f"[{thread_id}] ResponseService: gathered interaction data for turn {interaction_data.get('turn_count', 0)}")

            # 2. Add response to messages
            updated_messages = list(messages) if messages else []
            if response:
                updated_messages.append(AIMessage(content=response))

            # 3. Manage message history (summarization if needed)
            summarization_performed = False
            summarization_metadata = {}

            if len(updated_messages) > MAX_MESSAGES_BEFORE_SUMMARIZATION:
                logger.info(f"[{thread_id}] ResponseService: triggering message summarization ({len(updated_messages)} messages)")
                updated_messages, summarization_metadata = await self._manage_message_history(
                    updated_messages, thread_id
                )
                summarization_performed = summarization_metadata.get("summarized", False)

            # 4. Calculate profile updates
            profile_updates = self._calculate_profile_updates(
                profile, conversation_context
            )

            # 5. Identify fields to cleanup
            fields_to_cleanup = [
                "current_message",
                "user_greeting",
                "clarification_needed",
                "response_type"
            ]

            processing_time = (datetime.now() - start_time).total_seconds()

            # Log completion
            self._log_interaction_completion(interaction_data, thread_id)

            return FeedbackResult(
                success=True,
                interaction_data=interaction_data,
                messages_updated=updated_messages,
                summarization_performed=summarization_performed,
                summarization_metadata=summarization_metadata,
                profile_updates=profile_updates,
                fields_to_cleanup=fields_to_cleanup,
                processing_time=processing_time
            )

        except Exception as e:
            logger.error(f"[{thread_id}] ResponseService.process_feedback failed: {e}")
            # Minimal fallback - at least add response to messages
            fallback_messages = list(messages) if messages else []
            if response:
                fallback_messages.append(AIMessage(content=response))

            return FeedbackResult(
                success=False,
                messages_updated=fallback_messages,
                error_id=str(e)
            )

    def _gather_interaction_data(
        self,
        thread_id: str,
        conversation_context: Dict[str, Any],
        conversation_phase: str,
        extraction_metadata: Dict[str, Any],
        query_results: Dict[str, Any],
        enriched_results: List[Dict[str, Any]],
        response_type: str,
        profile: Dict[str, Any],
        routing_confidence: float,
        normalization_metadata: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Gather comprehensive interaction data. Stateless helper."""
        phase_value = conversation_phase if isinstance(conversation_phase, str) else str(conversation_phase)

        return {
            "thread_id": thread_id,
            "timestamp": datetime.now().isoformat(),
            "turn_count": conversation_context.get("turn_count", 0) if conversation_context else 0,
            "conversation_phase": phase_value,
            "intent": extraction_metadata.get("intent") if extraction_metadata else None,
            "extraction_success": extraction_metadata.get("success", False) if extraction_metadata else False,
            "extraction_confidence": extraction_metadata.get("confidence", 0.0) if extraction_metadata else 0.0,
            "response_type": response_type,
            "companies_shown": len(enriched_results) if enriched_results else 0,
            "search_success": query_results.get("success", False) if query_results else False,
            "search_source": query_results.get("source") if query_results else None,
            "profile_fields_count": len(profile) if profile else 0,
            "routing_confidence": routing_confidence,
            "processing_times": {
                "extraction": extraction_metadata.get("processing_time", 0.0) if extraction_metadata else 0.0,
                "normalization": normalization_metadata.get("processing_time", 0.0) if normalization_metadata else 0.0,
                "search": query_results.get("performance_metrics", {}).get("total_execution_time", 0.0) if query_results else 0.0
            }
        }

    async def _manage_message_history(
        self,
        messages: List[Any],
        thread_id: str
    ) -> tuple:
        """
        Manage message history to prevent unbounded growth.
        Returns (updated_messages, summarization_metadata).
        """
        if len(messages) <= MAX_MESSAGES_BEFORE_SUMMARIZATION:
            return messages, {"summarized": False}

        logger.info(f"[{thread_id}] ResponseService: summarizing {len(messages)} messages")

        try:
            # Check for existing summary
            existing_summary = None
            summary_index = -1
            for i, msg in enumerate(messages):
                if isinstance(msg, SystemMessage) and hasattr(msg, 'content'):
                    if msg.content.startswith("[CONVERSATION SUMMARY"):
                        existing_summary = msg
                        summary_index = i
                        break

            # Determine which messages to summarize
            start_index = summary_index + 1 if summary_index >= 0 else 0
            end_summarize_index = len(messages) - MESSAGES_TO_KEEP_FULL

            if end_summarize_index <= start_index:
                return messages, {"summarized": False}

            messages_to_summarize = messages[start_index:end_summarize_index]
            messages_to_keep = messages[end_summarize_index:]

            if len(messages_to_summarize) < 4:
                return messages, {"summarized": False}

            # Generate summary
            summary_text = await self._generate_message_summary(
                messages_to_summarize, existing_summary, thread_id
            )

            # Create new message list
            summary_message = SystemMessage(content=summary_text)
            new_messages = [summary_message] + messages_to_keep

            summarization_metadata = {
                "summarized": True,
                "timestamp": datetime.now().isoformat(),
                "messages_summarized": len(messages_to_summarize),
                "messages_kept": len(messages_to_keep),
                "previous_total": len(messages),
                "new_total": len(new_messages)
            }

            logger.info(f"[{thread_id}] ResponseService: summarization complete {len(messages)} → {len(new_messages)}")

            return new_messages, summarization_metadata

        except Exception as e:
            logger.error(f"[{thread_id}] ResponseService: summarization failed: {e}")
            return messages, {"summarized": False, "error": str(e)}

    async def _generate_message_summary(
        self,
        messages_to_summarize: List[Any],
        existing_summary: Optional[SystemMessage],
        thread_id: str
    ) -> str:
        """Generate a summary of conversation messages using LLM."""
        from core.llm import llm

        # Build conversation text
        conversation_parts = []

        if existing_summary:
            existing_content = existing_summary.content
            if "---\n" in existing_content:
                existing_content = existing_content.split("---\n", 1)[1]
            conversation_parts.append(f"Previous context: {existing_content}")

        for msg in messages_to_summarize:
            role = "User" if isinstance(msg, HumanMessage) else "Assistant"
            content = msg.content if hasattr(msg, 'content') else str(msg)
            if len(content) > 500:
                content = content[:500] + "..."
            conversation_parts.append(f"{role}: {content}")

        conversation_text = "\n".join(conversation_parts)

        summary_prompt = f"""Summarize this conversation excerpt concisely. Focus on:
1. What the user is looking for (industries, roles, locations, company types)
2. Key preferences mentioned (remote work, company size, etc.)
3. Any companies or search results discussed
4. Current state of the conversation

Keep the summary under 200 words. Be factual and specific.

Conversation:
{conversation_text}

Summary:"""

        try:
            response = await llm.ainvoke(summary_prompt)
            summary_content = response.content if hasattr(response, 'content') else str(response)

            timestamp = datetime.now().strftime("%Y-%m-%d %H:%M")
            return f"""[CONVERSATION SUMMARY - Updated {timestamp}]
---
{summary_content.strip()}
---
[End of summary - {len(messages_to_summarize)} messages condensed]"""

        except Exception as e:
            logger.error(f"[{thread_id}] ResponseService: LLM summarization failed: {e}")
            return self._generate_fallback_summary(messages_to_summarize, existing_summary)

    def _generate_fallback_summary(
        self,
        messages_to_summarize: List[Any],
        existing_summary: Optional[SystemMessage]
    ) -> str:
        """Generate simple fallback summary without LLM."""
        user_messages = []
        for msg in messages_to_summarize:
            if isinstance(msg, HumanMessage):
                content = msg.content if hasattr(msg, 'content') else str(msg)
                if len(content) < 200:
                    user_messages.append(content)

        parts = []
        if existing_summary:
            parts.append("Previous context preserved.")
        if user_messages:
            parts.append(f"User queries included: {'; '.join(user_messages[:5])}")
        parts.append(f"({len(messages_to_summarize)} messages summarized)")

        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M")
        return f"""[CONVERSATION SUMMARY - Updated {timestamp}]
---
{' '.join(parts)}
---
[End of summary]"""

    def _calculate_profile_updates(
        self,
        profile: Dict[str, Any],
        conversation_context: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Calculate profile updates from accumulated information. Stateless helper."""
        if not conversation_context:
            return {}

        accumulated = conversation_context.get("accumulated_profile", {})
        updates = {}

        for field, value in accumulated.items():
            if field not in (profile or {}) and value:
                updates[field] = value

        return updates

    def _log_interaction_completion(self, interaction_data: Dict[str, Any], thread_id: str):
        """Log interaction completion."""
        logger.info(f"[{thread_id}] ResponseService: Interaction completed:")
        logger.info(f"  Turn: {interaction_data.get('turn_count', 0)}")
        logger.info(f"  Phase: {interaction_data.get('conversation_phase', 'unknown')}")
        logger.info(f"  Intent: {interaction_data.get('intent', 'unknown')}")
        logger.info(f"  Companies Shown: {interaction_data.get('companies_shown', 0)}")

        processing_times = interaction_data.get("processing_times", {})
        total_time = sum(processing_times.values())
        logger.info(f"  Total Processing Time: {total_time:.3f}s")

    async def generate_clarification(
        self,
        clarification_needed: str,
        extraction_metadata: Dict[str, Any],
        conversation_context: Dict[str, Any],
        profile: Dict[str, Any],
        current_message: str,
        extracted_fields: Dict[str, Any],
        pending_clarifications: List[Dict[str, Any]],
        turn_count: int,
        thread_id: str = "unknown"
    ) -> ClarificationResult:
        """
        Generate clarification questions for ambiguous intent.

        Args:
            clarification_needed: Type of clarification needed
            extraction_metadata: Extraction metadata (intent, needs_clarification, etc.)
            conversation_context: Conversation context
            profile: User profile
            current_message: User's message
            extracted_fields: Extracted fields from message
            pending_clarifications: List of pending clarification questions
            turn_count: Current turn count
            thread_id: Thread ID for logging

        Returns:
            ClarificationResult with clarification response
        """
        logger.info(f"[{thread_id}] ResponseService.generate_clarification called")

        # Import here to avoid circular dependency
        from domains.response import generate_clarification

        # Build temporary state dict for existing function
        temp_state = {
            "clarification_needed": clarification_needed or "general",
            "extraction_metadata": extraction_metadata or {},
            "conversation_context": conversation_context or {},
            "profile": profile or {},
            "current_message": current_message or "",
            "extracted_fields": extracted_fields or {},
            "pending_clarifications": pending_clarifications or [],
            "turn_count": turn_count or 0,
            "thread_id": thread_id,
        }

        try:
            result_state = await generate_clarification(temp_state)

            response = result_state.get("response", "")
            response_type = result_state.get("response_type", "clarification")
            clarification_metadata = result_state.get("clarification_metadata", {})

            return ClarificationResult(
                success=True,
                response=response,
                response_type=response_type,
                clarification_metadata=clarification_metadata,
            )

        except Exception as e:
            logger.error(f"[{thread_id}] ResponseService.generate_clarification failed: {e}")
            return ClarificationResult(
                success=False,
                response="What would you like to explore? I can help you find companies and opportunities.",
                response_type="clarification",
                error_id=str(e),
            )


# Singleton instance for convenience
_response_service: Optional[ResponseService] = None


def get_response_service() -> ResponseService:
    """Get or create the response service singleton."""
    global _response_service
    if _response_service is None:
        _response_service = ResponseService()
    return _response_service
