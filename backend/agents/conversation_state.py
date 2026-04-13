"""
Runtime conversation state for the Akira voice agent.

Single source of truth for what the agent knows, what's been collected,
and what's missing. Updated in real time as the conversation progresses.

Usage:
    state = ConversationState(user_id="abc", session_id="voice-123")
    await state.load_profile()
    await state.load_session_summaries()
    print(state.get_missing_required_fields())  # ['target_role', 'deal_breakers', ...]
"""

import logging
from enum import Enum
from typing import Any, Optional

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Session mode
# ---------------------------------------------------------------------------

class SessionMode(Enum):
    NEW = "NEW"                # No profile or never had a voice session
    CV_PREFILL = "CV_PREFILL"  # Has CV/resume data but no prior voice session
    RETURNING = "RETURNING"    # Has had at least one voice session before


# ---------------------------------------------------------------------------
# Field definitions
# ---------------------------------------------------------------------------

REQUIRED_FIELDS: list[str] = [
    "resume_full_name",
    "resume_email",
    "current_role",
    "target_role",
    "target_industry",
    "target_location",
    "remote_preference",
    "deal_breakers",
    # P0.1: resume_skills is REQUIRED because the matches gate requires it.
    # CV parse is supposed to populate this, but if it misses, the voice agent
    # must collect it -- otherwise the user completes onboarding and still
    # gets blocked from /app/matches. See docs/FIXES_PLAN.md P0.1.
    "resume_skills",
]

OPTIONAL_FIELDS: list[str] = [
    "target_company_type",
    "availability_to_start",
    "visa_sponsorship_required",
    "working_language_pref",
    "min_salary_fulltime",
    "target_salary",
    "career_priority",
]

ALL_PROFILE_FIELDS: list[str] = REQUIRED_FIELDS + OPTIONAL_FIELDS

# Human-friendly names for prompts and conversation
FIELD_DISPLAY_NAMES: dict[str, str] = {
    "resume_full_name": "full name",
    "resume_email": "email address",
    "current_role": "current role",
    "target_role": "target role",
    "target_industry": "target industry",
    "target_location": "preferred location",
    "remote_preference": "remote/hybrid/onsite preference",
    "deal_breakers": "deal-breakers",
    "target_company_type": "preferred company type",
    "availability_to_start": "availability to start",
    "visa_sponsorship_required": "visa sponsorship requirement",
    "working_language_pref": "working language preference",
    "min_salary_fulltime": "minimum salary",
    "target_salary": "target salary",
    "career_priority": "career priority",
    "resume_skills": "key skills",
}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _has_value(value: Any) -> bool:
    """Return True if a profile field has a meaningful (non-empty) value."""
    if value is None:
        return False
    if isinstance(value, str):
        return bool(value.strip())
    if isinstance(value, list):
        return len(value) > 0
    return True


def _has_cv_data(profile: dict[str, Any]) -> bool:
    """True when the profile has resume-sourced data (skills, work history, or education)."""
    for key in ("resume_skills", "resume_work_experience", "resume_education"):
        val = profile.get(key)
        if isinstance(val, list) and len(val) > 0:
            return True
        if isinstance(val, str) and val.strip():
            return True
    return False


def determine_session_mode(
    profile: Optional[dict[str, Any]],
    session_summaries: list,
) -> SessionMode:
    """Determine session mode from profile state and voice session history.

    Key change from old code: RETURNING requires actual prior voice session
    summaries, not just profile data from CV upload.
    """
    if session_summaries and len(session_summaries) > 0 and profile:
        return SessionMode.RETURNING
    if profile and _has_cv_data(profile):
        return SessionMode.CV_PREFILL
    return SessionMode.NEW


# ---------------------------------------------------------------------------
# ConversationState
# ---------------------------------------------------------------------------

