# backend/graph/nodes/enhanced_extraction.py
"""
STRUCTURAL ENHANCEMENT: Multi-Intent Detection System
Handles complex, realistic user queries with multiple intents and context sharing
Designed for scalability, robustness, and natural language understanding
"""

from graph.state import ConversationState
from core.llm import llm
from core.metrics import metrics_collector, track_node_execution
from middleware.error_handler import get_error_handler
import json
import re
import logging
from typing import Dict, Any, List, Optional, Tuple
from datetime import datetime

# Configure detailed logging
logger = logging.getLogger(__name__)
error_handler = get_error_handler("enhanced_extraction")

# Enhanced confidence thresholds
CONFIDENCE_THRESHOLDS = {
    "very_high": 0.95,
    "high": 0.85,
    "medium": 0.65,
    "low": 0.45,
    "minimum": 0.25
}

# Intent priority matrix for multi-intent scenarios
INTENT_PRIORITY_MATRIX = {
    "search_companies": {"priority": 1, "actionable": True, "requires_context": True},
    "get_more_results": {"priority": 2, "actionable": True, "requires_context": True},
    "ask_information": {"priority": 3, "actionable": True, "requires_context": False},
    "share_info": {"priority": 4, "actionable": False, "requires_context": False},
    "conversation_flow": {"priority": 5, "actionable": False, "requires_context": False}
}

