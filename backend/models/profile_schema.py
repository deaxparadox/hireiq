"""
Single source of truth for profile field requirements.

Before this module existed, four different layers each defined their own
"required fields" list:
  - frontend/lib/profileJourney.ts (matches gate: 2 fields)
  - backend/routes/user_routes.py (profile-completeness endpoint: 2 fields)
  - backend/agents/conversation_state.py (voice agent: 8-9 fields)
  - backend/database/.../calculate_profile_completeness (DB function: 20 fields)

The lists drifted, causing Journey A to fail when a profile was "complete"
according to the voice agent but blocked by the matches gate.

This module establishes one canonical contract:
  - REQUIRED_FOR_MATCHES: hard gate -- profile cannot reach /app/matches
    without these
  - REQUIRED_FOR_FULL_PROFILE: superset for "fully onboarded" -- voice agent
    aims to collect all of these
  - OPTIONAL_FIELDS: nice to have, agent collects if conversation flows
  - DB_COLUMN_MAPPING: translation table for fields whose canonical name
    differs from the DB column name

All voice agent code, backend endpoints, and (via the typed equivalent in
the frontend) the React app must reference this module rather than maintain
their own lists.

Schema version is bumped when fields move between tiers so consumers can
detect drift in tests.
"""

from __future__ import annotations

# Schema version. Bump when fields move between tiers or when the canonical
# set changes. Tests should pin this to detect unintended drift.
SCHEMA_VERSION = "2026-04-14.1"

# ---------------------------------------------------------------------------
# Tier 1: Matches Gate
# ---------------------------------------------------------------------------
# These two fields are required to pass the matches gate. Without both,
# the user is routed to /app/profile?incomplete=true regardless of journey.
#
# Frontend: profileJourney.canProceedToMatches checks these.
# Backend: /user/profile-completeness returns can_proceed_to_matches=false
#          if either is missing.
# Voice agent: includes these in REQUIRED_FOR_FULL_PROFILE so they're always
#              collected before the session can complete.

REQUIRED_FOR_MATCHES: list[str] = [
    "target_role",
    "resume_skills",
]


# ---------------------------------------------------------------------------
# Tier 2: Full Profile (voice agent target)
# ---------------------------------------------------------------------------
# Superset of the matches gate. The voice agent considers a session
# "complete" only when all of these are populated. Includes the gate fields
# plus the contextual fields needed for high-quality matching and outreach.
#
# Voice agent: collects these as REQUIRED_FIELDS in conversation_state.py.
# Backend: /user/profile-completeness reports missing items in
#          missing_required so the frontend can highlight them.

REQUIRED_FOR_FULL_PROFILE: list[str] = [
    "resume_full_name",
    "resume_email",
    "current_role",
    "target_role",          # also in REQUIRED_FOR_MATCHES
    "target_industry",
    "target_location",
    "remote_preference",
    "deal_breakers",
    "resume_skills",        # also in REQUIRED_FOR_MATCHES
    "target_salary",        # promoted: matching needs salary alignment
    "availability_to_start",  # promoted: employers filter by urgency
    "working_language_pref",  # promoted: needed for multi-language markets
]


# ---------------------------------------------------------------------------
# Tier 3: Optional fields
# ---------------------------------------------------------------------------
# Collected if the conversation flows naturally. Their absence does NOT
# block the matches gate or mark the profile incomplete.

OPTIONAL_FIELDS: list[str] = [
    "target_company_type",
    "visa_sponsorship_required",
    "min_salary_fulltime",  # stays optional — don't ask for salary floor in voice
    "years_experience",
    "quantified_achievements",
]


# All fields the voice agent and ProfileModal write to user_profiles.
ALL_PROFILE_FIELDS: list[str] = REQUIRED_FOR_FULL_PROFILE + OPTIONAL_FIELDS


# ---------------------------------------------------------------------------
# Display names (UI labels)
# ---------------------------------------------------------------------------
# Used by voice agent prompts when it needs to mention a field name to the
# user, and by the frontend for tab labels and "missing field" lists.

FIELD_DISPLAY_NAMES: dict[str, str] = {
    "resume_full_name": "full name",
    "resume_email": "email address",
    "current_role": "current role",
    "target_role": "target role",
    "target_industry": "target industry",
    "target_location": "preferred location",
    "remote_preference": "remote/hybrid/onsite preference",
    "deal_breakers": "deal-breakers",
    "resume_skills": "key skills",
    "target_company_type": "preferred company type",
    "availability_to_start": "availability to start",
    "visa_sponsorship_required": "visa sponsorship requirement",
    "working_language_pref": "working language preference",
    "min_salary_fulltime": "minimum salary",
    "target_salary": "target salary",
    "years_experience": "years of experience",
    "quantified_achievements": "key achievements & metrics",
}


# ---------------------------------------------------------------------------
# DB column name translations
# ---------------------------------------------------------------------------
# Some canonical field names differ from their underlying DB column. The
# Supabase upsert function (auth_migration.sql) translates these. We keep
# the mapping here so consumers can be aware -- writing the canonical name
# is always correct, but reads of the underlying DB column will use the DB
# name on the right.

DB_COLUMN_MAPPING: dict[str, str] = {
    # canonical_name: db_column_name
    # Empty for now -- recent schema work standardised on the canonical names.
    # Add entries here if a field rename is introduced.
}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def is_required_for_matches(field: str) -> bool:
    """True if this field is part of the hard matches gate."""
    return field in REQUIRED_FOR_MATCHES


def is_required_for_full_profile(field: str) -> bool:
    """True if the voice agent should collect this before completing."""
    return field in REQUIRED_FOR_FULL_PROFILE


def get_display_name(field: str) -> str:
    """Return the human-friendly label for a field, or the field name itself."""
    return FIELD_DISPLAY_NAMES.get(field, field)


__all__ = [
    "SCHEMA_VERSION",
    "REQUIRED_FOR_MATCHES",
    "REQUIRED_FOR_FULL_PROFILE",
    "OPTIONAL_FIELDS",
    "ALL_PROFILE_FIELDS",
    "FIELD_DISPLAY_NAMES",
    "DB_COLUMN_MAPPING",
    "is_required_for_matches",
    "is_required_for_full_profile",
    "get_display_name",
]