class ConversationState:
    """Tracks the live state of a voice session."""

    def __init__(self, user_id: Optional[str], session_id: str) -> None:
        self.user_id = user_id
        self.session_id = session_id

        # Profile from DB (refreshable via load_profile)
        self.profile: dict[str, Any] = {}

        # Session history
        self.session_summaries: list[dict[str, Any]] = []
        self.fact_sheet: Optional[str] = None

        # Mode (set after load_profile + load_session_summaries)
        self.session_mode: SessionMode = SessionMode.NEW

        # Fields confirmed and saved to DB during THIS session
        self.collected_this_session: dict[str, Any] = {}

        # Fields heard but not yet confirmed by the user
        self.pending_confirmation: dict[str, Any] = {}

        # Session progress
        self.conversation_turns: int = 0
        self.profile_saved: bool = False
        self.profile_saved_at: Optional[float] = None

    # ------------------------------------------------------------------
    # Data loading
    # ------------------------------------------------------------------

    async def load_profile(self) -> None:
        """Fetch the user profile from DB. Called at session start and after saves."""
        if not self.user_id:
            self.profile = {}
            return

        try:
            from agents.database import async_get_user_profile
            row = await async_get_user_profile(self.user_id)
            self.profile = dict(row) if row else {}
        except Exception as e:
            logger.warning("ConversationState: profile load failed: %s", e)
            self.profile = {}

    async def load_session_summaries(self) -> None:
        """Load prior voice session summaries for RETURNING mode context.

        P0.4: Reads from the voice_session_summaries Supabase table that the
        voice agent writes to after each session. Previously this read from
        LongTermMemory's InMemoryStore which was never populated, so RETURNING
        mode never activated.
        """
        if not self.user_id:
            self.session_summaries = []
            return

        try:
            import asyncio
            from functools import partial
            from agents.database import supabase_client

            def _fetch_sync():
                result = (
                    supabase_client.table("voice_session_summaries")
                    .select("session_id,summary,fields_collected,created_at")
                    .eq("user_id", self.user_id)
                    .order("created_at", desc=True)
                    .limit(3)
                    .execute()
                )
                return result.data or []

            loop = asyncio.get_running_loop()
            rows = await loop.run_in_executor(None, partial(_fetch_sync))
            # Map to the shape expected by the prompt builder: list of dicts with "summary" key
            self.session_summaries = [
                {
                    "summary": row.get("summary", ""),
                    "session_id": row.get("session_id"),
                    "created_at": row.get("created_at"),
                }
                for row in rows
                if row.get("summary")
            ]
        except Exception as e:
            logger.warning("ConversationState: session summaries load failed: %s", e)
            self.session_summaries = []

        # Also try to load fact sheet (unrelated to session summaries; fact sheet
        # is generated by a different path in the main backend).
        try:
            from services.fact_sheet_service import get_fact_sheet
            self.fact_sheet = await get_fact_sheet(self.user_id)
        except Exception as e:
            logger.warning("ConversationState: fact sheet load failed: %s", e)
            self.fact_sheet = None

    def determine_mode(self) -> None:
        """Set session_mode based on loaded profile and summaries. Call after both loads."""
        self.session_mode = determine_session_mode(self.profile, self.session_summaries)

    # ------------------------------------------------------------------
    # Field tracking
    # ------------------------------------------------------------------

    def get_field_value(self, field: str) -> Any:
        """Get the current value of a field: session-collected overrides DB profile."""
        if field in self.collected_this_session:
            return self.collected_this_session[field]
        return self.profile.get(field)

    def get_missing_required_fields(self) -> list[str]:
        """Required fields not yet present in profile or collected this session."""
        missing = []
        for field in REQUIRED_FIELDS:
            if not _has_value(self.get_field_value(field)):
                missing.append(field)
        return missing

    def get_missing_optional_fields(self) -> list[str]:
        """Optional fields not yet present in profile or collected this session."""
        missing = []
        for field in OPTIONAL_FIELDS:
            if not _has_value(self.get_field_value(field)):
                missing.append(field)
        return missing

    def get_present_fields(self) -> dict[str, Any]:
        """All fields that have values (merged: DB profile + session collected)."""
        present = {}
        for field in ALL_PROFILE_FIELDS:
            val = self.get_field_value(field)
            if _has_value(val):
                present[field] = val
        return present

    def get_profile_summary(self) -> dict[str, Any]:
        """Full summary for the agent: present fields, missing required, missing optional."""
        return {
            "present": self.get_present_fields(),
            "missing_required": self.get_missing_required_fields(),
            "missing_optional": self.get_missing_optional_fields(),
            "is_complete": self.is_profile_complete(),
        }

    def mark_confirmed(self, field: str, value: Any) -> None:
        """Record a field value as confirmed by the user and collected this session."""
        self.collected_this_session[field] = value
        self.pending_confirmation.pop(field, None)

    def mark_pending(self, field: str, value: Any) -> None:
        """Store a value heard but not yet confirmed by the user."""
        self.pending_confirmation[field] = value

    def clear_pending(self, field: str) -> None:
        """Remove a pending confirmation (user rejected or corrected)."""
        self.pending_confirmation.pop(field, None)

    def is_profile_complete(self) -> bool:
        """True when all required fields have values."""
        return len(self.get_missing_required_fields()) == 0

    # ------------------------------------------------------------------
    # Greeting context
    # ------------------------------------------------------------------

    def get_greeting_context(self) -> dict[str, Any]:
        """Return data needed for building the greeting message."""
        p = self.profile
        user_name = str(p.get("resume_full_name") or "").strip()
        first_name = user_name.split()[0] if user_name else ""
        target_role = str(p.get("target_role") or "").strip()
        target_industry = str(p.get("target_industry") or "").strip()
        current_role = str(p.get("current_role") or "").strip()

        # Skills summary
        skills = p.get("resume_skills")
        if isinstance(skills, list) and skills:
            skills_summary = ", ".join(str(s).strip() for s in skills[:5] if s)
            if len(skills) > 5:
                skills_summary += "..."
        elif isinstance(skills, str) and skills.strip():
            skills_summary = skills.strip()[:100]
        else:
            skills_summary = ""

        missing_required = self.get_missing_required_fields()
        missing_display = [FIELD_DISPLAY_NAMES.get(f, f) for f in missing_required]

        return {
            "user_name": user_name,
            "first_name": first_name,
            "target_role": target_role,
            "target_industry": target_industry,
            "current_role": current_role,
            "skills_summary": skills_summary,
            "missing_required": missing_required,
            "missing_display": missing_display,
            "is_complete": len(missing_required) == 0,
            "session_mode": self.session_mode,
        }

    # ------------------------------------------------------------------
    # Profile state for prompt injection
    # ------------------------------------------------------------------

    def build_state_block(self) -> str:
        """Build a text block showing current profile state for prompt injection.

        This is the key difference from the old agent: the prompt always
        reflects the CURRENT state, not what was loaded at session start.
        """
        present = self.get_present_fields()
        missing_req = self.get_missing_required_fields()
        missing_opt = self.get_missing_optional_fields()

        lines = ["CURRENT PROFILE STATE:"]

        if present:
            lines.append("Fields on file:")
            for field, value in present.items():
                display = FIELD_DISPLAY_NAMES.get(field, field)
                # Mask email for privacy in prompt
                if field == "resume_email":
                    val_str = str(value)
                    if "@" in val_str:
                        local, domain = val_str.rsplit("@", 1)
                        val_str = local[:2] + "***@" + domain
                    lines.append(f"  - {display}: {val_str}")
                elif isinstance(value, list):
                    lines.append(f"  - {display}: {', '.join(str(v) for v in value[:5])}")
                else:
                    lines.append(f"  - {display}: {value}")
        else:
            lines.append("No profile data on file yet.")

        if missing_req:
            display_names = [FIELD_DISPLAY_NAMES.get(f, f) for f in missing_req]
            lines.append(f"\nStill needed (required): {', '.join(display_names)}")

        if missing_opt:
            display_names = [FIELD_DISPLAY_NAMES.get(f, f) for f in missing_opt]
            lines.append(f"Nice to have (optional): {', '.join(display_names)}")

        if not missing_req:
            lines.append("\nAll required fields are complete. Optional fields can still be collected.")

        return "\n".join(lines)
