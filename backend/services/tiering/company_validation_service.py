# backend/services/company_validation_service.py

import asyncio
import logging
import time
from typing import Dict, List, Optional, Tuple
from urllib.parse import urlparse
import aiohttp
from datetime import datetime, timedelta
from config.settings import settings

logger = logging.getLogger(__name__)

class CompanyValidationService:
    """
    Service for validating LLM-generated company data, specifically website URLs.
    Ensures only companies with verified, accessible websites are shown to users.
    """
    
    def __init__(self):
        self.validation_cache: Dict[str, Tuple[bool, datetime]] = {}
        self.cache_duration = timedelta(hours=settings.validation_cache_hours)
        self.request_timeout = settings.validation_timeout_seconds
        self.max_retries = settings.validation_max_retries
        
    async def validate_companies(self, companies: List[Dict]) -> List[Dict]:
        """
        Validate a list of companies and return only those with verified websites.
        
        Args:
            companies: List of company dictionaries with 'website' field
            
        Returns:
            List of companies with verified, accessible websites
        """
        if not companies:
            return []
            
        logger.info(f"🔍 Starting validation of {len(companies)} companies")
        start_time = time.time()
        
        # Extract unique websites to avoid duplicate validation
        unique_websites = {}
        for i, company in enumerate(companies):
            website = company.get('website', '').strip()
            if website:
                if website not in unique_websites:
                    unique_websites[website] = []
                unique_websites[website].append(i)
        
        logger.info(f"📊 Found {len(unique_websites)} unique websites to validate")
        
        # Validate websites concurrently
        validation_tasks = []
        for website in unique_websites.keys():
            task = self._validate_single_website(website)
            validation_tasks.append(task)
        
        # Wait for all validations to complete
        validation_results = await asyncio.gather(*validation_tasks, return_exceptions=True)
        
        # Build validation map
        website_validity = {}
        for website, result in zip(unique_websites.keys(), validation_results):
            if isinstance(result, Exception):
                logger.error(f"❌ Validation exception for {website}: {result}")
                website_validity[website] = False
            else:
                website_validity[website] = result
        
        # Filter companies based on validation results
        valid_companies = []
        invalid_count = 0
        
        for company in companies:
            website = company.get('website', '').strip()
            if not website:
                logger.warning(f"⚠️ Company '{company.get('name', 'Unknown')}' has no website - removing")
                invalid_count += 1
                continue
                
            is_valid = website_validity.get(website, False)
            if is_valid:
                # Add validation metadata
                company['validation_status'] = 'verified'
                company['validated_at'] = datetime.now().isoformat()
                valid_companies.append(company)
            else:
                logger.warning(f"❌ Removing company '{company.get('name', 'Unknown')}' - invalid website: {website}")
                invalid_count += 1
        
        validation_time = time.time() - start_time
        success_rate = len(valid_companies) / len(companies) * 100 if companies else 0
        
        logger.info(f"✅ Validation complete: {len(valid_companies)}/{len(companies)} companies verified "
                   f"({success_rate:.1f}% success rate) in {validation_time:.2f}s")
        
        if invalid_count > 0:
            logger.info(f"🚫 Filtered out {invalid_count} companies with invalid/dead websites")
        
        return valid_companies
    
    async def _validate_single_website(self, website: str) -> bool:
        """
        Validate a single website URL.
        
        Args:
            website: The website URL to validate
            
        Returns:
            True if website is accessible, False otherwise
        """
        if not website or not isinstance(website, str):
            return False
            
        # Check cache first
        cached_result = self._get_cached_result(website)
        if cached_result is not None:
            logger.debug(f"📋 Using cached validation for {website}: {cached_result}")
            return cached_result
        
        # Normalize URL
        normalized_url = self._normalize_url(website)
        if not normalized_url:
            logger.debug(f"❌ Invalid URL format: {website}")
            self._cache_result(website, False)
            return False
        
        # Validate with retries
        for attempt in range(self.max_retries + 1):
            try:
                is_valid = await self._check_url_accessibility(normalized_url)
                self._cache_result(website, is_valid)
                
                if is_valid:
                    logger.debug(f"✅ Website valid: {website}")
                else:
                    logger.debug(f"❌ Website invalid: {website}")
                
                return is_valid
                
            except (aiohttp.ClientError, asyncio.TimeoutError, TimeoutError, ValueError, TypeError, RuntimeError) as e:
                # TD1-2: Avoid blind exception handling; URL validation retries should degrade on expected transport/shape errors.
                if attempt < self.max_retries:
                    logger.debug(f"⚠️ Validation attempt {attempt + 1} failed for {website}: {e}")
                    await asyncio.sleep(1)  # Brief delay before retry
                else:
                    logger.warning(f"❌ All validation attempts failed for {website}: {e}")
                    self._cache_result(website, False)
                    return False
        
        return False
    
    async def _check_url_accessibility(self, url: str) -> bool:
        """
        Check if a URL is accessible via HTTP request.
        
        Args:
            url: The normalized URL to check
            
        Returns:
            True if URL returns 2xx or 3xx status, False otherwise
        """
        try:
            timeout = aiohttp.ClientTimeout(total=self.request_timeout)
            
            async with aiohttp.ClientSession(timeout=timeout) as session:
                async with session.head(url, allow_redirects=True, ssl=False) as response:
                    # Consider 2xx and 3xx status codes as valid
                    is_valid = 200 <= response.status < 400
                    
                    if not is_valid:
                        logger.debug(f"❌ HTTP {response.status} for {url}")
                    
                    return is_valid
                    
        except asyncio.TimeoutError:
            logger.debug(f"⏰ Timeout validating {url}")
            return False
        except aiohttp.ClientError as e:
            logger.debug(f"🌐 Network error validating {url}: {e}")
            return False
        except (ValueError, TypeError, RuntimeError, OSError) as e:
            # TD1-2: Avoid blind exception handling; unexpected IO/shape errors should degrade.
            logger.debug(f"❌ Unexpected error validating {url}: {e}")
            return False
    
    def _normalize_url(self, url: str) -> Optional[str]:
        """
        Normalize a URL to ensure it's properly formatted.
        
        Args:
            url: The URL to normalize
            
        Returns:
            Normalized URL or None if invalid
        """
        try:
            url = url.strip()
            
            # Add scheme if missing
            if not url.startswith(('http://', 'https://')):
                url = 'https://' + url
            
            # Parse and validate
            parsed = urlparse(url)
            
            # Must have valid scheme and netloc
            if not parsed.scheme or not parsed.netloc:
                return None
            
            # Avoid obviously fake URLs
            fake_domains = ['example.com', 'company.com', 'website.com', 'site.com']
            if any(fake in parsed.netloc.lower() for fake in fake_domains):
                logger.debug(f"🚫 Detected fake domain: {parsed.netloc}")
                return None
            
            return url
            
        except (ValueError, TypeError) as e:
            # TD1-2: Avoid blind exception handling; URL parsing should degrade on expected input errors.
            logger.debug(f"❌ URL normalization failed for '{url}': {e}")
            return None
    
    def _get_cached_result(self, website: str) -> Optional[bool]:
        """Get cached validation result if still valid."""
        if website in self.validation_cache:
            result, cached_at = self.validation_cache[website]
            if datetime.now() - cached_at < self.cache_duration:
                return result
            else:
                # Remove expired cache entry
                del self.validation_cache[website]
        return None
    
    def _cache_result(self, website: str, is_valid: bool) -> None:
        """Cache validation result with timestamp."""
        self.validation_cache[website] = (is_valid, datetime.now())
    
    def get_validation_stats(self) -> Dict:
        """Get validation statistics for monitoring."""
        total_cached = len(self.validation_cache)
        valid_cached = sum(1 for result, _ in self.validation_cache.values() if result)
        
        return {
            'cache_size': total_cached,
            'valid_cached': valid_cached,
            'invalid_cached': total_cached - valid_cached,
            'cache_hit_rate': f"{valid_cached/total_cached*100:.1f}%" if total_cached > 0 else "0%"
        }
    
    def clear_cache(self) -> None:
        """Clear validation cache."""
        self.validation_cache.clear()
        logger.info("🗑️ Validation cache cleared")


# Global instance for use across the application
validation_service = CompanyValidationService()