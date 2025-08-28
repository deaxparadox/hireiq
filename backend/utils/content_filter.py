# backend/utils/content_filter.py
"""
Content filtering utility for handling inappropriate language and content
Provides profanity detection and content sanitization for user inputs
"""

import re
from typing import Dict, List, Tuple, Any, Optional
import logging

logger = logging.getLogger(__name__)

# Professional inappropriate words that could appear in a career context
# This list is intentionally limited to clearly inappropriate words
PROFANITY_PATTERNS = [
    # Extreme profanity (high severity)
    r'\b(fuck|fucking|fucked|fucker)\b',
    r'\b(shit|shitty|bullshit)\b', 
    r'\b(damn|damned)\b',
    r'\b(bitch|bitches)\b',
    r'\b(ass|asses|asshole)\b',
    r'\b(hell)\b',
    r'\b(crap|crappy)\b',
    
    # Offensive slurs (highest severity)
    r'\b(retard|retarded)\b',
    r'\b(gay|faggot|fag)\b',
    
    # Sexual content (high severity)
    r'\b(sex|sexual|porn|pornography)\b',
    
    # Hateful language patterns
    r'\b(hate|hating|hatred)\s+(you|this|everything)\b',
    r'\b(kill|die|death)\s+(yourself|myself)\b',
]

# Compile regex patterns for performance
COMPILED_PATTERNS = [re.compile(pattern, re.IGNORECASE) for pattern in PROFANITY_PATTERNS]

# Severity levels for different types of inappropriate content
SEVERITY_LEVELS = {
    "low": ["damn", "hell", "crap"],
    "medium": ["ass", "shit", "bitch"], 
    "high": ["fuck", "sexual", "hate"],
    "extreme": ["kill", "die", "slur"]
}

class ContentFilterResult:
    """Result of content filtering analysis"""
    
    def __init__(self):
        self.is_appropriate = True
        self.severity_level = "none"
        self.detected_issues = []
        self.filtered_content = ""
        self.warning_message = None
        self.should_reject = False
        self.confidence = 1.0

def detect_profanity(text: str) -> ContentFilterResult:
    """
    Detect inappropriate language in user input
    
    Args:
        text: User input text to analyze
        
    Returns:
        ContentFilterResult with analysis details
    """
    result = ContentFilterResult()
    
    if not text or not isinstance(text, str):
        result.filtered_content = text or ""
        return result
    
    text_lower = text.lower()
    detected_patterns = []
    max_severity = "none"
    
    # Check against each profanity pattern
    for pattern in COMPILED_PATTERNS:
        matches = pattern.findall(text_lower)
        if matches:
            detected_patterns.extend(matches)
            
            # Determine severity
            for level, words in SEVERITY_LEVELS.items():
                if any(word in text_lower for word in words):
                    if _get_severity_rank(level) > _get_severity_rank(max_severity):
                        max_severity = level
    
    # Analyze results
    if detected_patterns:
        result.is_appropriate = False
        result.severity_level = max_severity
        result.detected_issues = list(set(detected_patterns))  # Remove duplicates
        result.confidence = min(1.0, len(detected_patterns) * 0.3)
        
        # Determine action based on severity
        if max_severity in ["high", "extreme"]:
            result.should_reject = True
            result.warning_message = _get_rejection_message(max_severity)
        else:
            result.should_reject = False
            result.warning_message = _get_warning_message(max_severity)
            result.filtered_content = _sanitize_content(text, detected_patterns)
    else:
        result.filtered_content = text
    
    return result

def is_vague_query(text: str) -> Dict[str, Any]:
    """
    Detect if a query is too vague to be useful
    
    Args:
        text: User input text to analyze
        
    Returns:
        Dictionary with vagueness analysis
    """
    if not text or not isinstance(text, str):
        return {
            "is_vague": True,
            "reason": "empty_message",
            "confidence": 1.0,
            "suggestions": ["Please tell me what kind of job or company you're looking for."]
        }
    
    text = text.strip()
    words = text.split()
    word_count = len(words)
    
    # Define vague patterns
    vague_patterns = [
        # Very generic job seeking
        r"^(i\s+want\s+a?\s*job|find\s+me\s+a?\s*job|get\s+me\s+a?\s*job)$",
        r"^(help\s+me|help)$",
        r"^(find\s+something|show\s+me\s+something)$",
        r"^(what\s+do\s+you\s+have|what\s+can\s+you\s+show\s+me)$",
        
        # Single word queries
        r"^(job|jobs|work|company|companies|help|find|show)$",
        
        # Very short generic phrases
        r"^(i\s+need\s+help|need\s+job|looking\s+for\s+work)$",
    ]
    
    text_lower = text.lower()
    matched_patterns = []
    
    for pattern in vague_patterns:
        if re.match(pattern, text_lower):
            matched_patterns.append(pattern)
    
    # Check for vague indicators
    is_vague = False
    reason = "specific_enough"
    confidence = 0.0
    
    if matched_patterns:
        is_vague = True
        reason = "vague_pattern_match"
        confidence = 0.9
    elif word_count <= 3:
        is_vague = True
        reason = "too_short" 
        confidence = 0.7
    elif word_count <= 5 and not _has_specific_entities(text):
        is_vague = True
        reason = "lacks_specifics"
        confidence = 0.6
    
    # Generate helpful suggestions
    suggestions = _generate_vague_query_suggestions(reason, text)
    
    return {
        "is_vague": is_vague,
        "reason": reason,
        "confidence": confidence,
        "word_count": word_count,
        "matched_patterns": matched_patterns,
        "suggestions": suggestions
    }

