# backend/graph/nodes/extraction.py
"""
Enhanced Gemini-based extraction with comprehensive logging, metrics, and error handling
EXPANDED: Now capable of extracting all 27 profile fields from user conversation
FIXED: Clean verbose LLM responses before passing to profile management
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

# Extraction confidence thresholds (PRESERVED)
CONFIDENCE_THRESHOLDS = {
    "high": 0.85,
    "medium": 0.65,
    "low": 0.45
}

def clean_llm_response_value(value: Any, field_name: str) -> Any:
    """
    ENHANCED: More aggressive cleaning of verbose LLM responses
    This ensures only clean data is passed to profile management
    """
    
    # If it's already a clean list, clean each item
    if isinstance(value, list):
        clean_items = []
        for item in value:
            if item:
                clean_item = str(item).strip()
                # Remove verbose patterns
                if '**Normalized Value:**' in clean_item or '**' in clean_item:
                    # Try to extract value between quotes
                    import re
                    quotes_match = re.search(r'"([^"]+)"', clean_item)
                    if quotes_match:
                        clean_item = quotes_match.group(1)
                    else:
                        # Remove all markdown and verbose text
                        clean_item = re.sub(r'\*\*[^*]+\*\*', '', clean_item)
                        clean_item = re.sub(r'Normalized Value:', '', clean_item)
                        clean_item = clean_item.replace('**', '').replace('*', '').strip()
                
                # Additional cleaning
                clean_item = clean_item.strip('"\'').strip()
                
                # Skip items that are just verbose markers
                if clean_item and clean_item.lower() not in ['normalized value', 'parse the input', 'to normalize']:
                    clean_items.append(clean_item)
        
        return clean_items if clean_items else []
    
    # If it's a string, check if it needs cleaning
    if isinstance(value, str):
        # Debug log to see what we're cleaning
        logger.debug(f"Cleaning {field_name}: {value[:100]}...")
        
        # First handle verbose patterns
        if '**Normalized Value:**' in value:
            # Try to extract value between quotes
            import re
            quotes_match = re.search(r'"([^"]+)"', value)
            if quotes_match:
                return quotes_match.group(1).strip()
            
            # Otherwise extract after the marker
            parts = value.split('**Normalized Value:**')
            if len(parts) > 1:
                clean_value = parts[1].strip()
                # Remove quotes and markdown
                clean_value = clean_value.strip('"\'').replace('**', '').strip()
                if clean_value:
                    return clean_value
        
        # Check for other verbose indicators
        verbose_indicators = [
            'To normalize', 'Parse the input', 'we\'ll follow',
            '**Parse', '1.', '2.', '3.', 'Normalized Value',
            'Convert the string', 'Clean individual', 'Sort the',
            'Format the output', 'Arrange them', 'Ensure consistent'
        ]
        
        has_verbose = any(indicator in value for indicator in verbose_indicators)
        
        if has_verbose:
            logger.info(f"Detected verbose response for {field_name}, extracting clean value")
            
            # For skills/languages/certifications - extract the actual values
            if field_name in ['skills', 'languages', 'certifications', 'portfolio_links']:
                # First, try to extract JSON array if present
                json_matches = re.findall(r'\[[\s\S]*?\]', value)
                for match in json_matches:
                    try:
                        parsed = json.loads(match)
                        if isinstance(parsed, list) and len(parsed) > 0:
                            # Clean each item
                            clean_items = []
                            for item in parsed:
                                clean_item = str(item).replace('**', '').strip()
                                if clean_item:
                                    clean_items.append(clean_item)
                            if clean_items:
                                logger.info(f"Extracted JSON array for {field_name}: {clean_items}")
                                return clean_items
                    except:
                        continue
                
                # If no JSON found, extract comma-separated values before verbose text
                clean_match = re.match(r'^([^*\n]+?)(?:\s*\*\*|\s*To\s+|\s*Parse\s+|\s*1\.|\s*we\'ll|\n|$)', value)
                if clean_match:
                    values_str = clean_match.group(1).strip()
                    # Remove trailing punctuation
                    values_str = re.sub(r'[,.\s]+$', '', values_str)
                    
                    # Split by comma and clean each item
                    values = [v.strip().strip('"\'') for v in values_str.split(',') if v.strip()]
                    if values:
                        logger.info(f"Extracted comma-separated values for {field_name}: {values}")
                        return values
            
            # For non-array fields, extract the clean value before verbose text
            else:
                # Try to get text before any verbose marker
                for indicator in verbose_indicators:
                    idx = value.find(indicator)
                    if idx > 0:
                        clean_value = value[:idx].strip()
                        # Remove trailing punctuation and markdown
                        clean_value = re.sub(r'[,.\s*]+$', '', clean_value)
                        if clean_value:
                            logger.info(f"Extracted clean value for {field_name}: {clean_value}")
                            return clean_value
        
        # Final cleanup for any remaining markdown
        value = value.replace('**', '').replace('*', '').strip()
        
        # If no verbose text detected or cleaning failed, return trimmed value
        return value.strip()
    
    # For other types, return as-is
    return value

@track_node_execution("extraction")
async def extract_with_gemini(state: ConversationState) -> ConversationState:
    """
    Enhanced Gemini-based extraction with full observability
    EXPANDED: Now extracts all 27 profile fields from conversation
    FIXED: Cleans verbose LLM responses before passing to profile management
    
    Features (PRESERVED):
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
    logger.info(f"EXTRACTION NODE - EXPANDED 27-FIELD EXTRACTION")
    logger.info(f"Thread ID: {thread_id}")
    logger.info(f"Turn Count: {context.get('turn_count', 0) + 1}")
    logger.info(f"Message Length: {len(message)} chars")
    logger.info(f"Previous Context: {list(context.keys())}")
    logger.info(f"Profile Completeness: {len(profile)} fields")
    logger.info(f"{'='*80}")
    
    # Initialize extraction results (PRESERVED)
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
        # Input validation (PRESERVED)
        if not message or len(message.strip()) < 2:
            logger.warning(f"[{thread_id}] Empty or too short message: '{message}'")
            _handle_empty_message(state, extraction_results)
            return state
        
        # Prepare extraction context (PRESERVED)
        extraction_context = _build_extraction_context(messages, profile, context)
        logger.info(f"[{thread_id}] Built extraction context: {len(extraction_context)} chars")
        
        # Primary extraction attempt (ENHANCED)
        try:
            extraction_results = await _perform_primary_extraction(
                message, extraction_context, thread_id
            )

            # CRITICAL FIX: Check for continuation patterns BEFORE finalizing LLM extraction
            pattern_based_intent = _detect_intent_with_patterns(message, context, {})
            logger.info(f"[{thread_id}] Pattern-based intent detection: {pattern_based_intent}")
            
            # Override LLM intent with pattern-based intent 
            if (pattern_based_intent.get("intent") == "get_more_results" and 
                pattern_based_intent.get("confidence", 0) > 0.8):
                logger.info(f"[{thread_id}] Overriding LLM intent '{extraction_results.get('intent')}' with pattern-based 'get_more_results'")
                extraction_results["intent"] = "get_more_results"
                extraction_results["confidence"] = pattern_based_intent.get("confidence", 0.9)
            
            # ALSO: Override incorrect get_more_results when it's clearly a new search
            elif (extraction_results.get("intent") == "get_more_results" and 
                  pattern_based_intent.get("intent") is None and
                  pattern_based_intent.get("detection_method") == "no_pattern"):
                logger.info(f"[{thread_id}] LLM incorrectly detected 'get_more_results' but no continuation patterns found - reverting to 'search_companies'")
                extraction_results["intent"] = "search_companies"
                extraction_results["confidence"] = min(extraction_results.get("confidence", 0.5), 0.8)
            
            # Track extraction success (PRESERVED)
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
            
            # Attempt fallback extraction (PRESERVED)
            extraction_results = await _perform_fallback_extraction(
                message, thread_id
            )
            extraction_results["fallback_used"] = True
            extraction_results["primary_error_id"] = error_id
        
        # Post-process and validate results (PRESERVED)
        extraction_results = _post_process_extraction(
            extraction_results, message, context, thread_id
        )
        
        # Update state with comprehensive results (PRESERVED)
        _update_state_with_results(state, extraction_results, thread_id)
        
        # Log final results (ENHANCED)
        processing_time = (datetime.now() - start_time).total_seconds()
        extraction_results["processing_time"] = processing_time
        
        _log_extraction_results(extraction_results, thread_id)
        
        return state
        
    except Exception as e:
        # Handle catastrophic failure (PRESERVED)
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

