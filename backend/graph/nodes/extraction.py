# backend/graph/nodes/extraction.py
"""
Enhanced Gemini-based extraction with comprehensive logging, metrics, and error handling
Implements the deep modularity and observability requirements
"""

from graph.state import ConversationState
from core.llm import llm
from core.metrics import metrics_collector, track_node_execution
from middleware.error_handler import get_error_handler
import json
import re
import logging
from typing import Dict, Any, List, Optional
from datetime import datetime

# Configure detailed logging
logger = logging.getLogger(__name__)
error_handler = get_error_handler("extraction")

# Extraction confidence thresholds
CONFIDENCE_THRESHOLDS = {
    "high": 0.85,
    "medium": 0.65,
    "low": 0.45
}

@track_node_execution("extraction")
async def extract_with_gemini(state: ConversationState) -> ConversationState:
    """
    Enhanced Gemini-based extraction with full observability
    
    Features:
    - Comprehensive input/output logging
    - Confidence scoring and validation
    - Context-aware extraction
    - Structured error handling
    - Metrics tracking
    - LangSmith integration
    """
    thread_id = state.get("thread_id", "unknown")
    message = state.get("current_message", "")
    context = state.get("conversation_context", {})
    profile = state.get("profile", {})
    messages = state.get("messages", [])
    
    logger.info(f"\n{'='*80}")
    logger.info(f"EXTRACTION NODE - DETAILED EXECUTION LOG")
    logger.info(f"Thread ID: {thread_id}")
    logger.info(f"Turn Count: {context.get('turn_count', 0) + 1}")
    logger.info(f"Message Length: {len(message)} chars")
    logger.info(f"Previous Context: {list(context.keys())}")
    logger.info(f"Profile Completeness: {len(profile)} fields")
    logger.info(f"{'='*80}")
    
    # Initialize extraction results
    extraction_results = {
        "success": False,
        "intent": "unclear",
        "confidence": 0.0,
        "extracted_fields": {},
        "validation_errors": [],
        "processing_time": 0.0,
        "gemini_calls": 0,
        "fallback_used": False
    }
    
    start_time = datetime.now()
    
    try:
        # Input validation
        if not message or len(message.strip()) < 2:
            logger.warning(f"[{thread_id}] Empty or too short message: '{message}'")
            _handle_empty_message(state, extraction_results)
            return state
        
        # Prepare extraction context
        extraction_context = _build_extraction_context(messages, profile, context)
        logger.info(f"[{thread_id}] Built extraction context: {len(extraction_context)} chars")
        
        # Primary extraction attempt
        try:
            extraction_results = await _perform_primary_extraction(
                message, extraction_context, thread_id
            )
            
            # Track extraction success
            metrics_collector.track_extraction_success(
                thread_id, 
                extraction_results["success"], 
                extraction_results["confidence"]
            )
            
        except Exception as extraction_error:
            logger.error(f"[{thread_id}] Primary extraction failed: {extraction_error}")
            error_id = error_handler.capture_error(
                extraction_error, 
                thread_id=thread_id,
                context={"message": message[:100], "stage": "primary_extraction"}
            )
            
            # Attempt fallback extraction
            extraction_results = await _perform_fallback_extraction(
                message, thread_id
            )
            extraction_results["fallback_used"] = True
            extraction_results["primary_error_id"] = error_id
        
        # Post-process and validate results
        extraction_results = _post_process_extraction(
            extraction_results, message, context, thread_id
        )
        
        # Update state with comprehensive results
        _update_state_with_results(state, extraction_results, thread_id)
        
        # Log final results
        processing_time = (datetime.now() - start_time).total_seconds()
        extraction_results["processing_time"] = processing_time
        
        _log_extraction_results(extraction_results, thread_id)
        
        return state
        
    except Exception as e:
        # Handle catastrophic failure
        error_id = error_handler.capture_error(
            e, 
            thread_id=thread_id,
            context={"message": message, "stage": "extraction_node"}
        )
        
        logger.error(f"[{thread_id}] Extraction node catastrophic failure: {error_id}")
        
        # Set minimal state for graceful degradation
        state["extracted_fields"] = {}
        state["extraction_metadata"] = {
            "success": False,
            "intent": "error",
            "confidence": 0.0,
            "error_id": error_id,
            "error_type": "catastrophic_failure"
        }
        
        return state