class MultiIntentAnalyzer:
    """
    Structural component for analyzing multiple intents in user messages
    Handles compound queries, context sharing, and action requests
    """
    
    def __init__(self):
        self.intent_patterns = self._build_intent_patterns()
        self.context_indicators = self._build_context_indicators()
        self.action_indicators = self._build_action_indicators()
    
    def _build_intent_patterns(self) -> Dict[str, List[str]]:
        """Build comprehensive intent detection patterns"""
        return {
            "search_companies": [
                # Direct search requests
                "show me", "find me", "list", "search for", "looking for",
                "want to find", "need to find", "help me find",
                # Company-specific patterns
                "companies in", "companies that", "opportunities in",
                "jobs in", "roles in", "positions in",
                # Intent with context patterns
                "want to join", "interested in", "looking to move",
                "transition to", "switch to"
            ],
            "get_more_results": [
                "more companies", "additional", "show me more", "other options",
                "what else", "more choices", "different companies",
                "similar companies", "other opportunities"
            ],
            "ask_information": [
                # Direct questions
                "what is", "what does", "what are", "how do", "how can",
                "can you explain", "tell me about", "help me understand",
                # Portfolio requests
                "create a portfolio", "generate a portfolio", "help me create",
                "make a portfolio", "build a portfolio",
                # Profile requests  
                "show my profile", "what do you know", "what information",
                "how complete", "what's missing"
            ],
            "share_info": [
                # Personal information sharing
                "i am", "i'm a", "my background", "i have", "i work",
                "i graduated", "my experience", "i've been", "currently",
                # Skills and qualifications
                "my skills", "i know", "certified in", "fluent in",
                "expertise in", "specialized in"
            ],
            "conversation_flow": [
                # Greetings
                "hi", "hello", "hey", "good morning", "good afternoon",
                # Thanks and acknowledgments
                "thanks", "thank you", "appreciate", "helpful",
                # Corrections and clarifications
                "actually", "i meant", "correction", "sorry",
                # Conversation management
                "let's start", "that's all", "goodbye", "bye"
            ]
        }
    
    def _build_context_indicators(self) -> List[str]:
        """Indicators that user is providing context (not requesting action)"""
        return [
            "my background", "i graduated", "i have experience", "currently working",
            "i've been", "my career", "i started as", "my expertise",
            "i'm fluent in", "certified in", "my skills include"
        ]
    
    def _build_action_indicators(self) -> List[str]:
        """Indicators that user is requesting action"""
        return [
            "show me", "find me", "help me", "can you", "could you",
            "i want", "i need", "looking for", "search for",
            "create", "generate", "build", "make"
        ]
    
    def analyze_message_structure(self, message: str) -> Dict[str, Any]:
        """
        Analyze the structural components of a user message
        Identifies context sharing vs action requests
        """
        message_lower = message.lower()
        
        # Detect compound query structure
        has_context = any(indicator in message_lower for indicator in self.context_indicators)
        has_action = any(indicator in message_lower for indicator in self.action_indicators)
        
        # Analyze sentence structure
        sentences = [s.strip() for s in re.split(r'[.!?]+', message) if s.strip()]
        
        # Identify transitions and connectors
        transition_words = ["but", "and", "so", "because", "since", "now", "however"]
        has_transitions = any(word in message_lower for word in transition_words)
        
        return {
            "compound_query": has_context and has_action,
            "context_sharing": has_context,
            "action_request": has_action,
            "sentence_count": len(sentences),
            "has_transitions": has_transitions,
            "message_length": len(message),
            "complexity_score": self._calculate_complexity_score(message, sentences, has_transitions)
        }
    
    def _calculate_complexity_score(self, message: str, sentences: List[str], has_transitions: bool) -> float:
        """Calculate message complexity score (0.0 - 1.0)"""
        score = 0.0
        
        # Length factor
        if len(message) > 100:
            score += 0.2
        if len(message) > 200:
            score += 0.2
        
        # Multiple sentences
        if len(sentences) > 1:
            score += 0.2
        if len(sentences) > 2:
            score += 0.1
        
        # Transitions and conjunctions
        if has_transitions:
            score += 0.2
        
        # Professional language patterns
        professional_indicators = ["experience", "background", "currently", "previous", "expertise"]
        professional_count = sum(1 for indicator in professional_indicators if indicator in message.lower())
        score += min(0.3, professional_count * 0.1)
        
        return min(1.0, score)
    
    def detect_multiple_intents(self, message: str, structure: Dict[str, Any]) -> Dict[str, Any]:
        """
        Detect all intents present in a message with confidence scores
        Returns multiple intents with priority ranking
        """
        message_lower = message.lower()
        detected_intents = {}
        
        # Enhanced pattern matching with better confidence scoring
        for intent, patterns in self.intent_patterns.items():
            confidence = 0.0
            matching_patterns = []
            
            for pattern in patterns:
                if pattern in message_lower:
                    # Enhanced confidence based on pattern specificity and length
                    base_confidence = 0.6  # Higher base confidence
                    pattern_bonus = len(pattern.split()) * 0.1  # Pattern specificity bonus
                    confidence = max(confidence, base_confidence + pattern_bonus)
                    matching_patterns.append(pattern)
            
            # Enhanced structural bonuses
            if intent == "search_companies":
                if structure["action_request"]:
                    confidence += 0.3
                if any(word in message_lower for word in ["companies", "jobs", "opportunities", "find", "show"]):
                    confidence += 0.15
                    
            elif intent == "share_info":
                if structure["context_sharing"]:
                    confidence += 0.3
                if any(word in message_lower for word in ["i am", "my", "i have", "currently", "background"]):
                    confidence += 0.15
                    
            elif intent == "ask_information":
                if "?" in message:
                    confidence += 0.25
                if any(word in message_lower for word in ["what", "how", "can you", "help me", "create", "generate"]):
                    confidence += 0.2
                    
            elif intent == "get_more_results":
                if any(word in message_lower for word in ["more", "additional", "other", "different"]):
                    confidence += 0.25
                    
            elif intent == "conversation_flow":
                if any(word in message_lower for word in ["hi", "hello", "thanks", "thank you", "actually"]):
                    confidence += 0.3
            
            # Normalize confidence to 0-1 range but ensure reasonable minimums
            confidence = min(1.0, confidence)
            
            # Lower threshold for detection but boost reasonable matches
            if confidence > 0.25:  # Lower threshold
                detected_intents[intent] = {
                    "confidence": confidence,
                    "matching_patterns": matching_patterns,
                    "priority": INTENT_PRIORITY_MATRIX[intent]["priority"]
                }
        
        return detected_intents
    
    def determine_primary_intent(self, detected_intents: Dict[str, Any], structure: Dict[str, Any]) -> Tuple[str, Dict[str, Any]]:
        """
        Determine primary intent from multiple detected intents
        Uses priority matrix and structural analysis
        """
        if not detected_intents:
            return "unclear", {"confidence": 0.3, "reasoning": "No clear intent detected"}
        
        # For compound queries, prioritize actionable intents
        if structure["compound_query"]:
            # Filter actionable intents
            actionable_intents = {
                intent: data for intent, data in detected_intents.items()
                if INTENT_PRIORITY_MATRIX[intent]["actionable"]
            }
            
            if actionable_intents:
                # Choose highest confidence actionable intent
                primary_intent = max(actionable_intents.keys(), 
                                   key=lambda x: actionable_intents[x]["confidence"])
                return primary_intent, {
                    "confidence": detected_intents[primary_intent]["confidence"],
                    "reasoning": f"Actionable intent in compound query: {primary_intent}",
                    "compound_query": True
                }
        
        # For simple queries, choose highest confidence
        primary_intent = max(detected_intents.keys(), 
                           key=lambda x: detected_intents[x]["confidence"])
        
        return primary_intent, {
            "confidence": detected_intents[primary_intent]["confidence"],
            "reasoning": f"Highest confidence intent: {primary_intent}",
            "compound_query": structure["compound_query"]
        }

