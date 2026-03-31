# backend/graph/nodes/reference_resolver.py
"""
Reference resolution node for handling user references to shown companies and results
Resolves queries like "this company", "the second one", "companies like that", etc.
"""

from graph.state import ConversationState, update_active_context
from core.embeddings import get_embedding_generator
from core.metrics import track_node_execution
from middleware.error_handler import get_error_handler
import logging
from typing import Dict, List, Any, Optional
from datetime import datetime
import re

logger = logging.getLogger(__name__)
error_handler = get_error_handler("reference_resolver")

# Reference patterns and their types
REFERENCE_PATTERNS = {
    # Direct positional references
    "positional": [
        r'\b(?:the\s+)?(?:first|1st)\s+(?:company|one|result)\b',
        r'\b(?:the\s+)?(?:second|2nd)\s+(?:company|one|result)\b', 
        r'\b(?:the\s+)?(?:third|3rd)\s+(?:company|one|result)\b',
        r'\b(?:the\s+)?(?:fourth|4th)\s+(?:company|one|result)\b',
        r'\b(?:the\s+)?(?:fifth|5th)\s+(?:company|one|result)\b',
        r'\b(?:the\s+)?(?:last|final)\s+(?:company|one|result)\b'
    ],
    
    # Demonstrative references  
    "demonstrative": [
        r'\b(?:this|that)\s+(?:company|one)\b',
        r'\b(?:these|those)\s+(?:companies|ones)\b',
        r'\b(?:this|that)\s+(?:startup|firm|business)\b'
    ],
    
    # ✅ FIX Bug 5: Collective and group references
    "collective": [
        r'\ball\s+of\s+them\b',
        r'\ball\s+of\s+(?:these|those)\b',
        r'\bevery\s+one\s+of\s+them\b',
        r'\beach\s+of\s+them\b',
        r'\bboth\s+(?:of\s+them|companies|options)\b',
        r'\bboth\b(?!\s+\w+(?:\s+and\s+\w+))',  # "both" not followed by "X and Y" pattern
        r'\ball\s+(?:these|those)\s+(?:companies|options)\b'
    ],
    
    # Similarity references
    "similarity": [
        r'\b(?:companies\s+)?(?:like|similar\s+to)\s+(?:this|that|these|those)\b',
        r'\b(?:more\s+)?(?:companies\s+)?(?:like|similar\s+to)\s+\w+\b',
        r'\bsimilar\s+(?:companies|ones|results)\b'
    ],
    
    # Action-based references
    "action": [
        r'\b(?:show|tell)\s+me\s+more\s+(?:about|like)\s+(?:this|that|these)\b',
        r'\b(?:more\s+)?(?:info|information|details)\s+(?:about|on)\s+(?:this|that)\b',
        r'\bexplore\s+(?:this|that)\s+(?:company|one)\b'
    ]
}

# Position word mapping
POSITION_MAPPING = {
    "first": 0, "1st": 0,
    "second": 1, "2nd": 1,
    "third": 2, "3rd": 2,
    "fourth": 3, "4th": 3,
    "fifth": 4, "5th": 4,
    "last": -1, "final": -1
}

