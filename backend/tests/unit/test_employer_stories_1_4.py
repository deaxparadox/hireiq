"""
Unit tests for E-MVP-1 Stories 1–4 (no DB, no LLM calls).

Coverage:
  Story 1 — EmployerOrg, EmployerTeamMember models
  Story 2 — EnrichedJD, EmployerRole, RolePatchRequest models; RoleService status transitions
  Story 3 — ArikaConversationState defaults; detect_branch ISSUE-07 rule
  Story 4 — BRANCH_SYSTEM_PROMPTS structure; BRANCH_GREETINGS spec compliance

Run:
  pytest tests/unit/test_employer_stories_1_4.py -v
"""

import sys
from pathlib import Path

import pytest

_backend = Path(__file__).resolve().parent.parent.parent
if str(_backend) not in sys.path:
    sys.path.insert(0, str(_backend))

from employer.models.employer import (
    EmployerOrg,
    EmployerTeamMember,
    EnrichedJD,
    EmployerRole,
    RolePatchRequest,
)
from employer.services.arika_state import ArikaConversationState
from employer.services.arika_branch_detector import VALID_BRANCHES
from employer.services.arika_prompts import BRANCH_SYSTEM_PROMPTS, BRANCH_GREETINGS
from employer.services.role_service import _VALID_TRANSITIONS


# ---------------------------------------------------------------------------
# Story 1 — models
# ---------------------------------------------------------------------------

class TestEmployerOrgModel:
    def test_required_fields(self):
        org = EmployerOrg(id="o1", name="Acme", industry="tech", company_size="50")
        assert org.id == "o1"
        assert org.website is None
        assert org.logo_url is None

    def test_optional_fields_accepted(self):
        org = EmployerOrg(
            id="o1", name="Acme", industry="tech", company_size="50",
            website="https://acme.com", logo_url="https://cdn.acme.com/logo.png",
        )
        assert org.website == "https://acme.com"


class TestEmployerTeamMemberModel:
    def test_invited_by_defaults_none(self):
        m = EmployerTeamMember(id="m1", org_id="o1", user_id="u1", role="owner")
        assert m.invited_by is None

    def test_role_literals_accepted(self):
        for role in ("owner", "admin", "member"):
            m = EmployerTeamMember(id="m1", org_id="o1", user_id="u1", role=role)
            assert m.role == role

    def test_invalid_role_rejected(self):
        with pytest.raises(Exception):
            EmployerTeamMember(id="m1", org_id="o1", user_id="u1", role="superadmin")


# ---------------------------------------------------------------------------
# Story 2 — models
# ---------------------------------------------------------------------------

class TestEnrichedJDModel:
    def _base(self, **kwargs):
        defaults = dict(
            title="Backend Engineer",
            seniority_level="senior",
            employment_type="full_time",
            location="London",
            remote_policy="hybrid",
            required_skills=["Python", "FastAPI"],
            preferred_skills=["Redis"],
            required_experience_years=5,
            required_industries=["fintech"],
            key_responsibilities=["Build APIs", "Code review"],
            intake_branch="new_role",
            confidence=0.85,
        )
        defaults.update(kwargs)
        return EnrichedJD(**defaults)

    def test_all_required_fields(self):
        jd = self._base()
        assert jd.title == "Backend Engineer"
        assert jd.confidence == 0.85

    def test_optional_fields_default_none(self):
        jd = self._base()
        assert jd.salary_range is None
        assert jd.team_context is None

    def test_salary_range_accepted(self):
        jd = self._base(salary_range={"min": 80000, "max": 120000, "currency": "GBP"})
        assert jd.salary_range["currency"] == "GBP"


class TestEmployerRoleModel:
    def test_defaults(self):
        role = EmployerRole(
            id="r1", org_id="o1", created_by="u1",
            title="SWE", status="draft",
        )
        assert role.raw_jd is None
        assert role.intake_branch is None
        assert role.enriched_jd is None

    def test_invalid_status_rejected(self):
        with pytest.raises(Exception):
            EmployerRole(
                id="r1", org_id="o1", created_by="u1",
                title="SWE", status="pending",
            )


class TestRolePatchRequestModel:
    def test_all_optional(self):
        p = RolePatchRequest()
        assert p.title is None
        assert p.status is None
        assert p.raw_jd is None

    def test_partial_patch(self):
        p = RolePatchRequest(title="New Title")
        assert p.title == "New Title"
        assert p.status is None


# ---------------------------------------------------------------------------
# Story 2 — RoleService status transitions
# ---------------------------------------------------------------------------

class TestStatusTransitions:
    def test_draft_can_go_to_active_or_closed(self):
        assert "active" in _VALID_TRANSITIONS["draft"]
        assert "closed" in _VALID_TRANSITIONS["draft"]
        assert "filled" not in _VALID_TRANSITIONS["draft"]

    def test_active_can_go_to_filled_or_closed(self):
        assert "filled" in _VALID_TRANSITIONS["active"]
        assert "closed" in _VALID_TRANSITIONS["active"]
        assert "draft" not in _VALID_TRANSITIONS["active"]

    def test_filled_is_terminal(self):
        assert len(_VALID_TRANSITIONS["filled"]) == 0

    def test_closed_is_terminal(self):
        assert len(_VALID_TRANSITIONS["closed"]) == 0

    def test_all_statuses_have_entries(self):
        for status in ("draft", "active", "filled", "closed"):
            assert status in _VALID_TRANSITIONS


