"""
Grounded Job Verification Service

6-stage pipeline for job verification using grounded search:
1. Serper URL Discovery - Find job page URLs
2. Smart URL Filtering - Keep company pages, block aggregators
3. HTML Fetching - Async fetch job pages
4. Text Extraction - ATS-first → Readability fallback
5. Semantic Scoring - Embeddings + optional LLM
6. Select & Enrich - Pick best job, enrich company data

This replaces the snippet-based serper_service.py with grounded search
that reads actual job pages for 2-3x improved accuracy.
"""

import asyncio
import aiohttp
import logging
import time
from typing import Dict, List, Any, Optional, Tuple
from datetime import datetime, timedelta
from dataclasses import dataclass, field
from urllib.parse import urlparse

from config.settings import settings
from core.embeddings import get_embedding_generator
from services.job_extraction import URLFilter, JobTextExtractor

logger = logging.getLogger(__name__)


@dataclass
class JobScore:
    """Job relevance score with metadata"""
    job_text: str
    job_url: str
    job_title: str = ""
    embedding_score: float = 0.0
    llm_score: Optional[float] = None
    confidence_level: str = 'weak'  # 'strong', 'borderline', 'weak'
    method: str = 'embedding'  # 'embedding', 'embedding+llm'
    match_reasons: List[str] = field(default_factory=list)


class JobVerificationCache:
    """24-hour cache for job verification results"""

    def __init__(self):
        self.cache: Dict[str, Tuple[Dict, datetime]] = {}
        self.ttl = timedelta(hours=settings.job_cache_hours)
        self.max_size = 1000  # LRU eviction

    def _generate_key(self, company_name: str, role: str, location: str) -> str:
        """
        Generate cache key from company, role, and location.

        Example: "adyen|backend developer|amsterdam"
        """
        return f"{company_name.lower()}|{role.lower() if role else ''}|{location.lower() if location else ''}"

    def get(self, company_name: str, role: str, location: str) -> Optional[Dict]:
        """Get cached result if not expired"""
        key = self._generate_key(company_name, role, location)

        if key in self.cache:
            result, timestamp = self.cache[key]

            if datetime.now() - timestamp < self.ttl:
                logger.debug(f"[grounded_cache] Cache hit: {key}")
                return result
            else:
                # Expired, remove from cache
                del self.cache[key]
                logger.debug(f"[grounded_cache] Cache expired: {key}")

        return None

    def put(self, company_name: str, role: str, location: str, result: Dict):
        """Store result with LRU eviction"""
        key = self._generate_key(company_name, role, location)

        # LRU eviction if cache full
        if len(self.cache) >= self.max_size:
            # Remove oldest entry
            oldest_key = min(self.cache.keys(), key=lambda k: self.cache[k][1])
            del self.cache[oldest_key]
            logger.debug(f"[grounded_cache] Evicted oldest: {oldest_key}")

        self.cache[key] = (result, datetime.now())
        logger.debug(f"[grounded_cache] Cached: {key}")


