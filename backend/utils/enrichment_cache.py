"""
Enrichment Cache

In-memory cache for enriched company data to avoid redundant LLM calls.
Particularly effective for browse/matches section where users repeatedly view same companies.

Cache Strategy:
- 24-hour TTL (configurable)
- Profile-aware cache keys (invalidates when user updates skills/role)
- Cache key format: user_id:company_id:profile_hash

Performance Impact:
- Cache hit: <10ms (vs 500-800ms for LLM call)
- Expected hit rate: >60% after 24 hours of usage
"""

import hashlib
import logging
from datetime import datetime, timedelta
from typing import Dict, Optional

logger = logging.getLogger(__name__)


class EnrichmentCache:
    """In-memory cache for enriched company data with TTL-based expiration"""

    # CA.8: Cap total entries. Previously expired entries were only removed
    # on their next get() call; entries that were cached once and never
    # queried again lived forever. Now we also evict expired entries and
    # oldest entries when we exceed max_size.
    DEFAULT_MAX_SIZE = 10_000

    def __init__(self, ttl_hours: int = 24, max_size: int = DEFAULT_MAX_SIZE):
        """
        Initialize enrichment cache.

        Args:
            ttl_hours: Time-to-live in hours (default 24)
            max_size: Soft cap on entry count; exceeded size triggers
                sweep of expired entries, then FIFO eviction if still over.
        """
        self.cache: Dict[str, tuple] = {}  # {cache_key: (data, expiry)}
        self.ttl = timedelta(hours=ttl_hours)
        self.max_size = max_size
        logger.info(f"🗂️  EnrichmentCache initialized with {ttl_hours}h TTL, max_size={max_size}")

    def _evict_if_over_capacity(self):
        """Sweep expired entries; if still over max_size, drop oldest by expiry."""
        if len(self.cache) <= self.max_size:
            return
        now = datetime.now()
        expired = [k for k, (_, exp) in self.cache.items() if now >= exp]
        for k in expired:
            del self.cache[k]
        if len(self.cache) <= self.max_size:
            return
        # Still over: evict the oldest entries (smallest expiry time).
        sorted_items = sorted(self.cache.items(), key=lambda kv: kv[1][1])
        overflow = len(self.cache) - self.max_size
        for k, _ in sorted_items[:overflow]:
            del self.cache[k]

    def _get_cache_key(
        self,
        user_id: str,
        company_id: str,
        profile_hash: str
    ) -> str:
        """
        Generate cache key from user, company, and profile state.

        Profile hash ensures cache invalidation when user updates their profile.

        Args:
            user_id: User identifier
            company_id: Company identifier
            profile_hash: MD5 hash of relevant profile fields

        Returns:
            Cache key string (format: user_id:company_id:profile_hash)
        """
        return f"{user_id}:{company_id}:{profile_hash}"

    def _hash_profile(self, user_profile: Dict) -> str:
        """
        Hash relevant profile fields to detect changes.

        Only hashes fields that affect enrichment output:
        - skills
        - current_role
        - target_role
        - target_industry
        - years_experience

        When user updates these fields, hash changes → cache invalidates automatically.

        Args:
            user_profile: User profile dictionary

        Returns:
            8-character MD5 hash of relevant fields
        """
        # Only hash fields that affect enrichment
        relevant = {
            'skills': sorted(user_profile.get('skills', [])),  # Sort for consistent hash
            'current_role': user_profile.get('current_role'),
            'target_role': user_profile.get('target_role'),
            'target_industry': user_profile.get('target_industry'),
            'years_experience': user_profile.get('years_experience')
        }

        # Generate MD5 hash and take first 8 chars for readability
        hash_str = hashlib.md5(str(relevant).encode()).hexdigest()[:8]
        return hash_str

    def get(
        self,
        user_id: str,
        company_id: str,
        user_profile: Dict
    ) -> Optional[Dict]:
        """
        Get cached enrichment if not expired.

        Args:
            user_id: User identifier
            company_id: Company identifier
            user_profile: User profile (for hash generation)

        Returns:
            Cached enriched company data, or None if cache miss/expired
        """
        profile_hash = self._hash_profile(user_profile)
        cache_key = self._get_cache_key(user_id, company_id, profile_hash)

        if cache_key in self.cache:
            data, expiry = self.cache[cache_key]

            # Check if cache entry is still valid
            if datetime.now() < expiry:
                logger.info(f"✅ Cache HIT for {company_id} (key: {cache_key})")
                return data
            else:
                # Expired - remove from cache
                logger.info(f"⏰ Cache EXPIRED for {company_id} (key: {cache_key})")
                del self.cache[cache_key]

        logger.info(f"❌ Cache MISS for {company_id} (key: {cache_key})")
        return None

    def set(
        self,
        user_id: str,
        company_id: str,
        user_profile: Dict,
        enriched_data: Dict
    ):
        """
        Store enriched company data in cache.

        Args:
            user_id: User identifier
            company_id: Company identifier
            user_profile: User profile (for hash generation)
            enriched_data: Enriched company data to cache
        """
        profile_hash = self._hash_profile(user_profile)
        cache_key = self._get_cache_key(user_id, company_id, profile_hash)
        expiry = datetime.now() + self.ttl

        self.cache[cache_key] = (enriched_data, expiry)
        self._evict_if_over_capacity()
        logger.info(f"💾 Cached enrichment for {company_id} (key: {cache_key}, expires: {expiry.strftime('%Y-%m-%d %H:%M')})")

    def clear(self):
        """Clear all cache entries (useful for testing)"""
        count = len(self.cache)
        self.cache.clear()
        logger.info(f"🗑️  Cleared {count} cache entries")

    def get_stats(self) -> Dict:
        """
        Get cache statistics.

        Returns:
            Dictionary with cache size and active entries count
        """
        now = datetime.now()
        active_count = sum(1 for _, (data, expiry) in self.cache.items() if now < expiry)
        expired_count = len(self.cache) - active_count

        return {
            "total_entries": len(self.cache),
            "active_entries": active_count,
            "expired_entries": expired_count,
            "ttl_hours": self.ttl.total_seconds() / 3600
        }


# CA.11.5: Process-wide singleton. Previously main.py and routes/companies_routes.py
# each instantiated their own EnrichmentCache, so cache hits in one didn't
# benefit the other. Use get_enrichment_cache() everywhere instead.
_shared_cache: EnrichmentCache | None = None


def get_enrichment_cache(ttl_hours: int = 24) -> EnrichmentCache:
    """Return the process-wide shared EnrichmentCache instance.

    The first call creates the cache with the provided TTL; subsequent calls
    ignore the ttl_hours argument and return the existing instance.
    """
    global _shared_cache
    if _shared_cache is None:
        _shared_cache = EnrichmentCache(ttl_hours=ttl_hours)
    return _shared_cache
