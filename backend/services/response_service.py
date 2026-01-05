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
    pending_clarifications_updated: List[Dict[str, Any]] = field(default_factory=list)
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

        Stateless implementation - returns all data needed for state updates.
        Logic migrated from: domains/response/clarification.py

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
            ClarificationResult with clarification response and updated pending clarifications
        """
        logger.info(f"[{thread_id}] ResponseService.generate_clarification called")
        start_time = datetime.now()

        try:
            metadata = extraction_metadata or {}
            updated_pending = list(pending_clarifications) if pending_clarifications else []

            # Check for context-aware clarification needs
            if metadata.get("needs_clarification"):
                logger.info(f"[{thread_id}] ResponseService: generating contextual clarification")
                result = self._generate_contextual_clarification(
                    metadata, conversation_context, thread_id
                )
                processing_time = (datetime.now() - start_time).total_seconds()
                return ClarificationResult(
                    success=True,
                    response=result["response"],
                    response_type="clarification",
                    clarification_metadata=result.get("metadata", {}),
                    pending_clarifications_updated=updated_pending,
                    processing_time=processing_time
                )

            # Try multi-turn clarification first
            clarification_text, updated_pending = self._create_pending_clarifications(
                extracted_fields, pending_clarifications, turn_count, thread_id
            )

            if clarification_text:
                logger.info(f"[{thread_id}] ResponseService: using multi-turn clarification")
                processing_time = (datetime.now() - start_time).total_seconds()
                return ClarificationResult(
                    success=True,
                    response=clarification_text,
                    response_type="clarification",
                    clarification_metadata={"type": "multi_turn"},
                    pending_clarifications_updated=updated_pending,
                    processing_time=processing_time
                )

            # Fallback to traditional clarification based on type
            clarification_type = clarification_needed or "general"
            logger.info(f"[{thread_id}] ResponseService: generating {clarification_type} clarification")

            if clarification_type == "new_search_prompt":
                response = self._generate_new_search_prompt()
            elif clarification_type == "search_criteria":
                response = await self._generate_search_criteria_clarification(
                    conversation_context, profile, thread_id
                )
            elif clarification_type == "which_company":
                response = self._generate_company_clarification()
            elif clarification_type == "understand_intent":
                response = await self._generate_intent_clarification(current_message, thread_id)
            else:
                response = self._generate_general_clarification()

            processing_time = (datetime.now() - start_time).total_seconds()

            return ClarificationResult(
                success=True,
                response=response,
                response_type="clarification",
                clarification_metadata={"type": clarification_type},
                pending_clarifications_updated=updated_pending,
                processing_time=processing_time
            )

        except Exception as e:
            logger.error(f"[{thread_id}] ResponseService.generate_clarification failed: {e}")
            return ClarificationResult(
                success=False,
                response="What would you like to explore? I can help you find companies and opportunities.",
                response_type="clarification",
                error_id=str(e)
            )

    def _generate_contextual_clarification(
        self,
        metadata: Dict[str, Any],
        conversation_context: Dict[str, Any],
        thread_id: str
    ) -> Dict[str, Any]:
        """Generate smart clarifications for ambiguous intents. Stateless helper."""
        clarification_context = metadata.get("clarification_context", {})
        reason = clarification_context.get("reason", "")
        current = clarification_context.get("current", {})
        new_context = clarification_context.get("new", {})

        if reason == "location_after_industry":
            industry = current.get("industry", "companies")
            location = new_context.get("location", "that location")
            response = f"""I see you're interested in {location}. Would you like to:

1. See **{industry} companies** specifically in {location}
2. See **all types of companies** in {location} (new search)

