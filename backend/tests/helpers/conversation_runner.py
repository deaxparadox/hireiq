"""
Conversation Runner Test Harness

This module provides a reusable test harness for running multi-turn conversations
through the LangGraph workflow and capturing state snapshots after each turn.

Usage:
    from tests.helpers.conversation_runner import run_conversation, ConversationTurn

    turns = [
        ConversationTurn(user="Show me fintech companies in Amsterdam"),
        ConversationTurn(user="only remote ones"),
    ]
    results = await run_conversation(turns, session_id="test-123")

    # Access state after each turn
    state1, output1 = results[0]
    state2, output2 = results[1]
"""

import logging
import uuid
from dataclasses import dataclass, field
from typing import Dict, Any, List, Optional
from datetime import datetime, timezone

logger = logging.getLogger(__name__)


@dataclass
class ConversationTurn:
    """Represents a single turn in a conversation."""
    user: str
    session_id: Optional[str] = None  # If None, uses the conversation's session_id
    user_id: Optional[str] = None  # For authenticated user tests
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class TurnResult:
    """Result of executing a single turn."""
    state: Dict[str, Any]  # Full state after the turn
    output: Dict[str, Any]  # Output from workflow invocation
    response: str  # Bot response text
    turn_number: int
    duration_ms: float

    # Convenience accessors
    @property
    def current_search(self) -> Dict[str, Any]:
        """Get current search criteria from context."""
        ctx = self.state.get("conversation_context", {})
        return ctx.get("current_search", {})

    @property
    def shown_companies(self) -> List[Dict[str, Any]]:
        """Get shown companies from context."""
        ctx = self.state.get("conversation_context", {})
        return ctx.get("shown_companies", [])

    @property
    def turn_classification(self) -> Dict[str, Any]:
        """Get turn classification from extraction metadata."""
        meta = self.state.get("extraction_metadata", {})
        return meta.get("turn_classification", {})

    @property
    def intent(self) -> str:
        """Get detected intent."""
        meta = self.state.get("extraction_metadata", {})
        return meta.get("intent", "unknown")

    @property
    def extracted_fields(self) -> Dict[str, Any]:
        """Get extracted fields."""
        return self.state.get("extracted_fields", {})

    @property
    def normalized_fields(self) -> Dict[str, Any]:
        """Get normalized fields."""
        return self.state.get("normalized_fields", {})


async def run_conversation(
    turns: List[ConversationTurn],
    session_id: Optional[str] = None,
    user_id: Optional[str] = None,
    initial_state: Optional[Dict[str, Any]] = None,
    workflow: Optional[Any] = None,
) -> List[TurnResult]:
    """
    Run a multi-turn conversation through the workflow and capture state snapshots.

    Args:
        turns: List of ConversationTurn objects representing user messages
        session_id: Session ID for the conversation (auto-generated if None)
        user_id: User ID for authenticated user tests
        initial_state: Optional initial state to seed the conversation
        workflow: Optional pre-compiled workflow (for reuse across tests)

    Returns:
        List of TurnResult objects, one per turn, containing state snapshots and outputs
    """
    from graph.workflow.graph import create_test_workflow

    # Generate session ID if not provided
    if session_id is None:
        session_id = f"test-{uuid.uuid4().hex[:8]}"

    # Get or create workflow - use fresh test workflow to avoid event loop issues
    if workflow is None:
        workflow = await create_test_workflow()

    results: List[TurnResult] = []

    for i, turn in enumerate(turns):
        turn_session = turn.session_id or session_id
        turn_user_id = turn.user_id or user_id

        logger.info(f"\n{'='*60}")
        logger.info(f"TURN {i+1}: {turn.user[:50]}...")
        logger.info(f"Session: {turn_session}")
        logger.info(f"{'='*60}")

        start_time = datetime.now(timezone.utc)

        # Build input for workflow
        input_data = {
            "current_message": turn.user,
            "thread_id": turn_session,
        }

        # Add user_id if provided
        if turn_user_id:
            input_data["user_id"] = turn_user_id
            input_data["authenticated"] = True

        # Add any metadata
        input_data.update(turn.metadata)

        # Configure LangGraph with thread_id for checkpointing
        config = {
            "configurable": {
                "thread_id": turn_session,
            }
        }

        try:
            # Invoke workflow
            output = await workflow.ainvoke(input_data, config=config)

            # Calculate duration
            duration_ms = (datetime.now(timezone.utc) - start_time).total_seconds() * 1000

            # Extract response
            response = output.get("response", "")

            # Create result
            result = TurnResult(
                state=output,
                output=output,
                response=response,
                turn_number=i + 1,
                duration_ms=duration_ms,
            )

            results.append(result)

            logger.info(f"Turn {i+1} completed in {duration_ms:.0f}ms")
            logger.info(f"Response: {response[:100]}..." if len(response) > 100 else f"Response: {response}")

        except (RuntimeError, ValueError, TypeError, KeyError) as e:
            # TD1-2: Avoid blind exception handling; conversation harness should surface actionable workflow errors.
            logger.error(f"Turn {i+1} failed: {e}")
            raise

    return results


async def run_conversation_simple(
    messages: List[str],
    session_id: Optional[str] = None,
) -> List[TurnResult]:
    """
    Simplified conversation runner that takes just a list of strings.

    Args:
        messages: List of user messages
        session_id: Optional session ID

    Returns:
        List of TurnResult objects
    """
    turns = [ConversationTurn(user=msg) for msg in messages]
    return await run_conversation(turns, session_id=session_id)


class ConversationTestContext:
    """
    Context manager for conversation tests with automatic cleanup.

    Usage:
        async with ConversationTestContext() as ctx:
            results = await ctx.run([
                "Show me fintech companies",
                "only remote ones",
            ])
            assert results[1].current_search.get("industry") == "fintech"
    """

    def __init__(
        self,
        session_id: Optional[str] = None,
        user_id: Optional[str] = None,
    ):
        self.session_id = session_id or f"test-{uuid.uuid4().hex[:8]}"
        self.user_id = user_id
        self.workflow = None
        self.results: List[TurnResult] = []

    async def __aenter__(self):
        from graph.workflow.graph import create_test_workflow
        self.workflow = await create_test_workflow()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        # Cleanup if needed (e.g., clear checkpointer state)
        pass

    async def run(self, messages: List[str]) -> List[TurnResult]:
        """Run messages through the conversation."""
        turns = [ConversationTurn(user=msg) for msg in messages]
        self.results = await run_conversation(
            turns,
            session_id=self.session_id,
            user_id=self.user_id,
            workflow=self.workflow,
        )
        return self.results

    async def add_turn(self, message: str) -> TurnResult:
        """Add a single turn to the existing conversation."""
        turn = ConversationTurn(user=message)
        new_results = await run_conversation(
            [turn],
            session_id=self.session_id,
            user_id=self.user_id,
            workflow=self.workflow,
        )
        self.results.extend(new_results)
        return new_results[0]

    @property
    def last_result(self) -> Optional[TurnResult]:
        """Get the last turn result."""
        return self.results[-1] if self.results else None

    @property
    def last_state(self) -> Optional[Dict[str, Any]]:
        """Get the state from the last turn."""
        return self.last_result.state if self.last_result else None


# Convenience function for simple one-off tests
async def quick_conversation(*messages: str, session_id: Optional[str] = None) -> List[TurnResult]:
    """
    Quick helper for simple conversation tests.

    Usage:
        results = await quick_conversation(
            "Show me fintech companies",
            "only remote ones",
        )
    """
    return await run_conversation_simple(list(messages), session_id=session_id)
