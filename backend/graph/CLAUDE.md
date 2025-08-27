# CLAUDE.md - Graph Module

This file provides guidance to Claude Code (claude.ai/code) when working with the graph module, which contains the LangGraph workflow orchestration system.

## Module Overview

The `backend/graph/` module contains the core LangGraph workflow engine that processes career advisor conversations through a sophisticated multi-node pipeline. This is the brain of the application that handles conversation flow, state management, and intelligent routing.

## Key Files

### Core Workflow Files

- **`workflow_refactored.py`** - Main workflow orchestration with node execution tracking
- **`state.py`** - Conversation state management and type definitions
- **`memory.py`** - Conversation checkpointing and persistence

### Node Directory (`nodes/`)

Each file handles a specific aspect of conversation processing:

#### Core Processing Nodes
- **`user_check.py`** - Detect returning vs new users
- **`extraction.py`** - Extract intent and entities with Gemini LLM
- **`normalization.py`** - Normalize fields using schema manager
- **`context_memory.py`** - Update conversation context and state

#### Contextual Routing Nodes (New)
- **`semantic_parser.py`** - Analyze user queries using embeddings and pattern matching for contextual understanding
- **`action_inference.py`** - Trajectory-based decision making analyzing conversation history and user patterns
- **`reference_resolver.py`** - Resolve user references to shown companies ("this company", "the second one")
- **`hybrid_routing.py`** - Multi-factor routing combining intent, semantic analysis, action inference, and context state
- **`context_filter.py`** - Apply contextual filters to existing results without re-searching

#### Action Execution Nodes
- **`search.py`** - Multi-strategy company search execution
- **`post_search_context.py`** - Update context after search completion
- **`clarification.py`** - Generate clarification requests for missing info
- **`enrichment.py`** - Enrich search results with additional context
- **`response.py`** - Generate contextual natural language responses
- **`feedback.py`** - Process conversation completion and metrics

#### Legacy Nodes
- **`routing.py`** - Legacy intent-based routing (kept for backward compatibility)

## Workflow Architecture

### Execution Flow

#### New Contextual Routing Flow
```
check_user → extraction → normalization → context_memory → semantic_parser → action_inference → reference_resolver → hybrid_routing → [search|context_filter|enrichment|clarification|response_generation] → response_generation → feedback → END
```

#### Legacy Flow (Backward Compatibility)
```
check_user → extraction → normalization → context_memory → routing → [search|clarification|response_generation] → response_generation → feedback → END
```

### State Management

The workflow uses `ConversationState` which includes:

```python
{
    "thread_id": str,                    # Unique conversation identifier
    "current_message": str,              # Current user message
    "messages": List[BaseMessage],       # Conversation history
    "profile": Dict[str, Any],          # User profile data
    "conversation_context": Dict,        # Context and metadata
    "pending_profile_suggestions": List, # Profile updates awaiting approval
    "extracted_fields": Dict,           # Extracted entities from current message
    "normalized_fields": Dict,          # Normalized field values
    "query_results": Dict,              # Company search results
    "enriched_results": List,           # Enriched company data
    "response": str,                    # Generated response
    "response_type": str,               # Type of response (search, clarification, etc.)
    "next_action": str,                 # Next routing decision
    "user_id": Optional[str],           # Authenticated user ID
    "authenticated": bool               # Authentication status
}
```

## Working with Workflow Nodes

### Adding a New Node

1. **Create the node file** in `backend/graph/nodes/`
```python
# backend/graph/nodes/my_new_node.py
async def process_my_feature(state: ConversationState) -> ConversationState:
    """Process my new feature"""
    # Your processing logic here
    return state
```

2. **Add to workflow** in `workflow_refactored.py`
```python
# Import the node
from graph.nodes.my_new_node import process_my_feature

# Add wrapper function
async def my_new_node(state: ConversationState) -> ConversationState:
    thread_id = state.get("thread_id", "unknown")
    node_tracker.track_node_start("my_new_node", thread_id)
    
    try:
        result = await process_my_feature(state)
        node_tracker.track_node_end("my_new_node", True, thread_id)
        return result
    except Exception as e:
        node_tracker.track_node_end("my_new_node", False, thread_id)
        # Handle error gracefully
        return state

# Add to workflow graph
workflow.add_node("my_new_node", my_new_node)

# Add edges
workflow.add_edge("previous_node", "my_new_node")
workflow.add_edge("my_new_node", "next_node")
```

### Node Development Best Practices

1. **Always preserve state** - Return the modified state dict
2. **Add comprehensive logging** - Use logger with thread_id context
3. **Handle errors gracefully** - Provide fallback behavior
4. **Update relevant state fields** - Modify appropriate state properties
5. **Include timing information** - Use node tracker for performance monitoring

### Common Node Patterns

#### Information Extraction Node
```python
async def extract_information(state: ConversationState) -> ConversationState:
    message = state.get("current_message", "")
    
    # Extract information
    extracted_data = await llm_extraction(message)
    
    # Update state
    state["extracted_fields"] = extracted_data
    state["extraction_metadata"] = {"success": True, "confidence": 0.85}
    
    return state
```

#### Decision/Routing Node
```python
async def make_routing_decision(state: ConversationState) -> ConversationState:
    intent = state.get("extraction_metadata", {}).get("intent")
    confidence = state.get("extraction_metadata", {}).get("confidence", 0.0)
    
    # Make routing decision
    if confidence > 0.7 and intent == "search_companies":
        next_action = "search"
    else:
        next_action = "clarification"
    
    state["next_action"] = next_action
    state["routing_confidence"] = confidence
    
    return state
```

