# Intelligent Intent Detection - Beyond Hardcoded Patterns

## Problem with Current Approach

The current system uses hardcoded patterns which are inherently brittle:

```python
refinement_patterns = ["focus on", "narrow down to", "only", "just", "limit to"]
```

**Issues:**
- ❌ Misses creative language: "let's explore", "what about", "I prefer", "switch to"
- ❌ Can't handle typos: "foucus on", "focuse on" 
- ❌ Doesn't understand context: "only" could mean refinement or exclusion
- ❌ Requires constant maintenance for new edge cases
- ❌ Language-dependent (won't work for non-English)

## Proposed Solution: Semantic Intent Detection

### 1. **Context-Aware LLM Classification**

Instead of pattern matching, use the LLM's semantic understanding:

```python
def detect_intent_semantically(message: str, context: dict) -> dict:
    """Use LLM to understand intent semantically, not pattern matching"""
    
    prompt = f"""
    Analyze this user message in the context of a career discovery conversation.
    
    USER MESSAGE: "{message}"
    
    CONVERSATION CONTEXT:
    - Previous search: {context.get('current_search', 'None')}
    - Companies shown: {len(context.get('shown_companies', []))}
    - User profile: {context.get('profile_summary', 'Unknown')}
    
    TASK: Determine the user's intent. Consider:
    1. Are they asking for MORE of the same? (get_more_results)
    2. Are they REFINING/NARROWING their search? (search_companies with refinement)
    3. Are they starting a COMPLETELY NEW search? (search_companies)
    4. Are they asking for INFO about something? (ask_information)
    5. Are they sharing PERSONAL info? (share_info)
    
    Return JSON: {{"intent": "intent_name", "confidence": 0.0-1.0, "reasoning": "why"}}
    """
    
    response = await llm.ainvoke(prompt)
    return parse_llm_response(response.content)
```

### 2. **Behavioral Pattern Learning**

Learn from successful interactions:

```python
class IntentLearningSystem:
    def __init__(self):
        self.successful_patterns = {}
        self.context_indicators = {}
    
    def learn_from_interaction(self, message: str, detected_intent: str, 
                              was_correct: bool, context: dict):
        """Learn from user feedback and successful interactions"""
        if was_correct:
            # Extract semantic features that led to correct classification
            features = self.extract_semantic_features(message, context)
            self.successful_patterns[detected_intent].append(features)
    
    def extract_semantic_features(self, message: str, context: dict) -> dict:
        """Extract semantic features beyond surface patterns"""
        return {
            "has_constraint_language": self.has_constraint_indicators(message),
            "references_previous_search": self.references_context(message, context),
            "expresses_dissatisfaction": self.has_dissatisfaction_markers(message),
            "contains_new_criteria": self.has_new_search_criteria(message),
            "tone": self.analyze_tone(message),
            "specificity": self.measure_specificity(message)
        }
```

### 3. **Multi-Signal Intent Detection**

Combine multiple signals for robust detection:

```python
class IntelligentIntentDetector:
    def __init__(self):
        self.semantic_classifier = SemanticClassifier()
        self.context_analyzer = ContextAnalyzer()
        self.behavioral_learner = BehavioralLearner()
    
    async def detect_intent(self, message: str, context: dict) -> dict:
        """Multi-signal intent detection"""
        
        # Signal 1: Semantic understanding
        semantic_result = await self.semantic_classifier.classify(message, context)
        
        # Signal 2: Context analysis
        context_signals = self.context_analyzer.analyze(message, context)
        
        # Signal 3: Learned patterns
        learned_signals = self.behavioral_learner.predict(message, context)
        
        # Signal 4: Structural indicators
        structural_signals = self.analyze_structure(message, context)
        
        # Combine signals with confidence weighting
        final_intent = self.combine_signals([
            (semantic_result, 0.4),
            (context_signals, 0.3), 
            (learned_signals, 0.2),
            (structural_signals, 0.1)
        ])
        
        return final_intent
    
    def analyze_structure(self, message: str, context: dict) -> dict:
        """Analyze message structure for intent clues"""
        return {
            "has_question_structure": message.strip().endswith('?'),
            "has_command_structure": self.is_imperative(message),
            "references_shown_items": self.references_shown_companies(message, context),
            "expresses_preference": self.has_preference_language(message),
            "indicates_continuation": self.suggests_continuation(message, context),
            "suggests_pivot": self.indicates_direction_change(message, context)
        }
```

### 4. **Context-Aware Refinement Detection**

```python
class RefinementDetector:
    def __init__(self):
        self.refinement_indicators = [
            "constraint_language",    # "only", "just", "specifically"
            "focus_language",        # "focus", "concentrate", "narrow"
            "preference_language",   # "prefer", "want", "like"
            "limitation_language",   # "limit", "restrict", "exclude"
            "specification_language" # "exactly", "precisely", "particularly"
        ]
    
    def detect_refinement_intent(self, message: str, context: dict) -> dict:
        """Detect if user wants to refine current search"""
        
        # Contextual requirements for refinement
        has_previous_search = bool(context.get('current_search'))
        has_shown_companies = len(context.get('shown_companies', [])) > 0
        
        if not (has_previous_search or has_shown_companies):
            return {"is_refinement": False, "confidence": 0.0}
        
        # Semantic analysis of refinement intent
        refinement_strength = 0.0
        detected_indicators = []
        
        for indicator_type in self.refinement_indicators:
            strength = self.detect_indicator_strength(message, indicator_type)
            if strength > 0.3:
                refinement_strength += strength
                detected_indicators.append(indicator_type)
        
        # Consider new criteria mentioned
        new_criteria = self.extract_new_criteria(message, context)
        if new_criteria:
            refinement_strength += 0.3
        
        return {
            "is_refinement": refinement_strength > 0.5,
            "confidence": min(refinement_strength, 1.0),
            "indicators": detected_indicators,
            "new_criteria": new_criteria
        }
```

## Implementation Strategy

### Phase 1: Hybrid Approach (Immediate)
Keep current patterns as fallback, add semantic classification on top:

```python
async def hybrid_intent_detection(message: str, context: dict) -> dict:
    # Try semantic classification first
    try:
        semantic_result = await semantic_classify_intent(message, context)
        if semantic_result["confidence"] > 0.7:
            return semantic_result
    except Exception as e:
        logger.warning(f"Semantic classification failed: {e}")
    
    # Fallback to pattern matching
    return pattern_based_detection(message, context)
```

### Phase 2: Full Semantic System (Long-term)
Replace patterns entirely with intelligent semantic understanding.

### Phase 3: Learning System (Advanced)
Implement behavioral learning from user interactions and feedback.

## Benefits of This Approach

1. **Handles Edge Cases Naturally**: Understands intent regardless of specific wording
2. **Language Agnostic**: Works with different phrasings and even typos
3. **Context Aware**: Considers conversation history and user state
4. **Self-Improving**: Learns from successful interactions
5. **Scalable**: No need to manually add patterns for new edge cases
6. **Robust**: Multiple signals provide redundancy and accuracy

## Example Transformations

**Before (Pattern Matching):**
```
"focus on" in message → refinement_intent
"narrow down" in message → refinement_intent
```

**After (Semantic Understanding):**
```
User: "I'd prefer to see companies that are more focused on sustainability"
System: Understands this is a refinement request despite no trigger words

User: "What about companies that do both AI and healthcare?"
System: Recognizes this as search refinement with multi-criteria

User: "These are too big, show me smaller ones"
System: Understands size constraint refinement

User: "Actually, let me try something completely different"
System: Recognizes context switch to new search
```

This approach makes the system truly intelligent and adaptive rather than pattern-dependent.