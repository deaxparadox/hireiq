# backend/graph/nodes/normalization/normalization_anchor.py
"""
Anchor Management for Multi-Turn Context Preservation.

This module provides a single source of truth for anchor state management,
replacing the fragmented anchor logic previously spread across multiple phases.

Architecture:
- AnchorManager is the ONLY component that decides anchor state transitions
- All anchor decisions flow through should_update_anchor()
- State machine semantics: UNSET → SET → LOCKED (on next turn)
- Full audit trail for debugging multi-turn issues

Design Principles:
1. Single Decision Point - no scattered if/else for anchor logic
2. Immutable Inputs - takes previous state, returns decisions (no side effects)
3. Explicit State Machine - clear state transitions with reasons
4. Confidence-Aware - respects ontology confidence in decisions
5. Fail-Safe - defaults to preserving existing anchors on uncertainty

Usage:
    manager = AnchorManager(
        previous_anchors=sticky_context,
        previous_keys=normalized_keys,
        explicit_fields=extraction_metadata.get("explicit_fields", {})
    )

    decision = manager.should_update_anchor(
        field="target_industry",
        new_value="Fintech",
        new_key="financial_technology",
        confidence=0.95,
        message="show me fintech companies"
    )

    if decision.should_update:
        # Apply the update
        normalized_keys[field] = decision.final_key
        normalized_fields[field] = decision.final_value
"""

import logging
import re
from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, Any, Optional, List

logger = logging.getLogger(__name__)


class AnchorState(Enum):
    """Explicit states for anchor lifecycle."""
    UNSET = "unset"           # No anchor exists
    SET = "set"               # Anchor was set this turn
    LOCKED = "locked"         # Anchor exists from previous turn, protected
    SWITCHING = "switching"   # User explicitly requested switch


@dataclass
class AnchorDecision:
    """
    Result of an anchor update decision.

    Immutable record of the decision with full audit trail.
    """
    should_update: bool           # Whether to update the anchor
    final_value: Optional[str]    # Value to use (new or previous)
    final_key: Optional[str]      # Key to use (new or previous)
    state: AnchorState            # Current anchor state
    reason: str                   # Human-readable explanation
    confidence: float             # Confidence in this decision
    audit_trail: List[str] = field(default_factory=list)  # Decision steps


# ============================================================================
# SWITCH DETECTION PATTERNS
# Strict patterns to detect explicit user intent to change anchors
# ============================================================================

# Industry switch patterns - user explicitly wants different industry
INDUSTRY_SWITCH_PATTERNS = [
    r'\bswitch\s+(?:to|the\s+)?(?:industry\s+)?(?:to\s+)?',
    r'\bchange\s+(?:the\s+)?industry\s+to\b',
    r'\bchange\s+to\b',
    r'\binstead\s+of\b',
    r'\bdifferent\s+industr',
    r'\bnot\s+\w+\s*,?\s*(?:but|instead)',
    r'\bactually\s+(?:looking\s+for|want|interested\s+in)',
]

# Location switch patterns - user explicitly wants different location
LOCATION_SWITCH_PATTERNS = [
    r'\bswitch\s+(?:to|the\s+)?(?:location\s+)?(?:to\s+)?',
    r'\bchange\s+(?:the\s+)?location\s+to\b',
    r'\bchange\s+to\b',
    r'\bmove\s+to\b',
    r'\binstead\s+of\b',
    r'\bdifferent\s+(?:city|country|region|location)',
    r'\bnot\s+in\s+\w+\s*,?\s*(?:but|instead)',
    r'\bactually\s+(?:looking\s+in|want\s+to\s+be\s+in)',
]

# Confidence threshold for ontology matches
ONTOLOGY_CONFIDENCE_THRESHOLD = 0.7

# PR1: Lower threshold for explicit user-initiated switches (e.g., "What about fintech?")
# When user explicitly signals a switch, we accept any valid ontology hit
EXPLICIT_SWITCH_CONFIDENCE_THRESHOLD = 0.3


