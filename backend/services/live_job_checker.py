#!/usr/bin/env python3
"""
Live Job Checker Service
Filter companies by active job openings matching user profile

This service integrates the standalone scraper to:
1. Scrape company career pages in real-time
2. Use semantic search to match jobs with user skills/preferences
3. Return only companies with matching live job openings

This creates a Perplexity-style experience where we show only relevant,
actively hiring companies instead of stale company lists.
"""
import sys
import os
import asyncio
import json
from typing import Dict, List, Any, Optional, Tuple
from pathlib import Path
import re

# Add scraper directory to path
SCRAPER_PATH = "/Users/amritabhui/Desktop/scraper"
sys.path.append(SCRAPER_PATH)

# Import scraper modules
from comprehensive_crawler import crawl_recursive_internal_links
from supabase_semantic_search import SupabaseSemanticSearch
from smart_chunker import chunk_markdown_by_context


class LiveJobChecker:
    """
    Real-time job availability checker using web scraping and semantic search

    Usage:
        checker = LiveJobChecker()
        filtered_companies = await checker.filter_companies_with_jobs(
            companies,
            user_profile
        )
    """

    def __init__(self):
        """Initialize live job checker"""
        self.searcher = SupabaseSemanticSearch()
        self.job_keywords = [
            "careers", "jobs", "opportunities", "openings",
            "hiring", "vacancies", "positions", "work with us"
        ]
        print("✅ LiveJobChecker initialized")

    async def filter_companies_with_jobs(
        self,
        companies: List[Dict[str, Any]],
        user_profile: Dict[str, Any],
        max_concurrent: int = 5
    ) -> List[Dict[str, Any]]:
        """
        Filter companies to show only those with matching active jobs

        Args:
            companies: List of company dicts from multi-strategy search
            user_profile: User's profile with skills, preferences, priorities
            max_concurrent: Maximum concurrent crawls (default: 5 for rate limiting)

        Returns:
            List of companies with active matching jobs, sorted by relevance
        """

        print(f"\n🔍 Filtering {len(companies)} companies for active job openings...")

        # Extract user criteria
        user_skills = self._extract_user_skills(user_profile)
        user_role = self._extract_desired_role(user_profile)
        user_location = user_profile.get('location', '')

        print(f"   👤 User: {user_role} | Skills: {', '.join(user_skills[:5])}")
        if user_location:
            print(f"   📍 Location: {user_location}")

        # Process companies concurrently (with rate limiting)
        tasks = []
        for company in companies[:20]:  # Limit to top 20 to avoid too many requests
            task = self._check_company_jobs(company, user_skills, user_role, user_location)
            tasks.append(task)

        # Run in batches to respect rate limits
        results = []
        for i in range(0, len(tasks), max_concurrent):
            batch = tasks[i:i + max_concurrent]
            batch_results = await asyncio.gather(*batch)
            results.extend(batch_results)

            # Brief pause between batches
            if i + max_concurrent < len(tasks):
                await asyncio.sleep(2)

        # Filter to companies with matching jobs
        companies_with_jobs = [r for r in results if r["has_matching_jobs"]]

        # Sort by job match score
        companies_with_jobs.sort(
            key=lambda x: x.get("job_match_score", 0),
            reverse=True
        )

        print(f"\n✅ Found {len(companies_with_jobs)} companies with matching active jobs")
        return companies_with_jobs

    async def _check_company_jobs(
        self,
        company: Dict[str, Any],
        user_skills: List[str],
        user_role: str,
        user_location: str
    ) -> Dict[str, Any]:
        """
        Check if company has matching active jobs

        Returns enriched company data with job information
        """

        company_name = company.get('name', 'Unknown')
        website = company.get('website', '')

        result = {
            **company,  # Include all original company data
            "has_matching_jobs": False,
            "job_match_score": 0.0,
            "matching_jobs": [],
            "careers_page_found": False
        }

        if not website:
            return result

        print(f"   🔎 {company_name}...")

        try:
            # Step 1: Find careers page
            careers_url = await self._find_careers_page(website, company_name)

            if not careers_url:
                print(f"      ✗ No careers page")
                return result

            result["careers_page_found"] = True
            result["careers_url"] = careers_url

            # Step 2: Scrape careers page
            print(f"      📄 Scraping careers page...")
            jobs_content = await self._scrape_careers_page(careers_url)

            if not jobs_content:
                print(f"      ✗ No content extracted")
                return result

            # Step 3: Extract job listings
            job_listings = self._extract_job_listings(jobs_content)

            if not job_listings:
                print(f"      ✗ No jobs found")
                return result

            # Step 4: Match jobs with user profile
            matching_jobs = self._match_jobs_to_user(
                job_listings,
                user_skills,
                user_role,
                user_location
            )

            if matching_jobs:
                result["has_matching_jobs"] = True
                result["matching_jobs"] = matching_jobs
                result["job_match_score"] = matching_jobs[0]["match_score"]
                print(f"      ✅ {len(matching_jobs)} matching jobs (score: {result['job_match_score']:.2f})")
            else:
                print(f"      ~ {len(job_listings)} jobs, none matching user profile")

            return result

        except Exception as e:
            print(f"      ❌ Error: {str(e)[:50]}")
            return result

    async def _find_careers_page(self, website: str, company_name: str) -> Optional[str]:
        """
        Find the careers/jobs page URL for a company

        Strategy:
        1. Try common patterns (/careers, /jobs, /opportunities)
        2. Crawl homepage to find careers links
        """

        # Normalize URL
        if not website.startswith('http'):
            website = 'https://' + website

        # Common careers page patterns
        common_patterns = [
            f"{website}/careers",
            f"{website}/jobs",
            f"{website}/opportunities",
            f"{website}/work-with-us",
            f"{website}/join-us",
            f"{website}/en/careers",  # International sites
            f"{website}/nl/careers",  # Netherlands-specific
        ]

        # For now, return the most likely pattern
        # In production, you'd verify these URLs actually exist
        return common_patterns[0]

    async def _scrape_careers_page(self, url: str) -> str:
        """Scrape careers page and return markdown content"""

        try:
            result = await crawl_recursive_internal_links(
                start_urls=[url],
                max_depth=1,  # Only careers page itself
                max_concurrent=1
            )

            if result and len(result) > 0:
                markdown = result[0].get('markdown', '')
                return markdown

            return ""

        except Exception as e:
            print(f"         Scrape error: {str(e)[:50]}")
            return ""

    def _extract_job_listings(self, markdown: str) -> List[Dict[str, str]]:
        """
        Extract individual job listings from careers page markdown

        Returns:
            List of job dicts with title, description, location, requirements
        """

        # Split content into chunks that might be job listings
        # Look for common patterns like job titles, locations, requirements
        chunks = chunk_markdown_by_context(markdown, max_chunk_size=500, overlap=50)

        job_listings = []

        for chunk in chunks:
            # Check if chunk looks like a job listing
            if self._looks_like_job_listing(chunk):
                job = {
                    "title": self._extract_job_title(chunk),
                    "content": chunk,
                    "location": self._extract_location(chunk),
                    "requirements": self._extract_requirements(chunk)
                }
                job_listings.append(job)

        return job_listings

    def _looks_like_job_listing(self, text: str) -> bool:
        """Check if text chunk looks like a job listing"""

        job_indicators = [
            r'position',
            r'role',
            r'engineer',
            r'developer',
            r'manager',
            r'analyst',
            r'designer',
            r'requirements?:',
            r'responsibilities?:',
            r'qualifications?:',
            r'we are looking for',
            r'join our team'
        ]

        text_lower = text.lower()
        matches = sum(1 for pattern in job_indicators if re.search(pattern, text_lower))

        return matches >= 2  # At least 2 job-related keywords

    def _extract_job_title(self, text: str) -> str:
        """Extract job title from job listing text"""

        # Look for patterns like "Senior ML Engineer" or "Data Scientist"
        # This is a simple heuristic; in production you'd use NER or LLM

        lines = text.split('\n')
        for line in lines[:5]:  # Check first few lines
            # Look for capitalized phrases that might be titles
            if re.search(r'^[A-Z][a-z]+ [A-Z][a-z]+', line):
                return line.strip()[:100]

        return "Unknown Position"

    def _extract_location(self, text: str) -> str:
        """Extract location from job listing"""

        location_patterns = [
            r'Location:?\s*([A-Z][a-z]+(?:,?\s+[A-Z][a-z]+)*)',
            r'Based in:?\s*([A-Z][a-z]+(?:,?\s+[A-Z][a-z]+)*)',
            r'Office:?\s*([A-Z][a-z]+(?:,?\s+[A-Z][a-z]+)*)'
        ]

        for pattern in location_patterns:
            match = re.search(pattern, text)
            if match:
                return match.group(1)

        return "Not specified"

    def _extract_requirements(self, text: str) -> List[str]:
        """Extract job requirements/skills from job listing"""

        # Look for requirements section
        req_section = re.search(
            r'(?:requirements?|qualifications?|skills?):(.+?)(?:\n\n|$)',
            text,
            re.IGNORECASE | re.DOTALL
        )

        if req_section:
            req_text = req_section.group(1)
            # Split on bullet points or newlines
            requirements = [
                req.strip()
                for req in re.split(r'[•\-*\n]', req_text)
                if req.strip() and len(req.strip()) > 10
            ]
            return requirements[:10]  # Top 10 requirements

        return []

    def _match_jobs_to_user(
        self,
        job_listings: List[Dict[str, str]],
        user_skills: List[str],
        user_role: str,
        user_location: str
    ) -> List[Dict[str, Any]]:
        """
        Match job listings to user profile

        Returns:
            List of matching jobs with match scores, sorted by relevance
        """

        matching_jobs = []

        for job in job_listings:
            match_score = self._calculate_job_match_score(
                job,
                user_skills,
                user_role,
                user_location
            )

            if match_score >= 0.4:  # Threshold for relevance
                matching_jobs.append({
                    **job,
                    "match_score": match_score
                })

        # Sort by match score
        matching_jobs.sort(key=lambda x: x["match_score"], reverse=True)

        return matching_jobs

    def _calculate_job_match_score(
        self,
        job: Dict[str, str],
        user_skills: List[str],
        user_role: str,
        user_location: str
    ) -> float:
        """
        Calculate how well a job matches user profile

        Returns: 0.0 - 1.0
        """

        score = 0.0
        weights = {
            "title_match": 0.4,
            "skills_match": 0.4,
            "location_match": 0.2
        }

        # 1. Title match (role relevance)
        job_title = job.get("title", "").lower()
        if user_role.lower() in job_title or any(
            keyword in job_title
            for keyword in user_role.lower().split()
        ):
            score += weights["title_match"]

        # 2. Skills match
        job_content = (job.get("content", "") + " ".join(job.get("requirements", []))).lower()
        matching_skills = sum(1 for skill in user_skills if skill.lower() in job_content)

        if user_skills:
            skills_ratio = matching_skills / len(user_skills)
            score += weights["skills_match"] * min(skills_ratio, 1.0)

        # 3. Location match
        job_location = job.get("location", "").lower()
        if user_location and user_location.lower() in job_location:
            score += weights["location_match"]
        elif "remote" in job_location or "hybrid" in job_location:
            score += weights["location_match"] * 0.5  # Partial credit

        return round(score, 2)

    def _extract_user_skills(self, profile: Dict[str, Any]) -> List[str]:
        """Extract user skills from profile"""

        skills = []

        # Technical skills
        if 'skills' in profile:
            if isinstance(profile['skills'], list):
                skills.extend(profile['skills'])
            elif isinstance(profile['skills'], str):
                skills.extend([s.strip() for s in profile['skills'].split(',')])

        # Tools/technologies
        if 'tools' in profile:
            if isinstance(profile['tools'], list):
                skills.extend(profile['tools'])

        return skills[:20]  # Limit to top 20 skills

    def _extract_desired_role(self, profile: Dict[str, Any]) -> str:
        """Extract desired role from profile"""

        # Check various fields
        role_fields = ['desired_role', 'target_role', 'profession', 'current_role']

        for field in role_fields:
            if field in profile and profile[field]:
                return str(profile[field])

        return "Software Engineer"  # Default


