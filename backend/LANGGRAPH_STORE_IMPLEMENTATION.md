# LangGraph Store Implementation Plan

> **Created:** 2024-11-29
> **Priority:** P1 - HIGH
> **Effort:** 8-12 hours
> **Status:** Planning Complete - Ready for Implementation

---

## Executive Summary

This document outlines the implementation plan for adding LangGraph's cross-thread memory Store to the career advisor bot. This enables:
- **Long-term user memory** that persists across conversation sessions
- **Semantic/Episodic/Procedural memory separation** per best practices
- **Cross-thread knowledge sharing** for multi-session learning

---

## Current State

### What We Have
```
┌─────────────────────────────────────────────────────────────────┐
│ CURRENT MEMORY ARCHITECTURE                                      │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  ┌─────────────────────────┐    ┌─────────────────────────┐    │
│  │     CHECKPOINTER        │    │     SUPABASE            │    │
│  │  (AsyncSqliteSaver)     │    │   (user_profiles)       │    │
│  ├─────────────────────────┤    ├─────────────────────────┤    │
│  │ • Thread-scoped state   │    │ • User profile data     │    │
│  │ • Conversation history  │    │ • Stored separately     │    │
│  │ • Per-session only      │    │ • Not integrated with   │    │
│  │                         │    │   LangGraph memory      │    │
│  └─────────────────────────┘    └─────────────────────────┘    │
│                                                                  │
│  LIMITATION: No cross-thread memory, no learning across sessions │
└─────────────────────────────────────────────────────────────────┘
```

### What We Need
```
┌─────────────────────────────────────────────────────────────────┐
│ TARGET MEMORY ARCHITECTURE                                       │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  ┌─────────────────────────┐    ┌─────────────────────────┐    │
│  │     CHECKPOINTER        │    │     LANGGRAPH STORE     │    │
│  │  (AsyncSqliteSaver)     │    │   (AsyncPostgresStore)  │    │
│  ├─────────────────────────┤    ├─────────────────────────┤    │
│  │ • Thread-scoped state   │    │ • Cross-thread memory   │    │
│  │ • Conversation history  │    │ • User preferences      │    │
│  │ • Per-session context   │    │ • Learned behaviors     │    │
│  │                         │    │ • Past interactions     │    │
│  └─────────────────────────┘    └─────────────────────────┘    │
│                                        │                        │
│                    ┌───────────────────┴───────────────────┐   │
│                    │         MEMORY NAMESPACES             │   │
│                    ├───────────────────────────────────────┤   │
│                    │ (user, {user_id}, semantic)           │   │
│                    │ (user, {user_id}, episodic)           │   │
│                    │ (user, {user_id}, procedural)         │   │
│                    └───────────────────────────────────────┘   │
│                                                                  │
│  BENEFIT: Learning across sessions, personalization, memory      │
└─────────────────────────────────────────────────────────────────┘
```

---

## Implementation Phases

### Phase 1: Store Setup (2 hours)

#### 1.1 Install Dependencies

```bash
cd backend
source venv/bin/activate
pip install langgraph-checkpoint-postgres
```

Add to `requirements.txt`:
```
langgraph-checkpoint-postgres>=1.0.0
```

#### 1.2 Create Store Module

**File:** `backend/graph/store.py`

