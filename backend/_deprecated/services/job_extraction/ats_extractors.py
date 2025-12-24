"""
ATS-Specific Content Extractors

Extractors for popular Applicant Tracking Systems (ATS):
- Greenhouse
- Lever
- Workday

These extractors target specific HTML structures used by each ATS,
providing higher accuracy than generic extraction.
"""

import logging
import json
from typing import Optional
from bs4 import BeautifulSoup

from .readability_extractor import ReadabilityExtractor

logger = logging.getLogger(__name__)


class ATSExtractor:
    """
    ATS-specific extraction methods.

    Each ATS has a unique HTML structure for job postings.
    This class provides extractors for the most common ATS platforms.
    """

    @staticmethod
    def detect_ats(html: str) -> Optional[str]:
        """
        Detect which ATS is being used based on HTML markers.

        Args:
            html: Raw HTML content

        Returns:
            ATS name ('greenhouse', 'lever', 'workday') or None
        """
        if not html:
            return None

        html_lower = html.lower()

        # Greenhouse detection
        if 'greenhouse.io' in html_lower or 'data-greenhouse' in html_lower:
            return 'greenhouse'

        # Lever detection
        if 'lever.co' in html_lower or 'data-qa-' in html_lower:
            return 'lever'

        # Workday detection
        if 'myworkdayjobs.com' in html_lower or 'workday' in html_lower:
            return 'workday'

        return None

    @staticmethod
    def extract_greenhouse(html: str) -> Optional[str]:
        """
        Extract job content from Greenhouse ATS.

        Greenhouse uses JSON-LD structured data with @type: "JobPosting".
        This is the most reliable method for extraction.

        Args:
            html: Raw HTML content

        Returns:
            Clean job text or None
        """
        try:
            soup = BeautifulSoup(html, 'lxml')

            # Method 1: JSON-LD structured data (most reliable)
            json_ld_scripts = soup.find_all('script', type='application/ld+json')

            for script in json_ld_scripts:
                try:
                    data = json.loads(script.string)

                    # Handle both single object and array of objects
                    if isinstance(data, list):
                        data = data[0] if data else {}

                    # Check if this is a JobPosting
                    if data.get('@type') == 'JobPosting':
                        description_html = data.get('description', '')

                        if description_html:
                            # Parse HTML description
                            desc_soup = BeautifulSoup(description_html, 'lxml')
                            text = desc_soup.get_text(separator='\n', strip=True)

                            # Also include title
                            title = data.get('title', '')
                            if title:
                                text = f"{title}\n\n{text}"

                            word_count = len(text.split())
                            if word_count >= 50:
                                logger.info(
                                    f"[ats:greenhouse] ✓ Extracted {word_count} words via JSON-LD"
                                )
                                return text

                except json.JSONDecodeError:
                    continue

            # Method 2: #content div (common Greenhouse pattern)
            content_div = soup.find(id='content')
            if content_div:
                text = content_div.get_text(separator='\n', strip=True)
                word_count = len(text.split())

                if word_count >= 50:
                    logger.info(
                        f"[ats:greenhouse] ✓ Extracted {word_count} words via #content"
                    )
                    return text

            # Method 3: div with class="content"
            content_class = soup.find('div', class_='content')
            if content_class:
                text = content_class.get_text(separator='\n', strip=True)
                word_count = len(text.split())

                if word_count >= 50:
                    logger.info(
                        f"[ats:greenhouse] ✓ Extracted {word_count} words via .content"
                    )
                    return text

            logger.debug("[ats:greenhouse] No Greenhouse content found")
            return None

        except Exception as e:
            logger.error(f"[ats:greenhouse] Extraction error: {e}")
            return None

    @staticmethod
    def extract_lever(html: str) -> Optional[str]:
        """
        Extract job content from Lever ATS.

        Lever uses data-qa attributes for structured content.

        Args:
            html: Raw HTML content

        Returns:
            Clean job text or None
        """
        try:
            soup = BeautifulSoup(html, 'lxml')

            # Method 1: div with class="content"
            content_div = soup.find('div', class_='content')
            if content_div:
                text = content_div.get_text(separator='\n', strip=True)
                word_count = len(text.split())

                if word_count >= 50:
                    logger.info(
                        f"[ats:lever] ✓ Extracted {word_count} words via .content"
                    )
                    return text

            # Method 2: div with class="posting-content"
            posting_content = soup.find('div', class_='posting-content')
            if posting_content:
                text = posting_content.get_text(separator='\n', strip=True)
                word_count = len(text.split())

                if word_count >= 50:
                    logger.info(
                        f"[ats:lever] ✓ Extracted {word_count} words via .posting-content"
                    )
                    return text

            # Method 3: Aggregate all data-qa tagged elements
            qa_elements = soup.find_all(attrs={'data-qa': True})
            if qa_elements:
                texts = []
                for elem in qa_elements:
                    elem_text = elem.get_text(separator='\n', strip=True)
                    if elem_text:
                        texts.append(elem_text)

                combined_text = '\n\n'.join(texts)
                word_count = len(combined_text.split())

                if word_count >= 50:
                    logger.info(
                        f"[ats:lever] ✓ Extracted {word_count} words via data-qa attributes"
                    )
                    return combined_text

            logger.debug("[ats:lever] No Lever content found")
            return None

        except Exception as e:
            logger.error(f"[ats:lever] Extraction error: {e}")
            return None

    @staticmethod
    def extract_workday(html: str) -> Optional[str]:
        """
        Extract job content from Workday ATS.

        Workday uses specific div classes and sometimes JSON-LD.

        Args:
            html: Raw HTML content

        Returns:
            Clean job text or None
        """
        try:
            soup = BeautifulSoup(html, 'lxml')

            # Method 1: JSON-LD structured data (if present)
            json_ld_scripts = soup.find_all('script', type='application/ld+json')

            for script in json_ld_scripts:
                try:
                    data = json.loads(script.string)

                    if isinstance(data, list):
                        data = data[0] if data else {}

                    if data.get('@type') == 'JobPosting':
                        description_html = data.get('description', '')

                        if description_html:
                            desc_soup = BeautifulSoup(description_html, 'lxml')
                            text = desc_soup.get_text(separator='\n', strip=True)

                            title = data.get('title', '')
                            if title:
                                text = f"{title}\n\n{text}"

                            word_count = len(text.split())
                            if word_count >= 50:
                                logger.info(
                                    f"[ats:workday] ✓ Extracted {word_count} words via JSON-LD"
                                )
                                return text

                except json.JSONDecodeError:
                    continue

            # Method 2: Main content div (common Workday pattern)
            # Workday often uses divs with GUID-like IDs
            main_content = soup.find('div', attrs={'data-automation-id': 'jobPostingDescription'})
            if main_content:
                text = main_content.get_text(separator='\n', strip=True)
                word_count = len(text.split())

                if word_count >= 50:
                    logger.info(
                        f"[ats:workday] ✓ Extracted {word_count} words via data-automation-id"
                    )
                    return text

            # Method 3: Look for class containing "job" and "description"
            for div in soup.find_all('div', class_=True):
                class_str = ' '.join(div['class']).lower()
                if 'job' in class_str and 'description' in class_str:
                    text = div.get_text(separator='\n', strip=True)
                    word_count = len(text.split())

                    if word_count >= 50:
                        logger.info(
                            f"[ats:workday] ✓ Extracted {word_count} words via class={div['class']}"
                        )
                        return text

            logger.debug("[ats:workday] No Workday content found")
            return None

        except Exception as e:
            logger.error(f"[ats:workday] Extraction error: {e}")
            return None


