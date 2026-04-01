# backend/services/reference_resolution_service.py
"""
Reference Resolution Service - Stateless Reference Resolution

Provides a clean stateless interface for resolving user references to
previously shown companies (e.g., "the first one", "this company", "both of them").

Architecture:
- Service: Takes explicit inputs, returns typed results (stateless)
- Node: Handles state mutation using service results

Logic migrated from: domains/conversation/reference_resolution.py

Usage:
    service = get_reference_resolution_service()

    result = await service.resolve_references(
        current_message="tell me more about the first one",
        shown_companies=[...],
        thread_id="abc123"
    )

    if result.success and result.has_references:
        # Apply result.resolved_companies to state
"""

from dataclasses import dataclass, field
from typing import Dict, Any, List, Optional
from datetime import datetime
import logging
import re

logger = logging.getLogger(__name__)


# =============================================================================
# TYPED RESULT DATACLASSES
# =============================================================================

@dataclass
class ReferenceResolutionResult:
    """Typed result from reference resolution."""
    success: bool
    has_references: bool = False
    resolved_companies: List[Dict[str, Any]] = field(default_factory=list)
    resolution_methods: List[str] = field(default_factory=list)
    overall_confidence: float = 0.0
    total_resolved: int = 0
    reference_analysis: Optional[Dict[str, Any]] = None
    resolution_timestamp: Optional[str] = None
    error_id: Optional[str] = None
    fallback: bool = False


# =============================================================================
# PATTERN CONSTANTS
# =============================================================================

REFERENCE_PATTERNS = {
    # Direct positional references
    "positional": [
        r'\b(?:the\s+)?(?:first|1st)\s+(?:company|one|result)\b',
        r'\b(?:the\s+)?(?:second|2nd)\s+(?:company|one|result)\b',
        r'\b(?:the\s+)?(?:third|3rd)\s+(?:company|one|result)\b',
        r'\b(?:the\s+)?(?:fourth|4th)\s+(?:company|one|result)\b',
        r'\b(?:the\s+)?(?:fifth|5th)\s+(?:company|one|result)\b',
        r'\b(?:the\s+)?(?:last|final)\s+(?:company|one|result)\b'
    ],

    # Demonstrative references
    "demonstrative": [
        r'\b(?:this|that)\s+(?:company|one)\b',
        r'\b(?:these|those)\s+(?:companies|ones)\b',
        r'\b(?:this|that)\s+(?:startup|firm|business)\b'
    ],

    # Collective and group references
    "collective": [
        r'\ball\s+of\s+them\b',
        r'\ball\s+of\s+(?:these|those)\b',
        r'\bevery\s+one\s+of\s+them\b',
        r'\beach\s+of\s+them\b',
        r'\bboth\s+(?:of\s+them|companies|options)\b',
        r'\bboth\b(?!\s+\w+(?:\s+and\s+\w+))',
        r'\ball\s+(?:these|those)\s+(?:companies|options)\b'
    ],

    # Similarity references
    "similarity": [
        r'\b(?:companies\s+)?(?:like|similar\s+to)\s+(?:this|that|these|those)\b',
        r'\b(?:more\s+)?(?:companies\s+)?(?:like|similar\s+to)\s+\w+\b',
        r'\bsimilar\s+(?:companies|ones|results)\b'
    ],

    # Action-based references
    "action": [
        r'\b(?:show|tell)\s+me\s+more\s+(?:about|like)\s+(?:this|that|these)\b',
        r'\b(?:more\s+)?(?:info|information|details)\s+(?:about|on)\s+(?:this|that)\b',
        r'\bexplore\s+(?:this|that)\s+(?:company|one)\b'
    ]
}

POSITION_MAPPING = {
    "first": 0, "1st": 0,
    "second": 1, "2nd": 1,
    "third": 2, "3rd": 2,
    "fourth": 3, "4th": 3,
    "fifth": 4, "5th": 4,
    "last": -1, "final": -1
}


# =============================================================================
# SERVICE CLASS
# =============================================================================