@track_node_execution("enhanced_extraction")
async def enhanced_extract_with_gemini(state: ConversationState) -> ConversationState:
    """
    STRUCTURAL ENHANCEMENT: Multi-intent detection with context-aware classification
    Handles complex, realistic user queries with robustness and scalability
    """
    thread_id = state.get("thread_id", "unknown")
    message = state.get("current_message", "")
    context = state.get("conversation_context", {})
    profile = state.get("profile", {})
    messages = state.get("messages", [])
    
    logger.info(f"\n{'='*90}")
    logger.info(f"ENHANCED EXTRACTION - MULTI-INTENT DETECTION SYSTEM")
    logger.info(f"Thread ID: {thread_id}")
    logger.info(f"Message: \"{message[:100]}{'...' if len(message) > 100 else ''}\"")
    logger.info(f"{'='*90}")
    
    start_time = datetime.now()
    
    try:
        # Initialize multi-intent analyzer
        analyzer = MultiIntentAnalyzer()
        
        # Phase 1: Analyze message structure
        structure = analyzer.analyze_message_structure(message)
        logger.info(f"[{thread_id}] Message structure analysis:")
        logger.info(f"   - Compound query: {structure['compound_query']}")
        logger.info(f"   - Context sharing: {structure['context_sharing']}")
        logger.info(f"   - Action request: {structure['action_request']}")
        logger.info(f"   - Complexity score: {structure['complexity_score']:.2f}")
        
        # Phase 2: Detect multiple intents
        detected_intents = analyzer.detect_multiple_intents(message, structure)
        logger.info(f"[{thread_id}] Detected intents: {list(detected_intents.keys())}")
        
        # Phase 3: Determine primary intent
        primary_intent, intent_metadata = analyzer.determine_primary_intent(detected_intents, structure)
        
        # Phase 4: Enhanced Gemini extraction for field data
        extraction_context = _build_enhanced_extraction_context(messages, profile, context)
        gemini_results = await _perform_enhanced_gemini_extraction(
            message, extraction_context, primary_intent, detected_intents, thread_id
        )
        
        # Phase 5: Compile comprehensive extraction results
        extraction_results = {
            "success": True,
            "intent": primary_intent,
            "confidence": intent_metadata["confidence"],
            "reasoning": intent_metadata["reasoning"],
            
            # Multi-intent analysis
            "detected_intents": detected_intents,
            "supporting_intents": [intent for intent in detected_intents.keys() if intent != primary_intent],
            "intent_analysis": structure,
            
            # Field extraction
            "extracted_fields": gemini_results.get("extracted_fields", {}),
            "raw_entities": gemini_results.get("raw_entities", {}),
            
            # Enhanced metadata
            "extraction_method": "enhanced_multi_intent",
            "gemini_calls": 1,
            "processing_time": (datetime.now() - start_time).total_seconds(),
            "complexity_score": structure["complexity_score"],
            "validation_errors": [],
            "ambiguities": gemini_results.get("ambiguities", [])
        }
        
        # Update state
        state["extraction_metadata"] = extraction_results
        state["extracted_fields"] = extraction_results["extracted_fields"]
        
        # Log comprehensive results
        _log_enhanced_extraction_results(extraction_results, thread_id)
        
        return state
        
    except Exception as e:
        error_id = error_handler.capture_error(
            e, 
            thread_id=thread_id,
            context={"stage": "enhanced_extraction", "message_preview": message[:100]}
        )
        
        logger.error(f"[{thread_id}] Enhanced extraction failed: {error_id}")
        
        # Graceful fallback
        state["extraction_metadata"] = {
            "success": False,
            "intent": "unclear",
            "confidence": 0.2,
            "extracted_fields": {},
            "error_id": error_id,
            "fallback_used": True
        }
        
        return state