Just let me know which you prefer, or tell me more about what you're looking for!"""

        elif reason == "industry_after_location":
            location = current.get("location", "that location")
            industry = new_context.get("industry", "that industry")
            response = f"""I notice you mentioned {industry}. Would you like to:

1. See **{industry} companies** in {location} (refining current search)
2. See **{industry} companies** anywhere (new search)

Which would be more helpful?"""

        elif reason == "no_previous_search":
            response = """I'd be happy to show you more companies! However, I don't have a previous search to continue from.

Could you tell me what type of companies you're interested in? For example:
- An industry (like "AI companies" or "fintech startups")
- A location (like "companies in Amsterdam")
- A company type (like "scale-ups" or "remote-first companies")"""

        else:
            response = """I want to make sure I understand what you're looking for. Could you clarify:

Are you looking to:
- Continue exploring the same type of companies?
- Refine your current search with additional criteria?
- Start a completely new search?

Just let me know what would be most helpful!"""

        logger.info(f"[{thread_id}] ResponseService: generated contextual clarification for reason: {reason}")

        return {
            "response": response,
            "metadata": {
                "reason": reason,
                "generated_at": datetime.now().isoformat(),
                "context": clarification_context
            }
        }

    def _create_pending_clarifications(
        self,
        extracted_fields: Dict[str, Any],
        pending_clarifications: List[Dict[str, Any]],
        turn_count: int,
        thread_id: str
    ) -> tuple:
        """
        Create pending clarification questions for missing fields.
        Returns (clarification_text, updated_pending_list).
        """
        extracted = extracted_fields or {}
        pending = list(pending_clarifications) if pending_clarifications else []

        # Detect what's missing for search
        missing_fields = []
        if not extracted.get("target_industry"):
            missing_fields.append(("target_industry", "What industry are you interested in?"))
        if not extracted.get("location"):
            missing_fields.append(("location", "What location are you looking for?"))

        # Check for existing open questions
        open_questions = [c for c in pending if c.get("status") == "open"]

        if open_questions:
            logger.info(f"[{thread_id}] ResponseService: repeating existing clarification: {open_questions[0]['question_id']}")
            return open_questions[0]["question_text"], pending

        # Create new clarification if we have missing fields
        if missing_fields:
            field_name, question_text = missing_fields[0]  # Ask one at a time
            question_id = f"q{turn_count}_{field_name}"

            new_clarification = {
                "question_id": question_id,
                "asked_field": field_name,
                "question_text": question_text,
                "asked_at_turn": turn_count,
                "status": "open"
            }

            pending.append(new_clarification)
            logger.info(f"[{thread_id}] ResponseService: created clarification {question_id} for field '{field_name}'")
            return question_text, pending

        return None, pending

    def _generate_new_search_prompt(self) -> str:
        """Generate prompt for new search request."""
        return (
            "Perfect! Let's start a fresh search. What are you looking for?\n\n"
            "You can search by:\n"
            "• **Industry** → 'FinTech companies' or 'Music Technology'\n"
            "• **Location** → 'Companies in Amsterdam' or 'Remote opportunities'\n"
            "• **Company type** → 'Startups' or 'Enterprise companies'\n"
            "• **Combination** → 'FinTech startups in London'\n\n"
            "What interests you most?"
        )

    async def _generate_search_criteria_clarification(
        self,
        context: Dict[str, Any],
        profile: Dict[str, Any],
        thread_id: str
    ) -> str:
        """Generate search criteria clarification using LLM."""
        from core.llm import llm
        import json

        profile_context = json.dumps(profile, indent=2) if profile else "No profile information yet"

        prompt = f"""Generate a helpful clarification question for a user who wants to search for companies but hasn't provided enough criteria.

USER PROFILE:
{profile_context}

CONVERSATION CONTEXT:
- Turn count: {context.get('turn_count', 0) if context else 0}
- Previous searches: {len(context.get('search_history', [])) if context else 0}

Generate a question that:
1. Asks for specific search criteria (industry, location, company type)
2. Gives concrete examples
3. Is encouraging and helpful
4. Takes their profile into account if available

Keep it conversational and action-oriented."""

        try:
            response = await llm.ainvoke(prompt)
            return response.content.strip()
        except Exception as e:
            logger.warning(f"[{thread_id}] ResponseService: LLM clarification failed: {e}")
            return (
                "What kind of companies are you looking for? You can tell me:\n"
                "• An industry (e.g., 'fintech', 'sustainability', 'robotics')\n"
                "• A location (e.g., 'Amsterdam', 'remote', 'Berlin')\n"
                "• A company type (e.g., 'startups', 'enterprises')\n"
                "• Or combine them (e.g., 'AI startups in London')"
            )

    def _generate_company_clarification(self) -> str:
        """Generate company-specific clarification."""
        return (
            "Which company would you like to know more about?\n"
            "Just tell me the company name and I'll find information for you."
        )

    async def _generate_intent_clarification(self, message: str, thread_id: str) -> str:
        """Generate intent clarification using LLM."""
        from core.llm import llm

        prompt = f"""The user said: "{message}"

I'm not sure what they want to do. Generate a helpful response that:
1. Acknowledges their message
2. Explains what I can help with
3. Gives specific examples
4. Asks a clarifying question

Keep it friendly and helpful."""

        try:
            response = await llm.ainvoke(prompt)
            return response.content.strip()
        except Exception as e:
            logger.warning(f"[{thread_id}] ResponseService: LLM intent clarification failed: {e}")
            return (
                "I want to help you find great opportunities! You can:\n"
                "• Search for companies: 'show me companies in solar energy'\n"
                "• Explore by location: 'tech companies in Paris'\n"
                "• Get specific: 'tell me about Tesla'\n"
                "• Or share your background and I'll guide you\n\n"
                "What would you like to do?"
            )

    def _generate_general_clarification(self) -> str:
        """Generate enhanced general clarification with helpful examples."""
        clarifications = [
            "I'd love to help you find the perfect career opportunity! To give you the most relevant suggestions, could you be more specific?\n\n💡 For example:\n• 'Show me fintech companies in London'\n• 'Find AI startups for software engineers'\n• 'I'm looking for healthcare companies in Amsterdam'\n\nWhat industry, location, or type of role interests you most?",

            "Great! I'm here to help you discover amazing companies. To provide the best matches, I need to understand what you're looking for.\n\n🎯 Try being more specific like:\n• 'Find remote-friendly startups in Europe'\n• 'Show me companies that use Python and React'\n• 'I want to work at a Series B fintech company'\n\nWhat would you like to focus on?",

            "I'm excited to help you find your next career move! To give you tailored suggestions, could you share more details?\n\n💼 Some helpful details might be:\n• Industry (fintech, healthcare, AI, etc.)\n• Location preference (London, San Francisco, remote)\n• Company stage (startup, scaleup, enterprise)\n• Your background or role\n\nWhat matters most to you in your search?"
        ]

        # Simple rotation based on current time
        index = datetime.now().minute % len(clarifications)
        return clarifications[index]

    def should_request_clarification(
        self,
        extraction_metadata: Dict[str, Any],
        clarification_confidence_min: float = 0.3
    ) -> bool:
        """
        Determine if clarification should be requested.
        Stateless helper for routing decisions.
        """
        metadata = extraction_metadata or {}

        # Check for explicit clarification need
        if metadata.get("needs_clarification"):
            return True

        # Check for ambiguous intent
        intent = metadata.get("intent", "")
        if intent == "ambiguous_refinement":
            return True

        # Check for very low confidence
        confidence = metadata.get("confidence", 0.0)
        if confidence < clarification_confidence_min and intent != "greeting":
            return True

        return False


# Singleton instance for convenience
_response_service: Optional[ResponseService] = None


def get_response_service() -> ResponseService:
    """Get or create the response service singleton."""
    global _response_service
    if _response_service is None:
        _response_service = ResponseService()
    return _response_service
