# backend/services/semantic_analysis_service.py
"""
Semantic Analysis Service - Stateless Semantic Parsing

Provides a clean stateless interface for semantic analysis of user messages,
including pattern matching, dimension detection, and action signal inference.

Architecture:
- Service: Takes explicit inputs, returns typed results (stateless)
- Node: Handles state mutation using service results

Logic migrated from: domains/conversation/semantic_analysis.py

Usage:
    service = get_semantic_analysis_service()

    result = await service.analyze(
        current_message="Show me fintech companies in London",
        extracted_fields={...},
        conversation_context={...},
        thread_id="abc123"
    )
"""

from dataclasses import dataclass, field
from typing import Dict, List, Any, Tuple, Optional
from datetime import datetime
from difflib import SequenceMatcher
import logging
import re

logger = logging.getLogger(__name__)


# =============================================================================
# PATTERN DEFINITIONS
# =============================================================================

SEMANTIC_PATTERN_TAXONOMY = {
    "reference_patterns": {
        "demonstrative": [
            r'\b(?:this|that|these|those)\s+(?:company|companies|one|ones?|startup|firm|place)\b',
            r'\b(?:this|that)\s+(?:specific\s+)?(?:company|startup|firm|organization)\b'
        ],
        "positional": [
            r'\b(?:the\s+)?(?:first|1st|second|2nd|third|3rd|fourth|4th|fifth|5th)\s+(?:company|one|result|option)\b',
            r'\b(?:last|final|previous)\s+(?:company|one|result|option)\b',
            r'\b(?:top|best|next)\s+(?:company|one|result|option)\b'
        ],
        "descriptive": [
            r'\b(?:show|tell)\s+me\s+(?:more\s+)?(?:about|regarding)\b',
            r'\b(?:similar|like)\s+(?:this|that|these|those|the)\b',
            r'\b(?:more\s+)?(?:companies\s+)?(?:like|similar\s+to)\s+(?:this|that|these)\b'
        ]
    },
    "filter_patterns": {
        "explicit_filtering": [
            r'\b(?:filter|narrow|refine|limit|restrict)\s+(?:by|to|for|down)\b',
            r'\b(?:only|just)\s+(?:show|display|list|companies?)\b',
            r'\b(?:exclude|remove|without|except)\s+(?:companies?)\b'
        ],
        "location_filtering": [
            r'\b(?:in|located|based|situated)\s+(?:in|at|around|near)\b',
            r'\b(?:from|within)\s+(?:[A-Z][a-z]+|\d+\s*(?:km|miles?))\b'
        ],
        "industry_filtering": [
            r'\b(?:in|within)\s+(?:the\s+)?(?:fintech|healthtech|edtech|cleantech|ai|ml|blockchain)\b',
            r'\b(?:focus|specializing|working)\s+(?:on|in)\s+(?:\w+\s*){1,3}\b'
        ]
    },
    "expansion_patterns": {
        "quantity_expansion": [
            r'\b(?:more|additional|other|different|alternative)\s+(?:companies?|options?)\b',
            r'\b(?:show|find|get)\s+me\s+(?:more|other|additional)\b',
            r'\b(?:any|are\s+there)\s+(?:other|more|additional)\b'
        ],
        "scope_expansion": [
            r'\b(?:broaden|expand|widen)\s+(?:the\s+)?(?:search|scope|criteria)\b',
            r'\b(?:look\s+)?(?:beyond|outside|apart\s+from)\b'
        ]
    },
    "information_patterns": {
        "clarification_requests": [
            r'\b(?:what|how|why|when|where)\s+(?:is|are|does|do|can|should)\b',
            r'\b(?:explain|describe|tell\s+me\s+about|help\s+me\s+understand)\b'
        ],
        "status_inquiries": [
            r'\b(?:how|what)\s+(?:is|are)\s+(?:my|the)\s+(?:profile|status|progress)\b',
            r'\b(?:show|display|review)\s+(?:my|the)\s+(?:profile|information)\b'
        ]
    },
    "action_patterns": {
        "creation_requests": [
            r'\b(?:create|generate|build|make|prepare)\s+(?:a\s+)?(?:portfolio|cv|resume)\b',
            r'\b(?:help\s+me\s+)?(?:write|draft|compose)\s+(?:a\s+)?(?:portfolio|cv|resume)\b'
        ],
        "preference_changes": [
            r'\b(?:actually|thinking\s+about\s+it|on\s+second\s+thought)\b',
            r'\b(?:forget|ignore|change\s+my\s+mind|rather)\b',
            r'\b(?:instead|alternatively|better\s+yet)\b'
        ]
    }
}