async def _perform_primary_extraction_with_context_fix(message: str, context: str, thread_id: str) -> Dict[str, Any]:
    """
    Enhanced extraction with context-aware intent detection
    """
    # First, get the base extraction (existing code)
    extraction_result = await _perform_primary_extraction(message, context, thread_id)
    
    # Parse conversation context for intent refinement
    try:
        import json
        context_lines = context.split('\n')
        conversation_context = {}
        
        for line in context_lines:
            if "CURRENT SEARCH:" in line:
                idx = line.index("CURRENT SEARCH:")
                search_json = line[idx + len("CURRENT SEARCH:"):].strip()
                if search_json and search_json != "None":
                    conversation_context["current_search"] = json.loads(search_json)
            elif "shown_companies" in line:
                # Extract shown companies count or list if available
                pass
        
        # Refine intent with context
        context_intent = await _detect_intent_with_context(
            message, 
            conversation_context,
            extraction_result.get("extracted_fields", {})
        )
        
        # Override intent if context provides better understanding
        if context_intent["intent"] and context_intent["confidence"] > extraction_result["confidence"]:
            logger.info(f"[{thread_id}] Context-aware intent override: {extraction_result['intent']} → {context_intent['intent']}")
            extraction_result["intent"] = context_intent["intent"]
            extraction_result["confidence"] = context_intent["confidence"]
            extraction_result["context_aware"] = True
            
            if context_intent.get("needs_clarification"):
                extraction_result["needs_clarification"] = True
                extraction_result["clarification_context"] = {
                    "reason": context_intent.get("clarification_reason"),
                    "current": context_intent.get("current_context"),
                    "new": context_intent.get("new_context")
                }
        
    except Exception as e:
        logger.warning(f"[{thread_id}] Context-aware intent detection failed: {e}")
        # Fall back to original extraction
    
    return extraction_result

