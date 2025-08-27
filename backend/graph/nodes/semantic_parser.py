# backend/graph/nodes/semantic_parser.py
"""
Semantic parser for contextual understanding and reference resolution
Analyzes user queries in the context of conversation state and shown results
"""

from graph.state import ConversationState
from core.embeddings import get_embedding_generator, compute_similarity, find_similar_texts
from core.metrics import track_node_execution
from middleware.error_handler import get_error_handler
import logging
from typing import Dict, List, Any, Tuple, Optional
from datetime import datetime
import re

logger = logging.getLogger(__name__)
error_handler = get_error_handler("semantic_parser")

# Semantic analysis thresholds
SEMANTIC_THRESHOLDS = {
    "high_similarity": 0.75,
    "medium_similarity": 0.60,
    "low_similarity": 0.40,
    "reference_threshold": 0.65,
    "filter_threshold": 0.55
}

# Enhanced pattern recognition system - structured and comprehensive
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
            r'\b(?:more\s+)?(?:companies\s+)?(?:like|similar\s+to)\s+(?:this|that|these)\b',
            r'\b(?:companies\s+)?(?:matching|resembling)\s+(?:this|that)\b'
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
            r'\b(?:from|within)\s+(?:[A-Z][a-z]+|\d+\s*(?:km|miles?))\b',
            r'\b(?:amsterdam|berlin|london|paris|madrid|europe|asia|us)\b'
        ],
        "size_filtering": [
            r'\b(?:with|having|employing)\s+(?:\d+[-+]?|over|under|more\s+than|less\s+than)\s+(?:employees|people|staff)\b',
            r'\b(?:small|medium|large|big|huge|startup|enterprise|corporation)\s+(?:companies?|firms?)\b',
            r'\b(?:series\s+[abc]|seed|pre-seed|growth\s+stage|established)\b'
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
            r'\b(?:look\s+)?(?:beyond|outside|apart\s+from)\b',
            r'\b(?:what\s+about|how\s+about|consider)\s+(?:also)?\b'
        ]
    },
    
    "information_patterns": {
        "clarification_requests": [
            r'\b(?:what|how|why|when|where)\s+(?:is|are|does|do|can|should)\b',
            r'\b(?:explain|describe|tell\s+me\s+about|help\s+me\s+understand)\b',
            r'\b(?:difference|distinction|comparison)\s+between\b'
        ],
        "status_inquiries": [
            r'\b(?:how|what)\s+(?:is|are)\s+(?:my|the)\s+(?:profile|status|progress)\b',
            r'\b(?:show|display|review)\s+(?:my|the)\s+(?:profile|information)\b',
            r'\b(?:complete|incomplete|missing)\s+(?:profile|information)\b'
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

# Confidence weights for different pattern types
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

@track_node_execution("semantic_parser")
async def analyze_semantic_context(state: ConversationState) -> ConversationState:
    """
    Analyze user query semantically in context of conversation state
    
    Returns enhanced state with:
    - semantic_analysis: Dict with similarity scores and patterns
    - reference_resolution: Resolved references to shown companies
    - action_signals: Inferred action type based on semantic analysis
    """
    thread_id = state.get("thread_id", "unknown")
    
    logger.info(f"\n{'='*80}")
    logger.info(f"SEMANTIC PARSER - CONTEXTUAL ANALYSIS")
    logger.info(f"Thread ID: {thread_id}")
    logger.info(f"{'='*80}")
    
    try:
        # Get current message and conversation context
        current_message = state.get("current_message", "")
        context = state.get("conversation_context", {})
        shown_companies = context.get("shown_companies", [])
        search_history = context.get("search_history", [])
        
        # Initialize semantic analysis result
        semantic_analysis = {
            "query": current_message,
            "timestamp": datetime.now().isoformat(),
            "patterns_detected": [],
            "similarity_scores": {},
            "reference_analysis": {},
            "action_signals": {},
            "confidence_factors": {}
        }
        
        # 1. Enhanced Pattern Detection with confidence scoring
        semantic_analysis["patterns_detected"] = _detect_enhanced_patterns(current_message)
        
        # 2. Intent validation using semantic patterns
        extracted_intent = state.get("extraction_metadata", {}).get("intent", "unclear")
        semantic_analysis["intent_validation"] = _validate_intent_with_patterns(
            extracted_intent, semantic_analysis["patterns_detected"], current_message
        )
        
        # 3. Reference Resolution (Enhanced)
        if shown_companies:
            semantic_analysis["reference_analysis"] = await _analyze_references(
                current_message, shown_companies, thread_id
            )
        
        # 4. Search History Similarity (Enhanced)
        if search_history:
            semantic_analysis["similarity_scores"] = await _analyze_search_similarity(
                current_message, search_history, thread_id
            )
        
        # 5. Enhanced Action Signal Detection
        semantic_analysis["action_signals"] = _detect_enhanced_action_signals(
            current_message, shown_companies, search_history, semantic_analysis["patterns_detected"], thread_id
        )
        
        # 5. Confidence Factor Calculation
        semantic_analysis["confidence_factors"] = _calculate_confidence_factors(
            semantic_analysis, context, thread_id
        )
        
        # Update state
        state["semantic_analysis"] = semantic_analysis
        
        # Log analysis results
        _log_semantic_analysis(semantic_analysis, thread_id)
        
        return state
        
    except Exception as e:
        error_id = error_handler.capture_error(
            e, 
            thread_id=thread_id,
            context={"stage": "semantic_parser", "message": current_message}
        )
        
        logger.error(f"[{thread_id}] Semantic parser error: {error_id}")
        
        # Minimal fallback analysis
        state["semantic_analysis"] = {
            "query": current_message,
            "error": error_id,
            "fallback": True,
            "action_signals": {"confidence": 0.0, "suggested_action": "fallback"}
        }
        
        return state

def _detect_enhanced_patterns(message: str) -> Dict[str, Any]:
    """
    Enhanced pattern detection using structured taxonomy with confidence scoring.
    Replaces the old _detect_patterns function with comprehensive analysis.
    """
    message_lower = message.lower()
    detected_categories = {}
    all_patterns = []
    pattern_scores = []
    
    # Scan each pattern category
    for category_name, category_patterns in SEMANTIC_PATTERN_TAXONOMY.items():
        category_matches = {}
        
        for subcategory, patterns in category_patterns.items():
            matches = []
            for pattern in patterns:
                if re.search(pattern, message_lower):
                    matches.append(pattern)
            
            if matches:
                category_matches[subcategory] = {
                    "patterns": matches,
                    "count": len(matches),
                    "weight": PATTERN_WEIGHTS.get(subcategory, 0.5)
                }
        
        if category_matches:
            detected_categories[category_name] = category_matches
    
    # Calculate pattern scores and find strongest signal
    strongest_signal = None
    highest_score = 0.0
    
    for category, subcategories in detected_categories.items():
        for subcategory, data in subcategories.items():
            score = data["weight"] * data["count"]
            pattern_scores.append({
                "category": category,
                "subcategory": subcategory,
                "score": score,
                "confidence": min(score, 1.0)
            })
            
            if score > highest_score:
                highest_score = score
                strongest_signal = {
                    "category": category,
                    "subcategory": subcategory,
                    "confidence": min(score, 1.0),
                    "patterns_matched": data["patterns"]
                }
    
    return {
        "categories": detected_categories,
        "pattern_scores": pattern_scores,
        "strongest_signal": strongest_signal,
        "total_patterns": sum(len(sc["patterns"]) for cat in detected_categories.values() for sc in cat.values()),
        "confidence_distribution": {ps["subcategory"]: ps["confidence"] for ps in pattern_scores}
    }

def _validate_intent_with_patterns(intent: str, pattern_analysis: Dict[str, Any], message: str) -> Dict[str, Any]:
    """
    Validate extracted intent against detected patterns for consistency checking.
    """
    validation_result = {
        "intent": intent,
        "pattern_support": 0.0,
        "consistency": "unknown",
        "alternative_suggestions": [],
        "confidence_adjustment": 0.0
    }
    
    strongest_signal = pattern_analysis.get("strongest_signal")
    if not strongest_signal:
        validation_result["consistency"] = "no_pattern_support"
        return validation_result
    
    pattern_category = strongest_signal["category"]
    pattern_confidence = strongest_signal["confidence"]
    
    # Intent-to-pattern mapping for validation
    intent_pattern_mapping = {
        "search_companies": ["filter_patterns", "expansion_patterns"],
        "share_info": ["information_patterns", "action_patterns"],
        "get_more_results": ["expansion_patterns", "filter_patterns"],
        "generate_portfolio": ["action_patterns"],
        "ask_clarification": ["information_patterns"],
        "view_profile": ["information_patterns"],
        "greeting": ["information_patterns"],
        "general_help": ["information_patterns"],
        "update_preferences": ["action_patterns"]
    }
    
    expected_categories = intent_pattern_mapping.get(intent, [])
    
    if pattern_category in expected_categories:
        validation_result["pattern_support"] = pattern_confidence
        validation_result["consistency"] = "high"
        validation_result["confidence_adjustment"] = 0.1  # Boost confidence
    elif pattern_category == "reference_patterns":
        validation_result["consistency"] = "reference_context"
        validation_result["confidence_adjustment"] = 0.05
    else:
        validation_result["consistency"] = "low"
        validation_result["confidence_adjustment"] = -0.1  # Reduce confidence
        
        # Suggest alternative intents based on patterns
        for alt_intent, alt_categories in intent_pattern_mapping.items():
            if pattern_category in alt_categories:
                validation_result["alternative_suggestions"].append(alt_intent)
    
    return validation_result

async def _analyze_references(message: str, shown_companies: List[Dict], 
                             thread_id: str) -> Dict[str, Any]:
    """Analyze if message references shown companies"""
    
    reference_analysis = {
        "has_references": False,
        "referenced_companies": [],
        "reference_type": None,
        "confidence": 0.0
    }
    
    if not shown_companies:
        return reference_analysis
    
    # Extract company names and descriptions for similarity matching
    company_texts = []
    for company in shown_companies:
        name = company.get("name", "")
        description = company.get("description", "")
        industry = company.get("industry", "")
        
        # Combine relevant text for matching
        company_text = f"{name} {description} {industry}".strip()
        company_texts.append(company_text)
    
    try:
        # Find semantically similar companies
        embedding_gen = get_embedding_generator()
        similarities = embedding_gen.compute_similarities_batch(message, company_texts)
        
        # Find companies above reference threshold
        referenced = []
        for i, (company, similarity) in enumerate(zip(shown_companies, similarities)):
            if similarity >= SEMANTIC_THRESHOLDS["reference_threshold"]:
                referenced.append({
                    "index": i,
                    "company": company,
                    "similarity": similarity,
                    "reference_strength": _categorize_similarity(similarity)
                })
        
        if referenced:
            reference_analysis["has_references"] = True
            reference_analysis["referenced_companies"] = referenced
            reference_analysis["confidence"] = max(r["similarity"] for r in referenced)
            
            # Determine reference type
            if len(referenced) == 1:
                reference_analysis["reference_type"] = "specific_company"
            elif len(referenced) <= 3:
                reference_analysis["reference_type"] = "multiple_companies"
            else:
                reference_analysis["reference_type"] = "broad_reference"
        
        logger.debug(f"[{thread_id}] Reference analysis: {len(referenced)} companies referenced")
        
    except Exception as e:
        logger.warning(f"[{thread_id}] Reference analysis failed: {e}")
        reference_analysis["error"] = str(e)
    
    return reference_analysis

async def _analyze_search_similarity(message: str, search_history: List[Dict], 
                                   thread_id: str) -> Dict[str, float]:
    """Analyze similarity to previous searches"""
    
    similarity_scores = {}
    
    if not search_history:
        return similarity_scores
    
    try:
        embedding_gen = get_embedding_generator()
        
        # Analyze similarity to recent searches
        for i, search in enumerate(search_history[-5:]):  # Last 5 searches
            search_context = search.get("search_context", {})
            
            # Build search description
            search_parts = []
            if search_context.get("industry"):
                search_parts.append(f"industry: {search_context['industry']}")
            if search_context.get("location"):
                search_parts.append(f"location: {search_context['location']}")
            if search_context.get("company_type"):
                search_parts.append(f"type: {search_context['company_type']}")
            
            if search_parts:
                search_description = " ".join(search_parts)
                similarity = embedding_gen.compute_similarity(message, search_description)
                similarity_scores[f"search_{len(search_history) - 5 + i}"] = similarity
        
        # Overall search context similarity
        if similarity_scores:
            similarity_scores["max_similarity"] = max(similarity_scores.values())
            similarity_scores["avg_similarity"] = sum(similarity_scores.values()) / len(similarity_scores)
        
        logger.debug(f"[{thread_id}] Search similarity analysis: max={similarity_scores.get('max_similarity', 0):.3f}")
        
    except Exception as e:
        logger.warning(f"[{thread_id}] Search similarity analysis failed: {e}")
        similarity_scores["error"] = str(e)
    
    return similarity_scores

# Old _detect_action_signals function removed - now using _detect_enhanced_action_signals exclusively

def _detect_enhanced_action_signals(message: str, shown_companies: List[Dict], 
                                   search_history: List[Dict], pattern_analysis: Dict[str, Any],
                                   thread_id: str) -> Dict[str, Any]:
    """
    Enhanced action signal detection using structural pattern analysis.
    Provides more accurate action inference with confidence scoring.
    """
    action_signals = {
        "suggested_action": "unclear",
        "confidence": 0.0,
        "reasoning": [],
        "alternative_actions": [],
        "context_factors": {}
    }
    
    # Get strongest pattern signal
    strongest_signal = pattern_analysis.get("strongest_signal")
    if not strongest_signal:
        # Enhanced fallback with simple keyword detection
        logger.warning(f"[{thread_id}] No pattern signal available, using simple fallback")
        action_signals["suggested_action"] = "search"  # Safe default
        action_signals["confidence"] = 0.4
        action_signals["reasoning"].append("fallback_simple_detection")
        return action_signals
    
    pattern_category = strongest_signal["category"]
    pattern_confidence = strongest_signal["confidence"]
    
    # Context analysis
    has_shown_companies = len(shown_companies) > 0
    has_search_history = len(search_history) > 0
    
    # Action mapping based on pattern categories
    if pattern_category == "reference_patterns":
        if has_shown_companies:
            action_signals["suggested_action"] = "reference"
            action_signals["confidence"] = min(pattern_confidence + 0.1, 0.95)
            action_signals["reasoning"].append("reference_pattern_with_context")
        else:
            action_signals["suggested_action"] = "clarify"
            action_signals["confidence"] = 0.6
            action_signals["reasoning"].append("reference_pattern_no_context")
    
    elif pattern_category == "filter_patterns":
        if has_shown_companies:
            action_signals["suggested_action"] = "filter"
            action_signals["confidence"] = min(pattern_confidence + 0.15, 0.95)
            action_signals["reasoning"].append("filter_pattern_with_results")
        else:
            action_signals["suggested_action"] = "search"
            action_signals["confidence"] = pattern_confidence * 0.8
            action_signals["reasoning"].append("filter_pattern_new_search")
    
    elif pattern_category == "expansion_patterns":
        if has_shown_companies or has_search_history:
            action_signals["suggested_action"] = "expand_search"
            action_signals["confidence"] = pattern_confidence
            action_signals["reasoning"].append("expansion_with_context")
        else:
            action_signals["suggested_action"] = "search"
            action_signals["confidence"] = pattern_confidence * 0.7
            action_signals["reasoning"].append("expansion_new_search")
    
    elif pattern_category == "action_patterns":
        # Check subcategories for specific actions
        categories = pattern_analysis.get("categories", {})
        action_subcategories = categories.get("action_patterns", {})
        
        if "creation_requests" in action_subcategories:
            action_signals["suggested_action"] = "generate_portfolio"
            action_signals["confidence"] = pattern_confidence
            action_signals["reasoning"].append("creation_request_detected")
        elif "preference_changes" in action_subcategories:
            action_signals["suggested_action"] = "update_preferences"
            action_signals["confidence"] = pattern_confidence
            action_signals["reasoning"].append("preference_change_detected")
        else:
            action_signals["suggested_action"] = "process_action"
            action_signals["confidence"] = pattern_confidence * 0.8
    
    elif pattern_category == "information_patterns":
        info_subcategories = pattern_analysis.get("categories", {}).get("information_patterns", {})
        
        if "clarification_requests" in info_subcategories:
            action_signals["suggested_action"] = "clarify"
            action_signals["confidence"] = pattern_confidence
            action_signals["reasoning"].append("clarification_request")
        elif "status_inquiries" in info_subcategories:
            action_signals["suggested_action"] = "show_profile"
            action_signals["confidence"] = pattern_confidence
            action_signals["reasoning"].append("profile_status_inquiry")
        else:
            action_signals["suggested_action"] = "provide_info"
            action_signals["confidence"] = pattern_confidence * 0.7
    
    else:
        # Default to search for unclear patterns
        action_signals["suggested_action"] = "search"
        action_signals["confidence"] = 0.4
        action_signals["reasoning"].append("unclear_pattern_fallback")
    
    # Context factors
    action_signals["context_factors"] = {
        "has_shown_companies": has_shown_companies,
        "shown_companies_count": len(shown_companies),
        "has_search_history": has_search_history,
        "pattern_category": pattern_category,
        "pattern_confidence": pattern_confidence
    }
    
    return action_signals

def _calculate_confidence_factors(semantic_analysis: Dict, context: Dict, 
                                thread_id: str) -> Dict[str, float]:
    """Calculate confidence factors for semantic analysis"""
    
    factors = {
        "pattern_confidence": 0.0,
        "reference_confidence": 0.0,
        "similarity_confidence": 0.0,
        "context_confidence": 0.0,
        "overall_confidence": 0.0
    }
    
    # Pattern confidence
    patterns = semantic_analysis.get("patterns_detected", [])
    if patterns:
        factors["pattern_confidence"] = min(1.0, len(patterns) * 0.3)
    
    # Reference confidence
    ref_analysis = semantic_analysis.get("reference_analysis", {})
    if ref_analysis.get("has_references"):
        factors["reference_confidence"] = ref_analysis.get("confidence", 0.0)
    
    # Similarity confidence
    similarity_scores = semantic_analysis.get("similarity_scores", {})
    if similarity_scores:
        max_sim = similarity_scores.get("max_similarity", 0.0)
        factors["similarity_confidence"] = max_sim
    
    # Context confidence (based on conversation state richness)
    context_factors = 0.0
    if context.get("shown_companies"):
        context_factors += 0.2
    if context.get("search_history"):
        context_factors += 0.2
    if context.get("current_search"):
        context_factors += 0.1
    
    factors["context_confidence"] = min(1.0, context_factors)
    
    # Overall confidence (weighted average)
    weights = [0.3, 0.3, 0.2, 0.2]  # Pattern, reference, similarity, context
    values = [factors[k] for k in ["pattern_confidence", "reference_confidence", 
                                  "similarity_confidence", "context_confidence"]]
    
    factors["overall_confidence"] = sum(w * v for w, v in zip(weights, values))
    
    return factors

def _categorize_similarity(similarity: float) -> str:
    """Categorize similarity score"""
    if similarity >= SEMANTIC_THRESHOLDS["high_similarity"]:
        return "high"
    elif similarity >= SEMANTIC_THRESHOLDS["medium_similarity"]:
        return "medium"
    elif similarity >= SEMANTIC_THRESHOLDS["low_similarity"]:
        return "low"
    else:
        return "very_low"

def _log_semantic_analysis(analysis: Dict[str, Any], thread_id: str):
    """Log semantic analysis results"""
    
    logger.info(f"[{thread_id}] SEMANTIC ANALYSIS COMPLETE:")
    logger.info(f"  Query: {analysis['query']}")
    logger.info(f"  Patterns: {analysis.get('patterns_detected', [])}")
    
    action_signals = analysis.get("action_signals", {})
    logger.info(f"  Suggested Action: {action_signals.get('suggested_action')} "
               f"(confidence: {action_signals.get('confidence', 0):.3f})")
    
    ref_analysis = analysis.get("reference_analysis", {})
    if ref_analysis.get("has_references"):
        logger.info(f"  References: {len(ref_analysis.get('referenced_companies', []))} companies "
                   f"(confidence: {ref_analysis.get('confidence', 0):.3f})")
    
    confidence_factors = analysis.get("confidence_factors", {})
    overall_confidence = confidence_factors.get("overall_confidence", 0)
    logger.info(f"  Overall Confidence: {overall_confidence:.3f}")
    
    if analysis.get("similarity_scores"):
        max_sim = analysis["similarity_scores"].get("max_similarity", 0)
        logger.info(f"  Max Search Similarity: {max_sim:.3f}")