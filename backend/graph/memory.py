# backend/graph/memory.py
import asyncio
import logging

import httpx
from config.settings import settings

logger = logging.getLogger(__name__)

# Thread-safe initialization lock to prevent race conditions
# when multiple concurrent requests try to initialize the checkpointer
_init_lock = asyncio.Lock()

# Import checkpointers
try:
    from langgraph.checkpoint.memory import MemorySaver
    MEMORY_AVAILABLE = True
except ImportError:
    MEMORY_AVAILABLE = False
    logger.warning("MemorySaver not available")

try:
    from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver
    import aiosqlite
    SQLITE_AVAILABLE = True
except ImportError:
    SQLITE_AVAILABLE = False
    logger.warning("AsyncSqliteSaver not available")

try:
    from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
    POSTGRES_AVAILABLE = True
except ImportError:
    POSTGRES_AVAILABLE = False
    AsyncPostgresSaver = None
    logger.warning("AsyncPostgresSaver not available (install langgraph-checkpoint-postgres)")

# Global checkpointer instance
_checkpointer = None
_sqlite_connection = None

async def create_async_checkpointer():
    """Create or return existing async checkpointer.

    Thread-safe: Uses asyncio.Lock to prevent race conditions when
    multiple concurrent requests try to initialize the checkpointer.
    """
    global _checkpointer, _sqlite_connection

    # Fast path: return existing if already created (no lock needed)
    if _checkpointer is not None:
        return _checkpointer

    # Slow path: acquire lock and initialize (only one caller can do this)
    async with _init_lock:
        # Double-check after acquiring lock (another caller might have initialized)
        if _checkpointer is not None:
            return _checkpointer

        if settings.debug:
            # Development mode
            if SQLITE_AVAILABLE:
                try:
                    # Create connection if needed
                    if _sqlite_connection is None:
                        _sqlite_connection = await aiosqlite.connect(
                            "career_advisor.db",
                            check_same_thread=False
                        )
                        # Enable WAL mode for better concurrency
                        await _sqlite_connection.execute("PRAGMA journal_mode=WAL")
                        await _sqlite_connection.execute("PRAGMA synchronous=NORMAL")

                    _checkpointer = AsyncSqliteSaver(_sqlite_connection)
                    logger.info("Using AsyncSqliteSaver for development")
                    return _checkpointer

                except (httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError, OSError) as e:
                    # TD1-2: Avoid blind exception handling; SQLite checkpointer init can fail for expected IO/shape issues.
                    logger.error(f"Failed to create AsyncSqliteSaver: {e}")
                    if MEMORY_AVAILABLE:
                        _checkpointer = MemorySaver()
                        logger.info("Fallback to MemorySaver")
                        return _checkpointer

            elif MEMORY_AVAILABLE:
                _checkpointer = MemorySaver()
                logger.info("Using MemorySaver for development")
                return _checkpointer

        else:
            # Production mode: prefer PostgreSQL when POSTGRES_CHECKPOINT_URL (or postgres DATABASE_URL) is set (Story 9)
            pg_url = settings.postgres_checkpoint_url
            if POSTGRES_AVAILABLE and pg_url:
                try:
                    cm = AsyncPostgresSaver.from_conn_string(pg_url)
                    _checkpointer = await cm.__aenter__()
                    await _checkpointer.setup()
                    logger.info("Using AsyncPostgresSaver (PostgreSQL) for production")
                    return _checkpointer
                except (httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError, OSError) as e:
                    # TD1-2: Avoid blind exception handling; Postgres checkpointer init can fail for expected transport/IO issues.
                    logger.error("PostgreSQL checkpointer failed: %s; falling back to SQLite/Memory", e)

            if SQLITE_AVAILABLE:
                try:
                    if _sqlite_connection is None:
                        _sqlite_connection = await aiosqlite.connect(
                            settings.database_url or "career_advisor.db",
                            check_same_thread=False
                        )
                        await _sqlite_connection.execute("PRAGMA journal_mode=WAL")

                    _checkpointer = AsyncSqliteSaver(_sqlite_connection)
                    logger.info("Using AsyncSqliteSaver for production")
                    return _checkpointer

                except (httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError, OSError) as e:
                    # TD1-2: Avoid blind exception handling; production checkpointer init can fail for expected IO/shape issues.
                    logger.error(f"Failed to create production checkpointer: {e}")

            if MEMORY_AVAILABLE:
                _checkpointer = MemorySaver()
                logger.warning("Using MemorySaver in production - data won't persist!")
                return _checkpointer

        raise ImportError("No checkpointer available!")

async def cleanup_checkpointer():
    """Cleanup checkpointer resources"""
    global _sqlite_connection

    if _sqlite_connection:
        try:
            await _sqlite_connection.close()
            _sqlite_connection = None
            logger.info("Closed SQLite connection")
        except (RuntimeError, ValueError, TypeError, OSError) as e:
            # TD1-2: Avoid blind exception handling; cleanup can fail for expected IO/runtime issues.
            logger.error(f"Error closing SQLite connection: {e}")


async def reset_checkpointer():
    """Reset global checkpointer state. Used by tests to ensure fresh state."""
    global _checkpointer, _sqlite_connection
    await cleanup_checkpointer()
    _checkpointer = None
    logger.info("Reset checkpointer state")


async def create_fresh_checkpointer(db_path: str = ":memory:"):
    """
    Create a fresh checkpointer instance (NOT the global singleton).

    This is used by tests to ensure each test gets its own checkpointer
    bound to the current event loop, avoiding 'bound to different event loop' errors.

    Args:
        db_path: Path to SQLite database. Use ":memory:" for in-memory DB (default)
                 or a file path for persistent storage.

    Returns:
        A fresh AsyncSqliteSaver or MemorySaver instance
    """
    if SQLITE_AVAILABLE:
        try:
            conn = await aiosqlite.connect(
                db_path,
                check_same_thread=False
            )
            # Enable WAL mode for better concurrency
            await conn.execute("PRAGMA journal_mode=WAL")
            await conn.execute("PRAGMA synchronous=NORMAL")

            checkpointer = AsyncSqliteSaver(conn)
            logger.debug(f"Created fresh AsyncSqliteSaver (db: {db_path})")
            return checkpointer

        except (httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError, OSError) as e:
            # TD1-2: Avoid blind exception handling; fresh checkpointer init can fail for expected IO/shape issues.
            logger.error(f"Failed to create fresh AsyncSqliteSaver: {e}")
            if MEMORY_AVAILABLE:
                return MemorySaver()

    if MEMORY_AVAILABLE:
        logger.debug("Created fresh MemorySaver")
        return MemorySaver()

    raise ImportError("No checkpointer available!")


# For backward compatibility
checkpointer = None  # Will be created async when needed