```python
# backend/graph/store.py
"""
LangGraph Store for cross-thread long-term memory.

Implements three memory types per LangMem best practices:
- Semantic: Facts about user (skills, preferences)
- Episodic: Past successful interactions
- Procedural: Learned behaviors and rules
"""

import os
import logging
from typing import Optional, Dict, Any, List
from datetime import datetime

logger = logging.getLogger(__name__)

# Try to import LangGraph Store
try:
    from langgraph.store.memory import InMemoryStore
    MEMORY_STORE_AVAILABLE = True
except ImportError:
    MEMORY_STORE_AVAILABLE = False
    logger.warning("InMemoryStore not available")

try:
    from langgraph.store.postgres import AsyncPostgresStore
    POSTGRES_STORE_AVAILABLE = True
except ImportError:
    POSTGRES_STORE_AVAILABLE = False
    logger.warning("AsyncPostgresStore not available - install langgraph-checkpoint-postgres")

from config.settings import settings

# Global store instance
_store = None


# ============================================
# NAMESPACE CONFIGURATION
# ============================================

class MemoryNamespaces:
    """Standard namespace patterns for memory organization"""

    @staticmethod
    def semantic(user_id: str) -> tuple:
        """Facts about user: skills, preferences, profile"""
        return ("user", user_id, "semantic")

    @staticmethod
    def episodic(user_id: str) -> tuple:
        """Past interactions: successful searches, liked companies"""
        return ("user", user_id, "episodic")

    @staticmethod
    def procedural(user_id: str) -> tuple:
        """Learned behaviors: preferred company sizes, work styles"""
        return ("user", user_id, "procedural")

    @staticmethod
    def session(user_id: str, thread_id: str) -> tuple:
        """Session-specific context"""
        return ("user", user_id, "session", thread_id)


# ============================================
# STORE CREATION
# ============================================

async def create_store() -> Optional[Any]:
    """
    Create or return existing LangGraph Store.

    Production: Uses AsyncPostgresStore connected to Supabase
    Development: Falls back to InMemoryStore
    """
    global _store

    if _store is not None:
        return _store

    # Try Postgres first (production)
    if POSTGRES_STORE_AVAILABLE and settings.supabase_url:
        try:
            # Construct connection string from Supabase
            # Note: Supabase provides a Postgres connection string
            connection_string = _get_postgres_connection_string()

            if connection_string:
                _store = AsyncPostgresStore(connection_string)
                logger.info("✅ Using AsyncPostgresStore for long-term memory")
                return _store

        except Exception as e:
            logger.warning(f"Failed to create PostgresStore: {e}")

    # Fallback to in-memory (development)
    if MEMORY_STORE_AVAILABLE:
        _store = InMemoryStore()
        logger.info("⚠️ Using InMemoryStore - long-term memory won't persist across restarts")
        return _store

    logger.error("❌ No store available - long-term memory disabled")
    return None


def _get_postgres_connection_string() -> Optional[str]:
    """
    Get Postgres connection string from environment.

    For Supabase, this is available in the project settings:
    Settings > Database > Connection string > URI
    """
    # Check for explicit Postgres URL
    pg_url = os.getenv("POSTGRES_URL") or os.getenv("DATABASE_URL")

    if pg_url and pg_url.startswith("postgres"):
        return pg_url

    # Could construct from Supabase credentials if needed
    # supabase_db_url = f"postgresql://postgres:{password}@{host}:5432/postgres"

    return None


# ============================================
# MEMORY OPERATIONS
# ============================================

class LongTermMemory:
    """
    High-level interface for long-term memory operations.

    Usage:
        memory = LongTermMemory(store, user_id)

        # Store semantic memory (user facts)
        await memory.store_semantic("profile", {"skills": ["Python", "React"]})

        # Store episodic memory (past interactions)
        await memory.store_episode("search_123", {
            "query": "fintech companies",
            "results_liked": ["Stripe", "Plaid"],
            "filters_used": {"remote": True}
        })

        # Retrieve memories
        preferences = await memory.get_semantic("profile")
        recent_searches = await memory.search_episodic("fintech")
    """

    def __init__(self, store, user_id: str):
        self.store = store
        self.user_id = user_id
        self.ns = MemoryNamespaces

    # --- SEMANTIC MEMORY (Facts) ---

    async def store_semantic(self, key: str, value: Dict[str, Any]) -> bool:
        """Store a fact about the user"""
        if not self.store:
            return False

        try:
            namespace = self.ns.semantic(self.user_id)
            await self.store.aput(namespace, key, {
                "value": value,
                "updated_at": datetime.now().isoformat(),
                "type": "semantic"
            })
            logger.debug(f"Stored semantic memory: {key}")
            return True
        except Exception as e:
            logger.error(f"Failed to store semantic memory: {e}")
            return False

    async def get_semantic(self, key: str) -> Optional[Dict[str, Any]]:
        """Retrieve a fact about the user"""
        if not self.store:
            return None

        try:
            namespace = self.ns.semantic(self.user_id)
            result = await self.store.aget(namespace, key)
            return result.get("value") if result else None
        except Exception as e:
            logger.error(f"Failed to get semantic memory: {e}")
            return None

    async def get_all_semantic(self) -> Dict[str, Any]:
        """Get all semantic memories for user"""
        if not self.store:
            return {}

        try:
            namespace = self.ns.semantic(self.user_id)
            items = await self.store.alist(namespace)
            return {item.key: item.value.get("value") for item in items}
        except Exception as e:
            logger.error(f"Failed to list semantic memories: {e}")
            return {}

    # --- EPISODIC MEMORY (Past Interactions) ---

    async def store_episode(self, episode_id: str, data: Dict[str, Any]) -> bool:
        """Store a past interaction episode"""
        if not self.store:
            return False

        try:
            namespace = self.ns.episodic(self.user_id)
            await self.store.aput(namespace, episode_id, {
                "data": data,
                "timestamp": datetime.now().isoformat(),
                "type": "episodic"
            })
            logger.debug(f"Stored episode: {episode_id}")
            return True
        except Exception as e:
            logger.error(f"Failed to store episode: {e}")
            return False

    async def get_recent_episodes(self, limit: int = 10) -> List[Dict[str, Any]]:
        """Get recent interaction episodes"""
        if not self.store:
            return []

        try:
            namespace = self.ns.episodic(self.user_id)
            items = await self.store.alist(namespace)

            # Sort by timestamp (newest first) and limit
            sorted_items = sorted(
                items,
                key=lambda x: x.value.get("timestamp", ""),
                reverse=True
            )[:limit]

            return [item.value.get("data") for item in sorted_items]
        except Exception as e:
            logger.error(f"Failed to get episodes: {e}")
            return []

    async def search_episodes(self, query: str) -> List[Dict[str, Any]]:
        """Search episodes by content (if store supports it)"""
        if not self.store:
            return []

        try:
            namespace = self.ns.episodic(self.user_id)
            # If store supports semantic search
            if hasattr(self.store, 'asearch'):
                items = await self.store.asearch(namespace, query=query)
                return [item.value.get("data") for item in items]
            else:
                # Fallback to listing and filtering
                items = await self.store.alist(namespace)
                # Basic keyword matching
                matches = []
                for item in items:
                    data = item.value.get("data", {})
                    if query.lower() in str(data).lower():
                        matches.append(data)
                return matches[:10]
        except Exception as e:
            logger.error(f"Failed to search episodes: {e}")
            return []

    # --- PROCEDURAL MEMORY (Learned Behaviors) ---

    async def store_procedure(self, key: str, rule: Dict[str, Any]) -> bool:
        """Store a learned behavior/rule"""
        if not self.store:
            return False

        try:
            namespace = self.ns.procedural(self.user_id)
            await self.store.aput(namespace, key, {
                "rule": rule,
                "learned_at": datetime.now().isoformat(),
                "type": "procedural"
            })
            logger.debug(f"Stored procedure: {key}")
            return True
        except Exception as e:
            logger.error(f"Failed to store procedure: {e}")
            return False

    async def get_procedures(self) -> Dict[str, Any]:
        """Get all learned procedures/rules"""
        if not self.store:
            return {}

        try:
            namespace = self.ns.procedural(self.user_id)
            items = await self.store.alist(namespace)
            return {item.key: item.value.get("rule") for item in items}
        except Exception as e:
            logger.error(f"Failed to get procedures: {e}")
            return {}

    # --- UTILITY METHODS ---

    async def clear_all(self) -> bool:
        """Clear all memories for user (use with caution!)"""
        if not self.store:
            return False

        try:
            for ns_func in [self.ns.semantic, self.ns.episodic, self.ns.procedural]:
                namespace = ns_func(self.user_id)
                items = await self.store.alist(namespace)
                for item in items:
                    await self.store.adelete(namespace, item.key)
            logger.info(f"Cleared all memories for user {self.user_id}")
            return True
        except Exception as e:
            logger.error(f"Failed to clear memories: {e}")
            return False
```

