# backend/core/routing_config.py
"""
Routing Configuration - Centralized Thresholds

This module defines all numeric thresholds used in routing decisions.
By centralizing these values, we enable:
1. Easy tuning without code changes
2. A/B testing of different threshold values
3. Clear documentation of decision boundaries
4. Test coverage for threshold-sensitive behavior

INTEGRITY RULES SUPPORTED:
- Rule 4: Workflow changes require tests. Threshold changes are testable.
- Rule 1: Turn classification thresholds affect routing decisions.

USAGE:
    from core.routing_config import (
        CLARIFICATION_CONFIDENCE_MIN,
        SEARCH_CONFIDENCE_THRESHOLD,
    )

NOTE: These are constants, not environment variables, to ensure deterministic
behavior across deployments. For A/B testing, consider a feature flag system.
"""

# ============================================
# CLARIFICATION VS SEARCH THRESHOLDS
# ============================================

# Minimum confidence below which clarification is triggered
# Used in: clarification.should_request_clarification()
# If confidence < this value (and not greeting), request clarification
CLARIFICATION_CONFIDENCE_MIN = 0.4

# Threshold for search intent confidence scoring
# Used in: hybrid_routing._analyze_intent_factor()
# If search intent confidence < this value, add small clarification score
SEARCH_INTENT_CONFIDENCE_THRESHOLD = 0.5

# Multiplier for clarification score when search confidence is low
# Used in: hybrid_routing._analyze_intent_factor()
# clarification_score = confidence * this value (when confidence < SEARCH_INTENT_CONFIDENCE_THRESHOLD)
CLARIFICATION_SCORE_MULTIPLIER_LOW_CONFIDENCE = 0.2

# Base clarification score for "unclear" intent
# Used in: hybrid_routing._analyze_intent_factor()
# For unclear intent, clarification score is max(this, confidence * 0.95)
UNCLEAR_INTENT_BASE_CLARIFICATION_SCORE = 0.8

# High confidence threshold for "unclear" intent
# Used in: hybrid_routing._analyze_intent_factor()
# If unclear intent has confidence > this value, maximize clarification
UNCLEAR_INTENT_HIGH_CONFIDENCE_THRESHOLD = 0.7

# Maximum clarification score for high-confidence unclear intent
UNCLEAR_INTENT_MAX_CLARIFICATION_SCORE = 0.95


# ============================================
# SEARCH SCORING THRESHOLDS
# ============================================

# Multiplier for search route preference from intent
# Used in: hybrid_routing._analyze_intent_factor()
SEARCH_SCORE_MULTIPLIER_HIGH = 0.8

# Multiplier for response_generation route from share/info intents
RESPONSE_SCORE_MULTIPLIER = 0.9


# ============================================
# SEMANTIC/ACTION SCORING WEIGHTS
# ============================================

# Weight for semantic analysis suggesting search
SEMANTIC_SEARCH_WEIGHT = 0.9

# Weight for semantic analysis suggesting continuation
SEMANTIC_CONTINUATION_WEIGHT = 0.8

# Weight for semantic analysis suggesting clarification
SEMANTIC_CLARIFICATION_WEIGHT = 0.9


# ============================================
# REFERENCE PATTERN CONFIDENCE BOOSTS
# ============================================

# Confidence boost per filter pattern match (max 3 matches counted)
FILTER_PATTERN_CONFIDENCE_BOOST = 0.4

# Confidence boost for subset reference (strong signal)
SUBSET_PATTERN_CONFIDENCE_BOOST = 0.5

# Confidence boost for positional reference (strong signal)
POSITIONAL_PATTERN_CONFIDENCE_BOOST = 0.5

# Maximum confidence cap
MAX_PATTERN_CONFIDENCE = 1.0


# ============================================
# LLM FALLBACK CONFIGURATION
# ============================================

# Maximum LLM calls per turn to prevent runaway costs
# Can be overridden via environment variable MAX_LLM_CALLS_PER_TURN
MAX_LLM_CALLS_PER_TURN_DEFAULT = 3