def _get_severity_rank(level: str) -> int:
    """Get numeric rank for severity level"""
    ranks = {"none": 0, "low": 1, "medium": 2, "high": 3, "extreme": 4}
    return ranks.get(level, 0)

def _get_rejection_message(severity: str) -> str:
    """Get appropriate rejection message for severity level"""
    if severity == "extreme":
        return "I cannot assist with messages containing offensive or harmful language. Please rephrase your request professionally."
    elif severity == "high": 
        return "I'd prefer to keep our conversation professional. Could you rephrase that in a more appropriate way?"
    return "Let's keep our conversation focused on your career goals. How can I help you professionally?"

def _get_warning_message(severity: str) -> str:
    """Get appropriate warning message for lower severity issues"""
    return "I've cleaned up some language in your message. Let's focus on finding great career opportunities for you!"

def _sanitize_content(text: str, detected_words: List[str]) -> str:
    """Replace inappropriate words with appropriate alternatives"""
    sanitized = text
    
    replacements = {
        "damn": "darn",
        "hell": "heck", 
        "crap": "poor quality",
        "shit": "poor",
        "shitty": "poor quality"
    }
    
    for word in detected_words:
        if word.lower() in replacements:
            sanitized = re.sub(rf'\b{re.escape(word)}\b', replacements[word.lower()], 
                             sanitized, flags=re.IGNORECASE)
    
    return sanitized

def _has_specific_entities(text: str) -> bool:
    """Check if text contains specific entities that make it less vague"""
    specific_indicators = [
        # Industry names
        r'\b(fintech|healthcare|tech|ai|software|engineering|marketing|sales|finance)\b',
        # Locations
        r'\b(london|san francisco|new york|amsterdam|berlin|paris|tokyo)\b', 
        # Company types
        r'\b(startup|scaleup|enterprise|public|private)\b',
        # Skills
        r'\b(python|javascript|react|java|aws|kubernetes|machine learning)\b',
        # Roles
        r'\b(engineer|developer|manager|director|analyst|designer)\b',
    ]
    
    text_lower = text.lower()
    return any(re.search(pattern, text_lower, re.IGNORECASE) for pattern in specific_indicators)

def _generate_vague_query_suggestions(reason: str, text: str) -> List[str]:
    """Generate helpful suggestions for vague queries"""
    base_suggestions = [
        "Try: 'Show me fintech companies in London'",
        "Try: 'Find AI startups for software engineers'", 
        "Try: 'I'm looking for healthcare companies in Amsterdam'",
        "Try: 'Show me companies that use Python and React'"
    ]
    
    if reason == "vague_pattern_match":
        return [
            "What industry interests you? (e.g., fintech, healthcare, AI)",
            "Which location would you prefer? (e.g., London, San Francisco)",
            "What type of role are you seeking? (e.g., software engineer, product manager)"
        ] + base_suggestions[:2]
    
    elif reason == "too_short":
        return [
            "Could you be more specific about what you're looking for?",
            "What kind of companies or roles interest you?"
        ] + base_suggestions[:2]
    
    elif reason == "lacks_specifics":
        return [
            "What industry or location would you like to focus on?",
            "Are there specific company types you prefer (startup, enterprise)?"
        ] + base_suggestions[:2]
    
    return base_suggestions[:3]

# Integration function for main.py
def filter_user_input(text: str) -> Dict[str, Any]:
    """
    Main function to filter and analyze user input
    
    Args:
        text: Raw user input
        
    Returns:
        Dictionary with filtering results
    """
    profanity_result = detect_profanity(text)
    vague_result = is_vague_query(text)
    
    return {
        "original_text": text,
        "filtered_text": profanity_result.filtered_content,
        "is_appropriate": profanity_result.is_appropriate,
        "profanity": {
            "detected": not profanity_result.is_appropriate,
            "severity": profanity_result.severity_level,
            "should_reject": profanity_result.should_reject,
            "warning_message": profanity_result.warning_message,
            "issues": profanity_result.detected_issues
        },
        "vagueness": {
            "is_vague": vague_result["is_vague"],
            "reason": vague_result["reason"],
            "confidence": vague_result["confidence"],
            "suggestions": vague_result["suggestions"]
        },
        "should_process": profanity_result.is_appropriate or not profanity_result.should_reject,
        "needs_clarification": vague_result["is_vague"]
    }