#### Data Processing Node
```python
async def process_search_results(state: ConversationState) -> ConversationState:
    raw_results = state.get("query_results", {}).get("companies", [])
    profile = state.get("profile", {})
    
    # Process and enrich results
    enriched_results = []
    for company in raw_results:
        enhanced_company = enrich_company_data(company, profile)
        enriched_results.append(enhanced_company)
    
    state["enriched_results"] = enriched_results
    
    return state
```

## Routing Logic

### Conditional Routing Functions

Routing functions determine the next node based on state:

```python
def route_after_my_node(state: ConversationState) -> Literal["option_a", "option_b"]:
    """Route based on processing results"""
    thread_id = state.get("thread_id", "unknown")
    
    # Make routing decision
    if some_condition(state):
        logger.info(f"   - Decision: ROUTE to option_a")
        return "option_a"
    else:
        logger.info(f"   - Decision: ROUTE to option_b") 
        return "option_b"
```

### Adding Conditional Edges

```python
# In create_enhanced_career_advisor_workflow()
workflow.add_conditional_edges(
    "my_node",
    route_after_my_node,
    {
        "option_a": "node_a",
        "option_b": "node_b"
    }
)
```

## State Persistence

### Checkpointing

The workflow uses AsyncSQLite checkpointing for conversation persistence:

- **Automatic**: State saved after each node execution
- **Thread-based**: Each conversation has unique thread_id
- **Resumable**: Conversations can be resumed from any point

### Working with Checkpointed State

```python
# Get current state
config = {"configurable": {"thread_id": thread_id}}
current_state = await workflow.aget_state(config)

# Update state manually
await workflow.aupdate_state(config, updated_state_dict)
```

## Debugging and Monitoring

### Node Execution Tracking

The `NodeTracker` class provides comprehensive debugging:

```python
# Start tracking
node_tracker.track_node_start("node_name", thread_id)

# End tracking
node_tracker.track_node_end("node_name", success=True, thread_id)

# Get execution summary
node_tracker.get_execution_summary(thread_id)
```

### Logging Best Practices

```python
# Node-level logging
logger.info(f"🔍 MY_NODE: Processing started")
logger.info(f"   - Thread ID: {thread_id}")
logger.info(f"   - Input data: {input_description}")

# Success logging
logger.info(f"✅ MY_NODE: Processing complete")
logger.info(f"   - Output: {output_description}")

# Error logging
logger.error(f"❌ MY_NODE FAILED: {error_description}")
```

### Debug Mode Features

Enable debug mode with `DEBUG=true` environment variable for:

- Detailed node execution logs
- Timing information for each node
- State dump at each step
- Error stack traces
- Performance metrics

## Common Development Tasks

### Modifying Profile Management

1. Update profile schema in `nodes/profile_management.py`
2. Modify pending suggestions logic
3. Update approval workflow in main API
4. Test with different user scenarios

### Adding New Search Strategies

1. Extend search logic in `nodes/search.py`
2. Add new search parameters to state
3. Update enrichment logic if needed
4. Test with various search criteria

### Enhancing Response Generation

1. Modify templates in `nodes/response.py`
2. Add new response types
3. Update routing logic to handle new types
4. Test response quality and relevance

## Error Handling Patterns

### Node-Level Error Handling

```python
async def my_processing_node(state: ConversationState) -> ConversationState:
    thread_id = state.get("thread_id", "unknown")
    
    try:
        # Main processing logic
        result = await process_data(state)
        return result
        
    except ExternalServiceError as e:
        # Handle external service failures
        logger.warning(f"External service unavailable: {e}")
        # Provide fallback behavior
        return state
        
    except ValidationError as e:
        # Handle validation failures
        logger.error(f"Data validation failed: {e}")
        # Set error state for user notification
        state["processing_error"] = str(e)
        return state
        
    except Exception as e:
        # Handle unexpected errors
        error_id = global_error_handler.capture_error(e, node_name="my_node", thread_id=thread_id)
        logger.error(f"Unexpected error: {error_id}")
        # Graceful degradation
        return state
```

## Performance Considerations

- **Node execution time**: Target < 500ms per node
- **State size management**: Keep state reasonably sized (< 1MB)
- **Database queries**: Minimize queries within nodes
- **Memory usage**: Clean up large objects after processing
- **Error recovery**: Ensure workflow can continue after failures

## Testing Workflow Components

### Unit Testing Nodes

```python
import pytest
from graph.nodes.my_node import process_my_feature
from graph.state import ConversationState

@pytest.mark.asyncio
async def test_my_node_processing():
    # Setup test state
    state = {
        "thread_id": "test-123",
        "current_message": "test message",
        # ... other required fields
    }
    
    # Execute node
    result = await process_my_feature(state)
    
    # Verify results
    assert result["processed_field"] == expected_value
```

### Integration Testing Workflow

```python
@pytest.mark.asyncio
async def test_complete_workflow():
    workflow = await get_enhanced_workflow()
    
    test_state = {
        "thread_id": "integration-test",
        "current_message": "show me fintech companies",
        "messages": [],
        "profile": {},
        "conversation_context": {}
    }
    
    config = {"configurable": {"thread_id": "integration-test"}}
    result = await workflow.ainvoke(test_state, config)
    
    assert result["response"]
    assert result["response_type"] in ["search", "clarification"]
```