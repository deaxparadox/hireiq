"""
Unit tests for voice agent session timeout and metrics (backend/agents/voice_agent.py).

Verifies SESSION_TIMEOUT_SECONDS and that session metrics exist and are numeric.
Does not run the agent or LiveKit.

Run from backend: pytest tests/unit/test_voice_agent_session.py -v
"""

import sys
import types
import importlib
from pathlib import Path

import pytest

_backend = Path(__file__).resolve().parent.parent.parent
if str(_backend) not in sys.path:
    sys.path.insert(0, str(_backend))
# Ensure agents dir is on path so "voice_agent" resolves to agents/voice_agent.py
_agents = _backend / "agents"
if str(_agents) not in sys.path:
    sys.path.insert(0, str(_agents))

# Stub "database" so voice_agent can be imported without real Supabase (unit test only)
_db = types.ModuleType("database")
_db.supabase_client = None
_db.get_user_profile = lambda *a, **kw: None
sys.modules["database"] = _db


def _import_voice_agent():
    return importlib.import_module("voice_agent")


def test_session_timeout_constant():
    """Session timeout matches the current 15-minute guardrail."""
    SESSION_TIMEOUT_SECONDS = _import_voice_agent().SESSION_TIMEOUT_SECONDS

    assert SESSION_TIMEOUT_SECONDS == 15 * 60


def test_voice_session_metrics_exist():
    """Module has metrics counters for started and errored sessions."""
    voice_agent = _import_voice_agent()

    assert hasattr(voice_agent, "_voice_sessions_started")
    assert hasattr(voice_agent, "_voice_sessions_errored")
    assert isinstance(voice_agent._voice_sessions_started, int)
    assert isinstance(voice_agent._voice_sessions_errored, int)


def test_remote_preference_aliases_are_normalized():
    """Remote/hybrid phrasing is normalized to the allowed DB values."""
    voice_agent = _import_voice_agent()

    assert voice_agent._normalize_remote_preference("Remote") == "remote"
    assert voice_agent._normalize_remote_preference("remote or hybrid") == "flexible"
    assert voice_agent._normalize_remote_preference("work from home") == "remote"
    assert voice_agent._normalize_remote_preference("WFH") == "remote"
    assert voice_agent._normalize_remote_preference("Berlin") == ""


def test_target_location_does_not_store_remote_phrase():
    """Remote-style answers are moved out of target_location."""
    voice_agent = _import_voice_agent()

    location, remote = voice_agent._normalize_location_and_remote_preference(
        "Remote or Hybrid",
        "",
    )

    assert location == ""
    assert remote == "flexible"


def test_incomplete_returning_profile_lists_missing_fields_in_prompt():
    """Returning users with gaps should get a completion-oriented prompt."""
    voice_agent = _import_voice_agent()

    profile = {
        "resume_full_name": "Ritesh Sharma",
        "target_role": "Product Manager",
        "target_industry": "SaaS",
        "resume_skills": [],
        "remote_preference": "",
        "deal_breakers": [],
    }

    prompt = voice_agent.get_prompt(profile)

    assert "PROFILE STILL MISSING" in prompt
    assert "resume_skills" in prompt
    assert "remote_preference" in prompt
    assert "deal_breakers" in prompt


def test_prompt_discourages_repetitive_got_it_replies():
    """Prompt should steer the agent away from robotic one-word acknowledgments."""
    voice_agent = _import_voice_agent()

    prompt = voice_agent.get_prompt({})

    assert "Do not repeatedly say" in prompt
    assert "Got it" in prompt
    assert "Never invent placeholder values" in prompt


def test_build_incremental_profile_update_payload_accepts_flat_fields():
    """Incremental-save helper should work with direct tool-style keyword args."""
    voice_agent = _import_voice_agent()

    payload = voice_agent._build_incremental_profile_update_payload(
        remote_preference="remote",
        deal_breakers=["flexible hours"],
        target_location="",
    )

    assert payload == {
        "remote_preference": "remote",
        "deal_breakers": ["flexible hours"],
    }


def test_build_incremental_profile_update_payload_normalizes_availability():
    """Incremental save should normalize natural-language availability to DB-safe enum values."""
    voice_agent = _import_voice_agent()

    payload = voice_agent._build_incremental_profile_update_payload(
        availability_to_start="Immediately",
    )

    assert payload == {"availability_to_start": "immediately"}


def test_build_incremental_profile_update_payload_drops_unknown_availability():
    """Unknown availability should not be coerced into a false immediate-start value."""
    voice_agent = _import_voice_agent()

    payload = voice_agent._build_incremental_profile_update_payload(
        availability_to_start="whenever needed",
    )

    assert payload == {}


def test_write_voice_session_log_persists_transcript(tmp_path):
    """Session logger should write a readable transcript file for inspection."""
    voice_agent = _import_voice_agent()

    output_path = voice_agent._write_voice_session_log(
        log_dir=tmp_path,
        session_id="room-123",
        user_id="user-123",
        session_mode="RETURNING",
        transcript_lines=["User: hello", "Akira: What role are you targeting?"],
        event_lines=["EVENT: incremental_save fields=target_role,resume_skills"],
    )

    content = output_path.read_text()
    assert "session_id: room-123" in content
    assert "mode: RETURNING" in content
    assert "User: hello" in content
    assert "Akira: What role are you targeting?" in content
    assert "EVENT: incremental_save fields=target_role,resume_skills" in content