class GroundedJobService:
    """
    Grounded search pipeline for job verification.

    Pipeline: URL Discovery → Filtering → Fetch → Extract → Score → Select → Enrich
    """

    def __init__(self):
        self.api_key = settings.serper_api_key
        self.base_url = "https://google.serper.dev/search"
        self.cache = JobVerificationCache()
        self.url_filter = URLFilter()
        self.job_extractor = JobTextExtractor()
        self.embedding_generator = get_embedding_generator()

    async def verify_companies_have_jobs(
        self,
        companies: List[Dict[str, Any]],
        search_context: Dict[str, Any],
        thread_id: str
    ) -> List[Dict[str, Any]]:
        """
        Main entry point - replaces serper_service.verify_companies_have_jobs().

        Process:
        1. Check cache first
        2. Run 6-stage pipeline for each company
        3. Filter to companies with jobs ≥0.55 score
        4. Enrich with job data
        5. Cache results (24h)

        Args:
            companies: List of company dictionaries from search
            search_context: Search context with location, industry, role info
            thread_id: Thread ID for logging

        Returns:
            Filtered list of companies with featured_job, active_job_count, confidence
        """
        if not companies:
            return []

        start_time = time.time()
        logger.info(f"[{thread_id}] [grounded] Verifying jobs for {len(companies)} companies...")

        # Extract search context
        location = search_context.get("location")
        # Handle location as list or string
        if isinstance(location, list):
            location = location[0] if location else None

        role = search_context.get("target_role") or search_context.get("current_role")  # FIX (2024-12-05): Fallback to current_role if no target_role
        # Handle role as list or string
        if isinstance(role, list):
            role = role[0] if role else None

        skills = search_context.get("skills", [])
        user_profile = search_context.get("user_profile")

        logger.info(  # Changed from debug to info for visibility
            f"[{thread_id}] [grounded] Context: role={role}, "
            f"skills={skills[:3] if skills else []}, location={location}, "
            f"target_role={search_context.get('target_role')}, current_role={search_context.get('current_role')}"
        )

        # Create verification tasks for all companies (parallel)
        tasks = []
        for company in companies:
            company_name = company.get("name", "")
            company_domain = self._extract_domain(company.get("website", ""))

            task = self._verify_single_company(
                company_name=company_name,
                company_domain=company_domain,
                company=company,
                role=role,
                location=location,
                skills=skills,
                user_profile=user_profile,
                thread_id=thread_id
            )
            tasks.append(task)

        # Execute all verifications in parallel
        verification_results = await asyncio.gather(*tasks, return_exceptions=True)

        # Filter companies and add verification metadata
        companies_with_jobs = []

        for company, verification in zip(companies, verification_results):
            # Handle exceptions
            if isinstance(verification, Exception):
                logger.error(
                    f"[{thread_id}] [grounded] Error verifying {company.get('name')}: {verification}"
                )
                continue

            # FILTER: Only include companies with confidence >= threshold
            if verification and verification.get("has_jobs", False):
                confidence = verification.get("confidence", 0)

                if confidence >= settings.job_embedding_threshold:
                    # Enrich company with job data
                    company["job_verification"] = {
                        "verified": True,
                        "confidence": confidence,
                        "job_count": verification["job_count"],
                        "sample_titles": verification.get("sample_titles", []),
                        "verified_at": datetime.now().isoformat(),
                        "method": "grounded_search_embedding"
                    }

                    # Top-level fields for frontend compatibility
                    company["active_job_count"] = verification["job_count"]
                    company["is_hiring"] = True

                    # Featured job (best matching)
                    if verification.get("featured_job"):
                        company["featured_job"] = verification["featured_job"]

                    # Hiring urgency indicator
                    if verification["job_count"] > 0:
                        urgency_msg = f"🔥 Actively hiring - {verification['job_count']} open positions"
                        company["hiring_urgency_indicators"] = [urgency_msg]

                    companies_with_jobs.append(company)

                    logger.debug(
                        f"[{thread_id}] [grounded] ✅ {company.get('name')}: "
                        f"{verification['job_count']} jobs (confidence: {confidence:.2f})"
                    )
                else:
                    logger.debug(
                        f"[{thread_id}] [grounded] ❌ {company.get('name')}: "
                        f"confidence {confidence:.2f} < threshold {settings.job_embedding_threshold}"
                    )
            else:
                logger.debug(
                    f"[{thread_id}] [grounded] ❌ {company.get('name')}: No matching jobs found"
                )

        elapsed = time.time() - start_time
        success_rate = len(companies_with_jobs) / len(companies) * 100 if companies else 0

        logger.info(
            f"[{thread_id}] [grounded] Verification complete: "
            f"{len(companies_with_jobs)}/{len(companies)} companies have jobs "
            f"({success_rate:.1f}% success rate) in {elapsed:.2f}s"
        )

        return companies_with_jobs

    async def _verify_single_company(
        self,
        company_name: str,
        company_domain: str,
        company: Dict[str, Any],
        role: Optional[str],
        location: Optional[str],
        skills: List[str],
        user_profile: Optional[Dict],
        thread_id: str
    ) -> Optional[Dict[str, Any]]:
        """
        Verify jobs for a single company through 6-stage pipeline.

        Returns:
            Verification result or None if failed
        """
        # Check cache first
        cached = self.cache.get(company_name, role or "", location or "")
        if cached:
            logger.debug(f"[{thread_id}] [grounded] Using cached result for {company_name}")
            return cached

        # Run 6-stage pipeline
        try:
            # Stage 1: Discover job URLs via Serper (with multi-query fallback)
            job_urls = await self._discover_job_urls(
                company_name, company_domain, role, location, thread_id, skills
            )

            if not job_urls:
                logger.debug(f"[{thread_id}] [grounded] Stage 1+2 failed: No valid URLs for {company_name}")
                result = {"has_jobs": False, "job_count": 0, "confidence": 0.0}
                self.cache.put(company_name, role or "", location or "", result)
                return result

            # Stage 2 is now integrated into Stage 1 (filtering happens during query fallback)
            # job_urls already contains filtered URLs

            # Stage 3: Fetch HTML
            fetched_pages = await self._fetch_job_pages(job_urls, thread_id)

            if not fetched_pages:
                logger.debug(f"[{thread_id}] [grounded] Stage 3 failed: No pages fetched for {company_name}")
                result = {"has_jobs": False, "job_count": 0, "confidence": 0.0}
                self.cache.put(company_name, role or "", location or "", result)
                return result

            # Stage 4: Extract text
            logger.info(f"[{thread_id}] [grounded] Stage 4: Processing {len(fetched_pages)} fetched pages for {company_name}")
            job_texts = []
            for url, html in fetched_pages:
                if html:
                    logger.info(f"[{thread_id}] [grounded] Stage 4: Attempting extraction from {url}")
                    text = self.job_extractor.extract_text(html, url)
                    if text:
                        job_texts.append((url, text))
                        logger.info(f"[{thread_id}] [grounded] Stage 4: ✓ Extracted {len(text.split())} words from {url}")
                    else:
                        logger.warning(f"[{thread_id}] [grounded] Stage 4: ✗ No text extracted from {url}")

            if not job_texts:
                logger.info(f"[{thread_id}] [grounded] Stage 4 failed: No text extracted from any of {len(fetched_pages)} pages for {company_name}")
                result = {"has_jobs": False, "job_count": 0, "confidence": 0.0}
                self.cache.put(company_name, role or "", location or "", result)
                return result

            logger.info(f"[{thread_id}] [grounded] Stage 4: ✓ Extracted text from {len(job_texts)}/{len(fetched_pages)} pages")

            # Stage 5: Score jobs (semantic scoring)
            scored_jobs = await self._score_jobs(job_texts, role, skills, user_profile, thread_id)

            if not scored_jobs:
                logger.debug(f"[{thread_id}] [grounded] Stage 5 failed: No jobs passed scoring for {company_name}")
                result = {"has_jobs": False, "job_count": 0, "confidence": 0.0}
                self.cache.put(company_name, role or "", location or "", result)
                return result

            # Stage 6: Select best job and enrich
            result = self._select_best_job(scored_jobs, company, thread_id)

            # Cache result
            self.cache.put(company_name, role or "", location or "", result)

            return result

        except Exception as e:
            logger.error(f"[{thread_id}] [grounded] Pipeline error for {company_name}: {e}", exc_info=True)
            return None

    async def _discover_job_urls(
        self,
        company_name: str,
        company_domain: str,
        role: Optional[str],
        location: Optional[str],
        thread_id: str,
        skills: Optional[List[str]] = None
    ) -> List[str]:
        """
        Stage 1: Discover job URLs using Serper API with multi-query fallback strategy.

        Tries queries in order of preference:
        1. Gold Standard: "{role} {location} site:{domain} jobs OR careers"
        2. ATS-Boosted: "{role} site:{domain} greenhouse OR lever OR workday"
        3. Title Exact: "\"{role}\" site:{domain} \"apply\""
        4. Skill-Biased: "{role} {skill} site:{domain} jobs"
        5. URL Pattern: "{role} site:{domain} inurl:jobs OR inurl:careers"
        6. Fallback: "{company} {role} {location} hiring"
        7. ATS Direct: "{role} \"{company}\" site:greenhouse.io"

        Stops at first query that returns valid URLs after filtering.
        """
        if not self.api_key:
            logger.warning("[grounded] SERPER_API_KEY not configured")
            return []

        if not company_domain:
            logger.warning(f"[grounded] No domain for {company_name}")
            return []

        # Build multi-query strategy
        queries = self._build_serper_queries(
            company_name=company_name,
            company_domain=company_domain,
            role=role,
            location=location,
            skills=skills or []
        )

        # Try each query until we get valid URLs
        for query_idx, query in enumerate(queries, 1):
            logger.debug(
                f"[{thread_id}] [grounded] Trying query {query_idx}/{len(queries)}: {query}"
            )

            # Execute query
            urls = await self._execute_serper_query(query, thread_id)

            if not urls:
                continue

            # Filter URLs early to check if query was successful
            filtered_urls = self.url_filter.filter_urls(
                urls, company_domain, max_urls=settings.job_max_urls_per_company
            )

            # If we got valid URLs, stop trying
            if len(filtered_urls) > 0:
                logger.info(
                    f"[{thread_id}] [grounded] Stage 1: Query success! "
                    f"Discovered {len(urls)} URLs → {len(filtered_urls)} valid "
                    f"(query #{query_idx}: {query[:60]}...)"
                )
                return filtered_urls
            else:
                logger.debug(
                    f"[{thread_id}] [grounded] Query {query_idx} returned 0 valid URLs after filtering"
                )

        # All queries failed
        logger.warning(
            f"[{thread_id}] [grounded] All {len(queries)} queries failed for {company_name}"
        )
        return []

    def _build_serper_queries(
        self,
        company_name: str,
        company_domain: str,
        role: Optional[str],
        location: Optional[str],
        skills: List[str]
    ) -> List[str]:
        """
        Build multi-query strategy for Serper API.

        Returns queries in order of preference (highest precision first).

        Based on research: These patterns consistently surface:
        - Greenhouse, Lever, Workday ATS pages
        - Company-owned job pages
        - High-quality job postings

        Returns:
            List of query strings to try in order
        """
        queries = []
        top_skill = skills[0] if skills else None

        # 1. GOLD STANDARD (highest precision + recall)
        # Pattern: "{role} {location} site:{domain} jobs OR careers"
        if role and location:
            queries.append(f"{role} {location} site:{company_domain} jobs OR careers")
        elif role:
            queries.append(f"{role} site:{company_domain} jobs OR careers")

        # 2. ATS-BOOSTED (targets Greenhouse, Lever, Workday)
        # Pattern: "{role} site:{domain} greenhouse OR lever OR workday OR job OR opening"
        if role:
            queries.append(
                f"{role} site:{company_domain} greenhouse OR lever OR workday OR job OR opening"
            )

        # 3. TITLE EXACT MATCH (high precision for specific roles)
        # Pattern: "\"{role}\" site:{domain} \"apply\""
        if role:
            queries.append(f'"{role}" site:{company_domain} "apply"')

        # 4. SKILL-BIASED (when role terms vary)
        # Pattern: "{role} {skill} site:{domain} jobs"
        if role and top_skill:
            queries.append(f"{role} {top_skill} site:{company_domain} jobs")

        # 5. URL PATTERN BOOSTER (inurl: filter)
        # Pattern: "{role} site:{domain} inurl:jobs OR inurl:careers OR inurl:position"
        if role:
            queries.append(
                f"{role} site:{company_domain} inurl:jobs OR inurl:careers OR inurl:position"
            )

        # 6. FALLBACK (when site: domain fails)
        # Pattern: "{company} {role} {location} hiring"
        if location:
            queries.append(f"{company_name} {role or 'jobs'} {location} hiring")
        else:
            queries.append(f"{company_name} {role or 'jobs'} hiring")

        # 7. ATS DIRECT MATCHER (for companies on ATS platforms)
        # Pattern: "{role} \"{company}\" site:greenhouse.io"
        if role:
            queries.append(f'{role} "{company_name}" site:greenhouse.io')
            queries.append(f'{role} "{company_name}" site:lever.co')
            queries.append(f'{role} "{company_name}" site:workday.com')

        logger.debug(f"[grounded] Built {len(queries)} fallback queries for {company_name}")

        return queries

    async def _execute_serper_query(
        self,
        query: str,
        thread_id: str
    ) -> List[str]:
        """
        Execute single Serper query and return URLs.

        Args:
            query: Search query string
            thread_id: Thread ID for logging

        Returns:
            List of URLs from organic results
        """
        if not self.api_key:
            return []

        try:
            async with aiohttp.ClientSession() as session:
                headers = {
                    "X-API-KEY": self.api_key,
                    "Content-Type": "application/json"
                }

                payload = {"q": query, "num": 10}
                timeout = aiohttp.ClientTimeout(total=5)

                async with session.post(
                    self.base_url,
                    json=payload,
                    headers=headers,
                    timeout=timeout
                ) as response:
                    if response.status != 200:
                        logger.debug(
                            f"[{thread_id}] [grounded] Serper API error {response.status}"
                        )
                        return []

                    data = await response.json()
                    organic_results = data.get("organic", [])

                    urls = [r.get("link") for r in organic_results if r.get("link")]

                    logger.debug(f"[{thread_id}] [grounded] Query returned {len(urls)} URLs")

                    return urls

        except asyncio.TimeoutError:
            logger.debug(f"[{thread_id}] [grounded] Serper timeout")
            return []
        except Exception as e:
            logger.debug(f"[{thread_id}] [grounded] Serper error: {e}")
            return []

    async def _fetch_job_pages(
        self,
        urls: List[str],
        thread_id: str
    ) -> List[Tuple[str, Optional[str]]]:
        """
        Stage 3: Fetch HTML pages asynchronously.

        Returns:
            List of (url, html) tuples
        """
        async def fetch_single(url: str) -> Tuple[str, Optional[str]]:
            """Fetch single URL with timeout"""
            try:
                async with aiohttp.ClientSession() as session:
                    timeout = aiohttp.ClientTimeout(total=settings.job_fetch_timeout)
                    async with session.get(url, timeout=timeout, allow_redirects=True) as response:
                        if response.status == 200:
                            html = await response.text()
                            logger.debug(f"[{thread_id}] [grounded] ✓ Fetched {url}")
                            return (url, html)
                        else:
                            logger.debug(f"[{thread_id}] [grounded] ✗ HTTP {response.status}: {url}")
                            return (url, None)
            except asyncio.TimeoutError:
                logger.debug(f"[{thread_id}] [grounded] ✗ Timeout: {url}")
                return (url, None)
            except Exception as e:
                logger.debug(f"[{thread_id}] [grounded] ✗ Error fetching {url}: {e}")
                return (url, None)

        # Fetch all URLs in parallel with concurrency limit
        semaphore = asyncio.Semaphore(settings.job_max_concurrent_fetches)

        async def fetch_with_semaphore(url):
            async with semaphore:
                return await fetch_single(url)

        tasks = [fetch_with_semaphore(url) for url in urls]
        results = await asyncio.gather(*tasks)

        # Filter out failed fetches
        successful = [(url, html) for url, html in results if html]

        logger.info(
            f"[{thread_id}] [grounded] Stage 3: Fetched {len(successful)}/{len(urls)} pages"
        )

        return successful

    async def _score_jobs(
        self,
        job_texts: List[Tuple[str, str]],
        role: Optional[str],
        skills: List[str],
        user_profile: Optional[Dict],
        thread_id: str
    ) -> List[JobScore]:
        """
        Stage 5: Score jobs using semantic similarity (embeddings).

        Process:
        1. Build search query from role + skills
        2. Generate embeddings (batched)
        3. Compute cosine similarity
        4. Classify: ≥0.70 (strong), ≥0.55 (borderline), <0.55 (discard)
        """
        if not job_texts:
            return []

        # Build search query
        query = self._build_search_query(role, skills, user_profile)
        logger.debug(f"[{thread_id}] [grounded] Scoring query: {query}")

        # Generate query embedding
        query_embedding = self.embedding_generator.generate_embedding(query)

        if query_embedding is None:
            logger.warning("[grounded] Failed to generate query embedding")
            return []

        # Score each job
        scored_jobs = []

        for url, text in job_texts:
            try:
                # Generate job embedding
                job_embedding = self.embedding_generator.generate_embedding(text[:2000])  # Truncate to first 2000 chars

                if job_embedding is None:
                    continue

                # Compute similarity
                similarity = self.embedding_generator.compute_similarity(query, text[:2000])

                # Classify confidence
                if similarity >= 0.70:
                    confidence_level = 'strong'
                elif similarity >= 0.55:
                    confidence_level = 'borderline'
                else:
                    confidence_level = 'weak'

                # Extract title from first line of text
                title = text.split('\n')[0][:100] if text else "Job Opening"

                job_score = JobScore(
                    job_text=text,
                    job_url=url,
                    job_title=title,
                    embedding_score=similarity,
                    confidence_level=confidence_level,
                    method='embedding'
                )

                # Only keep jobs >= threshold
                if similarity >= settings.job_embedding_threshold:
                    scored_jobs.append(job_score)
                    logger.debug(
                        f"[{thread_id}] [grounded] ✓ Scored {similarity:.2f} ({confidence_level}): {title[:50]}"
                    )

            except Exception as e:
                logger.error(f"[{thread_id}] [grounded] Scoring error for {url}: {e}")
                continue

        # Sort by score (highest first)
        scored_jobs.sort(key=lambda x: x.embedding_score, reverse=True)

        logger.info(
            f"[{thread_id}] [grounded] Stage 5: Scored {len(scored_jobs)} jobs "
            f"(threshold: {settings.job_embedding_threshold})"
        )

        return scored_jobs

    def _build_search_query(
        self,
        role: Optional[str],
        skills: List[str],
        user_profile: Optional[Dict]
    ) -> str:
        """
        Build search query for semantic matching.

        Strategy: Prioritize ROLE over specific skills to avoid over-filtering.
        - If user asks "Show me fintech companies", match ANY Backend Developer jobs
        - Skills are weighted lower to allow Java/Go/etc Backend Developer roles

        Query format: "{role} {role} {role}" (3x role weight) + optional top skill

        Example: "Backend Developer Backend Developer Backend Developer Python"
        This ensures role similarity dominates over tech stack differences.
        """
        parts = []

        # Get the role
        role_text = None
        if role:
            role_text = role
        elif user_profile and user_profile.get("target_role"):
            role_text = user_profile["target_role"]
        elif user_profile and user_profile.get("current_role"):
            role_text = user_profile["current_role"]

        # Add role 3x to give it heavy weight in embedding similarity
        if role_text:
            parts.extend([role_text, role_text, role_text])

        # Add ONLY top skill (not top 3) to avoid over-constraining
        # This allows "Backend Developer Java" to match "Backend Developer Python"
        if skills and len(skills) > 0:
            parts.append(skills[0])

        return " ".join(parts) if parts else "software engineer"

    def _select_best_job(
        self,
        scored_jobs: List[JobScore],
        company: Dict[str, Any],
        thread_id: str
    ) -> Dict[str, Any]:
        """
        Stage 6: Select best job and create verification result.

        Returns:
            Verification result with featured_job, job_count, confidence
        """
        if not scored_jobs:
            return {
                "has_jobs": False,
                "job_count": 0,
                "confidence": 0.0
            }

        # Best job is first (already sorted by score)
        best_job = scored_jobs[0]

        # Build reliable URL
        reliable_url = self._build_reliable_job_url(company, best_job.job_url)

        result = {
            "has_jobs": True,
            "job_count": len(scored_jobs),
            "confidence": round(best_job.embedding_score, 2),
            "sample_titles": [job.job_title for job in scored_jobs[:5]],
            "featured_job": {
                "title": best_job.job_title,
                "description": best_job.job_text[:200],  # Truncate to 200 chars
                "link": reliable_url,
                "relevance_score": best_job.embedding_score
            }
        }

        logger.info(
            f"[{thread_id}] [grounded] Stage 6: Selected best job "
            f"(score: {best_job.embedding_score:.2f}, count: {len(scored_jobs)})"
        )

        return result

    def _build_reliable_job_url(
        self,
        company: Dict[str, Any],
        job_url: str
    ) -> str:
        """
        Build reliable job URL, preferring company careers page over specific job URL.

        If job URL is from company domain, use it.
        Otherwise, fallback to company careers page.
        """
        company_website = company.get("website", "")

        if not company_website:
            return job_url

        # Ensure protocol
        if not company_website.startswith('http'):
            company_website = f"https://{company_website}"

        # Parse domains
        try:
            job_domain = urlparse(job_url).netloc.replace("www.", "")
            company_domain = urlparse(company_website).netloc.replace("www.", "")

            # If job URL is from company domain, use it
            if job_domain == company_domain or job_domain.endswith(f'.{company_domain}'):
                return job_url

            # Otherwise, return company careers page
            return f"{company_website.rstrip('/')}/careers"

        except:
            return job_url

    def _extract_domain(self, website: str) -> str:
        """Extract domain from website URL"""
        if not website:
            return ""

        try:
            if not website.startswith('http'):
                website = f"https://{website}"

            parsed = urlparse(website)
            domain = parsed.netloc.replace("www.", "")
            return domain
        except:
            return ""


# Global instance
grounded_job_service = GroundedJobService()
