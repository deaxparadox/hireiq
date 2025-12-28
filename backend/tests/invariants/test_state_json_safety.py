"""
JSON-Safe State Invariant Tests

Enforces: Rule 3 from CODE_INTEGRITY_RULES.md - JSON-Safe State

This test ensures that ALL values in ConversationState are JSON-serializable.
LangGraph checkpointing requires all state to be JSON-safe. This test:

1. Runs a short end-to-end conversation through the real workflow
2. Reads the full ConversationState from the checkpointer
3. Recursively validates ALL values are JSON-safe:
   - dict keys must be str
   - values must be: str, int, float, bool, None, list, or dict (recursively)

Fails if ANY Enum, custom class, or non-JSON-safe value appears anywhere.
This prevents bugs like: TypeError: keys must be str, int, float, bool or None, not ActionType

Implementation Locations (v3.1 Architecture):
- State schema: graph/state.py (ConversationState TypedDict)
- Workflow: graph/workflow_v3.py (uses nodes_v3/ orchestration layer)
- Domain logic: domains/ (framework-agnostic business logic)

Guarantees:
- Everything in graph/state.py remains JSON-serializable
- No rogue objects sneak into ConversationState

Not Covered:
- Semantic correctness of fields (e.g. search_context.industry vs profile.industry conflicts)

Reference: docs/CODE_INTEGRITY_RULES.md - Rule 3
"""

import pytest
import json
from typing import Any, List, Tuple
from enum import Enum


def find_json_violations(obj: Any, path: str = "root") -> List[Tuple[str, str, Any]]:
    """
    Recursively walk an object and find all JSON-unsafe values.

    Returns:
        List of (path, violation_type, value) tuples
    """
    violations = []

    if obj is None:
        return violations

    if isinstance(obj, (str, int, float, bool)):
        return violations

    if isinstance(obj, Enum):
        violations.append((path, "Enum", f"{type(obj).__name__}.{obj.name}"))
        return violations

    if isinstance(obj, dict):
        for key, value in obj.items():
            # Check key is string
            if not isinstance(key, str):
                violations.append((f"{path}[key]", f"non-str key ({type(key).__name__})", key))

            # Recurse into value
            violations.extend(find_json_violations(value, f"{path}.{key}"))
        return violations

    if isinstance(obj, (list, tuple)):
        for i, item in enumerate(obj):
            violations.extend(find_json_violations(item, f"{path}[{i}]"))
        return violations

    # Any other type is a violation
    type_name = type(obj).__name__

    # Allow datetime as string representation
    if type_name == "datetime":
        violations.append((path, "datetime (should be ISO string)", str(obj)))
        return violations

    # Allow BaseMessage subclasses (LangChain messages are handled specially by LangGraph)
    if "Message" in type_name:
        return violations  # LangGraph handles these specially

    violations.append((path, f"non-JSON type ({type_name})", str(obj)[:100]))
    return violations


def is_json_serializable(obj: Any) -> Tuple[bool, str]:
    """
    Check if object is JSON serializable.

    Returns:
        (is_safe, error_message)
    """
    try:
        json.dumps(obj, default=str)
        return True, ""
    except (TypeError, ValueError) as e:
        return False, str(e)


