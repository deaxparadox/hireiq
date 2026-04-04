"""
Extract implicit career preferences from user messages.

Hooks into the existing extraction_llm.py pass in extract_and_normalize node.
Same LLM call — adds preference extraction to the existing structured output schema.

Usage:
    from services.conversation.preference_extractor import extract_preferences
    preferences = await extract_preferences(user_message, conversation_context)

Created in M0b Sprint CI-1.
"""

import logging
from typing import List, Dict, Any, Optional

from core.llm import structured_llm

logger = logging.getLogger(__name__)


async def extract_preferences(
    user_message: str,
    conversation_context: Dict[str, Any],
    existing_profile: Dict[str, Any] = None,
) -> List[Dict[str, Any]]:
    """
    Extract implicit preferences from a user message.

    Returns list of preference dicts:
        {
            "preference_type": "exclusion" | "salary_floor" | "work_arrangement" | "location_preference" | "company_reaction",
            "category": str | None,
            "value": str,
            "sentiment": str | None,
            "reason": str | None,
            "confidence": float
        }

    Returns empty list if no preferences detected (most messages).

    Args:
        user_message: The user's message to analyze
        conversation_context: Current conversation context
        existing_profile: Optional user profile for context

    Returns:
        List of extracted preferences (empty if none found)
    """
    if not user_message or len(user_message.strip()) < 10:
        return []

    # Only run extraction on messages that look like they contain preferences
    preference_signals = [
        "don't want", "not interested", "prefer", "only", "avoid",
        "at least", "minimum", "no more than", "salary", "remote",
        "onsite", "hybrid", "not willing", "like this company",
        "not a good fit", "love", "hate", "reject", "exclude",
        "dealbreaker", "deal breaker", "must have", "no startups",
        "no consulting", "no banks", "not looking for", "stay away",
        "won't consider", "refuse", "absolutely not", "never",
    ]
    message_lower = user_message.lower()
    if not any(signal in message_lower for signal in preference_signals):
        return []

    prompt = f"""Analyze this message for implicit career preferences.
Only extract CLEAR preferences — do not infer or guess.

Message: "{user_message}"

Previous context: {conversation_context.get("summary", "No prior context")}

Extract any of these preference types:
- exclusion: industries, company types, or roles the user wants to avoid
- salary_floor: minimum salary mentioned
- work_arrangement: remote/hybrid/onsite preference
- location_preference: specific location requirements
- company_reaction: positive or negative reaction to a specific company

Return empty array if no clear preferences found.

Examples:
- "I don't want to work at banks" → [{{"preference_type": "exclusion", "category": "industry", "value": "banks", "confidence": 0.9}}]
- "salary should be above 80k" → [{{"preference_type": "salary_floor", "value": "80000", "confidence": 0.95}}]
- "only remote jobs please" → [{{"preference_type": "work_arrangement", "value": "remote", "confidence": 0.95}}]
- "not interested in Company X because of culture" → [{{"preference_type": "company_reaction", "value": "Company X", "sentiment": "negative", "reason": "culture fit concerns", "confidence": 0.85}}]
"""

    try:
        result = await structured_llm(
            prompt=prompt,
            response_schema={
                "type": "object",
                "properties": {
                    "preferences": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "preference_type": {"type": "string"},
                                "category": {"type": "string"},
                                "value": {"type": "string"},
                                "sentiment": {"type": "string"},
                                "reason": {"type": "string"},
                                "confidence": {"type": "number"},
                            },
                            "required": ["preference_type", "value"],
                        },
                    }
                },
                "required": ["preferences"],
            },
        )
        preferences = result.get("preferences", [])
        if preferences:
            logger.info(f"Extracted {len(preferences)} preference(s): {[p.get('preference_type') for p in preferences]}")
        return preferences
    except Exception as e:
        logger.warning(f"Preference extraction failed: {e}")
        return []
