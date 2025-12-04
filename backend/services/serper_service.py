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
        role: Optional[str] = None,
        skills: Optional[List[str]] = None,
        user_profile: Optional[Dict[str, Any]] = None
    ) -> str:
        """
        Build targeted job search query for Serper.dev with profile fallback.

        Examples:
        - company="Adyen", location="Amsterdam", role="ML Engineer", skills=["Python"]
          → "Adyen jobs Amsterdam ML Engineer Python"

        - company="Adyen", location="Amsterdam", industry="fintech", profile={"target_role": "Backend Developer"}
          → "Adyen jobs Amsterdam Backend Developer"

        Args:
            company_name: Name of the company
            location: User's target location (optional)
            industry: User's target industry (optional)
            role: User's target role (optional)
            skills: User's skills (optional)
            user_profile: Full user profile object (optional)

        Returns:
            Search query string optimized for job search
        """
        parts = [company_name, "jobs"]

        # Handle location as list or string
        if location:
            if isinstance(location, list):
                # Use first city from list (most relevant)
                location_str = location[0] if location else None
            else:
                location_str = location

            if location_str:
                parts.append(location_str)

        # Role (prioritized) - with profile fallback
        if role:
            parts.append(role)
        elif user_profile and user_profile.get("target_role"):
            # Fallback to user profile target_role
            parts.append(user_profile["target_role"])
            logger.debug(f"[serper] Using profile target_role: {user_profile['target_role']}")
        elif user_profile and user_profile.get("current_role"):
            # Further fallback to current_role
            parts.append(user_profile["current_role"])
            logger.debug(f"[serper] Using profile current_role: {user_profile['current_role']}")
        elif industry:
            # Only use industry if no role information available
            parts.append(industry)

        # Add top skill for better matching (optional but helpful)
        if skills and len(skills) > 0:
            # Add most relevant skill (first in list is usually most important)
            parts.append(skills[0])
            logger.debug(f"[serper] Adding top skill: {skills[0]}")

        # NOTE: Preference keywords removed (2024-12-04)
        # Companies already filtered by visa/salary/language at Stage 1
        # Adding these keywords causes over-specification and misses valid jobs
        # Job search should focus on: company + location + role + skills only

        query = " ".join(filter(None, parts))
        logger.debug(f"[serper] Built query: {query}")
        return query

    def _get_cache_key(self, company_name: str, location: str, industry: str, role: str) -> str:
        """Generate cache key for job search results."""
        return f"{company_name}|{location or ''}|{industry or ''}|{role or ''}"

    def _clean_job_title(self, raw_title: str) -> str:
        """
        Clean job title from search results by removing location, source, and metadata.

        Handles various formats from job boards:
        - "Quality Engineer - QMS - Elk Grove Village, IL 60007 - Indeed.com"
          → "Quality Engineer - QMS"
        - "19 Asml Quality Engineer jobs in United States (4 new) - LinkedIn"
          → "Asml Quality Engineer"
        - "Quality Engineer Jobs, Employment in North Carolina | Indeed"
          → "Quality Engineer"
        - "Quality & Regulatory jobs at Thermo Fisher Scientific"
          → "Quality & Regulatory"

        Args:
            raw_title: Raw title string from search API

        Returns:
            Clean job title without location or source metadata
        """
        import re

        if not raw_title:
            return ""

        title = raw_title.strip()

        # Remove leading count patterns like "19 " or "100+ "
        title = re.sub(r'^\d+\+?\s+', '', title)

        # Remove "Jobs, Employment in Location | Source" pattern (Indeed common format)
        title = re.sub(r'\s+Jobs,\s+Employment\s+in\s+.+$', '', title, flags=re.IGNORECASE)

        # Remove source suffixes with pipe separator: " | Indeed", " | LinkedIn"
        sources = [
            'Indeed.com', 'Indeed', 'LinkedIn', 'Glassdoor', 'ZipRecruiter',
            'Monster', 'CareerBuilder', 'SimplyHired', 'jobs.com', 'Salary.com'
        ]
        for source in sources:
            # Handle pipe separator: " | Source"
            if f' | {source}' in title:
                title = title.split(f' | {source}')[0]
            elif f'| {source}' in title:
                title = title.split(f'| {source}')[0]
            # Handle dash separator: " - Source"
            elif f' - {source}' in title:
                title = title.split(f' - {source}')[0]
            elif f'- {source}' in title:
                title = title.split(f'- {source}')[0]

        # Remove trailing metadata patterns
        # Pattern: "jobs in Location (X new)" or "jobs at Company"
        title = re.sub(r'\s+jobs\s+(in|at)\s+.+$', '', title, flags=re.IGNORECASE)

        # Remove US location patterns: "City, ST 12345"
        title = re.sub(r'\s+-\s+[A-Z][a-z]+,\s+[A-Z]{2}\s+\d{5}.*$', '', title)

        # Remove generic location patterns: "- City, Country" or "- Location"
        title = re.sub(r'\s+-\s+[A-Z][a-z]+.*,\s+[A-Z][a-z]+.*$', '', title)

        # Remove "- Careers - Domain.com" pattern (Myworkdayjobs, Greenhouse, etc.)
        title = re.sub(r'\s+-\s+Careers\s+-\s+\w+\.\w+.*$', '', title, flags=re.IGNORECASE)

        # Remove "- Jobs - Domain.com" pattern
        title = re.sub(r'\s+-\s+Jobs\s+-\s+\w+\.\w+.*$', '', title, flags=re.IGNORECASE)

        # Remove trailing domain patterns: "- Domain.com" or "- Subdomain.domain.com"
        title = re.sub(r'\s+-\s+[\w-]+\.[\w.-]+\s*$', '', title, flags=re.IGNORECASE)

        # Aggressive fallback: if title still has " - " followed by metadata keywords, take first part
        if ' - ' in title:
            parts = title.split(' - ')
            # Check if latter parts look like metadata (contain job boards, domains, or keywords)
            if len(parts) > 1:
                last_part = parts[-1].lower()
                if any(keyword in last_part for keyword in ['careers', 'jobs', '.com', '.org', '.io', 'employment', 'myworkday']):
                    title = parts[0]

        # Clean up any trailing dashes, pipes, or extra whitespace
        title = re.sub(r'\s*[-|]\s*$', '', title).strip()

        return title

    def _ensure_url_protocol(self, url: str) -> str:
        """
        Ensure URL has http:// or https:// protocol.

        Args:
            url: URL that may or may not have protocol

        Returns:
            URL with protocol guaranteed
        """
        if not url:
            return ""

        url = url.strip()

        # Already has protocol
        if url.startswith('http://') or url.startswith('https://'):
            return url

        # Add https:// as default
        return f"https://{url}"

    def _build_reliable_job_url(
        self,
        company: Dict[str, Any],
        job_title: str,
        original_link: str
    ) -> str:
        """
        Build a reliable URL for job search, preferring company careers page over unreliable job board links.

        Serper returns links that often:
        - Point to job board search results (not specific jobs)
        - Go to company homepages (not careers pages)
        - Become stale and return 404s

        This method builds a better fallback strategy.

        Args:
            company: Company object with website field
            job_title: Clean job title for search
            original_link: Original link from Serper (often unreliable)

        Returns:
            Best available URL for the user to find the job
        """
        company_website = self._ensure_url_protocol(company.get("website", ""))

        # If the original link is from the company's own domain, trust it
        if original_link and company_website:
            from urllib.parse import urlparse
            original_domain = urlparse(original_link).netloc
            company_domain = urlparse(company_website).netloc

            # Remove www. for comparison
            original_domain = original_domain.replace("www.", "")
            company_domain = company_domain.replace("www.", "")

            if original_domain == company_domain:
                # Link is from company domain, likely their careers page - use it
                return self._ensure_url_protocol(original_link)

        # Otherwise, build a reliable fallback to company careers page
        if company_website:
            # Clean up website URL (already has protocol from line 246)
            website = company_website.rstrip('/')

            # Most companies use /careers or /jobs
            # Return the careers page as a reliable fallback
            return f"{website}/careers"

        # Last resort: return original link even if unreliable
        return self._ensure_url_protocol(original_link) if original_link else "#"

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
        role: Optional[str] = None,
        skills: Optional[List[str]] = None,
        user_profile: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Search for jobs at a specific company using Serper.dev with role-specific filtering.

        Args:
            company_name: Name of the company to search
            location: Location filter (e.g., "Amsterdam")
            industry: Industry keywords (e.g., "fintech", "AI")
            role: Role keywords (e.g., "backend developer", "ML engineer")
            skills: User's skills (e.g., ["Python", "TensorFlow"])
            user_profile: Full user profile object with target_role, current_role, etc.

        Returns:
            {
                "has_jobs": bool,           # Whether matching jobs were found
                "job_count": int,            # Estimated number of jobs found
                "sample_titles": List[str],  # Sample job titles found
                "job_urls": List[str],       # URLs to job postings
                "job_postings": List[Dict],  # Full job posting details with relevance scores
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

        # Build query with profile fallback
        query = self._build_search_query(company_name, location, industry, role, skills, user_profile)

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

                    # Analyze with role awareness
                    result = self._analyze_search_results(
                        data,
                        company_name,
                        query,
                        target_role=role or (user_profile.get("target_role") if user_profile else None),
                        target_skills=skills
                    )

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
        query: str,
        target_role: Optional[str] = None,
        target_skills: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """
        Analyze Serper.dev search results with role-specific filtering.

        Looks for job-related signals in:
        1. Organic search results (titles, snippets, URLs)
        2. Role relevance scoring (NEW)
        3. Skill matching (NEW)

        Args:
            data: Raw Serper.dev API response
            company_name: Company being searched
            query: Search query used
            target_role: User's target role (e.g., "ML Engineer")
            target_skills: User's skills (e.g., ["Python", "TensorFlow"])

        Returns:
            Job verification result dictionary with relevance scores
        """
        job_postings = []  # Store job postings with relevance scores
        confidence_score = 0.0

        # Extract role keywords for matching
        role_keywords = []
        if target_role:
            role_keywords = self._extract_role_keywords(target_role)
            logger.debug(f"[serper] Role keywords: {role_keywords}")

        # Job-related keywords for initial filtering
        job_keywords = [
            "career", "careers", "job", "jobs", "hiring", "vacancy", "vacancies",
            "opening", "openings", "position", "positions", "apply", "application",
            "recruitment", "recruiting", "join our team", "work at", "work with us"
        ]

        # Get organic search results
        organic_results = data.get("organic", [])

        for result in organic_results[:10]:  # Analyze top 10 results
            title = (result.get("title") or "").lower()
            snippet = (result.get("snippet") or "").lower()
            link = result.get("link", "")

            # Step 1: Check if job-related (broad filter)
            is_job_related = any(keyword in title or keyword in snippet for keyword in job_keywords)

            if not is_job_related:
                continue

            # Step 2: Calculate role relevance score (NEW)
            relevance_score = self._calculate_role_relevance(
                title=title,
                snippet=snippet,
                target_role=target_role,
                role_keywords=role_keywords,
                target_skills=target_skills
            )

            # Step 3: Filter by relevance threshold
            if relevance_score >= 0.5:  # Only medium+ matches
                raw_title = result.get("title", "")
                clean_title = self._clean_job_title(raw_title)

                job_postings.append({
                    "title": clean_title,
                    "description": result.get("snippet", ""),
                    "link": link,
                    "source": result.get("source", ""),
                    "relevance_score": relevance_score  # NEW
                })
                logger.debug(
                    f"[serper] Matched job (score={relevance_score:.2f}): {clean_title}"
                )

        # Sort by relevance score (highest first)
        job_postings.sort(key=lambda x: x["relevance_score"], reverse=True)

        # Calculate overall confidence
        if job_postings:
            # Average relevance of top 3 jobs
            avg_relevance = sum(j["relevance_score"] for j in job_postings[:3]) / min(3, len(job_postings))
            confidence_score = avg_relevance
        else:
            confidence_score = 0.0

        has_jobs = confidence_score >= 0.5  # Stricter threshold (was 0.3)

        result = {
            "has_jobs": has_jobs,
            "job_count": len(job_postings),
            "sample_titles": [j["title"] for j in job_postings[:5]],
            "job_urls": [j["link"] for j in job_postings[:5]],
            "job_postings": job_postings[:5],  # Top 5 by relevance
            "confidence": round(confidence_score, 2),
            "search_query": query,
            "error": None
        }

        logger.info(
            f"[serper] {company_name}: "
            f"has_jobs={has_jobs}, "
            f"confidence={result['confidence']}, "
            f"job_count={len(job_postings)}, "
            f"target_role={target_role or 'none'}"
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

        # Extract search context (including profile data)
        location = search_context.get("location")
        industry = search_context.get("target_industry")
        role = search_context.get("target_role")
        skills = search_context.get("skills")  # NEW
        user_profile = search_context.get("user_profile")  # NEW

        logger.debug(
            f"[{thread_id}] [serper] Search context: "
            f"role={role}, skills={skills}, "
            f"profile_target_role={user_profile.get('target_role') if user_profile else None}"
        )

        # Create verification tasks for all companies (parallel)
        tasks = []
        for company in companies:
            company_name = company.get("name", "")
            task = self.search_jobs(
                company_name,
                location,
                industry,
                role,
                skills=skills,           # NEW
                user_profile=user_profile  # NEW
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
                    f"[{thread_id}] [serper] Error verifying {company.get('name')}: {verification}"
                )
                continue

            # STRICTER: Only include companies with confidence >= 0.5 (role-specific match)
            if verification.get("has_jobs", False) and verification.get("confidence", 0) >= 0.5:
                # Add verification metadata to company
                company["job_verification"] = {
                    "verified": True,
                    "confidence": verification["confidence"],
                    "job_count": verification["job_count"],
                    "sample_titles": verification["sample_titles"],
                    "job_postings": verification.get("job_postings", []),
                    "verified_at": datetime.now().isoformat(),
                    "method": "serper_role_specific"  # Updated method name
                }

                # IMPORTANT: Also add to top-level fields for frontend compatibility
                # Frontend components (InlineCompanyCard.tsx) look for these fields
                company["active_job_count"] = verification["job_count"]
                company["is_hiring"] = True

                # NEW: Add best matching job (first one, already sorted by relevance) for display on company card
                job_postings = verification.get("job_postings", [])
                if job_postings:
                    best_job = job_postings[0]  # Take the first/best matching job (sorted by relevance_score)
                    job_title = best_job.get("title", "")
                    original_link = best_job.get("link", "")

                    # Build reliable URL - prefer company careers page over unreliable job board links
                    reliable_link = self._build_reliable_job_url(
                        company=company,
                        job_title=job_title,
                        original_link=original_link
                    )

                    company["featured_job"] = {
                        "title": job_title,
                        "description": best_job.get("description", "")[:200],  # Truncate to 200 chars
                        "link": reliable_link,  # Use reliable link instead of potentially broken job board link
                        "source": best_job.get("source", ""),
                        "relevance_score": best_job.get("relevance_score", 0.0)  # NEW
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

    def _extract_role_keywords(self, role: str) -> List[str]:
        """
        Extract keywords from a role string for matching.

        Examples:
            "Machine Learning Engineer" -> ["machine", "learning", "engineer", "ml", "ai"]
            "Backend Developer" -> ["backend", "developer", "software", "engineer"]
            "Product Manager" -> ["product", "manager", "pm"]

        Args:
            role: Target role string

        Returns:
            List of keywords and synonyms for matching
        """
        role_lower = role.lower()
        keywords = role_lower.split()

        # Common role synonyms for better matching
        synonyms = {
            "ml": ["machine learning", "ai", "artificial intelligence", "data science"],
            "backend": ["back-end", "server-side", "api", "backend"],
            "frontend": ["front-end", "ui", "web", "frontend", "client-side"],
            "fullstack": ["full-stack", "full stack", "fullstack"],
            "pm": ["product manager", "product management"],
            "engineer": ["developer", "programmer", "software engineer"],
            "data": ["data science", "data analytics", "data engineering"],
            "devops": ["dev ops", "sre", "site reliability"],
        }

        # Expand keywords with synonyms
        expanded = set(keywords)
        for keyword in keywords:
            if keyword in synonyms:
                expanded.update(synonyms[keyword])

        return list(expanded)

    def _calculate_role_relevance(
        self,
        title: str,
        snippet: str,
        target_role: Optional[str],
        role_keywords: List[str],
        target_skills: Optional[List[str]]
    ) -> float:
        """
        Calculate how well a job posting matches the target role.

        Scoring criteria:
        - 0.9-1.0: Exact role match in title
        - 0.6-0.8: Role keywords in title or snippet
        - 0.4-0.5: Skills match but not role
        - 0.0-0.3: Generic job posting (filter out)

        Args:
            title: Job posting title
            snippet: Job posting description/snippet
            target_role: User's target role
            role_keywords: Extracted role keywords
            target_skills: User's skills

        Returns:
            Relevance score (0.0-1.0)
        """
        score = 0.0

        if not target_role:
            # No target role specified, accept any job-related result
            return 0.7  # Medium confidence

        title_lower = title.lower()
        snippet_lower = snippet.lower()

        # Exact role match in title (highest score)
        if target_role.lower() in title_lower:
            score = 0.95
            logger.debug(f"[serper] Exact role match in title: {title}")

        # Role keywords in title
        elif any(keyword in title_lower for keyword in role_keywords):
            score = 0.75
            logger.debug(f"[serper] Role keywords in title: {title}")

        # Role keywords in snippet
        elif any(keyword in snippet_lower for keyword in role_keywords):
            score = 0.60
            logger.debug(f"[serper] Role keywords in snippet")

        # Skills match (fallback)
        elif target_skills:
            skill_matches = sum(
                1 for skill in target_skills
                if skill.lower() in title_lower or skill.lower() in snippet_lower
            )
            if skill_matches > 0:
                score = 0.4 + (0.1 * min(skill_matches, 3))  # 0.4-0.7 based on skill matches
                logger.debug(f"[serper] {skill_matches} skill matches found")

        else:
            # Generic job posting with no role/skill match
            score = 0.2
            logger.debug(f"[serper] Generic job posting, low relevance")

        return score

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
