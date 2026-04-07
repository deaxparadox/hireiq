# backend/graph/store.py
"""
LangGraph Store for cross-thread long-term memory.

Implements three memory types per LangMem best practices:
- Semantic: Facts about user (skills, preferences)
- Episodic: Past successful interactions
- Procedural: Learned behaviors and rules

This is separate from the checkpointer (short-term, thread-scoped memory)
and enables learning across conversation sessions.
"""

import asyncio
import os
import logging
from typing import Optional, Dict, Any, List
from datetime import datetime
import httpx

logger = logging.getLogger(__name__)

# Thread-safe initialization lock to prevent race conditions
# when multiple concurrent requests try to initialize the store
_init_lock = asyncio.Lock()

# Try to import LangGraph Store components
try:
    from langgraph.store.memory import InMemoryStore
    MEMORY_STORE_AVAILABLE = True
except ImportError:
    MEMORY_STORE_AVAILABLE = False
    logger.warning("InMemoryStore not available - check langgraph version")

try:
    from langgraph.store.postgres import AsyncPostgresStore
    POSTGRES_STORE_AVAILABLE = True
except ImportError:
    POSTGRES_STORE_AVAILABLE = False
    logger.info("AsyncPostgresStore not available - install langgraph-checkpoint-postgres for production")

from config.settings import settings

# Global store instance (singleton pattern like checkpointer)
_store = None


# ============================================
# NAMESPACE CONFIGURATION
# ============================================

class MemoryNamespaces:
    """
    Standard namespace patterns for memory organization.

    LangGraph Store uses tuple namespaces to organize data:
    - ("user", user_id, "semantic") - User facts
    - ("user", user_id, "episodic") - Past interactions
    - ("user", user_id, "procedural") - Learned behaviors
    """

    @staticmethod
    def semantic(user_id: str) -> tuple:
        """
        Facts about user: skills, preferences, profile data.
        Example: ("user", "abc123", "semantic")
        """
        return ("user", user_id, "semantic")

    @staticmethod
    def episodic(user_id: str) -> tuple:
        """
        Past interactions: successful searches, liked companies.
        Example: ("user", "abc123", "episodic")
        """
        return ("user", user_id, "episodic")

    @staticmethod
    def procedural(user_id: str) -> tuple:
        """
        Learned behaviors: preferred company sizes, work styles.
        Example: ("user", "abc123", "procedural")
        """
        return ("user", user_id, "procedural")

    @staticmethod
    def session(user_id: str, thread_id: str) -> tuple:
        """
        Session-specific context (rarely needed with checkpointer).
        Example: ("user", "abc123", "session", "thread_456")
        """
        return ("user", user_id, "session", thread_id)


# ============================================
# STORE CREATION
# ============================================

async def create_store() -> Optional[Any]:
    """
    Create or return existing LangGraph Store.

    Thread-safe: Uses asyncio.Lock to prevent race conditions when
    multiple concurrent requests try to initialize the store.

    Production: Uses AsyncPostgresStore connected to Supabase
    Development: Falls back to InMemoryStore

    Returns:
        Store instance or None if unavailable
    """
    global _store

    # Fast path: return existing if already created (no lock needed)
    if _store is not None:
        return _store

    # Slow path: acquire lock and initialize (only one caller can do this)
    async with _init_lock:
        # Double-check after acquiring lock (another caller might have initialized)
        if _store is not None:
            return _store

        # Try Postgres first (production)
        if POSTGRES_STORE_AVAILABLE and settings.supabase_url:
            try:
                connection_string = _get_postgres_connection_string()

                if connection_string:
                    _store = AsyncPostgresStore(connection_string)
                    logger.info("Using AsyncPostgresStore for long-term memory")
                    return _store

            except (ImportError, AttributeError, OSError, ValueError, TypeError) as e:
                # TD1-2: Avoid blind exception handling; store init failures are expected on missing deps/IO/config.
                logger.warning(f"Failed to create PostgresStore: {e}")

        # Fallback to in-memory (development)
        if MEMORY_STORE_AVAILABLE:
            _store = InMemoryStore()
            logger.info("Using InMemoryStore - long-term memory won't persist across restarts")
            return _store

        logger.warning("No store available - long-term memory disabled")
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