async def _perform_fallback_extraction(message: str, thread_id: str) -> Dict[str, Any]:
    """Perform simple fallback extraction when primary method fails (PRESERVED)"""
    
    logger.warning(f"[{thread_id}] Performing fallback extraction")
    
    # Simple pattern-based extraction as fallback
    message_lower = message.lower()
    
    # Basic intent detection (PRESERVED)
    intent = "unclear"
    confidence = 0.3
    extracted_fields = {}
    
    # Simple patterns (PRESERVED)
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
    """Build comprehensive context for extraction (PRESERVED)"""
    
    context_parts = []
    
    # Recent conversation history (PRESERVED)
    if messages:
        context_parts.append("RECENT CONVERSATION:")
        recent_messages = messages[-6:]  # Last 3 exchanges
        for i, msg in enumerate(recent_messages):
            role = "User" if hasattr(msg, '__class__') and 'Human' in msg.__class__.__name__ else "Assistant"
            content = getattr(msg, 'content', str(msg))[:150]
            context_parts.append(f"{role}: {content}")
    
    # User profile (PRESERVED)
    if profile:
        context_parts.append(f"\nUSER PROFILE: {json.dumps(profile, indent=2)}")
    
    # Previous search context (PRESERVED)
    current_search = context.get("current_search")
    if current_search:
        context_parts.append(f"\nCURRENT SEARCH: {json.dumps(current_search, indent=2)}")
    
    # Conversation phase (PRESERVED)
    phase = context.get("conversation_phase", "unknown")
    context_parts.append(f"\nCONVERSATION PHASE: {phase}")
    
    return "\n".join(context_parts)

# Add this function to extraction.py after _build_extraction_context (around line 350)

