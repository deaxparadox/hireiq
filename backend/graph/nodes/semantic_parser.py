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

# Reference patterns for detecting user references
REFERENCE_PATTERNS = [
    r'\b(?:this|that|these|those)\s+(?:company|companies|one|ones?)\b',
    r'\b(?:the\s+)?(?:first|second|third|last|previous)\s+(?:company|one|result)\b',
    r'\b(?:show|tell)\s+me\s+more\s+(?:about|like)\b',
    r'\b(?:similar|like)\s+(?:this|that|these|those|the)\b',
    r'\b(?:more\s+)?(?:companies\s+)?like\s+(?:this|that|these)\b'
]

# Filter/refinement patterns
FILTER_PATTERNS = [
    r'\b(?:filter|narrow|refine|limit)\s+(?:by|to|for)\b',
    r'\b(?:only|just)\s+(?:show|companies)\b',
    r'\b(?:in|located|based)\s+(?:in|at)\b',
    r'\b(?:with|having)\s+(?:\d+|\w+)\s+(?:employees|people|staff)\b',
    r'\b(?:size|small|large|big|startup|enterprise)\b'
]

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
        
        # 1. Pattern Detection
        semantic_analysis["patterns_detected"] = _detect_patterns(current_message)
        
        # 2. Reference Resolution
        if shown_companies:
            semantic_analysis["reference_analysis"] = await _analyze_references(
                current_message, shown_companies, thread_id
            )
        
        # 3. Search History Similarity
        if search_history:
            semantic_analysis["similarity_scores"] = await _analyze_search_similarity(
                current_message, search_history, thread_id
            )
        
        # 4. Action Signal Detection
        semantic_analysis["action_signals"] = _detect_action_signals(
            current_message, shown_companies, search_history, thread_id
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

def _detect_patterns(message: str) -> List[str]:
    """Detect linguistic patterns in the message"""
    patterns_found = []
    message_lower = message.lower()
    
    # Reference patterns
    for pattern in REFERENCE_PATTERNS:
        if re.search(pattern, message_lower):
            patterns_found.append("reference_detected")
            break
    
    # Filter patterns
    for pattern in FILTER_PATTERNS:
        if re.search(pattern, message_lower):
            patterns_found.append("filter_detected")
            break
    
    # New search indicators
    new_search_indicators = [
        r'\b(?:new|different|other)\s+(?:search|companies|industry)\b',
        r'\b(?:start|begin)\s+(?:over|again|fresh)\b',
        r'\b(?:change|switch)\s+(?:to|industry|focus)\b'
    ]
    
    for pattern in new_search_indicators:
        if re.search(pattern, message_lower):
            patterns_found.append("new_search_detected")
            break
    
    # Continuation patterns
    continuation_patterns = [
        r'\b(?:more|additional|show\s+me\s+more)\b',
        r'\b(?:continue|keep\s+going|next)\b',
        r'\b(?:other|another|different)\s+(?:companies|options)\b'
    ]
    
    for pattern in continuation_patterns:
        if re.search(pattern, message_lower):
            patterns_found.append("continuation_detected")
            break
    
    return patterns_found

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

def _detect_action_signals(message: str, shown_companies: List[Dict], 
                          search_history: List[Dict], thread_id: str) -> Dict[str, Any]:
    """Detect action signals from message content and context"""
    
    action_signals = {
        "suggested_action": "unclear",
        "confidence": 0.0,
        "reasoning": [],
        "action_scores": {}
    }
    
    message_lower = message.lower()
    
    # Score different actions
    scores = {
        "search": 0.0,
        "filter": 0.0,
        "continuation": 0.0,
        "reference": 0.0,
        "clarification": 0.0
    }
    
    # Search indicators
    search_keywords = ["companies", "find", "search", "looking for", "show me"]
    for keyword in search_keywords:
        if keyword in message_lower:
            scores["search"] += 0.2
    
    # Filter indicators  
    filter_keywords = ["filter", "narrow", "only", "just", "specific", "with"]
    for keyword in filter_keywords:
        if keyword in message_lower:
            scores["filter"] += 0.3
    
    # Continuation indicators
    continuation_keywords = ["more", "additional", "other", "next", "continue"]
    for keyword in continuation_keywords:
        if keyword in message_lower:
            scores["continuation"] += 0.3
    
    # Reference indicators
    reference_keywords = ["this", "that", "these", "those", "like", "similar"]
    for keyword in reference_keywords:
        if keyword in message_lower:
            scores["reference"] += 0.3
    
    # Context-based scoring adjustments
    
    # If we have shown companies, boost reference and filter scores
    if shown_companies:
        scores["reference"] += 0.2
        scores["filter"] += 0.1
        scores["continuation"] += 0.1
    
    # If we have search history, boost continuation
    if search_history:
        scores["continuation"] += 0.2
    
    # Pattern-based adjustments
    patterns_detected = _detect_patterns(message)
    for pattern in patterns_detected:
        if "reference" in pattern:
            scores["reference"] += 0.3
        elif "filter" in pattern:
            scores["filter"] += 0.3
        elif "continuation" in pattern:
            scores["continuation"] += 0.3
        elif "new_search" in pattern:
            scores["search"] += 0.4
    
    # Determine suggested action
    action_scores = {k: min(1.0, v) for k, v in scores.items()}  # Cap at 1.0
    suggested_action = max(action_scores, key=action_scores.get)
    confidence = action_scores[suggested_action]
    
    # Build reasoning
    reasoning = []
    for action, score in action_scores.items():
        if score > 0.0:
            reasoning.append(f"{action}: {score:.2f}")
    
    action_signals.update({
        "suggested_action": suggested_action,
        "confidence": confidence,
        "reasoning": reasoning,
        "action_scores": action_scores
    })
    
    logger.debug(f"[{thread_id}] Action signals: {suggested_action} (confidence: {confidence:.2f})")
    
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