PATTERN_WEIGHTS = {
    "explicit_filtering": 0.90,
    "positional": 0.85,
    "demonstrative": 0.80,
    "creation_requests": 0.85,
    "preference_changes": 0.75,
    "clarification_requests": 0.70,
    "quantity_expansion": 0.65,
    "location_filtering": 0.60,
    "descriptive": 0.55
}

DIMENSION_PATTERNS = {
    'industry_alignment': {
        'patterns': [
            r'fintech', r'healthtech', r'edtech', r'cleantech', r'proptech',
            r'finance', r'banking', r'consulting', r'healthcare', r'software',
            r'ai', r'artificial.*intelligence', r'machine.*learning',
            r'cybersecurity', r'companies in \w+', r'\w+ companies'
        ],
        'weight': 0.25
    },
    'compensation_package': {
        'patterns': [
            r'salary', r'pay.*well', r'compensation', r'benefits',
            r'stock.*option', r'equity', r'bonus', r'competitive.*pay'
        ],
        'weight': 0.15
    },
    'work_life_balance': {
        'patterns': [
            r'work.*life.*balance', r'flexible', r'remote', r'wfh',
            r'vacation', r'pto', r'burnout', r'stress'
        ],
        'weight': 0.18
    },
    'location_flexibility': {
        'patterns': [
            r'remote.*work', r'work.*from.*home', r'hybrid',
            r'in\s+[A-Z][a-z]+', r'based.*in', r'located.*in'
        ],
        'weight': 0.15
    },
    'career_growth': {
        'patterns': [
            r'career.*growth', r'advancement', r'promotion',
            r'learning', r'mentorship', r'leadership'
        ],
        'weight': 0.12
    }
}

DIMENSION_PHRASE_BANKS = {
    'industry_alignment': [
        "technology sector", "financial services", "healthcare industry",
        "fintech space", "software development", "artificial intelligence"
    ],
    'compensation_package': [
        "competitive salary", "good pay", "stock options",
        "comprehensive benefits", "performance bonus"
    ],
    'work_life_balance': [
        "flexible schedules", "work life balance", "reasonable hours",
        "mental health support", "wellness programs"
    ],
    'location_flexibility': [
        "remote work", "work from home", "flexible location",
        "hybrid model", "distributed team"
    ],
    'career_growth': [
        "career advancement", "professional growth", "learning opportunities",
        "mentorship programs", "leadership development"
    ]
}


# =============================================================================
# TYPED RESULT DATACLASS
# =============================================================================

@dataclass
class SemanticAnalysisResult:
    """Typed result from semantic analysis service."""
    success: bool
    query: str = ""
    normalized_query: str = ""
    patterns: Dict[str, Any] = field(default_factory=dict)
    dimensions: Dict[str, Any] = field(default_factory=dict)
    context_analysis: Dict[str, Any] = field(default_factory=dict)
    references: Dict[str, Any] = field(default_factory=dict)
    action_signals: Dict[str, Any] = field(default_factory=dict)
    confidence_factors: Dict[str, float] = field(default_factory=dict)
    analysis_timestamp: Optional[str] = None
    error_id: Optional[str] = None
    fallback: bool = False


# =============================================================================
# SERVICE CLASS
# =============================================================================