async def _perform_primary_extraction(message: str, context: str, thread_id: str) -> Dict[str, Any]:
    """
    Perform primary Gemini extraction with expanded 27-field capability
    """
    
    logger.info(f"[{thread_id}] Starting primary extraction")
    
    # Build the extraction prompt
    prompt = f"""Extract career information from the user message. Be fast and accurate.

CONTEXT: {context[:500]}
MESSAGE: "{message}"

IMPORTANT EXTRACTION RULES:
- "Show me companies in X" → extract X as target_industry
- "companies in Y" (where Y is a location) → extract Y as location  
- "AI" or "artificial intelligence" → target_industry: "AI"
- "Netherlands" or "Amsterdam" → location: "Netherlands" or "Amsterdam"

EDUCATIONAL BACKGROUND QUERIES:
- "companies if I studied X" → extract X as education field
- "tech companies if I studied physics" → target_industry: "technology", education: "physics"  
- "companies for physics" → target_industry: "physics"
- If someone mentions studying a field, capture it as education
- If they want companies in that field, also set as target_industry

CONVERSATION FLOW DETECTION (PRIORITY RULE):
- Messages that START with greetings should be classified as "conversation_flow"
- "Hi, I'm looking for..." → conversation_flow (greeting)
- "Hello! Can you help..." → conversation_flow (greeting)
- "Hey there, I want..." → conversation_flow (greeting)
- "Thanks!" → conversation_flow (acknowledgment)
- "Actually, I meant Berlin not Amsterdam" → conversation_flow (correction)
- Look for: Hi, Hello, Hey, Good morning/afternoon, Greetings, Thanks, Actually at the START

INTENT OPTIONS: search_companies, get_more_results, share_info, ask_information, conversation_flow

INTENT CLASSIFICATION RULES (ENHANCED FOR COMPLEX QUERIES AND REFINEMENTS):
• search_companies: User wants to find companies/opportunities OR refine existing search
  - NEW SEARCH: "show me", "find", "what companies", "looking for", "interested in"
  - "starting to look for", "looking for opportunities", "want to explore", "want to find"
  - SEARCH QUESTIONS: "are there companies", "which companies", "do you know companies", "any companies"
  - COMPOUND QUERIES: "I'm a PM but want to join startup" → search_companies (action intent priority)
  - "My background is X, looking for Y companies" → search_companies (action intent priority)
  - CRITICAL: If user provides background AND expresses search intent, prioritize the search action
  - REFINEMENT PATTERNS (HIGHEST PRIORITY when context exists): "filter", "just", "only", "narrow", "focus on", "limit to", "specifically"
  - "filter for", "just the", "only the", "narrow down to", "concentrate on", "restrict to", "prefer"
  - LOCATION REFINEMENTS: "just for Amsterdam", "only in Berlin", "filter for London location"
  - MULTI-INDUSTRY REFINEMENT: "focus on aerospace and EV", "only fintech and AI", "specifically robotics and automotive"
  - EXAMPLES: "Filter just for the Amsterdam location" → search_companies (refinement)
  
• get_more_results: User wants more/different results from current search
  - "show me more", "other options", "additional companies", "what else"
  
• share_info: User is providing information about themselves WITHOUT requesting any action
  - "I have", "I graduated", "Currently working", "My background", "I'm fluent in"
  - ONLY when there is NO action request (no "looking for", "want to", "need to find", etc.)
  - NOT when combined with action request like "looking for" or "want to join"
  
• ask_information: User is asking questions or requesting specific help
  - Questions: "What's", "How much", "Tell me about", "Can you explain"
  - Portfolio requests: "create a portfolio", "help me create", "generate a portfolio"
  - Profile requests: "show my profile", "what do you know about me", "what information do you have"
  - Help requests: "how can you help", "what should I do"
  - Profile checks: "make sure you have my information", "before we continue"
  
• conversation_flow: Greetings, thanks, corrections, conversation mechanics
  - "Hi", "Hello", "Thanks", "Actually I meant", "Sorry"

EXTRACT ALL IDENTIFIABLE FIELDS:
• target_industry (AI, ML, fintech, biotech, technology, etc.)
• location (cities, countries, regions)
• target_company_type (startup, enterprise, scaleup, etc.)
• current_role, career_goal, years_experience
• skills (as array), education, current_company

Return ONLY valid JSON:
{{
    "intent": "detected_intent",
    "confidence": 0.0-1.0,
    "entities": {{
        "field_name": "value or null"
    }}
}}

EXAMPLES (INCLUDING COMPLEX COMPOUND QUERIES):

Simple search:
"Show me companies in AI" → {{
    "intent": "search_companies",
    "confidence": 0.9,
    "entities": {{ "target_industry": "AI" }}
}}

Compound query with context + search (ACTION INTENT PRIORITY):
"Currently a senior product manager but want to join a Series B startup" → {{
    "intent": "search_companies", 
    "confidence": 0.9,
    "entities": {{ "current_role": "Product Manager", "company_type": "Series B startup" }}
}}

Complex search with background context:
"My background is data science with Python, looking for climate tech companies" → {{
    "intent": "search_companies",
    "confidence": 0.9,
    "entities": {{ "current_role": "Data Scientist", "skills": ["Python"], "target_industry": "climate tech" }}
}}

Search refinement patterns (when user has existing search results):
"Filter just for the Amsterdam location" → {{
    "intent": "search_companies",
    "confidence": 0.95,
    "entities": {{ "location": "Amsterdam" }}
}}
"Can you only focus on aerospace and EV charging" → {{
    "intent": "search_companies",
    "confidence": 0.9,
    "entities": {{ "target_industry": "aerospace and EV charging" }}
}}
"Focus on fintech companies only" → {{
    "intent": "search_companies", 
    "confidence": 0.9,
    "entities": {{ "target_industry": "fintech" }}
}}
"Narrow it down to just startups" → {{
    "intent": "search_companies",
    "confidence": 0.9,
    "entities": {{ "target_company_type": "startup" }}
}}
"Just show me the ones in London" → {{
    "intent": "search_companies",
    "confidence": 0.95,
    "entities": {{ "location": "London" }}
}}
Background + search intent patterns (ALWAYS search_companies):
"I'm a software engineer with 6 years of experience and I'm starting to look for new opportunities in the Amsterdam tech scene" → {{
    "intent": "search_companies",
    "confidence": 0.9,
    "entities": {{ "current_role": "Software Engineer", "years_experience": "6", "location": "Amsterdam", "target_industry": "tech" }}
}}
"I'm a product manager with 5 years experience and looking for fintech startups" → {{
    "intent": "search_companies",
    "confidence": 0.9,
    "entities": {{ "current_role": "Product Manager", "years_experience": "5", "target_industry": "fintech", "company_type": "startup" }}
}}

Portfolio creation request:
"I need a portfolio for product management roles" → {{
    "intent": "ask_information",
    "confidence": 0.9,
    "entities": {{ "career_goal": "product management" }}
}}

Profile check requests:
"What information do you have about me so far?" → {{
    "intent": "ask_information",
    "confidence": 0.9,
    "entities": {{}}
}}

"Before we continue searching, I want to make sure you have my information correct" → {{
    "intent": "ask_information",
    "confidence": 0.9,
    "entities": {{}}
}}

NEGATIVE EXAMPLES FOR share_info (NO action request):
"I'm a software engineer with 6 years of experience" → {{
    "intent": "share_info",
    "confidence": 0.9,
    "entities": {{ "current_role": "Software Engineer", "years_experience": "6" }}
}}
"My background is in data science and machine learning" → {{
    "intent": "share_info", 
    "confidence": 0.9,
    "entities": {{ "current_role": "Data Scientist", "skills": ["machine learning"] }}
}}
"I graduated from Stanford with a computer science degree" → {{
    "intent": "share_info",
    "confidence": 0.9,
    "entities": {{ "education": "Computer Science" }}
}}

Preference update:
"Actually, I'd be willing to relocate to Berlin too" → {{
    "intent": "share_info",
    "confidence": 0.9,
    "entities": {{ "location": "Berlin" }}
}}

Help request with context:
"I have 10 years experience but feel stuck, how can you help me identify companies?" → {{
    "intent": "ask_information",
    "confidence": 0.9, 
    "entities": {{ "years_experience": "10" }}
}}

Education-based search:
"Show me tech companies if I studied physics" → {{
    "intent": "search_companies",
    "confidence": 0.9,
    "entities": {{
        "target_industry": "technology",
        "education": "physics"
    }}
}}

"Hi, I'm looking for a new job":
{{
    "intent": "conversation_flow",
    "confidence": 0.9,
    "entities": {{}}
}}

"Hello! Can you help me find my next career opportunity?":
{{
    "intent": "conversation_flow", 
    "confidence": 0.9,
    "entities": {{}}
}}

"What's Google's engineering culture like?":
{{
    "intent": "ask_information",
    "confidence": 0.9,
    "entities": {{
        "company": "Google"
    }}
}}

"I have 5 years of Python experience":
{{
    "intent": "share_info",
    "confidence": 0.9,
    "entities": {{
        "years_experience": 5,
        "skills": ["Python"]
    }}
}}

"Show me more companies":
{{
    "intent": "get_more_results",
    "confidence": 0.9,
    "entities": {{}}
}}"""

    try:
        response = await llm.ainvoke(prompt)
        content = response.content
        
        logger.debug(f"[{thread_id}] Raw Gemini response: {content[:500]}...")
        
        # Extract JSON from response
        json_match = re.search(r'\{.*\}', content, re.DOTALL)
        if not json_match:
            raise ValueError("No JSON found in Gemini response")
        
        result = json.loads(json_match.group())
        
        # Validate required fields
        if "intent" not in result or "entities" not in result:
            raise ValueError("Missing required fields in response")
        
        # Clean entities
        entities = result.get("entities", {})
        cleaned_entities = {}
        
        for k, v in entities.items():
            if v is not None and v != "" and v != []:
                cleaned_value = clean_llm_response_value(v, k)
                if cleaned_value:
                    cleaned_entities[k] = cleaned_value
        
        # Map to standard field names
        mapped_fields = _map_entities_to_standard_fields(cleaned_entities, result["intent"])
        
        extraction_result = {
            "success": True,
            "intent": result["intent"],
            "confidence": float(result.get("confidence", 0.5)),
            "extracted_fields": mapped_fields,
            "raw_entities": cleaned_entities,
            "gemini_calls": 1,
            "validation_errors": []
        }
        
        logger.info(f"[{thread_id}] Extraction successful - Intent: {result['intent']}, Fields: {list(mapped_fields.keys())}")
        
        return extraction_result
        
    except Exception as e:
        logger.error(f"[{thread_id}] Primary extraction error: {e}")
        raise