class ReferenceResolutionService:
    """
    Stateless reference resolution service.

    Resolves user references to previously shown companies without
    mutating any external state. All inputs are explicit parameters,
    and results are typed dataclass objects.

    Logic migrated from: domains/conversation/reference_resolution.py
    """

    async def resolve_references(
        self,
        current_message: str,
        shown_companies: List[Dict[str, Any]],
        thread_id: str = "unknown"
    ) -> ReferenceResolutionResult:
        """
        Resolve user references to previously shown companies.

        Args:
            current_message: Current user message to analyze
            shown_companies: List of companies previously shown to user
            thread_id: Thread ID for logging

        Returns:
            ReferenceResolutionResult with resolved companies and metadata
        """
        logger.info(f"[{thread_id}] ReferenceResolutionService.resolve_references called")

        try:
            # Skip if no message or no companies to reference
            if not current_message or not shown_companies:
                logger.info(f"[{thread_id}] ReferenceResolutionService: No references to resolve - message empty or no companies shown")
                return ReferenceResolutionResult(
                    success=True,
                    has_references=False
                )

            # Detect reference patterns
            reference_analysis = self._detect_references(current_message, thread_id)

            if not reference_analysis["has_references"]:
                logger.info(f"[{thread_id}] ReferenceResolutionService: No reference patterns detected")
                return ReferenceResolutionResult(
                    success=True,
                    has_references=False,
                    reference_analysis=reference_analysis
                )

            # Resolve references to specific companies
            resolved_companies = []
            resolution_methods = []
            confidence_scores = []

            detected_patterns = reference_analysis.get("detected_patterns", {})
            position_references = reference_analysis.get("position_references", [])

            # 1. Resolve positional references
            if "positional" in detected_patterns and position_references:
                for position in position_references:
                    resolved_company = self._resolve_positional_reference(
                        position, shown_companies, thread_id
                    )
                    if resolved_company:
                        resolved_companies.append({
                            "company": resolved_company,
                            "method": "positional",
                            "confidence": 0.9,
                            "position": position
                        })
                        resolution_methods.append("positional")
                        confidence_scores.append(0.9)
                        logger.info(f"[{thread_id}] ReferenceResolutionService: Resolved positional reference to '{resolved_company.get('name', 'unknown')}'")

            # 2. Resolve semantic similarity references
            if "similarity" in detected_patterns or "demonstrative" in detected_patterns:
                semantic_matches = await self._resolve_semantic_references(
                    current_message, shown_companies, thread_id
                )

                for match in semantic_matches:
                    resolved_companies.append({
                        "company": match["company"],
                        "method": "semantic",
                        "confidence": match["confidence"],
                        "similarity": match["similarity"]
                    })
                    resolution_methods.append("semantic")
                    confidence_scores.append(match["confidence"])

            # 3. Handle collective references ("all", "both", "these companies")
            if self._indicates_multiple_reference(current_message, detected_patterns):
                is_both_reference = "collective" in detected_patterns and any(
                    "both" in match["match"] for match in detected_patterns["collective"]
                )

                if is_both_reference:
                    companies_to_resolve = shown_companies[:2]
                    method = "both"
                    logger.info(f"[{thread_id}] ReferenceResolutionService: Resolved 'both' reference to first 2 companies")
                else:
                    companies_to_resolve = shown_companies
                    method = "all"
                    logger.info(f"[{thread_id}] ReferenceResolutionService: Resolved 'all' reference to {len(shown_companies)} companies")

                for i, company in enumerate(companies_to_resolve):
                    resolved_companies.append({
                        "company": company,
                        "method": method,
                        "confidence": 0.9,
                        "position": i
                    })
                resolution_methods.append(method)
                confidence_scores.append(0.9)

            # Calculate overall confidence
            overall_confidence = (
                sum(confidence_scores) / len(confidence_scores)
                if confidence_scores else 0.0
            )

            has_references = len(resolved_companies) > 0

            logger.info(
                f"[{thread_id}] ReferenceResolutionService: Resolved {len(resolved_companies)} companies "
                f"with confidence {overall_confidence:.2f} using methods: {list(set(resolution_methods))}"
            )

            return ReferenceResolutionResult(
                success=True,
                has_references=has_references,
                resolved_companies=resolved_companies,
                resolution_methods=list(set(resolution_methods)),
                overall_confidence=overall_confidence,
                total_resolved=len(resolved_companies),
                reference_analysis=reference_analysis,
                resolution_timestamp=datetime.now().isoformat()
            )

        except (ImportError, AttributeError, RuntimeError, ValueError, TypeError, KeyError) as e:
            # TD1-2: Avoid blind exception handling; reference resolution should degrade on expected dependency/shape errors.
            logger.error(f"[{thread_id}] ReferenceResolutionService.resolve_references failed: {e}")
            return ReferenceResolutionResult(
                success=False,
                has_references=False,
                error_id=str(e),
                fallback=True
            )

    def _detect_references(self, message: str, thread_id: str) -> Dict[str, Any]:
        """Detect reference patterns in the user message."""
        message_lower = message.lower()
        detected_patterns = {}
        has_references = False

        for pattern_type, patterns in REFERENCE_PATTERNS.items():
            matches = []

            for pattern in patterns:
                if re.search(pattern, message_lower):
                    match_obj = re.search(pattern, message_lower)
                    matches.append({
                        "pattern": pattern,
                        "match": match_obj.group(0) if match_obj else "",
                        "start": match_obj.start() if match_obj else -1,
                        "end": match_obj.end() if match_obj else -1
                    })
                    has_references = True

            if matches:
                detected_patterns[pattern_type] = matches

        # Extract position references
        position_references = []
        for pattern_type, matches in detected_patterns.items():
            if pattern_type == "positional":
                for match in matches:
                    position = self._extract_position(match["match"])
                    if position is not None:
                        position_references.append(position)

        return {
            "has_references": has_references,
            "detected_patterns": detected_patterns,
            "position_references": position_references,
            "reference_types": list(detected_patterns.keys()),
            "confidence": self._calculate_reference_confidence(detected_patterns)
        }

    def _extract_position(self, match_text: str) -> Optional[int]:
        """Extract position index from positional reference."""
        match_lower = match_text.lower()

        for position_word, index in POSITION_MAPPING.items():
            if position_word in match_lower:
                return index

        return None

    def _calculate_reference_confidence(self, patterns: Dict[str, List]) -> float:
        """Calculate confidence in reference detection."""
        if not patterns:
            return 0.0

        confidence = 0.0

        if "positional" in patterns:
            confidence += 0.4 * len(patterns["positional"])
        if "demonstrative" in patterns:
            confidence += 0.3 * len(patterns["demonstrative"])
        if "similarity" in patterns:
            confidence += 0.2 * len(patterns["similarity"])
        if "action" in patterns:
            confidence += 0.3 * len(patterns["action"])

        return min(1.0, confidence)

    def _resolve_positional_reference(
        self,
        position: int,
        shown_companies: List[Dict],
        thread_id: str
    ) -> Optional[Dict]:
        """Resolve positional reference to specific company."""
        if not shown_companies:
            return None

        try:
            if position < 0:
                position = len(shown_companies) + position

            if 0 <= position < len(shown_companies):
                company = shown_companies[position]
                logger.debug(f"[{thread_id}] Resolved position {position} to: {company.get('name', 'unknown')}")
                return company

        except (RuntimeError, ValueError, TypeError, KeyError) as e:
            # TD1-2: Avoid blind exception handling; positional reference resolution should degrade on expected shape errors.
            logger.warning(f"[{thread_id}] Error resolving position {position}: {e}")

        return None

    async def _resolve_semantic_references(
        self,
        message: str,
        shown_companies: List[Dict],
        thread_id: str
    ) -> List[Dict]:
        """Resolve references using semantic similarity."""
        if not shown_companies:
            return []

        try:
            from core.embeddings import get_embedding_generator
            embedding_gen = get_embedding_generator()

            company_texts = []
            for company in shown_companies:
                parts = []
                if company.get("name"):
                    parts.append(company["name"])
                if company.get("industry"):
                    parts.append(company["industry"])
                if company.get("description"):
                    parts.append(company["description"][:200])
                if company.get("location"):
                    parts.append(company["location"])

                company_texts.append(" ".join(parts))

            similarities = embedding_gen.compute_similarities_batch(message, company_texts)

            semantic_matches = []
            threshold = 0.5

            for i, (company, similarity) in enumerate(zip(shown_companies, similarities)):
                if similarity >= threshold:
                    semantic_matches.append({
                        "company": company,
                        "similarity": similarity,
                        "confidence": min(1.0, similarity * 1.2),
                        "index": i
                    })

            semantic_matches.sort(key=lambda x: x["similarity"], reverse=True)
            semantic_matches = semantic_matches[:3]

            logger.debug(f"[{thread_id}] Semantic resolution: {len(semantic_matches)} matches above threshold")

            return semantic_matches

        except (ImportError, AttributeError, RuntimeError, ValueError, TypeError, KeyError) as e:
            # TD1-2: Avoid blind exception handling; semantic reference resolution is best-effort.
            logger.warning(f"[{thread_id}] Semantic reference resolution failed: {e}")
            return []

    def _indicates_multiple_reference(self, message: str, patterns: Dict[str, List]) -> bool:
        """Check if message indicates reference to multiple companies."""
        message_lower = message.lower()

        if "collective" in patterns:
            return True

        multiple_indicators = [
            r'\b(?:these|those)\s+(?:companies|ones|results)\b',
            r'\ball\s+(?:of\s+)?(?:these|those|them)\b',
            r'\b(?:show|tell)\s+me\s+more\s+about\s+(?:all|these|those)\b',
            r'\b(?:companies\s+)?like\s+(?:these|those|them)\b'
        ]

        for indicator in multiple_indicators:
            if re.search(indicator, message_lower):
                return True

        if "demonstrative" in patterns:
            for match_info in patterns["demonstrative"]:
                match_text = match_info["match"]
                if any(plural in match_text for plural in ["these", "those", "companies", "ones"]):
                    return True

        return False

    # Utility methods for external use

    def get_referenced_companies_from_result(
        self,
        result: ReferenceResolutionResult
    ) -> List[Dict]:
        """Extract companies from resolution result."""
        if not result.has_references:
            return []

        return [r["company"] for r in result.resolved_companies]

    def has_references_in_result(self, result: ReferenceResolutionResult) -> bool:
        """Check if result contains resolved references."""
        return result.has_references and len(result.resolved_companies) > 0


# =============================================================================
# SINGLETON INSTANCE
# =============================================================================

_reference_resolution_service: Optional[ReferenceResolutionService] = None


def get_reference_resolution_service() -> ReferenceResolutionService:
    """Get or create the reference resolution service singleton."""
    global _reference_resolution_service
    if _reference_resolution_service is None:
        _reference_resolution_service = ReferenceResolutionService()
    return _reference_resolution_service