def _build_enhanced_extraction_context(messages: List, profile: Dict, context: Dict) -> str:
    """Build enhanced context for Gemini extraction"""
    context_parts = []
    
    # Conversation history with more context
    if messages:
        context_parts.append("CONVERSATION HISTORY:")
        recent_messages = messages[-8:]  # More context for complex queries
        for i, msg in enumerate(recent_messages):
            role = "User" if hasattr(msg, '__class__') and 'Human' in msg.__class__.__name__ else "Assistant"
            content = getattr(msg, 'content', str(msg))[:200]  # Longer excerpts
            context_parts.append(f"  {role}: {content}")
    
    # Enhanced user profile
    if profile:
        context_parts.append(f"\nUSER PROFILE:")
        for key, value in profile.items():
            if value:
                context_parts.append(f"  {key}: {value}")
    
    # Search and conversation context
    current_search = context.get("current_search")
    if current_search:
        context_parts.append(f"\nCURRENT SEARCH CONTEXT:")
        context_parts.append(f"  {json.dumps(current_search, indent=2)}")
    
    shown_companies = context.get("shown_companies", [])
    if shown_companies:
        context_parts.append(f"\nPREVIOUSLY SHOWN: {len(shown_companies)} companies")
    
    phase = context.get("conversation_phase", "unknown")
    turn_count = context.get("turn_count", 0)
    context_parts.append(f"\nCONVERSATION STATUS:")
    context_parts.append(f"  Phase: {phase}")
    context_parts.append(f"  Turn: {turn_count + 1}")
    
    return "\n".join(context_parts)

