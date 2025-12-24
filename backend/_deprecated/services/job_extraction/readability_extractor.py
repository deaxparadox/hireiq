"""
Readability-based Content Extraction

Fallback extractor for custom career pages using readability-lxml.
"""

import logging
from typing import Optional
from readability import Document
from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)


class ReadabilityExtractor:
    """
    Extract clean job content from HTML using readability algorithm.

    This is the fallback method when ATS-specific extractors don't work.
    Uses readability-lxml to identify and extract the main content,
    then BeautifulSoup to clean it up.
    """

    def extract_text(self, html: str, url: str = "") -> Optional[str]:
        """
        Extract main content from HTML.

        Process:
        1. Use readability to identify main content area
        2. Parse with BeautifulSoup
        3. Remove navigation, footer, ads
        4. Extract clean text
        5. Validate minimum length

        Args:
            html: Raw HTML content
            url: URL of the page (for logging)

        Returns:
            Clean text content or None if extraction fails

        Example:
            >>> extractor = ReadabilityExtractor()
            >>> html = "<html><body><div>Backend Engineer job...</div></body></html>"
            >>> text = extractor.extract_text(html)
            >>> len(text.split()) > 50
            True
        """
        if not html or not isinstance(html, str):
            logger.warning("[readability] Empty or invalid HTML")
            return None

        try:
            # Step 1: Use readability to extract main content
            doc = Document(html)
            title = doc.title()  # May contain job title
            clean_html = doc.summary()  # Main content area

            logger.debug(f"[readability] Extracted title: {title}")

            # Step 2: Parse with BeautifulSoup
            soup = BeautifulSoup(clean_html, 'lxml')

            # Step 3: Remove unwanted elements
            self._remove_unwanted_elements(soup)

            # Step 4: Extract text
            text = soup.get_text(separator='\n', strip=True)

            # Step 5: Clean up whitespace
            text = self._clean_whitespace(text)

            # Step 6: Validate minimum length (50 words)
            word_count = len(text.split())
            if word_count < 50:
                logger.debug(
                    f"[readability] Text too short ({word_count} words < 50 minimum)"
                )
                return None

            logger.info(
                f"[readability] ✓ Extracted {word_count} words from {url or 'page'}"
            )

            return text

        except Exception as e:
            logger.error(f"[readability] Extraction error: {e}", exc_info=True)
            return None

    def _remove_unwanted_elements(self, soup: BeautifulSoup) -> None:
        """
        Remove navigation, footer, ads, and other non-content elements.

        Args:
            soup: BeautifulSoup object (modified in-place)
        """
        # Common unwanted element selectors
        unwanted_selectors = [
            'nav',
            'header',
            'footer',
            'aside',
            '.navigation',
            '.navbar',
            '.sidebar',
            '.ad',
            '.advertisement',
            '.cookie-banner',
            '.social-share',
            '#comments',
            '.related-posts',
            'script',
            'style',
            'iframe',
            'noscript',
        ]

        for selector in unwanted_selectors:
            for element in soup.select(selector):
                element.decompose()

        logger.debug("[readability] Removed unwanted elements")

    def _clean_whitespace(self, text: str) -> str:
        """
        Clean up excessive whitespace.

        - Remove multiple consecutive newlines (max 2)
        - Remove leading/trailing whitespace
        - Normalize spaces

        Args:
            text: Raw text

        Returns:
            Cleaned text
        """
        if not text:
            return ""

        # Remove excessive newlines (max 2 consecutive)
        import re
        text = re.sub(r'\n{3,}', '\n\n', text)

        # Remove excessive spaces
        text = re.sub(r' {2,}', ' ', text)

        # Remove leading/trailing whitespace per line
        lines = [line.strip() for line in text.split('\n')]

        # Remove empty lines
        lines = [line for line in lines if line]

        return '\n'.join(lines)
