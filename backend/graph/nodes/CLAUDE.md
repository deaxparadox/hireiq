# CLAUDE.md - Graph Nodes Module

This file provides guidance to Claude Code (claude.ai/code) when working with the graph nodes module, which contains individual LangGraph workflow nodes for conversation processing.

## Module Overview

The `backend/graph/nodes/` module contains specialized LangGraph nodes that handle different aspects of career advisor conversation processing. The system has evolved from simple intent-based routing to sophisticated contextual routing with multi-factor decision making.

## Architecture Evolution

### Previous Architecture (Intent-Only)
- Simple linear flow: extraction → routing → action
- Relied solely on intent classification from LLM
- Couldn't handle references or apply contextual filters
- Caused conversation loops and poor user experience

### Current Architecture (Contextual Routing)
- Multi-factor decision making combining intent, semantics, trajectory, and context
- Reference resolution for natural conversation flow
- Context-aware filtering without re-searching
- Trajectory analysis for intelligent action inference

## Node Categories

### Core Processing Nodes

#### `user_check.py`
- **Purpose**: Identify returning vs new users
- **Input**: User message, thread context
- **Output**: User status, greeting generation
- **Key Functions**: `check_user_status()`

#### `extraction.py` 
- **Purpose**: Extract intent and entities using Google Gemini LLM
- **Input**: Raw user message
- **Output**: Intent classification, extracted entities (27 profile fields)
- **Key Functions**: `extract_with_gemini()`
- **LLM Used**: Google Gemini 2.5 Flash-Lite

#### `normalization.py`
- **Purpose**: Normalize extracted fields using comprehensive taxonomy
- **Input**: Raw extracted entities
- **Output**: Standardized field values using international standards
- **Key Functions**: `normalize_fields()`

#### `context_memory.py`
- **Purpose**: Manage conversation state and context
- **Input**: All conversation data
- **Output**: Updated conversation context, trajectory tracking
- **Key Functions**: `update_context_memory()`

### Contextual Routing Nodes (New)

#### `semantic_parser.py`
- **Purpose**: Analyze user queries using embeddings and pattern matching
- **Input**: User message, conversation context, shown companies
- **Output**: Semantic analysis with action signals and reference detection
- **Key Functions**: `analyze_semantic_context()`
- **Technologies**: sentence-transformers, pattern matching, embedding similarity
- **Features**:
  - Detects reference patterns ("this company", "the second one")
  - Calculates semantic similarity to previous searches
  - Identifies action signals (filter, search, reference, etc.)
  - Provides confidence factors for decision making

#### `action_inference.py`
- **Purpose**: Infer optimal actions based on conversation trajectory
- **Input**: Conversation history, context state, semantic analysis
- **Output**: Action recommendations with confidence scores
- **Key Functions**: `infer_action_from_trajectory()`
- **Features**:
  - Analyzes conversation trajectory patterns
  - Multi-factor action scoring (trajectory, context, semantic, temporal)
  - Confidence-based decision making
  - Handles action progressions (search → filter → continue)

#### `reference_resolver.py`
- **Purpose**: Resolve user references to previously shown companies
- **Input**: User message, shown companies, conversation context
- **Output**: Resolved company references with confidence
- **Key Functions**: `resolve_references()`
- **Features**:
  - Positional references ("first company", "second one", "last result")
  - Demonstrative references ("this company", "that startup")
  - Semantic similarity matching for indirect references
  - Multiple resolution methods with confidence scoring

#### `hybrid_routing.py`
- **Purpose**: Multi-factor routing combining all decision inputs
- **Input**: Intent data, semantic analysis, action inference, context state
- **Output**: Routing decision with method and confidence
- **Key Functions**: `hybrid_intelligent_routing()`
- **Decision Weights**:
  - 30% Intent confidence
  - 25% Semantic analysis
  - 25% Action inference
  - 20% Context state
- **Features**:
  - Comprehensive decision audit trail
  - Route validation and adjustment
  - Fallback handling for edge cases

#### `context_filter.py`
- **Purpose**: Apply contextual filters to existing results without re-searching
- **Input**: User message, shown companies, filter criteria
- **Output**: Filtered company list, filter metadata
- **Key Functions**: `apply_context_filters()`
- **Filter Types**:
  - Location filtering
  - Company size filtering
  - Industry filtering
  - Company type filtering (startup, public, etc.)
  - Skills/technology filtering
- **Features**:
  - Pattern-based filter extraction
  - Multiple filter application
  - Filter stack management for undo/modification

### Action Execution Nodes