async def _perform_enhanced_gemini_extraction(
    message: str, 
    context: str, 
    primary_intent: str, 
    detected_intents: Dict[str, Any], 
    thread_id: str
) -> Dict[str, Any]:
    """
    Enhanced Gemini extraction with multi-intent awareness
    Tailored prompts based on detected intent patterns
    """
    
    logger.info(f"[{thread_id}] Performing enhanced Gemini extraction")
    
    # Build simplified, reliable prompt focusing on accuracy
    prompt = f"""Extract career information from this user message. Be accurate and confident.

USER MESSAGE: "{message}"

Extract relevant information and return ONLY a JSON object:

{{
  "extracted_fields": {{
    "target_industry": "industry they want to work in (e.g., 'technology', 'fintech', 'climate tech') or null",
    "location": "location they want to work in (e.g., 'Amsterdam', 'Berlin', 'remote') or null", 
    "current_role": "their current/recent job title (e.g., 'Product Manager', 'Data Scientist') or null",
    "years_experience": "years of experience mentioned (number only) or null",
    "skills": ["list", "of", "skills", "mentioned"] or [],
    "education": "educational background mentioned (e.g., 'Computer Science', 'MBA') or null",
    "company_type": "type of company they want (e.g., 'startup', 'Series B', 'enterprise') or null",
    "work_preferences": "work style preferences (e.g., 'remote', 'hybrid', 'work-life balance') or null",
    "career_goal": "career goal or transition mentioned (e.g., 'become PM', 'join startup') or null",
    "specific_company": "specific company name mentioned or null"
  }},
  "extraction_confidence": 0.8
}}

EXAMPLES:
- "I'm a PM looking for fintech startups" → {{"current_role": "Product Manager", "target_industry": "fintech", "company_type": "startup"}}
- "5 years experience in data science, want climate tech companies" → {{"years_experience": "5", "current_role": "Data Scientist", "target_industry": "climate tech"}}
- "Can you create a portfolio?" → {{}} (no career info to extract)

Return ONLY valid JSON, no explanation."""
    
    try:
        logger.info(f"🤖 Enhanced-LLM call starting...")
        response = await llm.ainvoke(prompt)
        logger.info(f"✅ Enhanced-LLM completed in {(datetime.now() - datetime.now()).total_seconds():.2f}s")
        
        # Parse JSON response
        response_text = response.content.strip()
        if response_text.startswith("```json"):
            response_text = response_text.replace("```json", "").replace("```", "").strip()
        
        extracted_data = json.loads(response_text)
        
        # Clean and validate extracted fields
        cleaned_fields = {}
        for field, value in extracted_data.get("extracted_fields", {}).items():
            if value and value != "null" and value != "extracted or null":
                cleaned_fields[field] = value
        
        return {
            "extracted_fields": cleaned_fields,
            "raw_entities": extracted_data.get("raw_entities", {}),
            "ambiguities": extracted_data.get("ambiguities", []),
            "extraction_confidence": extracted_data.get("extraction_confidence", 0.8)
        }
        
    except json.JSONDecodeError as e:
        logger.error(f"[{thread_id}] JSON parsing failed: {e}")
        return {"extracted_fields": {}, "raw_entities": {}, "ambiguities": ["JSON parsing failed"]}
    except Exception as e:
        logger.error(f"[{thread_id}] Gemini extraction failed: {e}")
        return {"extracted_fields": {}, "raw_entities": {}, "ambiguities": ["Extraction failed"]}

def _log_enhanced_extraction_results(results: Dict[str, Any], thread_id: str):
    """Log comprehensive extraction results"""
    
    logger.info(f"\n{'='*80}")
    logger.info(f"ENHANCED EXTRACTION RESULTS")
    logger.info(f"Thread ID: {thread_id}")
    logger.info(f"{'='*80}")
    
    logger.info(f"PRIMARY INTENT: {results['intent']} (confidence: {results['confidence']:.3f})")
    logger.info(f"REASONING: {results['reasoning']}")
    
    if results.get("supporting_intents"):
        logger.info(f"SUPPORTING INTENTS: {results['supporting_intents']}")
    
    logger.info(f"ANALYSIS:")
    analysis = results.get("intent_analysis", {})
    logger.info(f"  - Compound Query: {analysis.get('compound_query', False)}")
    logger.info(f"  - Context Sharing: {analysis.get('context_sharing', False)}")
    logger.info(f"  - Action Request: {analysis.get('action_request', False)}")
    logger.info(f"  - Complexity Score: {results.get('complexity_score', 0):.2f}")
    
    extracted = results.get("extracted_fields", {})
    if extracted:
        logger.info(f"EXTRACTED FIELDS: {list(extracted.keys())}")
        for field, value in extracted.items():
            logger.info(f"  - {field}: {value}")
    
    logger.info(f"PROCESSING TIME: {results.get('processing_time', 0):.3f}s")
    logger.info(f"{'='*80}\n")