def get_store() -> Optional[Any]:
    """
    Get the current store instance (synchronous accessor).

    Returns None if store hasn't been created yet.
    Use create_store() for async initialization.
    """
    return _store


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
        recent_searches = await memory.get_recent_episodes(limit=5)
    """

    def __init__(self, store, user_id: str):
        self.store = store
        self.user_id = user_id
        self.ns = MemoryNamespaces

    # --- SEMANTIC MEMORY (Facts) ---

    async def store_semantic(self, key: str, value: Dict[str, Any]) -> bool:
        """
        Store a fact about the user.

        Args:
            key: Identifier for the fact (e.g., "skills", "preferences")
            value: The data to store

        Returns:
            True if stored successfully, False otherwise
        """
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
        except (httpx.HTTPError, RuntimeError, OSError, ValueError, TypeError, KeyError) as e:
            # TD1-2: Avoid blind exception handling; store operations should degrade only on expected transport/runtime/shape errors.
            logger.error(f"Failed to store semantic memory: {e}")
            return False

    async def get_semantic(self, key: str) -> Optional[Dict[str, Any]]:
        """
        Retrieve a fact about the user.

        Args:
            key: Identifier for the fact

        Returns:
            The stored value or None
        """
        if not self.store:
            return None

        try:
            namespace = self.ns.semantic(self.user_id)
            result = await self.store.aget(namespace, key)
            return result.get("value") if result else None
        except (httpx.HTTPError, RuntimeError, OSError, ValueError, TypeError, KeyError) as e:
            # TD1-2: Avoid blind exception handling; store operations should degrade only on expected transport/runtime/shape errors.
            logger.error(f"Failed to get semantic memory: {e}")
            return None

    async def get_all_semantic(self) -> Dict[str, Any]:
        """
        Get all semantic memories for user.

        Returns:
            Dict mapping keys to their values
        """
        if not self.store:
            return {}

        try:
            namespace = self.ns.semantic(self.user_id)
            items = await self.store.alist(namespace)
            return {item.key: item.value.get("value") for item in items}
        except (httpx.HTTPError, RuntimeError, OSError, ValueError, TypeError, KeyError) as e:
            # TD1-2: Avoid blind exception handling; store operations should degrade only on expected transport/runtime/shape errors.
            logger.error(f"Failed to list semantic memories: {e}")
            return {}

    # --- EPISODIC MEMORY (Past Interactions) ---

    async def store_episode(self, episode_id: str, data: Dict[str, Any]) -> bool:
        """
        Store a past interaction episode.

        Args:
            episode_id: Unique identifier for the episode
            data: Episode data (query, results, user reactions, etc.)

        Returns:
            True if stored successfully
        """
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
        except (httpx.HTTPError, RuntimeError, OSError, ValueError, TypeError, KeyError) as e:
            # TD1-2: Avoid blind exception handling; store operations should degrade only on expected transport/runtime/shape errors.
            logger.error(f"Failed to store episode: {e}")
            return False

    async def get_recent_session_summaries(self, limit: int = 3) -> List[Dict[str, Any]]:
        """
        Return recent episodic entries tagged as session_summary (newest first).

        Used at ingest to give the model short history from past threads.
        """
        if not self.store:
            return []

        try:
            namespace = self.ns.episodic(self.user_id)
            if not hasattr(self.store, "alist"):
                logger.info("Store does not support alist; returning no session summaries")
                return []
            items = await self.store.alist(namespace)
            session_rows: List[Dict[str, Any]] = []
            for item in items:
                data = (item.value or {}).get("data") or {}
                if not isinstance(data, dict):
                    continue
                if data.get("type") != "session_summary":
                    continue
                sort_ts = (item.value or {}).get("timestamp", "")
                row = dict(data)
                row["_sort_ts"] = sort_ts
                session_rows.append(row)
            session_rows.sort(key=lambda x: x.get("_sort_ts", ""), reverse=True)
            trimmed = session_rows[:limit]
            for r in trimmed:
                r.pop("_sort_ts", None)
            return trimmed
        except (httpx.HTTPError, RuntimeError, OSError, ValueError, TypeError, KeyError) as e:
            # TD1-2: Avoid blind exception handling; store operations should degrade only on expected transport/runtime/shape errors.
            logger.error(f"Failed to get session summaries: {e}")
            return []

    async def get_recent_episodes(self, limit: int = 10) -> List[Dict[str, Any]]:
        """
        Get recent interaction episodes.

        Args:
            limit: Maximum number of episodes to return

        Returns:
            List of episode data dicts, newest first
        """
        if not self.store:
            return []

        try:
            namespace = self.ns.episodic(self.user_id)
            if not hasattr(self.store, "alist"):
                logger.info("Store does not support alist; returning no recent episodes")
                return []
            items = await self.store.alist(namespace)

            # Sort by timestamp (newest first) and limit
            sorted_items = sorted(
                items,
                key=lambda x: x.value.get("timestamp", ""),
                reverse=True
            )[:limit]

            return [item.value.get("data") for item in sorted_items]
        except (httpx.HTTPError, RuntimeError, OSError, ValueError, TypeError, KeyError) as e:
            # TD1-2: Avoid blind exception handling; store operations should degrade only on expected transport/runtime/shape errors.
            logger.error(f"Failed to get episodes: {e}")
            return []

    async def search_episodes(self, query: str) -> List[Dict[str, Any]]:
        """
        Search episodes by content (if store supports it).

        Args:
            query: Search query string

        Returns:
            List of matching episode data dicts
        """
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
        except (httpx.HTTPError, RuntimeError, OSError, ValueError, TypeError, KeyError) as e:
            # TD1-2: Avoid blind exception handling; store operations should degrade only on expected transport/runtime/shape errors.
            logger.error(f"Failed to search episodes: {e}")
            return []

    # --- PROCEDURAL MEMORY (Learned Behaviors) ---

    async def store_procedure(self, key: str, rule: Dict[str, Any]) -> bool:
        """
        Store a learned behavior/rule.

        Args:
            key: Identifier for the procedure (e.g., "search_preferences")
            rule: The learned rule/behavior data

        Returns:
            True if stored successfully
        """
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
        except (httpx.HTTPError, RuntimeError, OSError, ValueError, TypeError, KeyError) as e:
            # TD1-2: Avoid blind exception handling; store operations should degrade only on expected transport/runtime/shape errors.
            logger.error(f"Failed to store procedure: {e}")
            return False

    async def get_procedures(self) -> Dict[str, Any]:
        """
        Get all learned procedures/rules.

        Returns:
            Dict mapping procedure keys to rule data
        """
        if not self.store:
            return {}

        try:
            namespace = self.ns.procedural(self.user_id)
            items = await self.store.alist(namespace)
            return {item.key: item.value.get("rule") for item in items}
        except (httpx.HTTPError, RuntimeError, OSError, ValueError, TypeError, KeyError) as e:
            # TD1-2: Avoid blind exception handling; store operations should degrade only on expected transport/runtime/shape errors.
            logger.error(f"Failed to get procedures: {e}")
            return {}

    # --- UTILITY METHODS ---

    async def clear_all(self) -> bool:
        """
        Clear all memories for user (use with caution!).

        This is useful for GDPR compliance or user data deletion requests.

        Returns:
            True if cleared successfully
        """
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
        except (httpx.HTTPError, RuntimeError, OSError, ValueError, TypeError, KeyError) as e:
            # TD1-2: Avoid blind exception handling; store operations should degrade only on expected transport/runtime/shape errors.
            logger.error(f"Failed to clear memories: {e}")
            return False

    async def get_memory_summary(self) -> Dict[str, Any]:
        """
        Get a summary of all memories for the user.

        Useful for debugging and displaying user memory status.

        Returns:
            Summary dict with counts and last updated times
        """
        if not self.store:
            return {"status": "unavailable"}

        try:
            summary = {
                "status": "available",
                "user_id": self.user_id,
                "semantic": {"count": 0, "keys": []},
                "episodic": {"count": 0, "latest": None},
                "procedural": {"count": 0, "keys": []}
            }

            # Semantic count
            semantic_items = await self.store.alist(self.ns.semantic(self.user_id))
            summary["semantic"]["count"] = len(list(semantic_items))
            summary["semantic"]["keys"] = [item.key for item in semantic_items][:10]

            # Episodic count and latest
            episodic_items = await self.store.alist(self.ns.episodic(self.user_id))
            episodic_list = list(episodic_items)
            summary["episodic"]["count"] = len(episodic_list)
            if episodic_list:
                sorted_episodes = sorted(
                    episodic_list,
                    key=lambda x: x.value.get("timestamp", ""),
                    reverse=True
                )
                summary["episodic"]["latest"] = sorted_episodes[0].value.get("timestamp")

            # Procedural count
            procedural_items = await self.store.alist(self.ns.procedural(self.user_id))
            summary["procedural"]["count"] = len(list(procedural_items))
            summary["procedural"]["keys"] = [item.key for item in procedural_items][:10]

            return summary
        except (httpx.HTTPError, RuntimeError, OSError, ValueError, TypeError, KeyError) as e:
            # TD1-2: Avoid blind exception handling; store operations should degrade only on expected transport/runtime/shape errors.
            logger.error(f"Failed to get memory summary: {e}")
            return {"status": "error", "error": str(e)}


# ============================================
# CONVENIENCE FUNCTIONS
# ============================================

async def get_user_memory(user_id: str) -> Optional[LongTermMemory]:
    """
    Get a LongTermMemory instance for a user.

    Args:
        user_id: The user's unique identifier

    Returns:
        LongTermMemory instance or None if store unavailable
    """
    store = await create_store()
    if store:
        return LongTermMemory(store, user_id)
    return None


async def store_user_preference(user_id: str, key: str, value: Any) -> bool:
    """
    Quick helper to store a user preference.

    Args:
        user_id: User identifier
        key: Preference key
        value: Preference value

    Returns:
        True if stored successfully
    """
    memory = await get_user_memory(user_id)
    if memory:
        return await memory.store_semantic(f"preference_{key}", {"value": value})
    return False


async def get_user_preference(user_id: str, key: str) -> Optional[Any]:
    """
    Quick helper to get a user preference.

    Args:
        user_id: User identifier
        key: Preference key

    Returns:
        Preference value or None
    """
    memory = await get_user_memory(user_id)
    if memory:
        result = await memory.get_semantic(f"preference_{key}")
        return result.get("value") if result else None
    return None


def _is_persistable_normalized_value(value: Any) -> bool:
    if value is None:
        return False
    if isinstance(value, str) and not value.strip():
        return False
    if isinstance(value, (list, dict)) and len(value) == 0:
        return False
    return True


async def persist_normalized_fields_semantic(
    user_id: Optional[str],
    normalized_fields: Optional[Dict[str, Any]],
) -> None:
    """Upsert canonical fields from this turn into semantic memory."""
    if not user_id or not normalized_fields:
        return
    memory = await get_user_memory(user_id)
    if not memory:
        return
    for field, value in normalized_fields.items():
        if not _is_persistable_normalized_value(value):
            continue
        key = str(field)[:200]
        try:
            await memory.store_semantic(
                key,
                {
                    "value": value,
                    "source": "conversation",
                    "updated_at": datetime.now().isoformat(),
                },
            )
        except (httpx.HTTPError, RuntimeError, OSError, ValueError, TypeError, KeyError) as e:
            # TD1-2: Avoid blind exception handling; semantic persist is best-effort.
            logger.warning(f"Semantic persist failed for {key}: {e}")


async def maybe_persist_session_summary_episode(
    user_id: Optional[str],
    thread_id: str,
    messages: List[Any],
    turn_count: int,
) -> None:
    """
    Periodically compress thread history into episodic memory for cross-session recall.

    Throttled: at least 4 messages, turn_count >= 4, and every 4th turn to limit LLM cost.
    """
    if not user_id or not thread_id or not messages:
        return
    if turn_count < 4 or turn_count % 4 != 0:
        return
    if len(messages) < 4:
        return
    memory = await get_user_memory(user_id)
    if not memory:
        return

    from langchain_core.messages import BaseMessage, HumanMessage, AIMessage

    lines: List[str] = []
    for m in messages[-24:]:
        if not isinstance(m, BaseMessage):
            continue
        content = getattr(m, "content", "") or ""
        if not str(content).strip():
            continue
        if isinstance(m, HumanMessage):
            role = "User"
        elif isinstance(m, AIMessage):
            role = "Assistant"
        else:
            role = m.__class__.__name__
        lines.append(f"{role}: {str(content)[:1200]}")

    transcript = "\n".join(lines)
    if len(transcript) < 80:
        return

    try:
        from core.llm import llm

        summary_prompt = (
            "Summarize this career advising conversation in 3-5 short bullet points.\n"
            "Focus on: what the candidate wants, what was searched or explored, "
            "decisions, and preference changes.\n\n"
            f"Conversation:\n{transcript}\n\n"
            "Bullets only, no preamble:"
        )
        result = await llm.ainvoke(summary_prompt)
        summary_text = (getattr(result, "content", None) or str(result)).strip()
        if not summary_text:
            return
        episode_id = f"session_{thread_id}_{turn_count}"
        await memory.store_episode(
            episode_id,
            {
                "type": "session_summary",
                "summary": summary_text,
                "thread_id": thread_id,
                "message_count": len(messages),
                "turn_count": turn_count,
                "timestamp": datetime.now().isoformat(),
            },
        )
        logger.info(f"Stored session summary episode {episode_id} for user {user_id[:8]}...")
    except (httpx.HTTPError, RuntimeError, OSError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; session summary persist is best-effort.
        logger.warning(f"Session summary persist skipped: {e}")


async def sync_voice_profile_to_semantic_store(
    user_id: Optional[str],
    profile_data: Dict[str, Any],
) -> None:
    """Dual-write voice onboarding profile fields to LangGraph semantic memory (Story 14)."""
    if not user_id or not profile_data:
        return
    memory = await get_user_memory(user_id)
    if not memory:
        return
    skip = {"id", "user_id", "created_at", "updated_at"}
    for key, value in profile_data.items():
        if key in skip or value is None:
            continue
        if isinstance(value, str) and not value.strip():
            continue
        if isinstance(value, (list, dict)) and len(value) == 0:
            continue
        try:
            await memory.store_semantic(
                f"voice_{key}"[:200],
                {
                    "value": value,
                    "source": "voice_session",
                    "updated_at": datetime.now().isoformat(),
                },
            )
        except (httpx.HTTPError, RuntimeError, OSError, ValueError, TypeError, KeyError) as e:
            # TD1-2: Avoid blind exception handling; voice semantic sync is best-effort.
            logger.warning(f"Voice semantic sync failed for {key}: {e}")


async def log_search_episode(
    user_id: str,
    query: str,
    results_count: int,
    filters: Dict[str, Any],
    liked_companies: List[str] = None
) -> bool:
    """
    Log a search interaction as an episodic memory.

    This is called after each search to build user history.

    Args:
        user_id: User identifier
        query: The search query
        results_count: Number of results returned
        filters: Filters used in the search
        liked_companies: Companies user expressed interest in

    Returns:
        True if logged successfully
    """
    memory = await get_user_memory(user_id)
    if memory:
        episode_id = f"search_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        return await memory.store_episode(episode_id, {
            "query": query,
            "results_count": results_count,
            "filters": filters,
            "liked_companies": liked_companies or [],
            "type": "search"
        })
    return False