### Phase 2: Workflow Integration (3 hours)

#### 2.1 Update Workflow Compilation

**File:** `backend/graph/workflow_refactored.py`

```python
# Add to imports
from graph.store import create_store

# Update get_enhanced_workflow()
async def get_enhanced_workflow():
    """Get the compiled enhanced workflow with checkpointer AND store"""
    from graph.memory import create_async_checkpointer

    try:
        # Create checkpointer (short-term, thread-scoped)
        checkpointer = await create_async_checkpointer()

        # Create store (long-term, cross-thread)
        store = await create_store()

        # Create and compile workflow
        graph = create_enhanced_career_advisor_workflow()

        # Compile with BOTH checkpointer and store
        compiled = graph.compile(
            checkpointer=checkpointer,
            store=store  # NEW: Add store for long-term memory
        )

        logger.info("✅ Workflow compiled with checkpointer AND store")
        return compiled

    except Exception as e:
        logger.error(f"❌ Workflow compilation failed: {e}")
        raise
```

#### 2.2 Add Memory Access to Nodes

Nodes that need memory access receive `store` in their config:

```python
# Example: In context_memory.py

async def update_context_memory(state: ConversationState, config: dict) -> ConversationState:
    """Update context with long-term memory integration"""

    thread_id = state.get("thread_id", "unknown")
    user_id = state.get("user_id")

    # Get store from config (injected by LangGraph)
    store = config.get("store")

    if store and user_id:
        # Load long-term memories
        memory = LongTermMemory(store, user_id)

        # Get user preferences to influence current context
        preferences = await memory.get_all_semantic()
        procedures = await memory.get_procedures()
        recent_searches = await memory.get_recent_episodes(limit=5)

        # Merge into context
        context = state.get("conversation_context", {})
        context["long_term_preferences"] = preferences
        context["learned_behaviors"] = procedures
        context["recent_search_history"] = recent_searches

        state["conversation_context"] = context

    # ... rest of context_memory logic
```