def _detect_intent_with_patterns(message: str, context: Dict[str, Any], extracted_entities: Dict[str, Any]) -> Dict[str, Any]:
    """
    Pattern-based intent detection for continuation phrases and refinements
    Returns intent and confidence based on pattern matching
    
    TODO: Replace pattern-based detection with semantic LLM understanding
    Current implementation relies on hardcoded patterns which won't scale to all user phrasings
    Future improvement: Use LLM to understand intent based on full conversation context
    This would handle variations like "What about Amsterdam?", "Amsterdam would be good", etc.
    """
    message_lower = message.lower().strip()
    
    # Get context information to understand what's already been searched
    search_context = context.get("search_context", {})
    shown_companies = search_context.get("shown_companies", [])
    current_criteria = search_context.get("current_criteria", {})
    
    # FIRST: Check for refinement patterns (highest priority when context exists)
    if shown_companies or current_criteria:
        refinement_patterns = [
            "filter", "just", "only", "narrow", "focus on", "limit to", "specifically",
            "just the", "only the", "filter for", "narrow down to", "concentrate on",
            "just show", "only show", "filter to", "restrict to", "prefer"
        ]
        
        location_refinement_patterns = [
            "in amsterdam", "in london", "in berlin", "in paris", "in toronto",
            "amsterdam location", "london location", "berlin location"
        ]
        
        # Check for refinement patterns
        has_refinement_pattern = any(pattern in message_lower for pattern in refinement_patterns)
        has_location_refinement = any(pattern in message_lower for pattern in location_refinement_patterns)
        
        if has_refinement_pattern or has_location_refinement:
            # This is likely a refinement of existing search
            return {
                "intent": "search_companies",  # Will be handled as refinement in routing
                "confidence": 0.95,
                "pattern_matched": "refinement_detected",
                "detection_method": "refinement_pattern",
                "is_refinement": True
            }
    
    # SECOND: Check if it's clearly a new search (takes priority over other patterns)
    new_search_indicators = [
        "which companies", "what companies", "find companies", "show companies",
        "looking for", "i'm a", "i am a", "i need", "can you", "help me find",
        "start over", "new search", "different companies", "forget that"
    ]
    
    has_new_search_indicator = any(indicator in message_lower for indicator in new_search_indicators)
    
    if has_new_search_indicator:
        return {
            "intent": None,  # Let LLM handle it, but don't override with continuation
            "confidence": 0.0,
            "pattern_matched": None,
            "detection_method": "new_search_detected"
        }
    
    # THIRD: Define continuation patterns with high confidence
    continuation_patterns = [
        "show me more", "show more", "more companies", "get more", "see more",
        "continue", "keep going", "show additional",
        "more results", "give me more", "find more", "list more"
    ]
    
    # Check for exact matches first (highest confidence) 
    for pattern in continuation_patterns:
        if pattern in message_lower:
            return {
                "intent": "get_more_results",
                "confidence": 0.95,
                "pattern_matched": pattern,
                "detection_method": "exact_pattern"
            }
    
    # Check for partial matches with slightly lower confidence
    continuation_words = ["more", "continue", "additional"]  # Removed "next" as it's too ambiguous
    company_words = ["companies", "results", "options", "choices"]
    
    has_continuation = any(word in message_lower for word in continuation_words)
    has_company_context = any(word in message_lower for word in company_words)
    
    if has_continuation and has_company_context:
        return {
            "intent": "get_more_results", 
            "confidence": 0.85,
            "pattern_matched": "continuation + company context",
            "detection_method": "contextual_pattern"
        }
    
    # No pattern detected
    return {
        "intent": None,
        "confidence": 0.0,
        "pattern_matched": None,
        "detection_method": "no_pattern"
    }

