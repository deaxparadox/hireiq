"""
Email draft service - orchestration layer.

Combines context building, LLM prompt generation, and response parsing.
Stateless service that can be instantiated per-request.
"""

import logging
import re
from typing import Optional, Dict, Any, Tuple, List

import httpx
from core.llm import llm
from .draft_context import (
    DraftContext,
    ContactContext,
    CompanyContext,
    JobContext,
    UserContext,
)
from .prompt_templates import get_prompt, BANNED_PHRASES

logger = logging.getLogger(__name__)


class EmailDraftService:
    """
    Orchestrates email draft generation.

    Stateless service - creates fresh DraftContext for each generation.
    Thread-safe and can be shared across requests.
    """

    async def generate_draft(
        self,
        tier: str,
        contact: Dict[str, Any],
        company: Dict[str, Any],
        user: Dict[str, Any],
        job: Optional[Dict[str, Any]] = None,
        tone: str = "warm",
    ) -> Dict[str, Any]:
        """
        Generate email draft from structured inputs.

        Args:
            tier: Company tier (A, B, C)
            contact: Contact info dict with name, title, contact_type, etc.
            company: Company info dict with name, industry, signals, etc.
            user: User info dict with name, current_role, target_role, skills
            job: Optional job info dict (for Tier A/B)
            tone: Email tone ("direct" or "warm")

        Returns:
            Dict with subject, body, and metadata

        Raises:
            ValueError: If required fields are missing or invalid
        """
        logger.info(
            f"EMAIL_DRAFT_START tier={tier} contact={contact.get('name')} "
            f"company={company.get('name')} tone={tone}"
        )

        # Validate required fields before building context
        self._validate_inputs(tier, contact, company, tone, job)

        # Build deterministic context with immutable objects
        try:
            context = self._build_context(tier, contact, company, user, job, tone)
        except ValueError as e:
            logger.error(f"EMAIL_DRAFT_CONTEXT_ERROR: {e}")
            raise

        # Generate with LLM
        prompt = get_prompt(context)

        try:
            response = await llm.ainvoke(prompt, called_from="email_draft")
            content = response.content if hasattr(response, 'content') else str(response)
            subject, body = self._parse_response(content)

            # Validate and sanitize output
            body = self._sanitize_body(body)
            word_count = len(body.split())

            logger.info(
                f"EMAIL_DRAFT_SUCCESS tier={tier} word_count={word_count} "
                f"subject_len={len(subject)}"
            )

            return {
                "subject": subject[:60],  # Enforce max length
                "body": body,
                "metadata": {
                    "tier": tier,
                    "tone": tone,
                    "word_count": word_count,
                    "used_signals": context.get_used_signals(),
                    "fallback": False,
                },
            }

        except (httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
            # TD1-2: Avoid blind exception handling; draft generation should degrade on expected transport/shape errors.
            logger.error(f"EMAIL_DRAFT_LLM_ERROR: {e}", exc_info=True)
            return self._fallback_draft(context)

    def _validate_inputs(
        self,
        tier: str,
        contact: Dict[str, Any],
        company: Dict[str, Any],
        tone: str,
        job: Optional[Dict[str, Any]] = None,
    ) -> None:
        """Validate inputs before processing."""
        if tier not in ("A", "B", "C"):
            raise ValueError(f"Invalid tier: {tier}. Must be A, B, or C")
        if tone not in ("direct", "warm"):
            raise ValueError(f"Invalid tone: {tone}. Must be 'direct' or 'warm'")
        if not contact.get("name"):
            raise ValueError("Contact name is required")
        if not contact.get("contact_type"):
            raise ValueError("Contact type is required")
        if not company.get("name"):
            raise ValueError("Company name is required")
        # Validate job fields if job is provided
        if job is not None:
            if not job.get("job_id"):
                raise ValueError("Job ID is required when job is provided")
            if not job.get("job_title"):
                raise ValueError("Job title is required when job is provided")

    def _build_context(
        self,
        tier: str,
        contact: Dict[str, Any],
        company: Dict[str, Any],
        user: Dict[str, Any],
        job: Optional[Dict[str, Any]],
        tone: str,
    ) -> DraftContext:
        """Build immutable DraftContext from input dicts."""
        # Convert signals list to tuple for immutability
        signals = company.get("signals", [])
        if isinstance(signals, list):
            signals = tuple(signals)

        skills = user.get("skills", [])
        if isinstance(skills, list):
            skills = tuple(skills)

        # Audit fix #4 — compute job-specific skill overlap so the prompt
        # can lead with the skills that actually match this job, instead
        # of dumping the user's whole top-6. Falls back to empty tuple
        # when no job context exists (Tier C exploratory) or when the
        # job lacks extracted_skills.
        matched_skills_tuple: tuple = ()
        if job and skills:
            job_skills_raw = job.get("extracted_skills") or job.get("required_skills") or []
            if isinstance(job_skills_raw, (list, tuple)) and job_skills_raw:
                _job_norm = {str(s).strip().lower() for s in job_skills_raw if s}
                if _job_norm:
                    matched = [s for s in skills if str(s).strip().lower() in _job_norm]
                    matched_skills_tuple = tuple(matched[:6])

        return DraftContext.build(
            tier=tier,
            contact=ContactContext(
                name=contact["name"],
                contact_type=contact["contact_type"],
                title=contact.get("title"),
                email=contact.get("email"),
                linkedin_url=contact.get("linkedin_url"),
            ),
            company=CompanyContext(
                name=company["name"],
                company_id=company.get("company_id"),
                domain=company.get("domain"),
                industry=company.get("industry"),
                location=company.get("location"),
                signals=signals,
            ),
            user=UserContext(
                name=user.get("name"),
                current_role=user.get("current_role"),
                target_role=user.get("target_role"),
                skills=skills,
                quantified_achievements=tuple(user.get("quantified_achievements") or []),
                # Audit fix #4 — populate persona pitch + matched skills
                # when the upstream caller provided them. recruiter_pitch
                # comes from user_profiles.recruiter_pitch (post-voice).
                recruiter_pitch=(user.get("recruiter_pitch") or None),
                matched_skills=matched_skills_tuple,
            ),
            job=JobContext(
                job_id=job["job_id"],
                job_title=job["job_title"],
                description=job.get("description"),
                role_domain=job.get("role_domain"),
                team_name=job.get("team_name"),
                reports_to=job.get("reports_to"),
            ) if job else None,
            tone=tone,
        )

    def _parse_response(self, response: str) -> Tuple[str, str]:
        """
        Extract subject and body from LLM output.

        Expected format:
        SUBJECT: <subject line>
        ---
        <email body>
        """
        cleaned = response.strip()

        # Remove common LLM preambles
        for prefix in ["Here", "Sure", "Of course", "I'd be happy", "Certainly", "Here's"]:
            if cleaned.startswith(prefix):
                # Find the actual content after the preamble
                lines = cleaned.split("\n")
                for i, line in enumerate(lines):
                    if line.strip().upper().startswith("SUBJECT"):
                        cleaned = "\n".join(lines[i:])
                        break
                break

        # Parse SUBJECT: ... --- body format
        if "SUBJECT:" in cleaned.upper() and "---" in cleaned:
            parts = cleaned.split("---", 1)
            subject_part = parts[0]
            body = parts[1].strip() if len(parts) > 1 else ""

            # Extract subject text
            subject_match = re.search(r'SUBJECT:\s*(.+)', subject_part, re.IGNORECASE)
            if subject_match:
                subject = subject_match.group(1).strip()
            else:
                subject = subject_part.replace("SUBJECT:", "").strip()

            return subject, body

        # Fallback: try to find subject line at start
        lines = cleaned.split("\n")
        if lines:
            first_line = lines[0].strip()
            if first_line.lower().startswith("subject:"):
                subject = first_line.replace("Subject:", "").replace("subject:", "").strip()
                body = "\n".join(lines[1:]).strip()
                return subject, body

        # Last resort: use first line as subject, rest as body
        if len(lines) > 1:
            return lines[0].strip(), "\n".join(lines[1:]).strip()

        return "Quick question about the opportunity", cleaned

    def _sanitize_body(self, body: str) -> str:
        """
        Remove banned phrases and clean up formatting.

        Ensures the email doesn't contain generic/cliche phrases.
        """
        result = body

        # Remove banned phrases (case-insensitive)
        for phrase in BANNED_PHRASES:
            # Use word boundaries to avoid partial matches
            pattern = re.compile(re.escape(phrase), re.IGNORECASE)
            result = pattern.sub("", result)

        # Clean up double spaces
        result = re.sub(r'  +', ' ', result)

        # Clean up excessive newlines
        result = re.sub(r'\n{3,}', '\n\n', result)

        # Clean up spaces around punctuation
        result = re.sub(r'\s+([.,!?])', r'\1', result)

        # Remove trailing/leading whitespace from lines
        lines = [line.strip() for line in result.split('\n')]
        result = '\n'.join(lines)

        return result.strip()

    def _fallback_draft(self, context: DraftContext) -> Dict[str, Any]:
        """
        Generate a template-based fallback when LLM fails.

        Uses simple string formatting for guaranteed output.
        Note: Avoids banned phrases to maintain quality even in fallback.
        """
        logger.warning(
            "EMAIL_DRAFT_FALLBACK company=%s tier=%s tone=%s contact_type=%s",
            context.company.name, context.tier, context.tone, context.contact.contact_type,
        )

        contact_first_name = context.get_contact_first_name()
        user_name = context.user.name or "[Your name]"
        # Extract first name only for sign-off
        sender_first_name = user_name.split()[0] if user_name and user_name != "[Your name]" else user_name
        current_role = context.user.current_role or "in a similar field"

        if context.job:
            subject = f"Question about {context.job.job_title} at {context.company.name}"
            body = f"""Hi {contact_first_name},

Saw {context.anchor_detail} - looks like a good fit for my background. I'm currently {current_role}.

Got 15 minutes for a quick call? Would be great to hear your perspective.

Best regards,
{sender_first_name}"""
        else:
            subject = f"Quick question about {context.company.name}"
            target_role = context.user.target_role or "similar"
            body = f"""Hi {contact_first_name},

I'm looking at {target_role} roles and {context.company.name} stood out - specifically {context.anchor_detail}.

Open to a brief chat? Would love to hear about your experience there.

Best regards,
{sender_first_name}"""

        return {
            "subject": subject[:60],
            "body": body,
            "metadata": {
                "tier": context.tier,
                "tone": context.tone,
                "word_count": len(body.split()),
                "used_signals": context.get_used_signals(),
                "fallback": True,
            },
        }