@track_node_execution("reference_resolver")
async def resolve_references(state: ConversationState) -> ConversationState:
    """
    Resolve user references to previously shown companies and results
    
    This node:
    1. Detects reference patterns in user messages
    2. Resolves references to specific companies or groups
    3. Updates active context with resolved references
    4. Prepares context for downstream nodes (search, enrichment, response)
    """
    thread_id = state.get("thread_id", "unknown")
    
    logger.info(f"\n{'='*80}")
    logger.info(f"REFERENCE RESOLVER - CONTEXTUAL REFERENCE RESOLUTION")
    logger.info(f"Thread ID: {thread_id}")
    logger.info(f"{'='*80}")
    
    try:
        current_message = state.get("current_message", "")
        conversation_context = state.get("conversation_context", {})

        # shown_companies: Read from conversation_context (written by post_search_context.py)
        shown_companies = conversation_context.get("shown_companies", [])
        
        # Skip if no message or no companies to reference
        if not current_message or not shown_companies:
            logger.info(f"[{thread_id}] No references to resolve - message empty or no companies shown")
            return state
        
        # Detect reference patterns
        reference_analysis = _detect_references(current_message, thread_id)
        
        if not reference_analysis["has_references"]:
            logger.info(f"[{thread_id}] No references detected in message")
            return state
        
        # Resolve references to specific companies
        resolution_results = await _resolve_company_references(
            current_message, shown_companies, reference_analysis, thread_id
        )

        # Get active_context from state (fix for NameError)
        active_context = state.get("active_context", {})

        # Update active context with resolved references
        updated_context = _update_reference_context(
            active_context, resolution_results, thread_id
        )
        
        # Update state
        state["active_context"] = updated_context
        state["reference_resolution"] = resolution_results
        
        # Log resolution results
        _log_resolution_results(resolution_results, thread_id)
        
        return state
        
    except (ImportError, AttributeError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; reference resolution should degrade on expected dependency/shape errors.
        error_id = error_handler.capture_error(
            e, 
            thread_id=thread_id,
            context={"stage": "reference_resolver", "message": current_message}
        )
        
        logger.error(f"[{thread_id}] Reference resolution error: {error_id}")
        
        # Fallback - no references resolved
        state["reference_resolution"] = {
            "error": error_id,
            "has_references": False,
            "resolved_companies": [],
            "fallback": True
        }
        
        return state

def _detect_references(message: str, thread_id: str) -> Dict[str, Any]:
    """Detect reference patterns in the user message"""
    
    message_lower = message.lower()
    detected_patterns = {}
    has_references = False
    
    # Check each pattern type
    for pattern_type, patterns in REFERENCE_PATTERNS.items():
        matches = []
        
        for pattern in patterns:
            if re.search(pattern, message_lower):
                match_obj = re.search(pattern, message_lower)
                matches.append({
                    "pattern": pattern,
                    "match": match_obj.group(0) if match_obj else "",
                    "start": match_obj.start() if match_obj else -1,
                    "end": match_obj.end() if match_obj else -1
                })
                has_references = True
        
        if matches:
            detected_patterns[pattern_type] = matches
    
    # Extract specific position references
    position_references = []
    for pattern_type, matches in detected_patterns.items():
        if pattern_type == "positional":
            for match in matches:
                position = _extract_position(match["match"])
                if position is not None:
                    position_references.append(position)
    
    analysis = {
        "has_references": has_references,
        "detected_patterns": detected_patterns,
        "position_references": position_references,
        "reference_types": list(detected_patterns.keys()),
        "confidence": _calculate_reference_confidence(detected_patterns)
    }
    
    logger.debug(f"[{thread_id}] Reference detection: {analysis}")
    
    return analysis

def _extract_position(match_text: str) -> Optional[int]:
    """Extract position index from positional reference"""
    
    match_lower = match_text.lower()
    
    for position_word, index in POSITION_MAPPING.items():
        if position_word in match_lower:
            return index
    
    return None

def _calculate_reference_confidence(patterns: Dict[str, List]) -> float:
    """Calculate confidence in reference detection"""
    
    if not patterns:
        return 0.0
    
    # Higher confidence for specific patterns
    confidence = 0.0
    
    # Positional references are very specific
    if "positional" in patterns:
        confidence += 0.4 * len(patterns["positional"])
    
    # Demonstrative references are clear
    if "demonstrative" in patterns:
        confidence += 0.3 * len(patterns["demonstrative"])
    
    # Similarity references indicate intent
    if "similarity" in patterns:
        confidence += 0.2 * len(patterns["similarity"])
    
    # Action-based references show clear intent
    if "action" in patterns:
        confidence += 0.3 * len(patterns["action"])
    
    return min(1.0, confidence)

async def _resolve_company_references(message: str, shown_companies: List[Dict], 
                                    reference_analysis: Dict[str, Any], 
                                    thread_id: str) -> Dict[str, Any]:
    """Resolve references to specific companies from shown results"""
    
    resolved_companies = []
    resolution_method = []
    confidence_scores = []
    
    detected_patterns = reference_analysis.get("detected_patterns", {})
    position_references = reference_analysis.get("position_references", [])
    
    # 1. Resolve positional references
    if "positional" in detected_patterns and position_references:
        for position in position_references:
            resolved_company = _resolve_positional_reference(
                position, shown_companies, thread_id
            )
            if resolved_company:
                resolved_companies.append({
                    "company": resolved_company,
                    "method": "positional",
                    "confidence": 0.9,
                    "position": position
                })
                resolution_method.append("positional")
                confidence_scores.append(0.9)
    
    # 2. Resolve semantic similarity references
    if "similarity" in detected_patterns or "demonstrative" in detected_patterns:
        semantic_matches = await _resolve_semantic_references(
            message, shown_companies, thread_id
        )
        
        for match in semantic_matches:
            resolved_companies.append({
                "company": match["company"],
                "method": "semantic",
                "confidence": match["confidence"],
                "similarity": match["similarity"]
            })
            resolution_method.append("semantic")
            confidence_scores.append(match["confidence"])
    
    # 3. Handle "all" or "these companies" references
    if _indicates_multiple_reference(message, detected_patterns):
        # ✅ FIX Bug 5: Handle "both" vs "all of them" differently
        is_both_reference = "collective" in detected_patterns and any(
            "both" in match["match"] for match in detected_patterns["collective"]
        )
        
        if is_both_reference:
            # "both" refers to first two companies only
            companies_to_resolve = shown_companies[:2]
            method = "both"
        else:
            # "all of them" refers to all shown companies
            companies_to_resolve = shown_companies
            method = "all"
        
        for i, company in enumerate(companies_to_resolve):
            resolved_companies.append({
                "company": company,
                "method": method,
                "confidence": 0.9,  # Higher confidence for explicit collective references
                "position": i
            })
        resolution_method.append(method)
        confidence_scores.append(0.9)
    
    # Calculate overall resolution confidence
    overall_confidence = (
        sum(confidence_scores) / len(confidence_scores)
        if confidence_scores else 0.0
    )
    
    return {
        "has_references": len(resolved_companies) > 0,
        "resolved_companies": resolved_companies,
        "resolution_methods": list(set(resolution_method)),
        "overall_confidence": overall_confidence,
        "total_resolved": len(resolved_companies),
        "reference_analysis": reference_analysis,
        "resolution_timestamp": datetime.now().isoformat()
    }

def _resolve_positional_reference(position: int, shown_companies: List[Dict], 
                                thread_id: str) -> Optional[Dict]:
    """Resolve positional reference to specific company"""
    
    if not shown_companies:
        return None
    
    try:
        # Handle negative indices (last, final)
        if position < 0:
            position = len(shown_companies) + position
        
        # Check bounds
        if 0 <= position < len(shown_companies):
            company = shown_companies[position]
            logger.debug(f"[{thread_id}] Resolved position {position} to company: {company.get('name', 'unknown')}")
            return company
        
    except (RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; positional resolution should degrade on expected shape errors.
        logger.warning(f"[{thread_id}] Error resolving position {position}: {e}")
    
    return None

async def _resolve_semantic_references(message: str, shown_companies: List[Dict], 
                                     thread_id: str) -> List[Dict]:
    """Resolve references using semantic similarity"""
    
    if not shown_companies:
        return []
    
    try:
        embedding_gen = get_embedding_generator()
        
        # Create company descriptions for semantic matching
        company_texts = []
        for company in shown_companies:
            # Combine key company information
            parts = []
            if company.get("name"):
                parts.append(company["name"])
            if company.get("industry"):
                parts.append(company["industry"])
            if company.get("description"):
                parts.append(company["description"][:200])  # Limit description length
            if company.get("location"):
                parts.append(company["location"])
            
            company_text = " ".join(parts)
            company_texts.append(company_text)
        
        # Calculate similarities
        similarities = embedding_gen.compute_similarities_batch(message, company_texts)
        
        # Find high-similarity matches
        semantic_matches = []
        threshold = 0.5  # Configurable threshold
        
        for i, (company, similarity) in enumerate(zip(shown_companies, similarities)):
            if similarity >= threshold:
                semantic_matches.append({
                    "company": company,
                    "similarity": similarity,
                    "confidence": min(1.0, similarity * 1.2),  # Boost confidence slightly
                    "index": i
                })
        
        # Sort by similarity (highest first)
        semantic_matches.sort(key=lambda x: x["similarity"], reverse=True)
        
        # Limit to top matches to avoid noise
        semantic_matches = semantic_matches[:3]
        
        logger.debug(f"[{thread_id}] Semantic resolution: {len(semantic_matches)} matches above threshold")
        
        return semantic_matches
        
    except (ImportError, AttributeError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; semantic resolution is best-effort.
        logger.warning(f"[{thread_id}] Semantic reference resolution failed: {e}")
        return []

def _indicates_multiple_reference(message: str, patterns: Dict[str, List]) -> bool:
    """Check if message indicates reference to multiple companies"""
    
    message_lower = message.lower()
    
    # ✅ FIX Bug 5: Check for collective patterns first
    if "collective" in patterns:
        return True
    
    # Multiple indicators
    multiple_indicators = [
        r'\b(?:these|those)\s+(?:companies|ones|results)\b',
        r'\ball\s+(?:of\s+)?(?:these|those|them)\b',
        r'\b(?:show|tell)\s+me\s+more\s+about\s+(?:all|these|those)\b',
        r'\b(?:companies\s+)?like\s+(?:these|those|them)\b'
    ]
    
    for indicator in multiple_indicators:
        if re.search(indicator, message_lower):
            return True
    
    # Check if "these" or "those" is used with plural forms
    if "demonstrative" in patterns:
        for match_info in patterns["demonstrative"]:
            match_text = match_info["match"]
            if any(plural in match_text for plural in ["these", "those", "companies", "ones"]):
                return True
    
    return False

def _update_reference_context(active_context: Dict[str, Any], 
                            resolution_results: Dict[str, Any], 
                            thread_id: str) -> Dict[str, Any]:
    """Update active context with resolved reference information"""
    
    if not resolution_results.get("has_references", False):
        return active_context
    
    resolved_companies = resolution_results.get("resolved_companies", [])
    
    # Update reference context
    reference_context = {
        "resolved_companies": resolved_companies,
        "resolution_confidence": resolution_results.get("overall_confidence", 0.0),
        "resolution_methods": resolution_results.get("resolution_methods", []),
        "resolved_at": datetime.now().isoformat(),
        "total_resolved": len(resolved_companies)
    }
    
    # Extract unique companies (avoid duplicates from different resolution methods)
    unique_companies = []
    seen_names = set()
    
    for resolved in resolved_companies:
        company = resolved["company"]
        company_name = company.get("name", "").lower()
        
        if company_name and company_name not in seen_names:
            unique_companies.append(company)
            seen_names.add(company_name)
    
    # Update active context
    updated_context = update_active_context(
        active_context,
        reference_context=reference_context,
        referenced_companies=unique_companies
    )
    
    logger.info(f"[{thread_id}] Updated reference context with {len(unique_companies)} unique companies")
    
    return updated_context

def _log_resolution_results(results: Dict[str, Any], thread_id: str):
    """Log reference resolution results"""
    
    if not results.get("has_references", False):
        logger.info(f"[{thread_id}] No references resolved")
        return
    
    resolved_companies = results.get("resolved_companies", [])
    methods = results.get("resolution_methods", [])
    confidence = results.get("overall_confidence", 0.0)
    
    logger.info(f"[{thread_id}] REFERENCE RESOLUTION COMPLETE:")
    logger.info(f"  Resolved Companies: {len(resolved_companies)}")
    logger.info(f"  Resolution Methods: {', '.join(methods)}")
    logger.info(f"  Overall Confidence: {confidence:.3f}")
    
    # Log specific resolutions
    for i, resolved in enumerate(resolved_companies[:3]):  # Show first 3
        company = resolved["company"]
        method = resolved["method"]
        conf = resolved["confidence"]
        
        logger.info(f"    {i+1}. {company.get('name', 'Unknown')} "
                   f"(method: {method}, confidence: {conf:.2f})")
    
    if len(resolved_companies) > 3:
        logger.info(f"    ... and {len(resolved_companies) - 3} more")

# Utility functions for other nodes to use

def get_referenced_companies(state: ConversationState) -> List[Dict]:
    """Get companies that were referenced in the current interaction"""
    
    resolution = state.get("reference_resolution", {})
    
    if not resolution.get("has_references", False):
        return []
    
    companies = []
    for resolved in resolution.get("resolved_companies", []):
        companies.append(resolved["company"])
    
    return companies

def has_company_references(state: ConversationState) -> bool:
    """Check if the current message has resolved company references"""
    
    resolution = state.get("reference_resolution", {})
    return resolution.get("has_references", False) and len(resolution.get("resolved_companies", [])) > 0

def get_reference_confidence(state: ConversationState) -> float:
    """Get overall confidence in reference resolution"""
    
    resolution = state.get("reference_resolution", {})
    return resolution.get("overall_confidence", 0.0)