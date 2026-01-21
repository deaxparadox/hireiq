"""
Job description signal extraction for enhanced contact targeting.

Extracts structured signals from job descriptions using Gemini:
- team_name: The specific team (e.g., "Platform Engineering")
- function: The broader function (e.g., "Engineering", "Data")
- reports_to_role: Title this role reports to
- hiring_manager_name: Named hiring manager if mentioned
- role_domain: Constrained domain cluster (platform, infra, data, ml, etc.)

DESIGN DECISIONS:
- No raw skills in JobSignals (logged internally only)
- No confidence scoring (use boolean has_* flags only)
- Extraction failures return empty JobSignals, never block contact flow
"""

from __future__ import annotations

import asyncio
import json
import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Dict, Optional

logger = logging.getLogger(__name__)

# Valid role domains (constrained set, not open-ended skills)
VALID_ROLE_DOMAINS = frozenset({
    "platform", "infra", "backend", "frontend", "fullstack",
    "data", "ml", "ai", "devops", "sre", "security",
    "mobile", "embedded", "systems", "networking",
})


@dataclass(frozen=True)
class JobSignals:
    """
    Extracted signals from job description.

    IMPORTANT: No confidence scoring. Use boolean has_* properties only.
    If extraction fails, return empty JobSignals - never a "low confidence" one.
    """
    job_id: str

    # Team/org signals
    team_name: Optional[str] = None
    function: Optional[str] = None
    department: Optional[str] = None

    # Reporting line signals
    reports_to_role: Optional[str] = None
    hiring_manager_name: Optional[str] = None

    # Domain signal (constrained, NOT raw skills)
    role_domain: Optional[str] = None  # e.g., "platform", "data", "ml"

    # Metadata (no confidence score!)
    extracted_at: datetime = field(default_factory=datetime.utcnow)
    extraction_failed: bool = False  # True only if Gemini call failed

    @property
    def has_hiring_manager(self) -> bool:
        """Deterministic check: named hiring manager found."""
        return bool(self.hiring_manager_name)

    @property
    def has_team_signal(self) -> bool:
        """Deterministic check: team or function identified."""
        return bool(self.team_name or self.function)

    @property
    def has_reporting_signal(self) -> bool:
        """Deterministic check: reporting line identified."""
        return bool(self.reports_to_role)

    @property
    def has_any_signal(self) -> bool:
        """Deterministic check: any useful signal extracted."""
        return self.has_hiring_manager or self.has_team_signal or self.has_reporting_signal

    @property
    def is_empty(self) -> bool:
        """True if no signals were extracted (use for fallback logic)."""
        return not self.has_any_signal and not self.role_domain


class JobSignalExtractor:
    """Extract structured signals from job descriptions using Gemini."""

    def __init__(self):
        self._cache: Dict[str, JobSignals] = {}
        self._cache_ttl = timedelta(hours=24)

    async def extract_signals(
        self,
        job_id: str,
        job_description: str,
        job_title: Optional[str] = None,
    ) -> JobSignals:
        """
        Extract signals from job description.

        Uses Gemini for NLP extraction with structured output.
        Caches results by job_id for 24 hours.
        """
        # Check cache
        if job_id in self._cache:
            cached = self._cache[job_id]
            if datetime.utcnow() - cached.extracted_at < self._cache_ttl:
                logger.debug(f"JOB_SIGNALS_CACHE_HIT job_id={job_id}")
                return cached

        # Extract using Gemini
        signals = await self._extract_with_gemini(job_id, job_description, job_title)

        # Cache and return
        self._cache[job_id] = signals
        return signals

    async def _extract_with_gemini(
        self,
        job_id: str,
        job_description: str,
        job_title: Optional[str],
    ) -> JobSignals:
        """
        Use Gemini to extract structured signals.

        GUARDRAILS:
        - 3 second timeout (never blocks contact fetching)
        - Exceptions return empty JobSignals, never raise
        - No confidence scoring - use boolean flags downstream
        """
        from core.llm import structured_llm

        # Truncate job description to avoid overly long prompts
        truncated_desc = job_description[:3000] if job_description else ""

        prompt = f"""Extract the following signals from this job description.
Return JSON with these fields (null if not found):

- team_name: The specific team name (e.g., "Platform Engineering", "Growth")
- function: The broader function (e.g., "Engineering", "Data", "Product")
- department: The department (e.g., "R&D", "Operations")
- reports_to_role: The title this role reports to (e.g., "Director of Engineering")
- hiring_manager_name: The hiring manager's full name if explicitly mentioned (e.g., "Sarah Chen")
- role_domain: One of: platform, infra, backend, frontend, fullstack, data, ml, ai, devops, sre, security, mobile, embedded, systems, networking (pick the closest match, null if unclear)

IMPORTANT:
- Only extract hiring_manager_name if a specific person's name is mentioned as the hiring manager
- Do NOT invent or guess names
- role_domain must be from the allowed list, not arbitrary skills

Job Title: {job_title or "Not provided"}

Job Description:
{truncated_desc}

Return valid JSON only, no markdown."""

        try:
            # 3 second timeout - extraction must never block contact fetching
            response = await asyncio.wait_for(
                structured_llm.ainvoke(prompt),
                timeout=3.0
            )

            # Parse the response content
            response_text = response.content if hasattr(response, 'content') else str(response)

            # Find JSON in response
            json_start = response_text.find('{')
            json_end = response_text.rfind('}') + 1

            if json_start == -1 or json_end <= json_start:
                logger.warning(f"JOB_SIGNALS_NO_JSON job_id={job_id}")
                return JobSignals(job_id=job_id, extraction_failed=True)

            data = json.loads(response_text[json_start:json_end])

            # Validate role_domain against allowed set
            role_domain = data.get("role_domain")
            if role_domain and role_domain.lower() not in VALID_ROLE_DOMAINS:
                logger.debug(f"JOB_SIGNALS_INVALID_DOMAIN job_id={job_id} domain={role_domain}")
                role_domain = None

            # Log raw skills internally for debugging (NOT stored in JobSignals)
            if data.get("_debug_skills"):
                logger.debug(f"JOB_SIGNALS_DEBUG_SKILLS job_id={job_id} skills={data.get('_debug_skills')}")

            return JobSignals(
                job_id=job_id,
                team_name=data.get("team_name"),
                function=data.get("function"),
                department=data.get("department"),
                reports_to_role=data.get("reports_to_role"),
                hiring_manager_name=data.get("hiring_manager_name"),
                role_domain=role_domain.lower() if role_domain else None,
                extraction_failed=False,
            )
        except asyncio.TimeoutError:
            logger.warning(f"JOB_SIGNALS_TIMEOUT job_id={job_id}")
            return JobSignals(job_id=job_id, extraction_failed=True)
        except json.JSONDecodeError as e:
            logger.warning(f"JOB_SIGNALS_JSON_ERROR job_id={job_id}: {e}")
            return JobSignals(job_id=job_id, extraction_failed=True)
        except Exception as e:
            logger.warning(f"JOB_SIGNALS_ERROR job_id={job_id}: {e}")
            return JobSignals(job_id=job_id, extraction_failed=True)


# Module singleton
_extractor: Optional[JobSignalExtractor] = None


def get_job_signal_extractor() -> JobSignalExtractor:
    """Get or create JobSignalExtractor singleton."""
    global _extractor
    if _extractor is None:
        _extractor = JobSignalExtractor()
    return _extractor


def reset_job_signal_extractor() -> None:
    """Reset the JobSignalExtractor singleton (for testing)."""
    global _extractor
    _extractor = None