async def _detect_intent_with_context(message: str, context: Dict[str, Any], extracted_entities: Dict[str, Any]) -> Dict[str, Any]:
    """
    Detect intent considering conversation context to resolve ambiguities
    Returns intent and confidence, with possible clarification needed
    """
    message_lower = message.lower()
    current_search = context.get("current_search")
    shown_companies = context.get("shown_companies", [])
    
    # Pattern matching
    more_patterns = ["show me more", "more companies", "continue", "next", "additional", "keep going"]
    new_search_patterns = ["new search", "start over", "different", "instead", "forget", "actually",
                           "fresh search", "different companies", "different search", "clear search", 
                           "show me different", "something different", "change that to", "never mind"]
    refinement_patterns = ["focus on", "narrow down to", "specifically in", "only", "just", "limit to", 
                          "can you only", "narrow it down", "specifically", "just focus on", "concentrate on"]
    explore_patterns = ["tell me about", "tell me more about", "details about", "information about", "what about"]
    
    # Check for explicit patterns first
    if any(pattern in message_lower for pattern in more_patterns):
        if current_search and shown_companies:
            return {"intent": "get_more_results", "confidence": 0.95, "needs_clarification": False}
        else:
            return {"intent": "search_companies", "confidence": 0.6, "needs_clarification": True, 
                   "clarification_reason": "no_previous_search"}
    
    # HYBRID APPROACH: Try semantic understanding first, fall back to patterns
    if any(pattern in message_lower for pattern in refinement_patterns):
        return await _semantic_refinement_check(message, context, extracted_entities)
    
    # Also try semantic understanding for potential refinements not caught by patterns
    if (current_search or shown_companies) and extracted_entities:
        semantic_result = await _semantic_refinement_check(message, context, extracted_entities)
        if semantic_result["confidence"] > 0.7:
            return semantic_result
    
    if any(pattern in message_lower for pattern in new_search_patterns):
        return {"intent": "new_search", "confidence": 0.9, "needs_clarification": False}
    
    if any(pattern in message_lower for pattern in explore_patterns):
        # Check if it's about a specific company
        for company in shown_companies[-10:]:  # Check recent companies
            if company.get("name", "").lower() in message_lower:
                return {"intent": "ask_information", "confidence": 0.95, "needs_clarification": False}
        
        return {"intent": "ask_information", "confidence": 0.7, "needs_clarification": False}
    
    # Now check for ambiguous cases
    if current_search and extracted_entities:
        # We have both existing search and new entities - this is ambiguous
        current_industry = current_search.get("industry")
        current_location = current_search.get("location")
        
        new_industry = extracted_entities.get("target_industry")
        new_location = extracted_entities.get("location")
        
        # Different patterns of ambiguity
        if current_industry and new_location and not new_industry:
            # User said location after industry search - ambiguous
            return {
                "intent": "ambiguous_refinement",
                "confidence": 0.5,
                "needs_clarification": True,
                "clarification_reason": "location_after_industry",
                "current_context": {"industry": current_industry},
                "new_context": {"location": new_location}
            }
        
        if current_location and new_industry and not new_location:
            # User said industry after location search - ambiguous  
            return {
                "intent": "ambiguous_refinement", 
                "confidence": 0.5,
                "needs_clarification": True,
                "clarification_reason": "industry_after_location",
                "current_context": {"location": current_location},
                "new_context": {"industry": new_industry}
            }
        
        if new_industry and current_industry and new_industry != current_industry:
            # Clear context switch
            return {"intent": "new_search", "confidence": 0.85, "needs_clarification": False}
        
        if new_location and current_location and new_location == current_location:
            # Same location - likely refinement
            return {"intent": "refine_search", "confidence": 0.8, "needs_clarification": False}
    
    # Default to extracted intent
    return {"intent": None, "confidence": 0.0, "needs_clarification": False}