async def _perform_primary_extraction(message: str, context: str, thread_id: str) -> Dict[str, Any]:
    """Perform primary Gemini extraction with detailed prompt engineering"""
    
    logger.info(f"[{thread_id}] Starting primary extraction")
    
    # Enhanced prompt with clear instructions
    prompt = f"""You are an expert entity extraction system for a career advisory platform. Your job is to understand what users want and extract structured information.

CONVERSATION CONTEXT:
{context}

CURRENT USER MESSAGE: "{message}"

Your task is to analyze this message and extract:
1. The user's PRIMARY INTENT (what they want to do)
2. Specific entities they mentioned
3. Your confidence in the extraction

POSSIBLE INTENTS:
- search_companies: Find/explore companies or opportunities
- get_more_results: Continue previous search (more results)
- refine_search: Modify/filter existing search criteria
- share_info: Sharing personal information
- ask_question: Asking a specific question
- explore_company: Details about specific company
- greeting: General greeting or conversation starter

EXTRACTION RULES:
1. For ANY mention of finding, showing, exploring companies/jobs/opportunities → intent: "search_companies"
2. For "show me more", "more results", "continue" → intent: "get_more_results"
3. For "I'm a...", "I have...", "My background..." → intent: "share_info"
4. Be conservative with confidence - only use >0.8 for very clear cases

ENTITY CATEGORIES:
- target_industry: Industry they're interested in
- location: Geographic location preference
- target_company_type: startup/scaleup/enterprise/mid-size
- specific_company: Named company they want to know about
- current_role: Their current job title
- career_goal: Role they want to transition to
- skills: Technical or professional skills
- years_experience: Years of work experience
- work_preferences: remote/hybrid/onsite preferences

Return ONLY a JSON object:
{{
    "intent": "primary_intent",
    "confidence": 0.0-1.0,
    "reasoning": "brief explanation of your analysis",
    "entities": {{
        "field_name": "extracted_value",
        ...
    }},
    "context_used": ["list", "of", "context", "clues", "used"],
    "ambiguities": ["any", "ambiguous", "parts"]
}}

EXAMPLES:
Input: "show me companies in robotics"
Output: {{"intent": "search_companies", "confidence": 0.95, "entities": {{"target_industry": "robotics"}}}}

Input: "I'm a product manager with 5 years experience"
Output: {{"intent": "share_info", "confidence": 0.9, "entities": {{"current_role": "product manager", "years_experience": 5}}}}

Input: "what about in Amsterdam?"
Output: {{"intent": "refine_search", "confidence": 0.85, "entities": {{"location": "Amsterdam"}}}}
"""

    try:
        response = await llm.ainvoke(prompt)
        content = response.content
        
        logger.debug(f"[{thread_id}] Raw Gemini response: {content[:200]}...")
        
        # Extract and parse JSON
        json_match = re.search(r'\{.*\}', content, re.DOTALL)
        if not json_match:
            raise ValueError("No JSON found in Gemini response")
        
        result = json.loads(json_match.group())
        
        # Validate required fields
        required_fields = ["intent", "confidence", "entities"]
        missing_fields = [f for f in required_fields if f not in result]
        if missing_fields:
            raise ValueError(f"Missing required fields: {missing_fields}")
        
        # Clean and validate entities
        entities = result.get("entities", {})
        cleaned_entities = {k: v for k, v in entities.items() if v is not None and v != ""}
        
        # Map to standard field names
        mapped_fields = _map_entities_to_standard_fields(cleaned_entities, result["intent"])
        
        extraction_result = {
            "success": True,
            "intent": result["intent"],
            "confidence": float(result["confidence"]),
            "extracted_fields": mapped_fields,
            "raw_entities": cleaned_entities,
            "reasoning": result.get("reasoning", ""),
            "context_used": result.get("context_used", []),
            "ambiguities": result.get("ambiguities", []),
            "gemini_calls": 1,
            "validation_errors": []
        }
        
        logger.info(f"[{thread_id}] Primary extraction successful - Intent: {result['intent']}, Confidence: {result['confidence']:.3f}")
        
        return extraction_result
        
    except json.JSONDecodeError as e:
        logger.error(f"[{thread_id}] JSON parsing failed: {e}")
        raise ValueError(f"Invalid JSON from Gemini: {e}")
    
    except Exception as e:
        logger.error(f"[{thread_id}] Primary extraction error: {e}")
        raise