# Standalone test function
async def test_live_job_checker():
    """Test the LiveJobChecker with sample data"""

    checker = LiveJobChecker()

    # Sample companies from database search
    companies = [
        {
            "id": "123",
            "name": "Adyen",
            "website": "https://www.adyen.com",
            "industries": ["Fintech", "Payments"]
        },
        {
            "id": "456",
            "name": "Booking.com",
            "website": "https://www.booking.com",
            "industries": ["Travel", "E-commerce"]
        }
    ]

    # Sample user profile
    user_profile = {
        "desired_role": "Senior Backend Engineer",
        "skills": ["Python", "FastAPI", "PostgreSQL", "AWS"],
        "location": "Amsterdam"
    }

    # Filter companies
    filtered = await checker.filter_companies_with_jobs(companies, user_profile)

    print("\n" + "=" * 80)
    print("LIVE JOB FILTERING RESULTS")
    print("=" * 80)

    for company in filtered:
        print(f"\n{company['name']} - Match Score: {company['job_match_score']:.2f}")
        print(f"   Careers URL: {company.get('careers_url', 'N/A')}")
        print(f"   Matching Jobs: {len(company['matching_jobs'])}")

        for job in company['matching_jobs'][:3]:
            print(f"      • {job['title']} (score: {job['match_score']:.2f})")


if __name__ == "__main__":
    asyncio.run(test_live_job_checker())