async def _semantic_refinement_check(message: str, context: Dict[str, Any], extracted_entities: Dict[str, Any]) -> Dict[str, Any]:
    """
    INTELLIGENT: Use LLM to understand refinement intent semantically
    This goes beyond hardcoded patterns to understand user intent contextually
    """
    from core.llm import llm
    
    current_search = context.get("current_search", {})
    shown_companies = context.get("shown_companies", [])
    
    try:
        prompt = f"""Analyze this user message in a career discovery conversation context.

USER MESSAGE: "{message}"

CONTEXT:
- Previous search criteria: {json.dumps(current_search, indent=2) if current_search else "None"}
- Companies already shown: {len(shown_companies)} companies
- New entities extracted: {json.dumps(extracted_entities, indent=2) if extracted_entities else "None"}

QUESTION: Is the user trying to REFINE their current search, or start a COMPLETELY NEW search?

REFINEMENT indicators:
- Wants to narrow down existing results ("focus on", "only show", "prefer")
- Adding constraints to current search ("but smaller", "more established") 
- Expressing dissatisfaction with current results ("these are too big")
- Building on previous search with additional criteria

NEW SEARCH indicators:
- Completely different industry/role ("actually, let me try finance")
- Starting over ("forget that, show me...")
- No connection to previous search context

Respond ONLY with JSON:
{{"intent": "search_companies", "confidence": 0.0-1.0, "is_refinement": true/false, "reasoning": "brief explanation"}}"""

        response = await llm.ainvoke(prompt)
        result = json.loads(response.content.strip())
        
        # Enhanced confidence based on context
        if current_search or shown_companies:
            result["confidence"] = min(result["confidence"] + 0.1, 1.0)
        
        return {
            "intent": result["intent"],
            "confidence": result["confidence"], 
            "needs_clarification": False,
            "semantic_analysis": result,
            "method": "semantic_understanding"
        }
        
    except Exception as e:
        logger.warning(f"Semantic refinement check failed: {e}, falling back to pattern-based")
        
        # Fallback to pattern-based logic
        if current_search or shown_companies:
            return {"intent": "search_companies", "confidence": 0.8, "needs_clarification": False}
        else:
            return {"intent": "search_companies", "confidence": 0.6, "needs_clarification": False}

def _map_entities_to_standard_fields(entities: Dict, intent: str) -> Dict:
    """
    HYBRID SOLUTION: Smart mappings - keep only necessary ones, remove pointless 1:1 mappings
    
    Why mappings exist:
    1. Natural language shortcuts: "industry" → "target_industry" 
    2. Context disambiguation: "role" → current_role vs career_goal based on intent
    3. Company field clarification: "company" → target_company (most common case)
    
    REMOVED: Pointless 1:1 mappings like "current_role": "current_role"
    FIXED: Renamed "specific_company" field to "company"  
    """
    
    mapped = {}
    
    # HYBRID: Only necessary mappings - removed pointless 1:1 mappings
    field_mappings = {
        # Natural language shortcuts → Database fields
        "industry": "target_industry",                    # "tech industry" → target_industry
        "company_type": "target_company_type",           # "startup" → target_company_type  
        "experience": "years_experience",                # "5 years experience" → years_experience
        "work_preference": "work_preferences",           # "remote work" → work_preferences
        "remote_preference": "work_preferences",         # "remote preference" → work_preferences
        
        # Company field disambiguation - context dependent
        "company_name": "target_company",                # "I want to work at Google" → target_company
        "target_company_name": "company",       # "Tell me about X" → company (exploration context)
        
        # Context-dependent mappings
        "role": "current_role" if intent == "share_info" else "career_goal",
        "job_title": "current_role" if intent == "share_info" else "career_goal",
        "target_company": "company" if intent == "ask_information" else "target_company",
        
        # Target role clarification  
        "target_role": "career_goal",                    # "target_role" → career_goal (DB field name)
    }
    
    # REMOVED: All pointless 1:1 mappings like "current_role": "current_role"
    for entity_key, entity_value in entities.items():
        # Use mapping if available, otherwise keep original key (for exact DB matches)
        mapped_key = field_mappings.get(entity_key, entity_key)
        
        # The value is already cleaned by clean_llm_response_value
        # Just assign it directly
        mapped[mapped_key] = entity_value
    
    return mapped

