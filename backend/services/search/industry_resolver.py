"""
SC-18: Auto-resolve unknown LinkedIn industry strings to ontology keys.

Resolution layers (in priority order):
  1. Static dict (LINKEDIN_TO_INDUSTRY_KEY) — already in ontology_translator.py
  2. DB-backed industry_mappings table (this module) — persistent cache
  3. Fuzzy match against all known strings — auto-learn new mappings
  4-6. Existing fallbacks in ontology_translator.py
  7. Log to unmapped_industries for review

Usage:
    from services.search.industry_resolver import get_industry_resolver
    
    # At app startup
    resolver = get_industry_resolver()
    resolver.load_from_db(supabase_client)
    
    # During search
    key = resolver.resolve("Blockchain Services")  # -> "information" (fuzzy)
    
    # If all resolution fails
    resolver.log_unmapped("Unknown Industry Name")
"""

import logging
from typing import Dict, Optional, Set
from difflib import SequenceMatcher
from threading import Lock

logger = logging.getLogger(__name__)

# Fuzzy match threshold (0.0-1.0)
# 0.70 = balanced (catches most valid matches, few false positives)
FUZZY_THRESHOLD = 0.70


class IndustryResolver:
    """
    Self-healing industry string resolver.
    
    Loads DB mappings into memory at startup for O(1) lookups.
    Falls back to fuzzy matching for unknown strings.
    Persists successful fuzzy matches to DB for future instant lookups.
    Logs unresolvable strings to unmapped_industries table for review.
    """
    
    def __init__(self):
        """Initialize resolver with empty caches."""
        self._db_mappings: Dict[str, str] = {}  # linkedin_string -> ontology_key
        self._unmapped_logged: Set[str] = set()  # In-memory dedup for unmapped logs
        self._lock = Lock()  # Thread-safe access to caches
        logger.info("IndustryResolver initialized (DB mappings will be loaded at startup)")
    
    async def load_from_db(self, supabase_client) -> int:
        """
        Load all industry_mappings from DB into memory.

        Called once at app startup. Enables O(1) lookups for known mappings.

        Args:
            supabase_client: Initialized Supabase client

        Returns:
            Number of mappings loaded
        """
        try:
            result = await supabase_client.table("industry_mappings").select(
                "linkedin_string, ontology_key"
            ).execute()
            
            mappings = result.data or []
            
            with self._lock:
                self._db_mappings = {
                    row["linkedin_string"]: row["ontology_key"]
                    for row in mappings
                }
            
            logger.info(
                "IndustryResolver: Loaded %d industry mappings from DB into memory",
                len(mappings)
            )
            return len(mappings)
            
        except Exception:
            logger.warning(
                "IndustryResolver: Failed to load DB mappings. "
                "Continuing with empty cache (will use fuzzy matching only).",
                exc_info=True,
            )
            return 0
    
    def resolve(self, linkedin_string: str) -> Optional[str]:
        """
        Resolve LinkedIn industry string to ontology key.
        
        Resolution flow:
          1. Check DB-backed cache (instant, O(1))
          2. Fuzzy match against all known strings (edit distance + token overlap)
          3. If fuzzy match succeeds (score >= 0.70), persist to DB and return
          4. Return None (caller will log to unmapped_industries)
        
        Args:
            linkedin_string: Industry string from companies.industry column
            
        Returns:
            Ontology key (e.g. "information") or None if unresolvable
        """
        if not linkedin_string or not linkedin_string.strip():
            return None
        
        s = linkedin_string.strip()
        
        # Layer 1: DB-backed mapping (loaded at startup)
        with self._lock:
            db_hit = self._db_mappings.get(s)
        if db_hit:
            logger.debug("IndustryResolver: DB cache hit for '%s' -> '%s'", s, db_hit)
            return db_hit
        
        # Layer 2: Fuzzy match against known strings
        best_key = self._fuzzy_resolve(s)
        if best_key:
            # Persist successful match to DB for future instant lookups — fire-and-forget coroutine
            import asyncio
            try:
                loop = asyncio.get_event_loop()
                if loop.is_running():
                    asyncio.ensure_future(self._persist_mapping(s, best_key))
                else:
                    loop.run_until_complete(self._persist_mapping(s, best_key))
            except Exception:
                pass
            return best_key
        
        # Layer 3: Return None (caller will use existing fallbacks or log unmapped)
        return None
    
    async def log_unmapped(self, linkedin_string: str, supabase_client=None):
        """
        Log an unresolved string to unmapped_industries table for review.
        
        Uses UPSERT to increment hit_count if string already logged.
        
        Args:
            linkedin_string: Industry string that couldn't be resolved
            supabase_client: Optional Supabase client (fetched if not provided)
        """
        if not linkedin_string or not linkedin_string.strip():
            return
        
        s = linkedin_string.strip()
        
        # In-memory dedup to avoid spamming DB with same string
        if s in self._unmapped_logged:
            return
        
        self._unmapped_logged.add(s)
        
        # Get Supabase client if not provided
        if not supabase_client:
            try:
                from utils.db_auth import db_auth_manager
                if not db_auth_manager.is_available():
                    logger.debug("IndustryResolver: DB not available, skipping unmapped log")
                    return
                supabase_client = db_auth_manager.supabase
            except Exception as e:
                logger.debug("IndustryResolver: Failed to get DB client: %s", e)
                return
        
        try:
            # Check if already exists
            existing = await supabase_client.table("unmapped_industries").select(
                "id, hit_count"
            ).eq("linkedin_string", s).execute()

            if existing.data:
                # Increment hit_count
                row_id = existing.data[0]["id"]
                new_count = existing.data[0]["hit_count"] + 1
                await supabase_client.table("unmapped_industries").update(
                    {"hit_count": new_count}
                ).eq("id", row_id).execute()
                logger.debug(
                    "IndustryResolver: Incremented hit_count for '%s' to %d",
                    s, new_count
                )
            else:
                # Insert new row
                await supabase_client.table("unmapped_industries").insert({
                    "linkedin_string": s,
                    "hit_count": 1,
                }).execute()
                logger.info("IndustryResolver: Logged new unmapped industry '%s'", s)
                
        except Exception as e:
            logger.debug("IndustryResolver: Failed to log unmapped industry '%s': %s", s, e)
    
    def _fuzzy_resolve(self, query: str) -> Optional[str]:
        """
        Fuzzy match against all known LinkedIn strings (static + DB).
        
        Two strategies, best score wins:
          1. SequenceMatcher ratio (edit distance) — catches typos, reordering
          2. Token overlap (Jaccard on words) — catches "IT Services" in
             "IT Services and IT Consulting"
        
        Args:
            query: LinkedIn industry string to match
            
        Returns:
            Ontology key if match score >= FUZZY_THRESHOLD, else None
        """
        from services.search.ontology_translator import LINKEDIN_TO_INDUSTRY_KEY
        
        # Build candidate pool: static dict + DB mappings
        candidates: Dict[str, str] = {}
        candidates.update(LINKEDIN_TO_INDUSTRY_KEY)
        with self._lock:
            candidates.update(self._db_mappings)
        
        if not candidates:
            logger.warning("IndustryResolver: No candidates for fuzzy matching")
            return None
        
        query_lower = query.lower()
        query_tokens = set(query_lower.split())
        
        best_key: Optional[str] = None
        best_score: float = 0.0
        best_match_string: str = ""
        
        for known_string, ontology_key in candidates.items():
            known_lower = known_string.lower()
            
            # Strategy 1: SequenceMatcher (edit distance ratio)
            seq_ratio = SequenceMatcher(None, query_lower, known_lower).ratio()
            
            # Strategy 2: Token overlap (Jaccard)
            known_tokens = set(known_lower.split())
            if query_tokens and known_tokens:
                intersection = query_tokens & known_tokens
                union = query_tokens | known_tokens
                token_ratio = len(intersection) / len(union) if union else 0.0
            else:
                token_ratio = 0.0
            
            # Take best of both strategies
            score = max(seq_ratio, token_ratio)
            
            if score > best_score:
                best_score = score
                best_key = ontology_key
                best_match_string = known_string
        
        if best_score >= FUZZY_THRESHOLD and best_key:
            logger.info(
                "IndustryResolver: Fuzzy resolved '%s' -> '%s' via '%s' (score=%.3f)",
                query, best_key, best_match_string, best_score
            )
            return best_key
        else:
            logger.debug(
                "IndustryResolver: Fuzzy match failed for '%s' (best='%s', score=%.3f < %.2f)",
                query, best_match_string, best_score, FUZZY_THRESHOLD
            )
            return None
    
    async def _persist_mapping(self, linkedin_string: str, ontology_key: str):
        """
        Write successful fuzzy match to DB for future instant lookup.
        
        Updates in-memory cache immediately for current request.
        Persists to DB asynchronously (best effort).
        
        Args:
            linkedin_string: LinkedIn industry string
            ontology_key: Resolved ontology key
        """
        # Update in-memory cache immediately (thread-safe)
        with self._lock:
            self._db_mappings[linkedin_string] = ontology_key
        
        # Persist to DB (best effort, don't block if it fails)
        try:
            from utils.db_auth import get_shared_supabase_service_role
            service_client, service_err = await get_shared_supabase_service_role()
            if not service_client:
                logger.debug("IndustryResolver: service role client unavailable, skipping persist: %s", service_err)
                return

            await service_client.table("industry_mappings").upsert(
                {
                    "linkedin_string": linkedin_string,
                    "ontology_key": ontology_key,
                    "source": "fuzzy",
                    "confidence": FUZZY_THRESHOLD,  # Minimum threshold used
                    "verified": False,  # Needs human review
                },
                on_conflict="linkedin_string",
            ).execute()
            
            logger.debug(
                "IndustryResolver: Persisted mapping '%s' -> '%s' to DB",
                linkedin_string, ontology_key
            )
            
        except Exception:
            logger.warning(
                "IndustryResolver: Failed to persist mapping '%s' -> '%s'",
                linkedin_string, ontology_key,
                exc_info=True,
            )


# Singleton instance
_resolver: Optional[IndustryResolver] = None
_resolver_lock = Lock()


def get_industry_resolver() -> IndustryResolver:
    """Get or create the singleton IndustryResolver instance."""
    global _resolver
    if _resolver is None:
        with _resolver_lock:
            if _resolver is None:
                _resolver = IndustryResolver()
    return _resolver


async def init_industry_resolver(supabase_client) -> int:
    """
    Initialize resolver with DB data. Call once at app startup.

    Args:
        supabase_client: Initialized Supabase client

    Returns:
        Number of mappings loaded from DB
    """
    resolver = get_industry_resolver()
    return await resolver.load_from_db(supabase_client)