async def _perform_fallback_extraction(message: str, thread_id: str) -> Dict[str, Any]:
    """Perform simple fallback extraction when primary method fails"""
    
    logger.warning(f"[{thread_id}] Performing fallback extraction")
    
    # Simple pattern-based extraction as fallback
    message_lower = message.lower()
    
    # Basic intent detection
    intent = "unclear"
    confidence = 0.3
    extracted_fields = {}
    
    # Simple patterns
    search_patterns = ["show", "find", "list", "search", "companies", "opportunities"]
    more_patterns = ["more", "continue", "next", "additional"]
    info_patterns = ["i am", "i'm", "my", "i have", "i work"]
    
    if any(pattern in message_lower for pattern in search_patterns):
        intent = "search_companies"
        confidence = 0.5
    elif any(pattern in message_lower for pattern in more_patterns):
        intent = "get_more_results"
        confidence = 0.6
    elif any(pattern in message_lower for pattern in info_patterns):
        intent = "share_info"
        confidence = 0.4
    
    return {
        "success": True,
        "intent": intent,
        "confidence": confidence,
        "extracted_fields": extracted_fields,
        "raw_entities": {},
        "reasoning": "Fallback pattern matching",
        "context_used": [],
        "ambiguities": ["Fallback extraction - limited accuracy"],
        "gemini_calls": 0,
        "validation_errors": ["Primary extraction failed"],
        "fallback_used": True
    }

def _build_extraction_context(messages: List, profile: Dict, context: Dict) -> str:
    """Build comprehensive context for extraction"""
    
    context_parts = []
    
    # Recent conversation history
    if messages:
        context_parts.append("RECENT CONVERSATION:")
        recent_messages = messages[-6:]  # Last 3 exchanges
        for i, msg in enumerate(recent_messages):
            role = "User" if hasattr(msg, '__class__') and 'Human' in msg.__class__.__name__ else "Assistant"
            content = getattr(msg, 'content', str(msg))[:150]
            context_parts.append(f"{role}: {content}")
    
    # User profile
    if profile:
        context_parts.append(f"\nUSER PROFILE: {json.dumps(profile, indent=2)}")
    
    # Previous search context - FIX: Use "current_search" instead of "last_search"
    current_search = context.get("current_search")
    if current_search:
        context_parts.append(f"\nCURRENT SEARCH: {json.dumps(current_search, indent=2)}")
    
    # Conversation phase
    phase = context.get("conversation_phase", "unknown")
    context_parts.append(f"\nCONVERSATION PHASE: {phase}")
    
    return "\n".join(context_parts)

def _map_entities_to_standard_fields(entities: Dict, intent: str) -> Dict:
    """Map extracted entities to standardized field names"""
    
    mapped = {}
    
    # Direct mappings
    field_mappings = {
        "industry": "target_industry",
        "location": "location",
        "company_type": "target_company_type",
        "company_name": "specific_company",
        "company": "specific_company",
        "role": "current_role" if intent == "share_info" else "career_goal",
        "job_title": "current_role" if intent == "share_info" else "career_goal",
        "skills": "skills",
        "experience": "years_experience",
        "years_experience": "years_experience",
        "work_preference": "work_preferences",
        "remote_preference": "work_preferences"
    }
    
    for entity_key, entity_value in entities.items():
        # Use mapping if available, otherwise use original key
        mapped_key = field_mappings.get(entity_key, entity_key)
        
        # Special handling for skills (ensure it's a list)
        if mapped_key == "skills":
            if isinstance(entity_value, str):
                mapped[mapped_key] = [entity_value]
            elif isinstance(entity_value, list):
                mapped[mapped_key] = entity_value
        else:
            mapped[mapped_key] = entity_value
    
    return mapped