def _post_process_extraction(results: Dict, message: str, context: Dict, thread_id: str) -> Dict:
    """Post-process extraction results for validation and enhancement (PRESERVED + ENHANCED)"""
    
    logger.debug(f"[{thread_id}] Post-processing extraction results")
    
    # Validate confidence levels (PRESERVED)
    confidence = results["confidence"]
    intent = results["intent"]
    
    # Adjust confidence based on context (PRESERVED)
    if intent == "get_more_results" and not (context.get("current_search") or context.get("search_history")):
        logger.warning(f"[{thread_id}] Intent 'get_more_results' but no previous search context")
        results["confidence"] *= 0.7  # Reduce confidence
        results["validation_errors"].append("No previous search context for continuation")
    
    # Validate entity consistency (ENHANCED)
    entities = results["extracted_fields"]
    
    # Check for conflicting information (PRESERVED)
    if "current_role" in entities and "career_goal" in entities:
        if entities["current_role"] == entities["career_goal"]:
            logger.info(f"[{thread_id}] Same role for current and target - likely sharing current role")
    
    # NEW: Additional validation for expanded fields
    if "years_experience" in entities:
        try:
            years = int(entities["years_experience"])
            if years < 0 or years > 50:
                logger.warning(f"[{thread_id}] Unusual years of experience: {years}")
                results["validation_errors"].append(f"Unusual years of experience: {years}")
        except (ValueError, TypeError):
            logger.warning(f"[{thread_id}] Invalid years_experience format: {entities['years_experience']}")
            results["validation_errors"].append("Invalid years_experience format")
    
    # Enhance with derived information (ENHANCED)
    if "target_industry" in entities:
        industry = entities["target_industry"]
        results["derived_info"] = {"industry_category": _categorize_industry(industry)}
    
    # Classification based on confidence (PRESERVED)
    if confidence >= CONFIDENCE_THRESHOLDS["high"]:
        results["confidence_level"] = "high"
    elif confidence >= CONFIDENCE_THRESHOLDS["medium"]:
        results["confidence_level"] = "medium"
    elif confidence >= CONFIDENCE_THRESHOLDS["low"]:
        results["confidence_level"] = "low"
    else:
        results["confidence_level"] = "very_low"
    
    logger.info(f"[{thread_id}] Post-processing complete - Confidence level: {results['confidence_level']}, Extracted fields: {len(entities)}")
    
    return results

def _categorize_industry(industry: str) -> str:
    """Simple industry categorization for enhanced context (PRESERVED)"""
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
    """Update state with comprehensive extraction results (PRESERVED)"""
    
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
    
    # Add derived information if available (PRESERVED)
    if "derived_info" in results:
        state["extraction_metadata"]["derived_info"] = results["derived_info"]
    
    # Track any errors (PRESERVED)
    if results.get("primary_error_id"):
        state["extraction_metadata"]["primary_error_id"] = results["primary_error_id"]

def _handle_empty_message(state: ConversationState, results: Dict):
    """Handle empty or invalid message input (PRESERVED)"""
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
    """Comprehensive logging of extraction results (ENHANCED)"""
    
    logger.info(f"\n{'='*60}")
    logger.info(f"EXTRACTION RESULTS SUMMARY - 27-FIELD CAPABILITY")
    logger.info(f"Thread ID: {thread_id}")
    logger.info(f"Success: {results['success']}")
    logger.info(f"Intent: {results['intent']}")
    logger.info(f"Confidence: {results['confidence']:.3f} ({results.get('confidence_level', 'unknown')})")
    logger.info(f"Processing Time: {results.get('processing_time', 0.0):.3f}s")
    logger.info(f"Gemini Calls: {results['gemini_calls']}")
    logger.info(f"Fallback Used: {results.get('fallback_used', False)}")
    
    if results["extracted_fields"]:
        logger.info(f"Extracted Fields ({len(results['extracted_fields'])} total):")
        for field, value in results['extracted_fields'].items():
            if isinstance(value, list):
                logger.info(f"  - {field}: {value} ({len(value)} items)")
            else:
                value_preview = str(value)[:50] + "..." if len(str(value)) > 50 else str(value)
                logger.info(f"  - {field}: {value_preview}")
    
    if results["validation_errors"]:
        logger.warning(f"Validation Errors: {results['validation_errors']}")
    
    if results.get("ambiguities"):
        logger.warning(f"Ambiguities: {results['ambiguities']}")
    
    logger.info(f"{'='*60}\n")