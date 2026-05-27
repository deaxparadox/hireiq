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
from datetime import datetime, timedelta, timezone
from threading import Lock
from typing import Dict, Optional

logger = logging.getLogger(__name__)


# =============================================================================
# TELEMETRY - Phase 1 metrics for validating signal extraction yield
# =============================================================================

@dataclass
class JobSignalTelemetry:
    """
    Telemetry counters for job signal extraction.

    Track these metrics to validate Phase 1 before proceeding to Phase 2:
    - total: Total extraction attempts
    - has_any: Extractions with any signal
    - has_manager: Extractions with named hiring manager
    - has_team: Extractions with team/function signal
    - has_reporting: Extractions with reporting line signal
    - has_domain: Extractions with role domain
    - failed: Extraction failures (timeout, error)
    - cache_hits: Cache hits (not counted in other metrics)
    """
    total: int = 0
    has_any: int = 0
    has_manager: int = 0
    has_team: int = 0
    has_reporting: int = 0
    has_domain: int = 0
    failed: int = 0
    cache_hits: int = 0

    _lock: Lock = field(default_factory=Lock, repr=False)

    def record(self, signals: "JobSignals", from_cache: bool = False) -> None:
        """Record telemetry for an extraction result."""
        with self._lock:
            if from_cache:
                self.cache_hits += 1
                return

            self.total += 1

            if signals.extraction_failed:
                self.failed += 1
                return

            if signals.has_any_signal:
                self.has_any += 1
            if signals.has_hiring_manager:
                self.has_manager += 1
            if signals.has_team_signal:
                self.has_team += 1
            if signals.has_reporting_signal:
                self.has_reporting += 1
            if signals.role_domain:
                self.has_domain += 1

    def get_stats(self) -> Dict[str, any]:
        """Get telemetry stats as dict for logging/API."""
        with self._lock:
            total = self.total or 1  # Avoid division by zero
            return {
                "total": self.total,
                "has_any": self.has_any,
                "has_any_pct": round(100 * self.has_any / total, 1),
                "has_manager": self.has_manager,
                "has_manager_pct": round(100 * self.has_manager / total, 1),
                "has_team": self.has_team,
                "has_team_pct": round(100 * self.has_team / total, 1),
                "has_reporting": self.has_reporting,
                "has_reporting_pct": round(100 * self.has_reporting / total, 1),
                "has_domain": self.has_domain,
                "has_domain_pct": round(100 * self.has_domain / total, 1),
                "failed": self.failed,
                "failed_pct": round(100 * self.failed / total, 1),
                "cache_hits": self.cache_hits,
            }

    def log_stats(self) -> None:
        """Log current telemetry stats."""
        stats = self.get_stats()
        logger.info(
            f"JOB_SIGNAL_TELEMETRY "
            f"total={stats['total']} "
            f"has_any={stats['has_any']}({stats['has_any_pct']}%) "
            f"has_manager={stats['has_manager']}({stats['has_manager_pct']}%) "
            f"has_team={stats['has_team']}({stats['has_team_pct']}%) "
            f"has_reporting={stats['has_reporting']}({stats['has_reporting_pct']}%) "
            f"failed={stats['failed']}({stats['failed_pct']}%) "
            f"cache_hits={stats['cache_hits']}"
        )

    def reset(self) -> None:
        """Reset all counters (for testing)."""
        with self._lock:
            self.total = 0
            self.has_any = 0
            self.has_manager = 0
            self.has_team = 0
            self.has_reporting = 0
            self.has_domain = 0
            self.failed = 0
            self.cache_hits = 0


# Module-level telemetry instance
_telemetry: Optional[JobSignalTelemetry] = None


def get_job_signal_telemetry() -> JobSignalTelemetry:
    """Get or create JobSignalTelemetry singleton."""
    global _telemetry
    if _telemetry is None:
        _telemetry = JobSignalTelemetry()
    return _telemetry


def reset_job_signal_telemetry() -> None:
    """Reset the telemetry singleton (for testing)."""
    global _telemetry
    if _telemetry:
        _telemetry.reset()
    _telemetry = None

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
        Records telemetry for Phase 1 validation.
        """
        telemetry = get_job_signal_telemetry()

        # Check cache
        if job_id in self._cache:
            cached = self._cache[job_id]
            if datetime.now(timezone.utc) - cached.extracted_at < self._cache_ttl:
                logger.debug(f"JOB_SIGNALS_CACHE_HIT job_id={job_id}")
                telemetry.record(cached, from_cache=True)
                return cached

        # Extract using Gemini
        signals = await self._extract_with_gemini(job_id, job_description, job_title)

        # Record telemetry (Phase 1 validation)
        telemetry.record(signals, from_cache=False)

        # Log telemetry periodically (every 10 extractions)
        if telemetry.total > 0 and telemetry.total % 10 == 0:
            telemetry.log_stats()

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
        from core.llm import structured_llm_lite as structured_llm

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
                structured_llm.ainvoke(prompt, called_from="job_signals"),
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
        except (ValueError, TypeError, KeyError, RuntimeError) as e:
            # TD1-2: Avoid blind exception handling; extraction should degrade on expected parsing/shape errors.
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