def test_placeholder_values_are_treated_as_missing_profile_data():
    """Synthetic placeholder strings should not count as real stored profile values."""
    voice_agent = _import_voice_agent()

    assert voice_agent._has_profile_value("[Your Email]") is False
    assert voice_agent._has_profile_value("Your Name") is False
    assert voice_agent._has_profile_value("actual@example.com") is True


def test_missing_profile_fields_include_required_save_fields():
    """Recovery prompt should include save-critical fields, not only match gating."""
    voice_agent = _import_voice_agent()

    missing_required, missing_optional = voice_agent._get_missing_profile_fields({
        "target_role": "Technical Lead",
        "resume_email": "[Your Email]",
        "resume_full_name": "[Your Name]",
        "resume_skills": [],
    })

    assert "resume_email" in missing_required
    assert "resume_full_name" in missing_required
    assert "resume_skills" in missing_required
    assert "remote_preference" in missing_optional
    assert "availability_to_start" not in missing_optional


def test_incremental_payload_validation_reuses_bulk_validators():
    """Incremental saves should reject malformed values instead of bypassing validation."""
    voice_agent = _import_voice_agent()

    with pytest.raises(ValueError):
        voice_agent._validate_incremental_profile_update_payload(
            {"resume_email": "not-an-email"},
            {},
        )


def test_bulk_save_merge_preserves_existing_incremental_values():
    """Final bulk save should not wipe previously saved optional fields with None."""
    voice_agent = _import_voice_agent()

    merged = voice_agent._merge_profile_update_with_existing(
        {
            "remote_preference": "hybrid",
            "deal_breakers": ["No fully onsite"],
            "availability_to_start": "2_weeks",
        },
        {
            "remote_preference": None,
            "deal_breakers": None,
            "availability_to_start": None,
            "target_role": "Product Manager",
        },
    )

    assert merged["remote_preference"] == "hybrid"
    assert merged["deal_breakers"] == ["No fully onsite"]
    assert merged["availability_to_start"] == "2_weeks"
    assert merged["target_role"] == "Product Manager"


def test_final_save_email_uses_existing_profile_email_when_missing():
    """Returning users should not be forced to re-provide an email we already have."""
    voice_agent = _import_voice_agent()

    resolved = voice_agent._resolve_resume_email_for_save(
        provided_email="",
        existing_profile_email="ritesh@realmail.com",
    )

    assert resolved == "ritesh@realmail.com"


def test_final_save_email_rejects_synthetic_example_domain():
    """Model-invented example.com emails should never be written to the profile."""
    voice_agent = _import_voice_agent()

    with pytest.raises(ValueError, match="real email"):
        voice_agent._resolve_resume_email_for_save(
            provided_email="ritesh@example.com",
            existing_profile_email="",
        )


def test_final_save_email_prefers_existing_over_synthetic_generated_value():
    """If a fake email appears while a real stored email exists, keep the stored value."""
    voice_agent = _import_voice_agent()

    resolved = voice_agent._resolve_resume_email_for_save(
        provided_email="ritesh@example.com",
        existing_profile_email="ritesh@realmail.com",
    )

    assert resolved == "ritesh@realmail.com"


def test_placeholder_profile_does_not_use_returning_prompt():
    """Placeholder-only identity data should not trigger the returning-user prompt."""
    voice_agent = _import_voice_agent()

    prompt = voice_agent.get_prompt({
        "resume_full_name": "[Your Name]",
        "resume_email": "[Your Email]",
        "target_role": "Technical Lead",
        "resume_skills": [],
    })

    assert "Welcome back" not in prompt


def test_email_only_profile_does_not_trigger_returning_session():
    """Auth email alone should not be enough to treat the user as a returning voice user."""
    voice_agent = _import_voice_agent()

    assert voice_agent._profile_is_returning_session({
        "target_role": "Technical Lead",
        "resume_email": "user@example.com",
        "resume_skills": [],
        "resume_work_experience": [],
        "resume_education": [],
    }) is False


def test_extract_transcript_line_from_user_input_transcribed_event():
    """Final user transcription events should become transcript lines."""
    voice_agent = _import_voice_agent()

    line = voice_agent._extract_transcript_line(
        "user_input_transcribed",
        {"transcript": "I prefer hybrid", "is_final": True},
    )

    assert line == "User: I prefer hybrid"


def test_extract_transcript_line_from_conversation_item_added_event():
    """Assistant conversation items should become transcript lines."""
    voice_agent = _import_voice_agent()

    line = voice_agent._extract_transcript_line(
        "conversation_item_added",
        {"item": {"role": "assistant", "content": "What salary are you targeting?"}},
    )

    assert line == "Akira: What salary are you targeting?"


def test_extract_transcript_line_ignores_user_conversation_item_duplicates():
    """User chat items should not be logged twice when final STT already captured them."""
    voice_agent = _import_voice_agent()

    line = voice_agent._extract_transcript_line(
        "conversation_item_added",
        {"item": {"role": "user", "content": "I prefer hybrid"}},
    )

    assert line is None


def test_realtime_runtime_defaults_reduce_interrupt_churn():
    """Realtime defaults should prefer complete answers over speculative cancellations."""
    voice_agent = _import_voice_agent()

    assert voice_agent.REALTIME_INTERRUPT_RESPONSE is False
    assert voice_agent.REALTIME_PREEMPTIVE_GENERATION is False