### Phase 3: Memory Formation (3 hours)

#### 3.1 Extract Memories After Successful Interactions

**File:** `backend/graph/nodes/feedback.py` (add to existing)

```python
async def _extract_and_store_memories(state: ConversationState, store, thread_id: str):
    """
    Extract learnable patterns from successful interactions.

    Called after each turn to:
    1. Update semantic memory with new user facts
    2. Store episodic memory of successful searches
    3. Update procedural memory with learned preferences
    """
    user_id = state.get("user_id")
    if not store or not user_id:
        return

    memory = LongTermMemory(store, user_id)

    # --- SEMANTIC: Extract user facts ---
    profile = state.get("profile", {})
    if profile:
        await memory.store_semantic("profile", profile)

    # Extract preferences from normalized fields
    normalized = state.get("normalized_fields", {})
    if normalized.get("target_industry"):
        current_prefs = await memory.get_semantic("industry_preferences") or {"history": []}
        current_prefs["history"].append({
            "industry": normalized["target_industry"],
            "timestamp": datetime.now().isoformat()
        })
        # Keep last 20
        current_prefs["history"] = current_prefs["history"][-20:]
        await memory.store_semantic("industry_preferences", current_prefs)

    # --- EPISODIC: Store successful search ---
    query_results = state.get("query_results", {})
    if query_results.get("success") and query_results.get("companies"):
        episode_id = f"search_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        await memory.store_episode(episode_id, {
            "query": state.get("current_message", ""),
            "intent": state.get("extraction_metadata", {}).get("intent"),
            "normalized_fields": normalized,
            "results_count": len(query_results.get("companies", [])),
            "companies_shown": [c.get("name") for c in query_results.get("companies", [])[:5]]
        })

    # --- PROCEDURAL: Learn preferences ---
    # Example: If user consistently searches for remote companies
    enriched = state.get("enriched_results", [])
    if enriched:
        remote_count = sum(1 for c in enriched if c.get("work_arrangement") == "remote")
        if remote_count / len(enriched) > 0.7:
            await memory.store_procedure("prefers_remote", {
                "strength": 0.8,
                "evidence_count": len(enriched),
                "last_observed": datetime.now().isoformat()
            })
```

### Phase 4: Memory-Aware Search (2 hours)

#### 4.1 Use Long-Term Memory in Search

**File:** `backend/graph/nodes/search.py` (enhance existing)

```python
async def _apply_long_term_preferences(state: ConversationState, store) -> Dict[str, Any]:
    """
    Apply learned preferences from long-term memory to search.

    Returns adjustments to apply to search criteria.
    """
    user_id = state.get("user_id")
    if not store or not user_id:
        return {}

    memory = LongTermMemory(store, user_id)
    adjustments = {}

    # Get learned procedures
    procedures = await memory.get_procedures()

    # Apply remote preference
    if procedures.get("prefers_remote", {}).get("strength", 0) > 0.5:
        adjustments["boost_remote"] = True
        logger.info(f"[{state.get('thread_id')}] Applying learned remote preference")

    # Get recent successful searches for similar queries
    current_query = state.get("current_message", "")
    similar_episodes = await memory.search_episodes(current_query)

    if similar_episodes:
        # Use successful past search patterns
        adjustments["similar_searches"] = similar_episodes[:3]
        logger.info(f"[{state.get('thread_id')}] Found {len(similar_episodes)} similar past searches")

    return adjustments
```

---

## Database Schema

### Option A: Use Supabase Postgres (Recommended)

Add these tables to Supabase:

```sql
-- LangGraph Store tables (if not auto-created)

CREATE TABLE IF NOT EXISTS langgraph_memories (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    namespace TEXT[] NOT NULL,
    key TEXT NOT NULL,
    value JSONB NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    UNIQUE(namespace, key)
);

-- Index for fast namespace lookups
CREATE INDEX idx_memories_namespace ON langgraph_memories USING GIN (namespace);

-- Index for semantic search (if using vector search)
-- CREATE INDEX idx_memories_value ON langgraph_memories USING GIN (value);
```

### Option B: Use Separate SQLite (Development)

For local development, InMemoryStore works but data won't persist.

---

## Environment Variables

Add to `.env`:

```env
# For LangGraph Store (Supabase Postgres connection)
POSTGRES_URL=postgresql://postgres:[password]@[host]:5432/postgres

# Or individual components
POSTGRES_HOST=db.xxxxx.supabase.co
POSTGRES_PORT=5432
POSTGRES_USER=postgres
POSTGRES_PASSWORD=your-password
POSTGRES_DB=postgres
```

---

## Testing Plan

### Unit Tests

```python
# tests/unit/test_long_term_memory.py

import pytest
from graph.store import LongTermMemory, create_store, MemoryNamespaces

@pytest.mark.asyncio
async def test_semantic_memory():
    """Test storing and retrieving semantic memories"""
    store = await create_store()
    memory = LongTermMemory(store, "test_user")

    # Store
    await memory.store_semantic("profile", {"skills": ["Python"]})

    # Retrieve
    result = await memory.get_semantic("profile")
    assert result == {"skills": ["Python"]}

    # Cleanup
    await memory.clear_all()

@pytest.mark.asyncio
async def test_episodic_memory():
    """Test storing and retrieving episodes"""
    store = await create_store()
    memory = LongTermMemory(store, "test_user")

    # Store episodes
    await memory.store_episode("search_1", {"query": "fintech", "results": 5})
    await memory.store_episode("search_2", {"query": "healthcare", "results": 3})

    # Retrieve recent
    episodes = await memory.get_recent_episodes(limit=2)
    assert len(episodes) == 2

    # Cleanup
    await memory.clear_all()

@pytest.mark.asyncio
async def test_procedural_memory():
    """Test storing and retrieving procedures"""
    store = await create_store()
    memory = LongTermMemory(store, "test_user")

    # Store procedure
    await memory.store_procedure("prefers_remote", {"strength": 0.8})

    # Retrieve
    procedures = await memory.get_procedures()
    assert "prefers_remote" in procedures

    # Cleanup
    await memory.clear_all()
```

### Integration Tests

```python
# tests/integration/test_memory_workflow.py

@pytest.mark.asyncio
async def test_memory_persists_across_threads():
    """Test that memories persist across conversation threads"""
    workflow = await get_enhanced_workflow()
    user_id = "test_user_123"

    # Thread 1: User searches for fintech
    thread1_config = {"configurable": {"thread_id": "thread_1", "user_id": user_id}}
    result1 = await workflow.ainvoke(
        {"current_message": "show me fintech companies", "user_id": user_id},
        config=thread1_config
    )

    # Thread 2: New conversation should remember preference
    thread2_config = {"configurable": {"thread_id": "thread_2", "user_id": user_id}}
    result2 = await workflow.ainvoke(
        {"current_message": "show me more companies", "user_id": user_id},
        config=thread2_config
    )

    # Verify memory influenced second search
    # (fintech preference should be applied)
```

---

## Rollout Plan

### Week 1: Core Implementation
- [ ] Create `graph/store.py` with LongTermMemory class
- [ ] Add store to workflow compilation
- [ ] Test with InMemoryStore locally

### Week 2: Integration
- [ ] Add memory extraction to feedback node
- [ ] Add memory loading to context_memory node
- [ ] Set up Postgres connection for production

### Week 3: Enhancement
- [ ] Add memory-aware search adjustments
- [ ] Add procedural learning
- [ ] Production testing

---

## Success Metrics

1. **Memory Persistence:** User preferences survive across sessions
2. **Personalization:** Search results improve based on past interactions
3. **Performance:** Memory operations < 50ms latency
4. **Coverage:** 80%+ of authenticated users have stored memories

---

## References

- [LangGraph Store Documentation](https://docs.langchain.com/oss/python/langgraph/memory)
- [LangMem Conceptual Guide](https://langchain-ai.github.io/langmem/concepts/conceptual_guide/)
- [AsyncPostgresStore](https://blog.langchain.com/langgraph-v0-2/)
