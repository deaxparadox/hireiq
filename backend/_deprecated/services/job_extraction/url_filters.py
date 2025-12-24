"""
URL Filtering Module

Smart URL filtering for job pages - keeps company career pages, blocks aggregators.
"""

import logging
import re
from typing import List
from urllib.parse import urlparse

logger = logging.getLogger(__name__)


class URLFilter:
    """
    Smart URL filtering for job pages.

    Filters URLs to:
    1. Keep only company domain URLs (not aggregators)
    2. Ensure URL contains job/career path patterns
    3. Limit to max N URLs per company
    """

    # Job page path patterns (regex)
    JOB_PATH_PATTERNS = [
        r'/careers?/',
        r'/jobs?/',
        r'/join/',
        r'/positions?/',
        r'/opportunities/',
        r'/openings?/',
        r'/vacancies/',
        r'/work-with-us/',
        r'/apply/',
    ]

    # Job aggregator domains to block
    AGGREGATOR_DOMAINS = [
        'indeed.com',
        'linkedin.com',
        'glassdoor.com',
        'ziprecruiter.com',
        'monster.com',
        'careerbuilder.com',
        'simplyhired.com',
        'jobs.com',
        'jooble.org',
        'jooble.com',
        'adzuna.com',
        'talent.com',
        'jobstreet.com',
        'seek.com',
        'totaljobs.com',
    ]

    def __init__(self):
        # Compile regex patterns for efficiency
        self.path_pattern = re.compile('|'.join(self.JOB_PATH_PATTERNS), re.IGNORECASE)

    def filter_urls(
        self,
        urls: List[str],
        company_domain: str,
        max_urls: int = 3
    ) -> List[str]:
        """
        Filter URLs to company career pages only.

        Process:
        1. Parse URL and extract domain
        2. Check if domain matches company (not aggregator)
        3. Check if path contains job/career keywords
        4. Limit to max_urls

        Args:
            urls: List of URLs from Serper API
            company_domain: Company website domain (e.g., "adyen.com")
            max_urls: Maximum URLs to return (default: 3)

        Returns:
            Filtered list of company career page URLs

        Examples:
            >>> filter = URLFilter()
            >>> urls = [
            ...     "https://adyen.com/careers/backend-engineer",
            ...     "https://linkedin.com/jobs/adyen",
            ...     "https://adyen.com/jobs/senior-developer"
            ... ]
            >>> filter.filter_urls(urls, "adyen.com", max_urls=3)
            ["https://adyen.com/careers/backend-engineer", "https://adyen.com/jobs/senior-developer"]
        """
        filtered = []

        # Normalize company domain (remove www, lowercase)
        normalized_company_domain = self._normalize_domain(company_domain)

        for url in urls:
            # Skip empty URLs
            if not url or not isinstance(url, str):
                continue

            try:
                # Parse URL
                parsed = urlparse(url)
                url_domain = parsed.netloc
                url_path = parsed.path.lower()

                # Normalize URL domain
                normalized_url_domain = self._normalize_domain(url_domain)

                # Check 1: Must match company domain (not aggregator)
                if not self._is_company_domain(normalized_url_domain, normalized_company_domain):
                    logger.debug(
                        f"[url_filter] Blocked (domain mismatch): {url_domain} != {company_domain}"
                    )
                    continue

                # Check 2: Must contain job/career path pattern
                if not self.path_pattern.search(url_path):
                    logger.debug(
                        f"[url_filter] Blocked (no job path): {url_path}"
                    )
                    continue

                # Check 3: Must not be an aggregator
                if self._is_aggregator(url_domain):
                    logger.debug(
                        f"[url_filter] Blocked (aggregator): {url_domain}"
                    )
                    continue

                # Passed all filters - add to results
                filtered.append(url)
                logger.debug(f"[url_filter] ✓ Accepted: {url}")

                # Stop if we hit max_urls
                if len(filtered) >= max_urls:
                    break

            except Exception as e:
                logger.warning(f"[url_filter] Error parsing URL {url}: {e}")
                continue

        logger.info(
            f"[url_filter] Filtered {len(urls)} URLs → {len(filtered)} company career pages "
            f"(domain: {company_domain})"
        )

        return filtered

    def _normalize_domain(self, domain: str) -> str:
        """
        Normalize domain for comparison.

        - Remove www. prefix
        - Lowercase
        - Strip whitespace

        Args:
            domain: Domain string

        Returns:
            Normalized domain
        """
        if not domain:
            return ""

        domain = domain.lower().strip()

        # Remove www. prefix
        if domain.startswith('www.'):
            domain = domain[4:]

        return domain

    def _is_company_domain(self, url_domain: str, company_domain: str) -> bool:
        """
        Check if URL domain matches company domain.

        Handles:
        - Exact match: adyen.com == adyen.com
        - Subdomain match: careers.adyen.com contains adyen.com

        Args:
            url_domain: Normalized URL domain
            company_domain: Normalized company domain

        Returns:
            True if domains match
        """
        if not url_domain or not company_domain:
            return False

        # Exact match
        if url_domain == company_domain:
            return True

        # Subdomain match (e.g., careers.adyen.com)
        if url_domain.endswith(f'.{company_domain}'):
            return True

        # Company domain is subdomain of URL domain (e.g., adyen.com vs careers.adyen.com)
        if company_domain.endswith(f'.{url_domain}'):
            return True

        return False

    def _is_aggregator(self, domain: str) -> bool:
        """
        Check if domain is a job aggregator.

        Args:
            domain: Domain to check

        Returns:
            True if domain is an aggregator
        """
        normalized = self._normalize_domain(domain)

        for aggregator in self.AGGREGATOR_DOMAINS:
            # Check if domain matches or is subdomain of aggregator
            if normalized == aggregator or normalized.endswith(f'.{aggregator}'):
                return True

        return False