class SemanticAnalysisService:
    """
    Stateless semantic analysis service.

    Provides comprehensive semantic analysis including pattern matching,
    dimension detection, and action signal inference without mutating
    any external state.

    Logic migrated from: domains/conversation/semantic_analysis.py
    """

    def __init__(self):
        self.compiled_patterns = self._compile_patterns()
        self.common_misspellings = {
            'teh': 'the', 'adn': 'and', 'compnay': 'company',
            'salray': 'salary', 'rmeote': 'remote'
        }
        self.abbreviations = {
            'sf': 'san francisco', 'ny': 'new york', 'ai': 'artificial intelligence',
            'ml': 'machine learning', 'wfh': 'work from home'
        }
        logger.info("SemanticAnalysisService initialized")

    def _compile_patterns(self) -> Dict[str, Dict[str, List[re.Pattern]]]:
        """Pre-compile all regex patterns for performance."""
        compiled = {}
        for category, subcategories in SEMANTIC_PATTERN_TAXONOMY.items():
            compiled[category] = {}
            for subcategory, patterns in subcategories.items():
                compiled[category][subcategory] = [
                    re.compile(pattern, re.IGNORECASE) for pattern in patterns
                ]
        return compiled

    async def analyze(
        self,
        current_message: str,
        extracted_fields: Dict[str, Any],
        conversation_context: Dict[str, Any],
        messages: List[Dict[str, Any]] = None,
        thread_id: str = "unknown"
    ) -> SemanticAnalysisResult:
        """
        Perform comprehensive semantic analysis on the message.

        Args:
            current_message: User's current message
            extracted_fields: Fields extracted from the message
            conversation_context: Current conversation context
            messages: Conversation message history
            thread_id: Thread ID for logging

        Returns:
            SemanticAnalysisResult with analysis data
        """
        logger.info(f"[{thread_id}] SemanticAnalysisService.analyze called")

        try:
            # Normalize message
            normalized_message = self._normalize_text(current_message or "")

            # Pattern matching
            pattern_results = self._match_patterns(normalized_message)

            # Dimension detection
            dimension_results = self._detect_dimensions(
                normalized_message, extracted_fields or {}
            )

            # Context analysis
            context_results = self._analyze_context(
                conversation_context or {}, messages or []
            )

            # Reference analysis
            reference_results = self._analyze_references(
                normalized_message, conversation_context or {}
            )

            # Infer action signals
            action_signals = self._infer_action_signals(
                pattern_results, dimension_results, context_results, reference_results
            )

            # Calculate confidence
            confidence_factors = self._calculate_confidence(
                pattern_results, dimension_results, context_results
            )

            logger.info(
                f"[{thread_id}] SemanticAnalysisService: Action={action_signals.get('suggested_action')} "
                f"confidence={action_signals.get('confidence', 0):.2f}"
            )

            return SemanticAnalysisResult(
                success=True,
                query=current_message or "",
                normalized_query=normalized_message,
                patterns=pattern_results,
                dimensions=dimension_results,
                context_analysis=context_results,
                references=reference_results,
                action_signals=action_signals,
                confidence_factors=confidence_factors,
                analysis_timestamp=datetime.now().isoformat()
            )

        except (RuntimeError, ValueError, TypeError, KeyError) as e:
            # TD1-2: Avoid blind exception handling; semantic analysis should degrade on expected runtime/shape errors.
            logger.error(f"[{thread_id}] SemanticAnalysisService.analyze failed: {e}")
            return SemanticAnalysisResult(
                success=False,
                query=current_message or "",
                error_id=str(e),
                fallback=True,
                action_signals={"confidence": 0.0, "suggested_action": "search"},
                analysis_timestamp=datetime.now().isoformat()
            )

    # =========================================================================
    # PATTERN MATCHING
    # =========================================================================

    def _match_patterns(self, message: str) -> Dict[str, Any]:
        """Find all pattern matches with confidence scores."""
        message_lower = message.lower()
        detected_categories = {}
        all_matches = []

        for category_name, category_patterns in self.compiled_patterns.items():
            category_matches = {}

            for subcategory, compiled_patterns in category_patterns.items():
                matches = []
                for pattern in compiled_patterns:
                    if pattern.search(message_lower):
                        matches.append(pattern.pattern)

                if matches:
                    weight = PATTERN_WEIGHTS.get(subcategory, 0.5)
                    category_matches[subcategory] = {
                        "patterns": matches,
                        "count": len(matches),
                        "weight": weight,
                        "confidence": min(weight * len(matches), 1.0)
                    }
                    all_matches.extend(matches)

            if category_matches:
                detected_categories[category_name] = category_matches

        strongest_signal = self._find_strongest_signal(detected_categories)

        return {
            "categories": detected_categories,
            "all_matches": all_matches,
            "strongest_signal": strongest_signal,
            "total_patterns": len(all_matches),
            "match_confidence": strongest_signal["confidence"] if strongest_signal else 0.0
        }

    def _find_strongest_signal(self, categories: Dict) -> Optional[Dict]:
        """Find the pattern with highest confidence."""
        strongest = None
        highest_score = 0.0

        for category, subcategories in categories.items():
            for subcategory, data in subcategories.items():
                confidence = data["confidence"]
                if confidence > highest_score:
                    highest_score = confidence
                    strongest = {
                        "category": category,
                        "subcategory": subcategory,
                        "confidence": confidence,
                        "patterns_matched": data["patterns"]
                    }

        return strongest

    # =========================================================================
    # DIMENSION DETECTION
    # =========================================================================

    def _detect_dimensions(self, message: str, extracted_fields: Dict) -> Dict[str, Any]:
        """Detect career dimensions using pattern matching."""
        message_lower = message.lower()
        dimension_scores = {}

        for dim_name, dim_config in DIMENSION_PATTERNS.items():
            patterns = dim_config['patterns']
            weight = dim_config['weight']

            score = 0.0
            triggers = []
            matched_patterns = []

            for pattern in patterns:
                if re.search(pattern, message_lower, re.IGNORECASE):
                    score += 0.3
                    triggers.append('pattern_match')
                    matched_patterns.append(pattern)

            # Field-based boosting
            score += self._boost_from_fields(dim_name, extracted_fields, triggers)

            # Semantic similarity
            semantic_score = self._calculate_semantic_similarity(message_lower, dim_name)
            score += semantic_score * 0.2

            if score > 0.0:
                dimension_scores[dim_name] = {
                    'score': min(score, 1.0),
                    'triggers': list(set(triggers)),
                    'matched_patterns': matched_patterns,
                    'semantic_score': semantic_score,
                    'confidence': min(score * weight, 1.0)
                }

        return {
            'detected_dimensions': dimension_scores,
            'dimension_count': len(dimension_scores),
            'max_confidence': max([d['confidence'] for d in dimension_scores.values()], default=0.0)
        }

    def _boost_from_fields(self, dim_name: str, extracted_fields: Dict, triggers: List) -> float:
        """Boost dimension scores based on extracted fields."""
        boost = 0.0

        if dim_name == 'industry_alignment':
            if extracted_fields.get('target_industry'):
                boost += 0.8
                triggers.append('field_industry')
            if extracted_fields.get('current_role'):
                boost += 0.3
                triggers.append('field_role')

        elif dim_name == 'location_flexibility':
            if extracted_fields.get('location'):
                boost += 0.4
                triggers.append('field_location')

        elif dim_name == 'compensation_package':
            if any(field in extracted_fields for field in ['salary_expectation', 'salary_range']):
                boost += 0.6
                triggers.append('field_salary')

        return boost

    def _calculate_semantic_similarity(self, message: str, dim_name: str) -> float:
        """Calculate lightweight semantic similarity."""
        phrases = DIMENSION_PHRASE_BANKS.get(dim_name, [])
        if not phrases:
            return 0.0

        message_words = set(message.lower().split())
        max_similarity = 0.0

        for phrase in phrases:
            phrase_words = set(phrase.lower().split())
            overlap = len(message_words.intersection(phrase_words))
            total_words = len(message_words.union(phrase_words))

            if total_words > 0:
                similarity = overlap / total_words
                max_similarity = max(max_similarity, similarity)

        return max_similarity

    # =========================================================================
    # CONTEXT ANALYSIS
    # =========================================================================

    def _analyze_context(self, conversation_context: Dict, messages: List) -> Dict[str, Any]:
        """Analyze conversation context."""
        shown_companies = conversation_context.get("shown_companies", [])
        search_history = conversation_context.get("search_history", [])

        richness = 0.0
        if shown_companies:
            richness += 0.3
        if search_history:
            richness += 0.2
        if conversation_context.get("current_search"):
            richness += 0.2
        if conversation_context.get("persistent_dimensions"):
            richness += 0.2

        # Infer phase
        if len(messages) <= 2:
            phase = "greeting"
        elif shown_companies:
            phase = "exploring_results"
        elif search_history:
            phase = "refining_search"
        else:
            phase = "gathering_info"

        return {
            "has_shown_companies": len(shown_companies) > 0,
            "companies_count": len(shown_companies),
            "has_search_history": len(search_history) > 0,
            "search_count": len(search_history),
            "context_richness": min(richness, 1.0),
            "conversation_phase": phase
        }

    # =========================================================================
    # REFERENCE ANALYSIS
    # =========================================================================

    def _analyze_references(self, message: str, conversation_context: Dict) -> Dict[str, Any]:
        """Analyze references to shown companies."""
        shown_companies = conversation_context.get("shown_companies", [])

        if not shown_companies:
            return {"has_references": False}

        reference_patterns = [
            r'\b(?:this|that|these|those)\s+(?:company|one)\b',
            r'\b(?:first|second|third|last)\s+(?:company|one)\b',
            r'\b(?:like|similar)\s+(?:this|that)\b'
        ]

        has_references = any(re.search(pattern, message.lower()) for pattern in reference_patterns)

        return {
            "has_references": has_references,
            "companies_count": len(shown_companies),
            "reference_confidence": 0.8 if has_references else 0.0
        }

    # =========================================================================
    # ACTION INFERENCE
    # =========================================================================

    def _infer_action_signals(
        self,
        patterns: Dict,
        dimensions: Dict,
        context: Dict,
        references: Dict
    ) -> Dict[str, Any]:
        """Infer action signals from combined analysis."""
        suggested_action = "search"
        confidence = 0.4
        reasoning = ["default_search"]

        strongest_pattern = patterns.get("strongest_signal")
        if strongest_pattern:
            category = strongest_pattern["category"]

            if category == "reference_patterns" and context.get("has_shown_companies"):
                suggested_action = "reference"
                confidence = 0.8
                reasoning = ["reference_pattern_with_companies"]

            elif category == "filter_patterns":
                if context.get("has_shown_companies"):
                    suggested_action = "filter"
                    confidence = 0.75
                    reasoning = ["filter_pattern_with_results"]
                else:
                    suggested_action = "search"
                    confidence = 0.6
                    reasoning = ["filter_pattern_new_search"]

            elif category == "expansion_patterns":
                suggested_action = "expand_search"
                confidence = 0.7
                reasoning = ["expansion_pattern"]

        if dimensions.get("dimension_count", 0) > 0:
            confidence = min(confidence + 0.1, 0.95)
            reasoning.append("dimensions_detected")

        return {
            "suggested_action": suggested_action,
            "confidence": confidence,
            "reasoning": reasoning,
            "alternative_actions": self._get_alternative_actions(suggested_action)
        }

    def _get_alternative_actions(self, primary_action: str) -> List[str]:
        """Get alternative actions based on primary action."""
        alternatives = {
            "search": ["clarify", "expand_search"],
            "filter": ["search", "reference"],
            "reference": ["search", "expand_search"],
            "expand_search": ["search", "filter"],
            "clarify": ["search", "reference"]
        }
        return alternatives.get(primary_action, ["search"])

    # =========================================================================
    # CONFIDENCE CALCULATION
    # =========================================================================

    def _calculate_confidence(self, patterns: Dict, dimensions: Dict, context: Dict) -> Dict[str, float]:
        """Calculate confidence factors."""
        factors = {
            "pattern_confidence": patterns.get("match_confidence", 0.0),
            "dimension_confidence": dimensions.get("max_confidence", 0.0),
            "context_confidence": context.get("context_richness", 0.0),
            "overall_confidence": 0.0
        }

        weights = [0.4, 0.3, 0.3]
        values = [factors["pattern_confidence"], factors["dimension_confidence"], factors["context_confidence"]]
        factors["overall_confidence"] = sum(w * v for w, v in zip(weights, values))

        return factors

    # =========================================================================
    # TEXT NORMALIZATION
    # =========================================================================

    def _normalize_text(self, text: str) -> str:
        """Normalize text by fixing typos and expanding abbreviations."""
        words = text.lower().split()
        normalized_words = []

        for word in words:
            if word in self.common_misspellings:
                word = self.common_misspellings[word]
            elif word in self.abbreviations:
                word = self.abbreviations[word]
            normalized_words.append(word)

        return ' '.join(normalized_words)


# =============================================================================
# SINGLETON INSTANCE
# =============================================================================

_semantic_analysis_service: Optional[SemanticAnalysisService] = None


def get_semantic_analysis_service() -> SemanticAnalysisService:
    """Get or create the semantic analysis service singleton."""
    global _semantic_analysis_service
    if _semantic_analysis_service is None:
        _semantic_analysis_service = SemanticAnalysisService()
    return _semantic_analysis_service