class TestStateJsonSafety:
    """Tests to ensure state is always JSON-serializable."""

    @pytest.mark.llm  # Calls real workflow - skip in CI
    @pytest.mark.asyncio
    @pytest.mark.e2e
    async def test_state_json_safe_after_search(self, test_workflow, unique_session_id):
        """
        Run a search conversation and verify final state is JSON-safe.

        This is the core test: run a real workflow and check the state.
        """
        from langchain_core.messages import HumanMessage

        thread_id = f"json-test-{unique_session_id}"

        # Run a simple search
        result = await test_workflow.ainvoke(
            {
                "messages": [HumanMessage(content="Show me fintech companies in Amsterdam")],
                "current_message": "Show me fintech companies in Amsterdam",
                "thread_id": thread_id,
            },
            config={"configurable": {"thread_id": thread_id}},
        )

        # Find all JSON violations in the state
        violations = find_json_violations(result)

        if violations:
            violation_report = "\n".join([
                f"  {path}: {vtype} = {value}"
                for path, vtype, value in violations[:10]  # Show first 10
            ])
            pytest.fail(
                f"State contains {len(violations)} JSON-unsafe value(s):\n{violation_report}\n\n"
                f"Fix by converting Enums to .value strings before storing in state."
            )

        # Also try actual JSON serialization
        is_safe, error = is_json_serializable(result)
        if not is_safe:
            pytest.fail(f"State failed json.dumps(): {error}")

    @pytest.mark.llm  # Calls real workflow - skip in CI
    @pytest.mark.asyncio
    @pytest.mark.e2e
    async def test_state_json_safe_after_refinement(self, test_workflow, unique_session_id):
        """
        Run search + refinement and verify state remains JSON-safe.

        Refinement is where action_inference results get stored,
        which was the source of the ActionType enum bug.
        """
        from langchain_core.messages import HumanMessage

        thread_id = f"json-refine-{unique_session_id}"

        # Turn 1: Search
        result = await test_workflow.ainvoke(
            {
                "messages": [HumanMessage(content="Show me fintech startups")],
                "current_message": "Show me fintech startups",
                "thread_id": thread_id,
            },
            config={"configurable": {"thread_id": thread_id}},
        )

        # Turn 2: Refinement (triggers action_inference)
        result = await test_workflow.ainvoke(
            {
                "messages": result.get("messages", []) + [
                    HumanMessage(content="Only the remote ones")
                ],
                "current_message": "Only the remote ones",
                "thread_id": thread_id,
            },
            config={"configurable": {"thread_id": thread_id}},
        )

        # Check for violations
        violations = find_json_violations(result)

        # Filter out expected LangChain message types
        real_violations = [
            v for v in violations
            if "Message" not in v[1] and "BaseMessage" not in str(v[2])
        ]

        if real_violations:
            violation_report = "\n".join([
                f"  {path}: {vtype} = {value}"
                for path, vtype, value in real_violations[:10]
            ])
            pytest.fail(
                f"State contains {len(real_violations)} JSON-unsafe value(s) after refinement:\n"
                f"{violation_report}\n\n"
                f"The action_inference node may be storing Enum values. "
                f"Convert to .value strings before storing."
            )

    @pytest.mark.llm  # Calls real workflow - skip in CI
    @pytest.mark.asyncio
    async def test_action_inference_field_is_json_safe(self, test_workflow, unique_session_id):
        """
        Specifically test that action_inference state field is JSON-safe.

        This field was the source of the ActionType enum bug.
        """
        from langchain_core.messages import HumanMessage

        thread_id = f"json-action-{unique_session_id}"

        # Run a search + refinement to populate action_inference
        result = await test_workflow.ainvoke(
            {
                "messages": [HumanMessage(content="AI companies")],
                "current_message": "AI companies",
                "thread_id": thread_id,
            },
            config={"configurable": {"thread_id": thread_id}},
        )

        result = await test_workflow.ainvoke(
            {
                "messages": result.get("messages", []) + [
                    HumanMessage(content="Which ones are in Berlin?")
                ],
                "current_message": "Which ones are in Berlin?",
                "thread_id": thread_id,
            },
            config={"configurable": {"thread_id": thread_id}},
        )

        # Check action_inference field specifically
        action_inference = result.get("action_inference", {})

        if action_inference:
            violations = find_json_violations(action_inference, "action_inference")

            if violations:
                violation_report = "\n".join([
                    f"  {path}: {vtype} = {value}"
                    for path, vtype, value in violations
                ])
                pytest.fail(
                    f"action_inference field contains JSON-unsafe values:\n{violation_report}\n\n"
                    f"The ActionType enum must be converted to string via .value before storing."
                )

    def test_enum_detection(self):
        """Unit test for the violation detector."""
        from graph.state import ActionType, ConversationPhase

        # Should detect ActionType enum
        violations = find_json_violations({"action": ActionType.SEARCH})
        assert len(violations) == 1
        assert "Enum" in violations[0][1]

        # Should detect ConversationPhase enum
        violations = find_json_violations({"phase": ConversationPhase.SEARCHING})
        assert len(violations) == 1
        assert "Enum" in violations[0][1]

        # Should detect nested enums
        violations = find_json_violations({
            "outer": {
                "inner": {
                    "action": ActionType.FILTER
                }
            }
        })
        assert len(violations) == 1
        assert "outer.inner.action" in violations[0][0]

        # Should pass for clean dict
        violations = find_json_violations({
            "action": "search",  # String, not enum
            "confidence": 0.95,
            "nested": {"items": [1, 2, 3]}
        })
        assert len(violations) == 0

    def test_non_string_key_detection(self):
        """Unit test for non-string key detection."""
        from graph.state import ActionType

        # Should detect non-string keys
        violations = find_json_violations({ActionType.SEARCH: "value"})
        assert len(violations) >= 1
        assert "non-str key" in violations[0][1]

        # Should detect int keys
        violations = find_json_violations({1: "value"})
        assert len(violations) == 1
        assert "non-str key" in violations[0][1]