def _post_process_extraction(results: Dict, message: str, context: Dict, thread_id: str) -> Dict:
    """Post-process extraction results for validation and enhancement"""
    
    logger.debug(f"[{thread_id}] Post-processing extraction results")
    
    # Validate confidence levels
    confidence = results["confidence"]
    intent = results["intent"]
    
    # Adjust confidence based on context
    if intent == "get_more_results" and not (context.get("current_search") or context.get("search_history")):
        logger.warning(f"[{thread_id}] Intent 'get_more_results' but no previous search context")
        results["confidence"] *= 0.7  # Reduce confidence
        results["validation_errors"].append("No previous search context for continuation")
    
    # Validate entity consistency
    entities = results["extracted_fields"]
    
    # Check for conflicting information
    if "current_role" in entities and "career_goal" in entities:
        if entities["current_role"] == entities["career_goal"]:
            logger.info(f"[{thread_id}] Same role for current and target - likely sharing current role")
    
    # Enhance with derived information
    if "target_industry" in entities:
        industry = entities["target_industry"]
        # Could add industry validation/normalization hints here
        results["derived_info"] = {"industry_category": _categorize_industry(industry)}
    
    # Classification based on confidence
    if confidence >= CONFIDENCE_THRESHOLDS["high"]:
        results["confidence_level"] = "high"
    elif confidence >= CONFIDENCE_THRESHOLDS["medium"]:
        results["confidence_level"] = "medium"
    elif confidence >= CONFIDENCE_THRESHOLDS["low"]:
        results["confidence_level"] = "low"
    else:
        results["confidence_level"] = "very_low"
    
    logger.info(f"[{thread_id}] Post-processing complete - Confidence level: {results['confidence_level']}")
    
    return results

def _categorize_industry(industry: str) -> str:
    """Simple industry categorization for enhanced context"""
    industry_lower = industry.lower()
    
    tech_keywords = ["tech", "software", "ai", "ml", "data", "cyber", "digital"]
    if any(keyword in industry_lower for keyword in tech_keywords):
        return "technology"
    
    healthcare_keywords = ["health", "medical", "biotech", "pharma"]
    if any(keyword in industry_lower for keyword in healthcare_keywords):
        return "healthcare"
    
    finance_keywords = ["finance", "fintech", "banking", "investment"]
    if any(keyword in industry_lower for keyword in finance_keywords):
        return "finance"
    
    return "other"

def _update_state_with_results(state: ConversationState, results: Dict, thread_id: str):
    """Update state with comprehensive extraction results"""
    
    state["extracted_fields"] = results["extracted_fields"]
    state["extraction_metadata"] = {
        "success": results["success"],
        "intent": results["intent"],
        "confidence": results["confidence"],
        "confidence_level": results.get("confidence_level", "unknown"),
        "reasoning": results.get("reasoning", ""),
        "gemini_calls": results["gemini_calls"],
        "processing_time": results.get("processing_time", 0.0),
        "fallback_used": results.get("fallback_used", False),
        "validation_errors": results["validation_errors"],
        "context_used": results.get("context_used", []),
        "ambiguities": results.get("ambiguities", [])
    }
    
    # Add derived information if available
    if "derived_info" in results:
        state["extraction_metadata"]["derived_info"] = results["derived_info"]
    
    # Track any errors
    if results.get("primary_error_id"):
        state["extraction_metadata"]["primary_error_id"] = results["primary_error_id"]

def _handle_empty_message(state: ConversationState, results: Dict):
    """Handle empty or invalid message input"""
    results.update({
        "success": False,
        "intent": "empty_message",
        "confidence": 0.0,
        "extracted_fields": {},
        "validation_errors": ["Empty or too short message"]
    })
    
    state["extracted_fields"] = {}
    state["extraction_metadata"] = {
        "success": False,
        "intent": "empty_message",
        "confidence": 0.0,
        "error": "Empty message",
        "validation_errors": results["validation_errors"]
    }

def _log_extraction_results(results: Dict, thread_id: str):
    """Comprehensive logging of extraction results"""
    
    logger.info(f"\n{'='*60}")
    logger.info(f"EXTRACTION RESULTS SUMMARY")
    logger.info(f"Thread ID: {thread_id}")
    logger.info(f"Success: {results['success']}")
    logger.info(f"Intent: {results['intent']}")
    logger.info(f"Confidence: {results['confidence']:.3f} ({results.get('confidence_level', 'unknown')})")
    logger.info(f"Processing Time: {results.get('processing_time', 0.0):.3f}s")
    logger.info(f"Gemini Calls: {results['gemini_calls']}")
    logger.info(f"Fallback Used: {results.get('fallback_used', False)}")
    
    if results["extracted_fields"]:
        logger.info(f"Extracted Fields: {json.dumps(results['extracted_fields'], indent=2)}")
    
    if results["validation_errors"]:
        logger.warning(f"Validation Errors: {results['validation_errors']}")
    
    if results.get("ambiguities"):
        logger.warning(f"Ambiguities: {results['ambiguities']}")
    
    logger.info(f"{'='*60}\n")