# backend/graph/memory.py
import os
from config.settings import settings
from typing import Optional
import logging

logger = logging.getLogger(__name__)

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

# Global checkpointer instance
_checkpointer = None
_sqlite_connection = None

async def create_async_checkpointer():
    """Create or return existing async checkpointer"""
    global _checkpointer, _sqlite_connection
    
    # Return existing if already created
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
                
            except Exception as e:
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
        # Production mode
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
                
            except Exception as e:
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
        except Exception as e:
            logger.error(f"Error closing SQLite connection: {e}")

# For backward compatibility
checkpointer = None  # Will be created async when needed