# ---------------------------------------------------------------------------
# Story 3 — ArikaConversationState
# ---------------------------------------------------------------------------

class TestArikaConversationState:
    def test_defaults(self):
        s = ArikaConversationState(
            session_id="employer-org1-role1",
            employer_user_id="user-123",
            org_id="org-456",
            role_id="role-789",
        )
        assert s.turn_count == 0
        assert s.branch_detected is False
        assert s.jd_complete is False
        assert s.intake_branch is None
        assert s.enriched_jd is None
        assert s.messages == []

    def test_role_id_can_be_none(self):
        s = ArikaConversationState(
            session_id="s1", employer_user_id="u1", org_id="o1", role_id=None
        )
        assert s.role_id is None

    def test_messages_list_is_independent_per_instance(self):
        s1 = ArikaConversationState(session_id="s1", employer_user_id="u1", org_id="o1", role_id=None)
        s2 = ArikaConversationState(session_id="s2", employer_user_id="u2", org_id="o2", role_id=None)
        s1.messages.append({"role": "user", "content": "hello"})
        assert len(s2.messages) == 0

    def test_room_name_convention(self):
        org_id = "org-abc"
        role_id = "role-xyz"
        room_name = f"employer-{org_id}-{role_id}"
        s = ArikaConversationState(
            session_id=room_name, employer_user_id="u1", org_id=org_id, role_id=role_id
        )
        assert s.session_id.startswith("employer-")


# ---------------------------------------------------------------------------
# Story 3 — branch detector ISSUE-07 rule (no LLM, logic only)
# ---------------------------------------------------------------------------

class TestBranchDetectorIssue07:
    """ISSUE-07: 'returning' branch requires a known role_id."""

    def _apply_rule(self, branch: str, role_id):
        """Mirrors the post-LLM logic in detect_branch()."""
        if branch not in VALID_BRANCHES:
            branch = "cold_start"
        if branch == "returning" and role_id is None:
            branch = "new_role"
        return branch

    def test_returning_without_role_id_becomes_new_role(self):
        assert self._apply_rule("returning", None) == "new_role"

    def test_returning_with_role_id_stays_returning(self):
        assert self._apply_rule("returning", "role-123") == "returning"

    def test_has_jd_unaffected_by_rule(self):
        assert self._apply_rule("has_jd", None) == "has_jd"

    def test_cold_start_unaffected_by_rule(self):
        assert self._apply_rule("cold_start", None) == "cold_start"

    def test_unknown_branch_falls_back_to_cold_start(self):
        assert self._apply_rule("random_branch", None) == "cold_start"

    def test_valid_branches_set(self):
        assert VALID_BRANCHES == frozenset({"has_jd", "returning", "new_role", "cold_start"})


# ---------------------------------------------------------------------------
# Story 4 — prompts structure
# ---------------------------------------------------------------------------

class TestBranchPrompts:
    EXPECTED_BRANCHES = {"has_jd", "returning", "new_role", "cold_start"}

    def test_all_branches_present_in_prompts(self):
        assert set(BRANCH_SYSTEM_PROMPTS.keys()) == self.EXPECTED_BRANCHES

    def test_all_branches_present_in_greetings(self):
        assert set(BRANCH_GREETINGS.keys()) == self.EXPECTED_BRANCHES

    @pytest.mark.parametrize("branch", ["has_jd", "returning", "new_role", "cold_start"])
    def test_prompt_contains_enriched_jd_fields(self, branch):
        prompt = BRANCH_SYSTEM_PROMPTS[branch]
        for field in ("required_skills", "seniority_level", "key_responsibilities", "confidence"):
            assert field in prompt, f"{branch}: missing field '{field}'"

    @pytest.mark.parametrize("branch", ["has_jd", "returning", "new_role", "cold_start"])
    def test_prompt_contains_jd_complete_condition(self, branch):
        assert "mark_jd_complete" in BRANCH_SYSTEM_PROMPTS[branch]

    @pytest.mark.parametrize("branch", ["has_jd", "returning", "new_role", "cold_start"])
    def test_prompt_has_data_quality_rule_not_eu_ai_act(self, branch):
        prompt = BRANCH_SYSTEM_PROMPTS[branch]
        assert "Do not infer or embellish" in prompt, f"{branch}: missing data quality rule"
        assert "EU AI Act" not in prompt, f"{branch}: EU AI Act must not appear (ISSUE-10)"

    def test_returning_greeting_does_not_ask_which_role(self):
        # ISSUE-07: role is set in state before session starts
        assert "which role" not in BRANCH_GREETINGS["returning"].lower()

    def test_greetings_match_spec(self):
        assert BRANCH_GREETINGS["has_jd"] == "I can see you have a job description ready. Share it and I'll extract everything we need."
        assert BRANCH_GREETINGS["returning"] == "Welcome back. What's changed about this role since we last spoke?"
        assert BRANCH_GREETINGS["new_role"] == "Let's build out this role together. What's the title, and who's the hire for?"
        assert BRANCH_GREETINGS["cold_start"] == "No problem — let's figure out what you need. What problem are you trying to solve with this hire?"
