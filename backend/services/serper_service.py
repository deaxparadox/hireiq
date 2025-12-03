# backend/services/serper_service.py
"""
Serper.dev Job Search Service

Uses Serper.dev Google Search API to verify job openings at companies.
This is the PRIMARY method for job verification due to cost-effectiveness.

Cost: ~$0.002-0.005 per search (vs $0.035 for Google Grounded Search)
Speed: 1-2 seconds per search
API: https://serper.dev/
"""

import asyncio
import logging
import time
from typing import Dict, List, Any, Optional
import aiohttp
from datetime import datetime, timedelta

from config.settings import settings

logger = logging.getLogger(__name__)


class SerperJobSearchService:
    """
    Service for verifying job openings using Serper.dev Google Search API.

    Searches for "{company_name} jobs {location} {keywords}" and analyzes
    results to determine if matching jobs exist.
    """

    def __init__(self):
        self.api_key = settings.serper_api_key
        self.base_url = "https://google.serper.dev/search"
        self.timeout = settings.job_verification_timeout
        self.cache: Dict[str, Dict[str, Any]] = {}
        self.cache_duration = timedelta(hours=24)

    def _build_search_query(
        self,
        company_name: str,
        location: Optional[str] = None,
        industry: Optional[str] = None,
        role: Optional[str] = None
    ) -> str:
        """
        Build targeted job search query for Serper.dev.

        Examples:
        - company="Adyen", location="Amsterdam", industry="fintech"
          → "Adyen jobs Amsterdam fintech"

        - company="DeepL", location="Berlin", role="ML engineer"
          → "DeepL jobs Berlin ML engineer"

        Args:
            company_name: Name of the company
            location: User's target location (optional)
            industry: User's target industry (optional)
            role: User's target role (optional)

        Returns:
            Search query string optimized for job search
        """
        parts = [company_name, "jobs"]

        # FIX (2024-12-03): Handle location as list or string
        # Modern 2025 best practice: Let Python handle type coercion gracefully
        if location:
            if isinstance(location, list):
                # Use first city from list (most relevant)
                location_str = location[0] if location else None
            else:
                location_str = location

            if location_str:
                parts.append(location_str)

        if role:
            parts.append(role)
        elif industry:
            # Only add industry if no specific role mentioned
            parts.append(industry)

        query = " ".join(filter(None, parts))
        logger.debug(f"[serper] Built query: {query}")
        return query

    def _get_cache_key(self, company_name: str, location: str, industry: str, role: str) -> str:
        """Generate cache key for job search results."""
        return f"{company_name}|{location or ''}|{industry or ''}|{role or ''}"

    def _get_cached_result(self, cache_key: str) -> Optional[Dict[str, Any]]:
        """Get cached job search result if still valid."""
        if cache_key in self.cache:
            cached_data = self.cache[cache_key]
            cached_at = cached_data.get("cached_at")

            if cached_at and datetime.now() - cached_at < self.cache_duration:
                logger.debug(f"[serper] Cache hit for: {cache_key}")
                return cached_data["result"]
            else:
                # Remove expired cache entry
                del self.cache[cache_key]

        return None

    def _cache_result(self, cache_key: str, result: Dict[str, Any]) -> None:
        """Cache job search result."""
        self.cache[cache_key] = {
            "result": result,
            "cached_at": datetime.now()
        }

    async def search_jobs(
        self,
        company_name: str,
        location: Optional[str] = None,
        industry: Optional[str] = None,
        role: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Search for jobs at a specific company using Serper.dev.

        Args:
            company_name: Name of the company to search
            location: Location filter (e.g., "Amsterdam")
            industry: Industry keywords (e.g., "fintech", "AI")
            role: Role keywords (e.g., "backend developer", "ML engineer")

        Returns:
            {
                "has_jobs": bool,           # Whether matching jobs were found
                "job_count": int,            # Estimated number of jobs found
                "sample_titles": List[str],  # Sample job titles found
                "job_urls": List[str],       # URLs to job postings
                "confidence": float,         # Confidence score (0.0-1.0)
                "search_query": str,         # Query used
                "error": Optional[str]       # Error message if failed
            }
        """
        if not self.api_key:
            logger.warning("[serper] SERPER_API_KEY not configured, skipping job verification")
            return {
                "has_jobs": False,
                "job_count": 0,
                "sample_titles": [],
                "job_urls": [],
                "confidence": 0.0,
                "search_query": "",
                "error": "SERPER_API_KEY not configured"
            }

        # Check cache first
        cache_key = self._get_cache_key(company_name, location or "", industry or "", role or "")
        cached_result = self._get_cached_result(cache_key)
        if cached_result:
            return cached_result

        query = self._build_search_query(company_name, location, industry, role)

        try:
            async with aiohttp.ClientSession() as session:
                headers = {
                    "X-API-KEY": self.api_key,
                    "Content-Type": "application/json"
                }

                payload = {
                    "q": query,
                    "num": 10  # Get top 10 results
                }

                timeout = aiohttp.ClientTimeout(total=self.timeout)

                async with session.post(
                    self.base_url,
                    json=payload,
                    headers=headers,
                    timeout=timeout
                ) as response:
                    if response.status != 200:
                        error_text = await response.text()
                        logger.error(f"[serper] API error {response.status}: {error_text}")
                        return {
                            "has_jobs": False,
                            "job_count": 0,
                            "sample_titles": [],
                            "job_urls": [],
                            "confidence": 0.0,
                            "search_query": query,
                            "error": f"API error {response.status}"
                        }

                    data = await response.json()
                    result = self._analyze_search_results(data, company_name, query)

                    # Cache the result
                    self._cache_result(cache_key, result)

                    return result

        except asyncio.TimeoutError:
            logger.warning(f"[serper] Timeout searching jobs for {company_name}")
            return {
                "has_jobs": False,
                "job_count": 0,
                "sample_titles": [],
                "job_urls": [],
                "confidence": 0.0,
                "search_query": query,
                "error": "Timeout"
            }
        except Exception as e:
            logger.error(f"[serper] Error searching jobs for {company_name}: {e}")
            return {
                "has_jobs": False,
                "job_count": 0,
                "sample_titles": [],
                "job_urls": [],
                "confidence": 0.0,
                "search_query": query,
                "error": str(e)
            }

    def _analyze_search_results(
        self,
        data: Dict[str, Any],
        company_name: str,
        query: str
    ) -> Dict[str, Any]:
        """
        Analyze Serper.dev search results to determine job availability.

        Looks for job-related signals in:
        1. Organic search results (titles, snippets, URLs)
        2. Knowledge graph data
        3. Answer boxes

        Args:
            data: Raw Serper.dev API response
            company_name: Company being searched
            query: Search query used

        Returns:
            Job verification result dictionary
        """
        job_titles = []
        job_urls = []
        job_postings = []  # NEW: Store full job posting details
        confidence_score = 0.0

        # Job-related keywords to look for
        job_keywords = [
            "career", "careers", "job", "jobs", "hiring", "vacancy", "vacancies",
            "opening", "openings", "position", "positions", "apply", "application",
            "recruitment", "recruiting", "join our team", "work at", "work with us"
        ]

        # Get organic search results
        organic_results = data.get("organic", [])

        job_indicators = 0
        total_relevant_results = 0

        for result in organic_results[:10]:  # Analyze top 10 results
            title = (result.get("title") or "").lower()
            snippet = (result.get("snippet") or "").lower()
            link = result.get("link", "")

            # Check if this result is job-related
            is_job_related = any(keyword in title or keyword in snippet for keyword in job_keywords)

            if is_job_related:
                job_indicators += 1
                total_relevant_results += 1

                # Extract job title if possible
                if "job" in title or "career" in title:
                    # Clean up the title
                    clean_title = result.get("title", "")
                    if clean_title and clean_title not in job_titles:
                        job_titles.append(clean_title)

                    # NEW: Store full job posting details (title, description, link)
                    job_postings.append({
                        "title": result.get("title", ""),
                        "description": result.get("snippet", ""),
                        "link": link,
                        "source": result.get("source", "")
                    })

                # Store job URL
                if link and link not in job_urls:
                    job_urls.append(link)

        # Calculate confidence score
        if total_relevant_results > 0:
            # Base confidence on proportion of job-related results
            confidence_score = min(job_indicators / 10.0, 1.0)

            # Boost confidence if we found actual job titles
            if job_titles:
                confidence_score = min(confidence_score + 0.2, 1.0)

            # Boost if company careers page is in results
            if any("career" in url.lower() or "jobs" in url.lower() for url in job_urls):
                confidence_score = min(confidence_score + 0.1, 1.0)

        has_jobs = confidence_score >= 0.3  # Threshold for considering jobs exist

        result = {
            "has_jobs": has_jobs,
            "job_count": job_indicators,
            "sample_titles": job_titles[:5],  # Top 5 titles
            "job_urls": job_urls[:5],  # Top 5 URLs
            "job_postings": job_postings[:5],  # NEW: Top 5 full job postings
            "confidence": round(confidence_score, 2),
            "search_query": query,
            "error": None
        }

        logger.info(
            f"[serper] {company_name}: "
            f"has_jobs={has_jobs}, "
            f"confidence={result['confidence']}, "
            f"job_count={job_indicators}"
        )

        return result

    async def verify_companies_have_jobs(
        self,
        companies: List[Dict[str, Any]],
        search_context: Dict[str, Any],
        thread_id: str
    ) -> List[Dict[str, Any]]:
        """
        Verify which companies have matching jobs (parallel execution).

        This is the main integration point with the company search flow.

        Args:
            companies: List of company dictionaries from search
            search_context: Search context with location, industry, role info
            thread_id: Thread ID for logging

        Returns:
            Filtered list of companies with verified jobs, each enhanced with:
            - job_verification: Dict with verification results
        """
        if not companies:
            return []

        start_time = time.time()
        logger.info(f"[{thread_id}] [serper] Verifying jobs for {len(companies)} companies...")

        # Extract search context
        location = search_context.get("location")
        industry = search_context.get("target_industry")
        role = search_context.get("target_role")

        # Create verification tasks for all companies (parallel)
        tasks = []
        for company in companies:
            company_name = company.get("name", "")
            task = self.search_jobs(company_name, location, industry, role)
            tasks.append(task)

        # Execute all verifications in parallel
        verification_results = await asyncio.gather(*tasks, return_exceptions=True)

        # Filter companies and add verification metadata
        companies_with_jobs = []

        for company, verification in zip(companies, verification_results):
            # Handle exceptions
            if isinstance(verification, Exception):
                logger.error(
                    f"[{thread_id}] [serper] Error verifying {company.get('name')}: {verification}"
                )
                continue

            # Check if jobs were found
            if verification.get("has_jobs", False):
                # Add verification metadata to company
                company["job_verification"] = {
                    "verified": True,
                    "confidence": verification["confidence"],
                    "job_count": verification["job_count"],
                    "sample_titles": verification["sample_titles"],
                    "job_postings": verification.get("job_postings", []),  # NEW: Full job details
                    "verified_at": datetime.now().isoformat(),
                    "method": "serper"
                }

                # IMPORTANT: Also add to top-level fields for frontend compatibility
                # Frontend components (InlineCompanyCard.tsx) look for these fields
                company["active_job_count"] = verification["job_count"]
                company["is_hiring"] = True

                # NEW: Add best matching job (first one) for display on company card
                job_postings = verification.get("job_postings", [])
                if job_postings:
                    best_job = job_postings[0]  # Take the first/best matching job
                    company["featured_job"] = {
                        "title": best_job.get("title", ""),
                        "description": best_job.get("description", "")[:200],  # Truncate to 200 chars
                        "link": best_job.get("link", ""),
                        "source": best_job.get("source", "")
                    }

                # Add hiring urgency indicator if we found jobs
                if verification["job_count"] > 0:
                    urgency_msg = f"🔥 Actively hiring - {verification['job_count']} open positions"
                    company["hiring_urgency_indicators"] = [urgency_msg]

                companies_with_jobs.append(company)

                logger.debug(
                    f"[{thread_id}] [serper] ✅ {company.get('name')}: "
                    f"{verification['job_count']} jobs (confidence: {verification['confidence']})"
                )
            else:
                logger.debug(
                    f"[{thread_id}] [serper] ❌ {company.get('name')}: "
                    f"No matching jobs found"
                )

        elapsed = time.time() - start_time
        success_rate = len(companies_with_jobs) / len(companies) * 100 if companies else 0

        logger.info(
            f"[{thread_id}] [serper] Verification complete: "
            f"{len(companies_with_jobs)}/{len(companies)} companies have jobs "
            f"({success_rate:.1f}% success rate) in {elapsed:.2f}s"
        )

        return companies_with_jobs

    def clear_cache(self) -> None:
        """Clear the job search cache."""
        self.cache.clear()
        logger.info("[serper] Cache cleared")

    def get_cache_stats(self) -> Dict[str, Any]:
        """Get cache statistics."""
        return {
            "cache_size": len(self.cache),
            "cache_duration_hours": self.cache_duration.total_seconds() / 3600
        }


# Global instance
serper_service = SerperJobSearchService()