class AnchorManager:
    """
    Single source of truth for anchor state management.

    Consolidates all anchor logic previously spread across:
    - compute_anchor_locks()
    - Phase 3 sticky context inheritance
    - Phase 4 normalized keys sync
    - Phase 4b anchor preservation
    - Final invariant enforcement

    Now ALL anchor decisions flow through this class.
    """

    def __init__(
        self,
        previous_anchors: Dict[str, Any],
        previous_keys: Dict[str, Any],
        explicit_fields: Dict[str, bool],
        thread_id: str = "unknown",
        turn_classification: Optional[Dict[str, Any]] = None
    ):
        """
        Initialize AnchorManager with previous state.

        Args:
            previous_anchors: sticky_context with location/industry values
            previous_keys: normalized_keys from previous turn
            explicit_fields: extraction_metadata.explicit_fields
            thread_id: For logging
            turn_classification: Turn classification from extraction (turn_type, switched_fields)
                                 Used to respect upstream anchor_switch decisions.
        """
        self.thread_id = thread_id

        # Previous anchor values
        self.previous_industry = previous_anchors.get("industry")
        self.previous_location = previous_anchors.get("location")

        # Previous ontology keys
        prev_norm_keys = previous_anchors.get("normalized_keys", {})
        self.previous_industry_key = prev_norm_keys.get("target_industry") or previous_keys.get("target_industry")
        # Story 6: location is value-only anchor; keep legacy slot name-free.
        self.previous_location_anchor = prev_norm_keys.get("location") or previous_keys.get("location") or self.previous_location

        # Explicit field tracking from extraction
        self.explicit_fields = explicit_fields or {}

        # Turn classification from upstream (extraction/turn_utils)
        # This allows us to respect anchor_switch decisions from turn classification
        self.turn_classification = turn_classification or {}
        self.turn_type = self.turn_classification.get("turn_type")
        # Extract switched_fields from turn_classification signals
        signals = self.turn_classification.get("signals", {})
        self.switched_fields = set(signals.get("switched_fields", []))

        # Decision log for audit
        self.decisions: List[AnchorDecision] = []

        logger.info(
            f"[{thread_id}] AnchorManager initialized: "
            f"industry='{self.previous_industry}' (key={self.previous_industry_key}), "
            f"location='{self.previous_location}' (anchor={self.previous_location_anchor}), "
            f"turn_type='{self.turn_type}', switched_fields={self.switched_fields}"
        )

    def _detect_switch_intent(self, field: str, message: str) -> bool:
        """
        Detect if user explicitly wants to switch this anchor.

        Uses strict patterns to avoid false positives.
        """
        if not message:
            return False

        message_lower = message.lower()

        patterns = (
            INDUSTRY_SWITCH_PATTERNS if field == "target_industry"
            else LOCATION_SWITCH_PATTERNS
        )

        for pattern in patterns:
            if re.search(pattern, message_lower):
                logger.info(f"[{self.thread_id}] Switch intent detected for {field}: pattern='{pattern}'")
                return True

        return False

    def _get_anchor_state(self, field: str, has_switch_intent: bool) -> AnchorState:
        """
        Determine current anchor state based on previous value and switch intent.

        Priority order for SWITCHING state:
        1. Explicit switch patterns in message (has_switch_intent)
        2. Turn classification says anchor_switch AND field is in switched_fields

        This respects upstream turn classification decisions while still allowing
        explicit switch patterns to override.
        """
        previous_key = (
            self.previous_industry_key if field == "target_industry"
            else self.previous_location_anchor
        )

        if not previous_key:
            return AnchorState.UNSET

        # Check explicit switch intent from message patterns (highest priority)
        if has_switch_intent:
            return AnchorState.SWITCHING

        # Check turn classification for anchor_switch (structural fix)
        # This respects upstream turn classification decisions
        if self.turn_type == "anchor_switch":
            # Map field name to turn classification field name
            # Turn classification uses "industry"/"location", we use "target_industry"/"location"
            tc_field = "industry" if field == "target_industry" else field
            if tc_field in self.switched_fields:
                logger.info(
                    f"[{self.thread_id}] ANCHOR_SWITCH from turn classification: "
                    f"field={field} is in switched_fields={self.switched_fields}"
                )
                return AnchorState.SWITCHING

        # LLM extracted this field explicitly from the user's message this turn —
        # the user said a new value, respect it without requiring "switch to" phrasing
        if self.explicit_fields.get(field):
            logger.info(
                f"[{self.thread_id}] ANCHOR_SWITCH from explicit_fields: "
                f"field={field} was explicitly provided by user this turn"
            )
            return AnchorState.SWITCHING

        return AnchorState.LOCKED

    def _resolve_compound_term(self, value: str, field: str) -> tuple:
        """Split comma-separated value, try each part against ontology."""
        from core.ontology_cache import get_ontology_cache
        cache = get_ontology_cache()
        if not cache:
            return None, value
        ontology_type = "industry" if field == "target_industry" else None
        for part in value.split(","):
            part = part.strip()
            if not part:
                continue
            canonical, meta = cache.normalize_term(part, ontology_type)
            key = meta.get("key")
            if key and meta.get("confidence", 0) >= EXPLICIT_SWITCH_CONFIDENCE_THRESHOLD:
                logger.info(f"[{self.thread_id}] Compound term resolved: '{part}' → key='{key}'")
                return key, canonical
        return None, value

    def should_update_anchor(
        self,
        field: str,
        new_value: Optional[str],
        new_key: Optional[str],
        confidence: float,
        message: str,
        is_ontology_hit: bool = True
    ) -> AnchorDecision:
        """
        Single decision point for whether to update an anchor.

        This is the ONLY method that decides anchor state transitions.
        All other code should call this method instead of implementing
        their own anchor logic.

        Args:
            field: "target_industry" or "location"
            new_value: Proposed new canonical value
            new_key: Proposed new ontology key
            confidence: Ontology confidence (0-1)
            message: Current user message (for switch detection)
            is_ontology_hit: Whether ontology returned a valid match (vs fallback)

        Returns:
            AnchorDecision with should_update, final_value, final_key, reason
        """
        audit_trail = []

        # Get previous values for this field
        previous_value = (
            self.previous_industry if field == "target_industry"
            else self.previous_location
        )
        previous_key = (
            self.previous_industry_key if field == "target_industry"
            else self.previous_location_anchor
        )

        audit_trail.append(f"Previous: value='{previous_value}', key='{previous_key}'")
        audit_trail.append(f"Proposed: value='{new_value}', key='{new_key}', confidence={confidence:.2f}")

        # Detect switch intent
        has_switch_intent = self._detect_switch_intent(field, message)
        audit_trail.append(f"Switch intent: {has_switch_intent}")

        # Determine current state
        state = self._get_anchor_state(field, has_switch_intent)
        audit_trail.append(f"Anchor state: {state.value}")

        # ============================================================================
        # DECISION LOGIC
        # ============================================================================

        # Case 1: No previous anchor - accept any valid new value
        if state == AnchorState.UNSET:
            if new_key and is_ontology_hit and confidence >= ONTOLOGY_CONFIDENCE_THRESHOLD:
                decision = AnchorDecision(
                    should_update=True,
                    final_value=new_value,
                    final_key=new_key,
                    state=AnchorState.SET,
                    reason=f"New anchor set: {field}='{new_value}' (key={new_key})",
                    confidence=confidence,
                    audit_trail=audit_trail
                )
            elif new_value and not is_ontology_hit:
                # Value exists but no ontology key - store value without key
                decision = AnchorDecision(
                    should_update=True,
                    final_value=new_value,
                    final_key=None,  # No valid key
                    state=AnchorState.SET,
                    reason=f"Anchor set with fallback (no ontology key): {field}='{new_value}'",
                    confidence=confidence * 0.5,  # Lower confidence
                    audit_trail=audit_trail
                )
            else:
                decision = AnchorDecision(
                    should_update=False,
                    final_value=None,
                    final_key=None,
                    state=AnchorState.UNSET,
                    reason=f"No valid value for {field}",
                    confidence=0.0,
                    audit_trail=audit_trail
                )

        # Case 2: User explicitly wants to switch
        elif state == AnchorState.SWITCHING:
            # Compound term resolution: "Medical Device, Life Sciences, High-Tech"
            # fails ontology as one blob — split and try each part
            if not new_key and new_value and "," in new_value:
                resolved_key, resolved_value = self._resolve_compound_term(new_value, field)
                if resolved_key:
                    new_key = resolved_key
                    new_value = resolved_value
                    is_ontology_hit = True
                    confidence = max(confidence, EXPLICIT_SWITCH_CONFIDENCE_THRESHOLD)
                    audit_trail.append(f"Compound term resolved: '{resolved_value}' → key='{resolved_key}'")

            # PR1: Use lower confidence threshold for explicit switches
            # When user says "What about fintech?", we know they want to switch,
            # so we accept any valid ontology hit (not just high-confidence ones)
            if new_key and is_ontology_hit and confidence >= EXPLICIT_SWITCH_CONFIDENCE_THRESHOLD:
                decision = AnchorDecision(
                    should_update=True,
                    final_value=new_value,
                    final_key=new_key,
                    state=AnchorState.SET,
                    reason=f"Anchor switched (user intent): {field}='{previous_value}' → '{new_value}'",
                    confidence=confidence,
                    audit_trail=audit_trail
                )
            elif new_value and self.explicit_fields.get(field):
                # User explicitly said it — accept even without ontology key
                decision = AnchorDecision(
                    should_update=True,
                    final_value=new_value,
                    final_key=new_key,
                    state=AnchorState.SET,
                    reason=f"Anchor switched (explicit, no ontology key): {field}='{previous_value}' → '{new_value}'",
                    confidence=confidence * 0.5,
                    audit_trail=audit_trail
                )
            else:
                # User wants to switch but new value is invalid - reject
                decision = AnchorDecision(
                    should_update=False,
                    final_value=previous_value,
                    final_key=previous_key,
                    state=AnchorState.LOCKED,
                    reason=f"Switch rejected - new value invalid: confidence={confidence:.2f}, ontology_hit={is_ontology_hit}",
                    confidence=0.8,
                    audit_trail=audit_trail
                )

        # Case 3: Anchor is locked - preserve unless same key
        elif state == AnchorState.LOCKED:
            # Same key - no conflict, can update value if more specific
            if new_key == previous_key:
                decision = AnchorDecision(
                    should_update=False,  # Key unchanged
                    final_value=previous_value,
                    final_key=previous_key,
                    state=AnchorState.LOCKED,
                    reason=f"Anchor preserved (same key): {field}='{previous_value}'",
                    confidence=1.0,
                    audit_trail=audit_trail
                )
            # Different key without switch intent - BLOCK
            elif new_key and new_key != previous_key:
                audit_trail.append(f"BLOCKED: new_key '{new_key}' differs from locked '{previous_key}'")
                decision = AnchorDecision(
                    should_update=False,
                    final_value=previous_value,
                    final_key=previous_key,
                    state=AnchorState.LOCKED,
                    reason=f"Anchor LOCKED - blocked change: {field} stays '{previous_value}' (blocked '{new_value}')",
                    confidence=1.0,
                    audit_trail=audit_trail
                )
            # No new key - preserve existing
            else:
                decision = AnchorDecision(
                    should_update=False,
                    final_value=previous_value,
                    final_key=previous_key,
                    state=AnchorState.LOCKED,
                    reason=f"Anchor preserved (no new key): {field}='{previous_value}'",
                    confidence=1.0,
                    audit_trail=audit_trail
                )

        else:
            # Fallback - preserve existing anchor
            decision = AnchorDecision(
                should_update=False,
                final_value=previous_value,
                final_key=previous_key,
                state=state,
                reason=f"Fallback: preserving existing {field}",
                confidence=0.5,
                audit_trail=audit_trail
            )

        # Log and store decision
        self.decisions.append(decision)
        logger.info(
            f"[{self.thread_id}] ANCHOR DECISION: {field} - "
            f"update={decision.should_update}, "
            f"state={decision.state.value}, "
            f"reason='{decision.reason}'"
        )

        return decision

    def detect_new_search(
        self,
        new_industry_key: Optional[str],
        new_location_anchor: Optional[str]
    ) -> bool:
        """
        Detect if both anchors changed - indicates completely new search.

        Only returns True if:
        1. Both previous anchors existed
        2. Both new keys are valid
        3. Both keys actually changed

        This is a special case that unlocks both anchors.
        """
        # Must have both previous anchors
        if not (self.previous_industry_key and self.previous_location_anchor):
            return False

        # Must have both new keys
        if not (new_industry_key and new_location_anchor):
            return False

        # Both must have changed
        industry_changed = new_industry_key != self.previous_industry_key
        location_changed = new_location_anchor != self.previous_location_anchor

        is_new_search = industry_changed and location_changed

        if is_new_search:
            logger.info(
                f"[{self.thread_id}] NEW SEARCH DETECTED: "
                f"industry {self.previous_industry_key} → {new_industry_key}, "
                f"location {self.previous_location_anchor} → {new_location_anchor}"
            )

        return is_new_search

    def get_audit_log(self) -> List[Dict[str, Any]]:
        """Return all decisions made by this manager for debugging."""
        return [
            {
                "field": "industry" if i == 0 else "location",
                "should_update": d.should_update,
                "final_value": d.final_value,
                "final_key": d.final_key,
                "state": d.state.value,
                "reason": d.reason,
                "confidence": d.confidence,
                "audit_trail": d.audit_trail
            }
            for i, d in enumerate(self.decisions)
        ]


