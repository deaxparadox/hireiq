"""Audit fix #4 — outreach email drafts must use the user's persona
pitch + quantified achievements + job-matched skills.

Background — the email-draft prompt previously got only name,
current_role, target_role, and the top 6 skills. quantified_achievements
were passed but joined with ";" assuming string format, which produced
"{'text': ...}; {'text': ...}" gibberish for the new structured-dict
shape that the voicebot pipeline writes. recruiter_pitch (the
persona's elevator pitch) and job-specific matched_skills weren't
passed at all.

These tests pin the new contract:
1. UserContext exposes recruiter_pitch + matched_skills fields.
2. The prompt includes the persona pitch when present.
3. The prompt renders dict-shape achievements correctly (using
   enriched_text or text, never str(dict)).
4. EmailDraftService computes job-matched skills from job.extracted_skills.
"""

from unittest.mock import patch

import pytest

from services.engage.draft_context import (
    CompanyContext,
    ContactContext,
    DraftContext,
    JobContext,
    UserContext,
)
from services.engage.email_draft_service import EmailDraftService
from services.engage.prompt_templates import get_prompt


def _make_context(
    *,
    tier: str = "A",
    pitch: str | None = None,
    achievements: tuple = (),
    matched: tuple = (),
    with_job: bool = True,
) -> DraftContext:
    user = UserContext(
        name="Jane",
        current_role="Senior PM",
        target_role="Director of Product",
        skills=("python", "sql", "product strategy"),
        quantified_achievements=achievements,
        recruiter_pitch=pitch,
        matched_skills=matched,
    )
    job = JobContext(job_id="j-1", job_title="Director of Product") if with_job else None
    return DraftContext.build(
        tier=tier,
        contact=ContactContext(name="Alex", contact_type="hiring_manager"),
        company=CompanyContext(name="Acme"),
        user=user,
        job=job,
        tone="warm",
    )


def test_user_context_exposes_persona_and_matched_skills():
    """UserContext must accept the new fields without raising."""
    u = UserContext(
        name="x",
        recruiter_pitch="I scale data teams",
        matched_skills=("python", "sql"),
    )
    assert u.recruiter_pitch == "I scale data teams"
    assert u.matched_skills == ("python", "sql")


def test_prompt_includes_recruiter_pitch_when_present():
    ctx = _make_context(pitch="I scale data teams from 0 to 30 PMs.")
    prompt = get_prompt(ctx)
    assert "I scale data teams from 0 to 30 PMs." in prompt
    assert "elevator pitch" in prompt.lower()


def test_prompt_says_not_provided_when_pitch_missing():
    """Empty pitch must render literal 'not provided' so the LLM
    doesn't hallucinate one."""
    ctx = _make_context(pitch=None)
    prompt = get_prompt(ctx)
    assert "not provided" in prompt


def test_prompt_includes_matched_skills_in_job_template():
    ctx = _make_context(matched=("python", "sql"))
    prompt = get_prompt(ctx)
    assert "Skills that overlap with THIS job" in prompt
    assert "python, sql" in prompt


def test_prompt_falls_back_when_no_matched_skills():
    """No overlap → tell the LLM to use the general list, don't render
    an empty 'matched' line."""
    ctx = _make_context(matched=())
    prompt = get_prompt(ctx)
    assert "no specific overlap" in prompt


def test_dict_shape_achievements_render_text_not_dict_repr():
    """Audit caught this: dict-shape achievements were producing
    str(dict) gibberish in the prompt body."""
    achievements = (
        {"enriched_text": "Grew ARR from $2M to $8M in 18 months"},
        {"text": "Hired and managed a team of 12 engineers"},
        {"enriched_text": "Cut deploy time 73% via CI rewrite"},
    )
    ctx = _make_context(achievements=achievements)
    prompt = get_prompt(ctx)

    assert "Grew ARR from $2M to $8M in 18 months" in prompt
    assert "Hired and managed a team of 12 engineers" in prompt
    assert "Cut deploy time 73% via CI rewrite" in prompt
    # The dict-repr leak that the audit flagged must be gone.
    assert "{'enriched_text'" not in prompt
    assert "{'text'" not in prompt


def test_legacy_string_achievements_still_render():
    """Backward compat: rows that are still in the old string format
    must keep working."""
    ctx = _make_context(achievements=("Shipped feature X", "Won deal Y"))
    prompt = get_prompt(ctx)
    assert "Shipped feature X" in prompt
    assert "Won deal Y" in prompt


def test_email_draft_service_computes_matched_skills_from_job_extracted_skills():
    """EmailDraftService._build_context must filter user skills to the
    intersection with job.extracted_skills (case-insensitive)."""
    svc = EmailDraftService()
    ctx = svc._build_context(
        tier="A",
        contact={"name": "Alex", "contact_type": "hiring_manager"},
        company={"name": "Acme"},
        user={
            "skills": ["Python", "SQL", "Project Management", "React"],
            "recruiter_pitch": "I ship data products end-to-end.",
            "quantified_achievements": [],
        },
        job={
            "job_id": "j-1",
            "job_title": "Senior Data Scientist",
            "extracted_skills": ["python", "sql", "spark"],
        },
        tone="warm",
    )
    # Overlap is python + sql; "Project Management" and "React" are not in
    # the job's skills. matched_skills must preserve the user's casing.
    assert "Python" in ctx.user.matched_skills
    assert "SQL" in ctx.user.matched_skills
    assert "Project Management" not in ctx.user.matched_skills
    assert "React" not in ctx.user.matched_skills


def test_email_draft_service_handles_no_job_extracted_skills():
    """Missing extracted_skills on the job must not crash; matched
    falls back to empty tuple and the prompt uses the general list."""
    svc = EmailDraftService()
    ctx = svc._build_context(
        tier="A",
        contact={"name": "Alex", "contact_type": "hiring_manager"},
        company={"name": "Acme"},
        user={"skills": ["Python", "SQL"]},
        job={"job_id": "j-1", "job_title": "PM"},  # no extracted_skills key
        tone="warm",
    )
    assert ctx.user.matched_skills == ()


def test_email_draft_service_no_job_no_matched_skills():
    """Tier C exploratory email — no job context → no matched_skills."""
    svc = EmailDraftService()
    ctx = svc._build_context(
        tier="C",
        contact={"name": "Alex", "contact_type": "founder"},
        company={"name": "Acme"},
        user={"skills": ["Python", "SQL"]},
        job=None,
        tone="warm",
    )
    assert ctx.user.matched_skills == ()