#### `search.py`
- **Purpose**: Execute multi-strategy company search
- **Input**: Search criteria, user profile, context
- **Output**: Company search results
- **Key Functions**: `search_companies_supabase()`

#### `post_search_context.py`
- **Purpose**: Update conversation context after search completion
- **Input**: Search results, previous context
- **Output**: Updated context with search metadata
- **Key Functions**: `update_search_context_after_search()`

#### `clarification.py`
- **Purpose**: Generate clarification requests for missing information
- **Input**: Incomplete criteria, context
- **Output**: Clarification questions
- **Key Functions**: `generate_clarification()`

#### `enrichment.py`
- **Purpose**: Enrich search results with additional context
- **Input**: Raw search results, user profile
- **Output**: Enhanced company data with match reasons
- **Key Functions**: `enrich_results()`

#### `response.py`
- **Purpose**: Generate contextual natural language responses
- **Input**: All conversation data, results, context
- **Output**: Natural language response
- **Key Functions**: `generate_contextual_response()`

#### `feedback.py`
- **Purpose**: Process conversation completion and collect metrics
- **Input**: Complete conversation state
- **Output**: Interaction feedback, metrics
- **Key Functions**: `process_feedback()`

### Legacy Nodes

#### `routing.py` (Legacy)
- **Purpose**: Traditional intent-based routing (backward compatibility)
- **Input**: Intent classification, basic context
- **Output**: Simple routing decision
- **Key Functions**: `intelligent_routing()`
- **Status**: Maintained for fallback but bypassed in new flow

## Node Development Patterns

### Standard Node Structure

```python
from graph.state import ConversationState
from core.metrics import track_node_execution
from middleware.error_handler import get_error_handler

logger = logging.getLogger(__name__)
error_handler = get_error_handler("node_name")

@track_node_execution("node_name")
async def process_node_function(state: ConversationState) -> ConversationState:
    thread_id = state.get("thread_id", "unknown")
    
    try:
        # Main processing logic
        result = await perform_processing(state)
        return result
        
    except Exception as e:
        error_id = error_handler.capture_error(
            e, 
            thread_id=thread_id,
            context={"stage": "node_name"}
        )
        
        logger.error(f"[{thread_id}] Node error: {error_id}")
        
        # Graceful fallback
        return state
```

### Contextual Node Enhancements

New contextual nodes include these additional features:

1. **Multi-Factor Analysis**: Combine multiple inputs (semantic, trajectory, context)
2. **Confidence Scoring**: Provide confidence metrics for decision quality
3. **Fallback Handling**: Graceful degradation when advanced features fail
4. **Performance Optimization**: Caching and efficient processing
5. **Comprehensive Logging**: Detailed debugging information

## Common Development Tasks

### Adding New Contextual Nodes

1. Create node file following standard structure
2. Implement multi-factor analysis if applicable
3. Add confidence scoring and fallback handling
4. Include comprehensive logging and error handling
5. Add node to workflow in `workflow_refactored.py`
6. Update routing logic if needed
7. Add tests for the new functionality

### Modifying Existing Nodes

1. Maintain backward compatibility
2. Add new features as optional enhancements
3. Update state fields appropriately
4. Preserve existing error handling
5. Update documentation and logging

### Working with State

- Always preserve and return the complete state
- Use helper functions from `state.py` for state management
- Update relevant state fields based on node purpose
- Maintain state consistency across nodes

## Integration Points

### With Core Systems
- **Embeddings**: Use `backend/core/embeddings.py` for semantic processing
- **Metrics**: Use `core.metrics` for performance tracking
- **Error Handling**: Use `middleware.error_handler` for error management

### With Workflow
- Nodes are orchestrated by `workflow_refactored.py`
- Follow execution flow and routing logic
- Maintain compatibility with LangGraph StateGraph

### With State Management
- Use `ConversationState` type for all node functions
- Follow state update patterns from `state.py`
- Maintain trajectory and context information

## Performance Considerations

- **Response Time**: Target < 500ms per node
- **Memory Usage**: Efficient state management
- **Error Recovery**: Graceful fallbacks for all nodes
- **Caching**: Use embedding cache and state optimization
- **Batch Processing**: Process multiple items efficiently when possible

## Testing Strategies

### Unit Testing
- Test individual node functions
- Mock external dependencies
- Verify state transformations
- Test error handling paths

### Integration Testing
- Test node sequences
- Verify state flow between nodes
- Test contextual routing decisions
- Validate end-to-end workflows

### Performance Testing
- Measure node execution times
- Test under load conditions
- Verify memory usage patterns
- Test caching effectiveness