def get_or_recover_active_context(state: Dict[str, Any], thread_id: str = "unknown") -> Dict[str, Any]:
    """
    Get active_context with anchor preservation guarantee.

    CRITICAL: This function ensures we NEVER lose anchors due to state initialization.
    If active_context is missing or corrupted, we reconstruct from alternative state locations.

    Args:
        state: Current conversation state
        thread_id: For logging

    Returns:
        Active context with sticky_context preserved
    """
    active_context = state.get("active_context")

    # Happy path - active_context exists and has sticky_context
    if active_context and active_context.get("sticky_context"):
        return active_context

    # RECOVERY PATH - reconstruct from state
    logger.warning(f"[{thread_id}] ANCHOR RECOVERY: active_context missing or corrupted, reconstructing")

    # Initialize fresh context
    from graph.state import initialize_active_context
    new_context = initialize_active_context()

    # Ensure sticky_context exists
    if "sticky_context" not in new_context:
        new_context["sticky_context"] = {
            "location": None,
            "industry": None,
            "last_updated_turn": None,
            "explicit_when_set": {"location": False, "industry": False},
            "normalized_keys": {}
        }

    # RECOVERY: Preserve anchors from alternative state locations
    normalized_fields = state.get("normalized_fields", {})
    normalized_keys = state.get("normalized_keys", {})

    # Recover industry anchor
    if normalized_fields.get("target_industry"):
        new_context["sticky_context"]["industry"] = normalized_fields["target_industry"]
        logger.info(f"[{thread_id}] RECOVERED industry anchor: '{normalized_fields['target_industry']}'")

    if normalized_keys.get("target_industry"):
        if "normalized_keys" not in new_context["sticky_context"]:
            new_context["sticky_context"]["normalized_keys"] = {}
        new_context["sticky_context"]["normalized_keys"]["target_industry"] = normalized_keys["target_industry"]
        logger.info(f"[{thread_id}] RECOVERED industry key: '{normalized_keys['target_industry']}'")

    # Recover location anchor
    if normalized_fields.get("location"):
        new_context["sticky_context"]["location"] = normalized_fields["location"]
        logger.info(f"[{thread_id}] RECOVERED location anchor: '{normalized_fields['location']}'")

    # Story 4: location key recovery removed (location is value-only anchor).

    return new_context


__all__ = [
    'AnchorState',
    'AnchorDecision',
    'AnchorManager',
    'get_or_recover_active_context',
    'INDUSTRY_SWITCH_PATTERNS',
    'LOCATION_SWITCH_PATTERNS',
    'ONTOLOGY_CONFIDENCE_THRESHOLD',
]