class JobTextExtractor:
    """
    Main job text extraction orchestrator.

    Tries ATS-specific extractors first, then falls back to readability.
    """

    def __init__(self):
        self.readability_extractor = ReadabilityExtractor()

    def extract_text(self, html: str, url: str = "") -> Optional[str]:
        """
        Extract job text using ATS-first approach with readability fallback.

        Pipeline:
        1. Detect ATS type
        2. Try ATS-specific extraction
        3. Fallback to readability if ATS extraction fails
        4. Validate minimum length (50 words)

        Args:
            html: Raw HTML content
            url: URL of the page (for logging)

        Returns:
            Clean job text or None if extraction fails

        Example:
            >>> extractor = JobTextExtractor()
            >>> html = "<html>...</html>"  # Greenhouse job page
            >>> text = extractor.extract_text(html, "https://company.greenhouse.io/jobs/123")
            >>> text is not None
            True
        """
        if not html:
            logger.warning(f"[job_extractor] Empty HTML for {url}")
            return None

        logger.info(f"[job_extractor] Extracting from {url}")

        # Step 1: Detect ATS
        ats_type = ATSExtractor.detect_ats(html)
        logger.info(f"[job_extractor] Detected ATS: {ats_type or 'none'}")

        # Step 2: Try ATS-specific extraction
        extracted_text = None

        if ats_type == 'greenhouse':
            extracted_text = ATSExtractor.extract_greenhouse(html)
        elif ats_type == 'lever':
            extracted_text = ATSExtractor.extract_lever(html)
        elif ats_type == 'workday':
            extracted_text = ATSExtractor.extract_workday(html)

        # Step 3: Fallback to readability if ATS extraction failed
        if not extracted_text:
            logger.info(
                f"[job_extractor] ATS extraction failed, falling back to readability"
            )
            extracted_text = self.readability_extractor.extract_text(html, url)

        # Step 4: Validate result
        if extracted_text:
            word_count = len(extracted_text.split())
            logger.info(
                f"[job_extractor] ✓ Final extraction: {word_count} words "
                f"(method: {ats_type or 'readability'})"
            )
            return extracted_text
        else:
            logger.warning(f"[job_extractor] ✗ Extraction failed for {url}")
            return None
