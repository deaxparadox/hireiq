"""
Akira Voice Agent -- LiveKit entry point and session orchestrator.

This is a thin orchestrator that wires together:
  - ConversationState (runtime state tracking)
  - AkiraAgent (agent with 3 tools)
  - TranscriptHandler (transcript extraction + dedup)
  - SessionLogger (dual-stream logging)
  - Prompt builder (dynamic prompt from state)
  - Greeting builder (adapts to user type)

The agent runs as a separate microservice via LiveKit's agent framework.
Launch: python backend/agents/voice_agent.py dev
"""

import asyncio
import logging
import os
import sys
import time
from pathlib import Path
from typing import Any, Optional

from dotenv import load_dotenv

# Ensure backend root is on path for imports
BASE_DIR = Path(__file__).resolve().parent
if str(BASE_DIR.parent) not in sys.path:
    sys.path.insert(0, str(BASE_DIR.parent))

# Load .env from project root
import pathlib

_project_root = pathlib.Path(__file__).resolve().parent.parent.parent
load_dotenv(_project_root / ".env")

from livekit import agents, rtc
from livekit.agents import AgentServer, AgentSession, room_io
from livekit.plugins import openai, deepgram, cartesia, noise_cancellation, silero, turn_detector

from config.settings import settings
from agents.conversation_state import ConversationState, FIELD_DISPLAY_NAMES
from agents.agent_tools import AkiraAgent
from agents.prompts import build_prompt
from agents.greeting import build_greeting
from agents.transcript_handler import TranscriptHandler
from agents.session_logger import SessionLogger
from utils.background_tasks import safe_create_task

logger = logging.getLogger(__name__)
logging.getLogger("hpack").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)
logging.getLogger("httpx").setLevel(logging.WARNING)

# ---------------------------------------------------------------------------
# Configuration (env-overridable)
# ---------------------------------------------------------------------------

# Pipeline model config (env-overridable for A/B testing and cost control)
STT_PROVIDER = os.getenv("AKIRA_STT_PROVIDER", "deepgram")  # "deepgram" or "openai"
STT_MODEL_DEEPGRAM = os.getenv("AKIRA_STT_MODEL_DEEPGRAM", "nova-3")
STT_MODEL_OPENAI = os.getenv("AKIRA_STT_MODEL", "gpt-4o-mini-transcribe")
LLM_MODEL_VOICE = os.getenv("AKIRA_LLM_MODEL_VOICE", "gpt-4o")
# Cartesia TTS — sonic-3 is their latest model (lower latency than OpenAI tts-1)
CARTESIA_TTS_MODEL = os.getenv("AKIRA_CARTESIA_MODEL", "sonic-3")
# Default voice: "Gabriella" (warm, professional female) — override via env var
# with any Cartesia voice ID from https://play.cartesia.ai/voices
CARTESIA_VOICE_ID = os.getenv("AKIRA_CARTESIA_VOICE_ID", "f786b574-daa5-4673-aa0c-cbe3e8534c02")
# TTS speed for sonic-3: float where 0.0 = normal, -1.0 = slowest, 1.0 = fastest
# Good values to try: -0.3 (slightly slow/warm), 0.0 (normal), 0.3 (brisk)
CARTESIA_TTS_SPEED = float(os.getenv("AKIRA_TTS_SPEED", "0.8"))

# VAD tuning -- previous defaults (0.5 / 300 / 500) were too sensitive.
# Live testing showed VAD triggering on ambient noise, cutting Akira off
# mid-sentence and producing endless self-conversations:
#   "Akira: Let me                   <- truncated by phantom user input
#    Akira: So far, I've got...      <- new response to noise
#    Akira: Got it.                  <- responding to nothing"
#
# Bumped to OpenAI's recommended range for normal home/office environments:
#   THRESHOLD: 0=very sensitive, 1=very strict. 0.7 ignores moderate
#     background noise (typing, fans, distant talking) but catches normal
#     conversational speech.
#   SILENCE: how long after speech stops before VAD declares "user done".
#     500ms balances responsiveness with natural pauses. Safe at 0.7 threshold.
#   PREFIX: how much pre-speech audio to send. 500ms helps the model hear
#     the start of words that begin softly.
VAD_THRESHOLD = settings.AKIRA_VAD_THRESHOLD
VAD_PREFIX_PADDING_MS = settings.AKIRA_VAD_PREFIX_MS
VAD_SILENCE_DURATION_MS = settings.AKIRA_VAD_SILENCE_MS

SESSION_TIMEOUT_SECONDS = 15 * 60  # 15 min hard cap
IDLE_SILENCE_TIMEOUT = 90          # disconnect after 90s of no user speech
WALL_CLOCK_CAP_FIRST = 12 * 60    # 12 min: ~5 min fields + ~7 min depth
WALL_CLOCK_CAP_RETURN = 8 * 60    # 8 min: ~2 min catch-up + ~6 min depth
WALL_CLOCK_WARN_BEFORE = 60       # warn 60s before cap

VOICE_SESSION_LOG_DIR = BASE_DIR.parent / "logs" / "voice_sessions"

# Farewell detection
_FAREWELL_PHRASES = frozenset(
    [
        "goodbye",
        "good luck",
        "take care",
        "bye",
        "best of luck",
        "talk soon",
        "all the best",
        "have a great",
        "see you",
    ]
)


def _is_farewell(text: str) -> bool:
    lower = text.lower()
    return any(phrase in lower for phrase in _FAREWELL_PHRASES)


# ---------------------------------------------------------------------------
# Participant detection (fixes the 43% empty session problem)
# ---------------------------------------------------------------------------

import re as _re

# UUID v4 pattern: 8-4-4-4-12 hex digits, version nibble = 4 (allow 1-5 for
# forward compatibility). Supabase user IDs are UUIDs. Identity coming in via
# LiveKit is set by our token endpoint from the authenticated user JWT
# (livekit_routes.py line 88), so it MUST match this pattern.
_UUID_RE = _re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$",
    _re.IGNORECASE,
)


def _validate_identity(identity: Optional[str]) -> Optional[str]:
    """Return identity if it looks like a valid Supabase user_id (UUID), else None.

    P1.2: Defence in depth. The identity is already cryptographically enforced
    by LiveKit (the token was signed by our LIVEKIT_API_SECRET with this
    identity baked in at /livekit/token). This extra validation guards against:
      - future changes to the token flow that accept client-supplied identities
      - LiveKit SDK behaviour changes
      - typos/bugs that cause malformed identities to reach the voice agent

    If the identity is invalid, we treat the session as anonymous (user_id=None)
    so no profile data is written to a malformed user_id.
    """
    if not identity:
        return None
    stripped = identity.strip()
    if not _UUID_RE.match(stripped):
        logger.warning(
            "VOICE: refusing participant identity (not a valid UUID): %r",
            stripped[:20],
        )
        return None
    return stripped


async def _wait_for_participant(ctx: agents.JobContext, timeout: float = 10) -> Optional[str]:
    """Wait for a remote participant and return their validated identity (user_id).

    Checks existing participants first, then waits for a new one.
    Returns None if no participant connects within timeout OR if the identity
    fails validation (P1.2).
    """
    # Check already-connected participants
    for rp in ctx.room.remote_participants.values():
        if rp.identity:
            return _validate_identity(rp.identity)

    # Wait for participant to connect
    connected = asyncio.Event()
    user_id_ref: list[Optional[str]] = [None]

    def on_participant_connected(participant: rtc.RemoteParticipant) -> None:
        user_id_ref[0] = participant.identity
        connected.set()

    ctx.room.on("participant_connected", on_participant_connected)
    try:
        await asyncio.wait_for(connected.wait(), timeout=timeout)
    except asyncio.TimeoutError:
        logger.warning("VOICE: no participant connected within %.0fs", timeout)

    return _validate_identity(user_id_ref[0])


# ---------------------------------------------------------------------------
# Watchdogs
# ---------------------------------------------------------------------------


async def _idle_watchdog(
    ctx: agents.JobContext,
    state: ConversationState,
    slog: SessionLogger,
) -> None:
    """Disconnect after sustained silence — conversation is done, not form."""
    while True:
        await asyncio.sleep(10)
        if state.last_user_speech_at is not None:
            silence = time.monotonic() - state.last_user_speech_at
            if silence >= IDLE_SILENCE_TIMEOUT:
                slog.system("idle_watchdog", silence_sec=round(silence))
                await ctx.room.disconnect()
                return


async def _wall_clock_watchdog(
    ctx: agents.JobContext,
    wall_clock_cap: float,
    state: ConversationState,
    slog: SessionLogger,
    session: Optional[AgentSession] = None,
) -> None:
    """Warn the user before time runs out, then disconnect at wall-clock cap."""
    warn_at = wall_clock_cap - WALL_CLOCK_WARN_BEFORE
    if warn_at > 0:
        await asyncio.sleep(warn_at)

        # Make the agent tell the user time is running out
        if ctx.room.isconnected() and session:
            fields_collected = len(state.collected_this_session)
            missing = state.get_missing_required_fields()
            missing_display = [FIELD_DISPLAY_NAMES.get(f, f) for f in missing[:3]]

            if missing_display:
                wrap_up = (
                    f"We're coming up on time. Before we wrap up, I still want to "
                    f"grab your {', '.join(missing_display)} -- quick-fire style. "
                    f"We can always go deeper next time."
                )
            else:
                wrap_up = (
                    "We're coming up on time. This has been a great conversation -- "
                    "I've got a solid picture of where you're at and what you're "
                    "looking for. We can always pick up again if anything changes."
                )

            slog.system(
                "wall_clock_warning",
                remaining_sec=WALL_CLOCK_WARN_BEFORE,
                profile_saved=state.profile_saved,
            )
            slog.conversation_event(f"[WALL CLOCK WARNING: {WALL_CLOCK_WARN_BEFORE}s remaining]")

            try:
                # NOTE: allow_interruptions defaults to True in pipeline mode.
                await session.generate_reply(
                    instructions=f"Say this to the user (naturally, in your own words): {wrap_up}",
                )
                # Give TTS time to finish speaking, but bail early if the
                # room disconnects (user closed the tab).
                for _ in range(16):  # up to 8s in 500ms ticks
                    if not ctx.room.isconnected():
                        break
                    await asyncio.sleep(0.5)
            except Exception as e:  # noqa: BLE001 — best-effort wall-clock wrap-up; never crash the live session
                logger.warning("VOICE: wall clock wrap-up message failed: %s", e)
                # Don't sleep WALL_CLOCK_WARN_BEFORE again -- the time already
                # elapsed at the top of this branch; just fall through to the
                # disconnect at the end.
        else:
            await asyncio.sleep(WALL_CLOCK_WARN_BEFORE)
    else:
        await asyncio.sleep(wall_clock_cap)

    if ctx.room.isconnected():
        slog.system("wall_clock_cap_hit", cap_sec=round(wall_clock_cap))
        await ctx.room.disconnect()


# ---------------------------------------------------------------------------
# Post-session cleanup
# ---------------------------------------------------------------------------


async def _run_post_session_tasks(
    user_id: str,
    session_id: str,
    transcript_text: str,
    state: ConversationState,
    slog: SessionLogger,
) -> None:
    """Lightweight post-session tasks that run inside the voice agent worker.

    Only runs tasks that use lightweight dependencies (openai, supabase).
    Heavy tasks (persona generation, LMR, knowledge graph) are NOT run here
    because they import the full backend stack (ontology cache, knowledge graph)
    which takes 10+ seconds to initialize and causes LiveKit to kill the process.
    Those tasks should be triggered from the main backend on the next profile access.
    """
    if not user_id or not transcript_text:
        return

    # Run assessment and narrative extraction in parallel — both need the
    # transcript before GDPR cleanup nulls it. Summary, fact_sheet, and
    # field_extraction_fallback run sequentially after.

    async def _assessment_and_narrative() -> None:
        from agents.background_assessment import run_background_assessment
        from agents.narrative_extractor import extract_candidate_narrative
        from datetime import datetime, timezone

        assessment_ok, narrative_ok = await asyncio.gather(
            run_background_assessment(user_id, transcript_text),
            extract_candidate_narrative(user_id, transcript_text, session_id),
            return_exceptions=True,
        )
        if isinstance(assessment_ok, Exception):
            slog.system("background_task_error", task="assessment", error=str(assessment_ok))
            assessment_ok = False
        if isinstance(narrative_ok, Exception):
            slog.system("background_task_error", task="narrative", error=str(narrative_ok))
            narrative_ok = False

        slog.system("background_task_completed", task="assessment", success=bool(assessment_ok))
        slog.system("background_task_completed", task="narrative", success=bool(narrative_ok))

        # GDPR cleanup only after BOTH tasks complete (both had a chance to read transcript)
        if assessment_ok and session_id:
            try:
                from agents.database import _get_supabase_client
                db = await _get_supabase_client()
                await db.table("voice_session_summaries").update({
                    "transcript_text": None,
                    "transcript_cleaned_at": datetime.now(timezone.utc).isoformat(),
                }).eq("session_id", session_id).execute()
                slog.system("transcript_cleaned", session_id=session_id)
            except Exception as e:
                slog.system("transcript_cleanup_failed", session_id=session_id, error=str(e))

    async def _summary() -> None:
        await _generate_session_summary(user_id, session_id, transcript_text, slog, state)

    async def _fact_sheet() -> None:
        from services.fact_sheet_service import generate_fact_sheet
        profile = dict(state.profile) if state and state.profile else {}
        summaries = list(state.session_summaries) if state and state.session_summaries else []
        result = await generate_fact_sheet(user_id, profile, summaries)
        slog.system(
            "fact_sheet_generated" if result else "fact_sheet_skipped",
            chars=len(result) if result else 0,
        )

    # SPEC-106: If LLM never called save_profile_fields during the session,
    # extract fields from the transcript as a fallback (same approach as
    # employer ArikaEmployerAgent post-session extraction).
    fields_collected = len(state.collected_this_session) if state else 0

    async def _field_extraction_fallback() -> None:
        if fields_collected > 0:
            slog.system("transcript_extraction_skipped", reason="fields_already_saved", count=fields_collected)
            return
        await _extract_fields_from_transcript(user_id, transcript_text, slog)

    # assessment_and_narrative runs first (parallel internally) — GDPR cleanup
    # fires inside it after both complete. Other tasks follow sequentially.
    for name, coro in [
        ("assessment_and_narrative", _assessment_and_narrative()),
        ("summary", _summary()),
        ("fact_sheet", _fact_sheet()),
        ("field_extraction_fallback", _field_extraction_fallback()),
    ]:
        try:
            await asyncio.wait_for(coro, timeout=30 if name == "assessment_and_narrative" else 12)
        except asyncio.TimeoutError:
            slog.system("background_task_timeout", task=name, timeout_sec=30 if name == "assessment_and_narrative" else 12)
        except Exception as e:  # noqa: BLE001
            slog.system("background_task_error", task=name, error=str(e))

    # NOTE: post_voice_tasks (persona, LMR) intentionally NOT run here.
    # They import core.llm -> ontology_cache -> knowledge_graph (10+ sec, 800MB).
    # Those tasks will run when the user next accesses their profile via the main backend.


async def _extract_fields_from_transcript(
    user_id: str,
    transcript_text: str,
    slog: SessionLogger,
) -> None:
    """
    Post-session safety net: if the LLM never called save_profile_fields during
    the session (fields_collected=0), extract confirmed field values from the
    transcript and save them directly.

    Only runs when fields_collected==0. Uses gpt-4o-mini with a structured
    extraction prompt — same approach as the employer ArikaEmployerAgent's
    post-session EnrichedJD extraction.
    """
    import json as _json
    import openai as openai_lib
    from agents.database import async_upsert_profile

    _EXTRACTION_PROMPT = """\
Extract career profile fields from this voice conversation transcript.
Only extract values the user CLEARLY STATED. Do not infer, guess, or fill in defaults.
If a field is ambiguous or not mentioned, omit it.

Fields to extract (include only ones clearly stated):
- resume_full_name: user's full name
- current_role: their current job title
- target_role: the job title they are looking for
- target_industry: target industry
- target_company_type: "Startup", "Scaleup", or "Corporate"
- target_location: preferred city or region
- remote_preference: one of "remote", "hybrid", "onsite", "flexible"
- availability_to_start: one of "immediately", "2_weeks", "1_month", "2_months", "3_months"
- deal_breakers: comma-separated list of deal-breakers, or "none" if user said they have none
- resume_skills: comma-separated list of technical/professional skills
- min_salary_fulltime: integer minimum annual salary (numbers only, no currency symbols)
- target_salary: integer target annual salary
- working_language_pref: preferred working language (e.g. "English")

TRANSCRIPT:
{transcript}

Respond with a JSON object containing only the fields clearly stated by the user.
Example: {{"target_role": "Software Engineer", "target_industry": "Fintech"}}
If nothing can be extracted: {{}}
Return ONLY the JSON object, no other text."""

    try:
        client = openai_lib.AsyncOpenAI()
        response = await client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": "You are a data extractor. Return only valid JSON."},
                {"role": "user", "content": _EXTRACTION_PROMPT.format(transcript=transcript_text[:8000])},
            ],
            temperature=0.0,
            max_tokens=500,
        )
        raw = (response.choices[0].message.content or "").strip()

        # Strip markdown fences if present
        if raw.startswith("```"):
            lines = raw.splitlines()
            raw = "\n".join(l for l in lines if not l.startswith("```")).strip()

        extracted = _json.loads(raw)
        if not isinstance(extracted, dict) or not extracted:
            slog.system("transcript_extraction_empty")
            return

        # Convert comma-separated string fields to lists — the LLM returns
        # these as strings but the DB columns are text[]. Mirrors the same
        # parsing that save_profile_fields does on the real-time path.
        for _arr_field in ("resume_skills", "deal_breakers"):
            if _arr_field in extracted and isinstance(extracted[_arr_field], str):
                _val = extracted[_arr_field].strip().lower()
                if _val in ("none", "no", "n/a", ""):
                    extracted[_arr_field] = []
                else:
                    extracted[_arr_field] = [s.strip() for s in extracted[_arr_field].split(",") if s.strip()]

        # Reuse the same normalizer as the real-time tool path
        from agents.agent_tools import _normalize_fields
        clean = _normalize_fields(extracted)
        if not clean:
            slog.system("transcript_extraction_normalization_empty", raw_fields=list(extracted.keys()))
            return

        success = await async_upsert_profile(user_id, clean)
        slog.system(
            "transcript_extraction_saved" if success else "transcript_extraction_save_failed",
            fields=list(clean.keys()),
        )

    except Exception as e:
        slog.system("transcript_extraction_error", error=str(e))
        logger.warning("VOICE: transcript field extraction failed: %s", e)


async def _generate_session_summary(
    user_id: str,
    session_id: str,
    transcript_text: str,
    slog: SessionLogger,
    state: Optional[ConversationState] = None,
) -> None:
    """Generate a session summary using OpenAI directly (not core.llm).

    This avoids importing the full Gemini/LangGraph stack into the voice worker.
    Summary is written to the `voice_session_summaries` Supabase table so
    subsequent voice sessions can activate RETURNING mode (P0.4).
    It's also written to the session log files for debugging.
    """
    import openai as openai_lib

    client = openai_lib.AsyncOpenAI()
    response = await client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {
                "role": "system",
                "content": "Summarize this voice session in 3-5 bullet points. "
                "Focus on: fields collected, what the candidate wants, "
                "preferences, deal-breakers, unresolved questions.",
            },
            {
                "role": "user",
                "content": transcript_text[:6000],
            },
        ],
        temperature=0.3,
        max_tokens=500,
    )
    summary_text = (response.choices[0].message.content or "").strip()
    if not summary_text:
        return

    slog.system("session_summary_generated", summary_len=len(summary_text))

    # P0.4: Persist to voice_session_summaries so RETURNING mode works next time.
    # Audit fix #6: also persist the verbatim transcript so nuanced
    # verbal preferences ("I'd love consulting but not McKinsey-style
    # hours") aren't lost in the summary's bullet compression. Capped
    # at 200K chars so a runaway loop can't send multi-MB JSON.
    # Requires migration 032 (transcript_text + transcript_lines
    # columns); writers degrade silently on schema-missing errors.
    try:
        from agents.database import _get_supabase_client

        client = await _get_supabase_client()
        if client is None:
            slog.system("session_summary_persist_skipped", reason="no supabase client")
            return

        fields_collected = len(state.collected_this_session) if state else 0
        _TRANSCRIPT_MAX_CHARS = 200_000
        capped_transcript = (transcript_text or "")[:_TRANSCRIPT_MAX_CHARS]
        payload = {
            "user_id": user_id,
            "session_id": session_id,
            "summary": summary_text,
            "fields_collected": fields_collected,
            "transcript_text": capped_transcript or None,
            "transcript_lines": (capped_transcript.count("\n") + 1) if capped_transcript else None,
        }
        await client.table("voice_session_summaries").insert(payload).execute()
        slog.system(
            "session_summary_persisted",
            table="voice_session_summaries",
            transcript_chars=len(capped_transcript),
        )
    except Exception as e:  # noqa: BLE001 — best-effort persist; log files still hold the transcript so RETURNING-mode degrades gracefully
        slog.system("session_summary_persist_failed", error=str(e))
        logger.warning("VOICE: failed to persist session summary: %s", e)
    slog.conversation_event(f"[SESSION SUMMARY]\n{summary_text}")
    logger.info("VOICE [%s] session summary: %s", session_id[:20], summary_text[:300])


# ---------------------------------------------------------------------------
# Main session handler
# ---------------------------------------------------------------------------

server = AgentServer(
    num_idle_processes=1,  # prod default is 12 — exhausts Railway container PID limit
)


@server.rtc_session(agent_name="akira")
async def my_agent(ctx: agents.JobContext) -> None:
    # SPEC-065: Only handle candidate rooms — employer rooms go to arika_voice_agent.py
    if ctx.room.name.startswith("employer-"):
        logger.info("voice_agent: skipping employer room %s", ctx.room.name)
        return

    start_time = time.monotonic()
    slog = SessionLogger(session_id=ctx.room.name, log_dir=VOICE_SESSION_LOG_DIR)
    state: Optional[ConversationState] = None
    transcript: Optional[TranscriptHandler] = None
    session: Optional[AgentSession] = None  # populated in try block; used in finally for usage read
    cost_tracker = None  # populated in try block; used in finally for cost persist

    try:
        # 1. Connect and identify user
        await ctx.connect()
        user_id = await _wait_for_participant(ctx, timeout=10)

        slog.set_user_id(user_id or "anonymous")
        slog.system("session_start", user_id=(user_id or "")[:8], participant_found=bool(user_id))

        # P1.4: Create cost tracker and session row so finalize_and_persist has
        # something to update. Actual usage is pulled from session.usage at end.
        from agents.cost_tracker import SessionCostTracker

        cost_tracker = SessionCostTracker(
            user_id=user_id or "anonymous",
            session_id=ctx.room.name,
        )
        if user_id:
            await cost_tracker.create_session_row()

        # 2. Build conversation state
        state = ConversationState(user_id=user_id, session_id=ctx.room.name)
        await state.load_profile()
        await state.load_session_summaries()
        state.determine_mode()

        slog.set_session_mode(state.session_mode.value)
        slog.system(
            "profile_loaded",
            mode=state.session_mode.value,
            fields_present=len(state.get_present_fields()),
            fields_missing_required=len(state.get_missing_required_fields()),
        )

        # 3. Build prompt and agent
        prompt = build_prompt(state)
        agent = AkiraAgent(state=state, slog=slog, instructions=prompt)
        transcript = TranscriptHandler(slog)

        # 4. Determine wall-clock cap
        from agents.conversation_state import SessionMode

        wall_clock_cap = (
            WALL_CLOCK_CAP_RETURN
            if state.session_mode == SessionMode.RETURNING
            else WALL_CLOCK_CAP_FIRST
        )

        # 5. Create pipeline session: STT + LLM + TTS (separate components).
        #
        # Default STT: Deepgram Nova-3 (streaming — starts transcribing as
        # user speaks, ~100ms to first partial vs Whisper's full-chunk latency).
        # Fallback: set AKIRA_STT_PROVIDER=openai for Whisper if needed.
        #
        # LLM: gpt-4o-mini text mode (16x cheaper than Realtime audio tokens)
        # TTS: Cartesia sonic-3 (lower latency than OpenAI tts-1)
        if STT_PROVIDER == "deepgram":
            stt_instance = deepgram.STT(
                model=STT_MODEL_DEEPGRAM,
                language="en",
            )
        else:
            stt_instance = openai.STT(
                model=STT_MODEL_OPENAI,
                language="en",
            )

        session = AgentSession(
            vad=silero.VAD.load(
                activation_threshold=VAD_THRESHOLD,
                min_silence_duration=VAD_SILENCE_DURATION_MS / 1000,
                prefix_padding_duration=VAD_PREFIX_PADDING_MS / 1000,
            ),
            stt=stt_instance,
            llm=openai.LLM(model=LLM_MODEL_VOICE),
            tts=cartesia.TTS(
                model=CARTESIA_TTS_MODEL,
                voice=CARTESIA_VOICE_ID,
                language="en",
                speed=CARTESIA_TTS_SPEED,
                emotion=["curious", "Enthusiastic", 'Curious', 'Excited', 'Happy', "Disappointed", "Joking/Comedic", "Surprised"]
            ),
            turn_handling={
                "turn_detection": turn_detector.english.EnglishModel(),
                "interruption": {
                    "mode": "adaptive",
                    "min_duration": 0.2,
                    "false_interruption_timeout": 0.8
                },
                "endpointing": {
                    "min_delay": 0.5,
                },
            },
        )

        # 6. Wire up transcript events
        _turn_start: list[float] = [0.0]  # mutable container so closure can write

        @session.on("user_input_transcribed")
        def _on_user_input(event: Any) -> None:
            text = transcript.handle_user_input(event)
            if text:
                state.conversation_turns += 1
                state.last_user_speech_at = time.monotonic()
                _turn_start[0] = time.monotonic()

        @session.on("agent_speech_started")
        def _on_agent_speech_started(event: Any) -> None:
            if _turn_start[0] > 0:
                latency_ms = round((time.monotonic() - _turn_start[0]) * 1000, 1)
                slog.system("turn_latency", turn=state.conversation_turns, latency_ms=latency_ms)
                _turn_start[0] = 0.0

        @session.on("conversation_item_added")
        def _on_agent_output(event: Any) -> None:
            text = transcript.handle_agent_output(event)
            # Farewell detection: disconnect after agent says goodbye post-save
            if text and state.profile_saved and _is_farewell(text):
                slog.system("farewell_detected", profile_saved=True)

                async def _delayed_disconnect() -> None:
                    await asyncio.sleep(2)
                    if ctx.room.isconnected():
                        await ctx.room.disconnect()

                safe_create_task(_delayed_disconnect(), name="voice_delayed_disconnect")

        # Track session close
        session_closed = asyncio.get_running_loop().create_future()

        @session.on("close")
        def _on_close(event: Any) -> None:
            reason = getattr(getattr(event, "reason", None), "value", None) or str(
                getattr(event, "reason", "unknown")
            )
            slog.system("session_close", reason=reason)
            if not session_closed.done():
                session_closed.set_result(reason)

        # 7. Start agent session
        greeting = build_greeting(state)
        slog.system("greeting_sent", mode=state.session_mode.value, greeting_preview=greeting[:80])

        await session.start(
            room=ctx.room,
            agent=agent,
            room_options=room_io.RoomOptions(
                audio_input=room_io.AudioInputOptions(
                    noise_cancellation=lambda params: (
                        noise_cancellation.BVCTelephony()
                        if params.participant.kind == rtc.ParticipantKind.PARTICIPANT_KIND_SIP
                        else noise_cancellation.BVC()
                    ),
                ),
            ),
        )

        # Generate initial greeting reply.
        # We pass the greeting verbatim as the instruction so the agent's
        # opening line is the one we crafted in greeting.py for the user's
        # session mode (NEW / CV_PREFILL / RETURNING). The system prompt is
        # already loaded as the agent's instructions; this generate_reply
        # call just tells the LLM what to say first.
        await session.generate_reply(
            instructions=f'Say EXACTLY this as your opening line, word for word. Do not rephrase, summarise, or add anything: "{greeting}"',
            allow_interruptions=True,
        )

        # 8. Start watchdogs and wait for session to end
        watchdog_tasks = [
            safe_create_task(_idle_watchdog(ctx, state, slog), name="voice_idle_watchdog"),
            safe_create_task(
                _wall_clock_watchdog(ctx, wall_clock_cap, state, slog, session),
                name="voice_wall_clock_watchdog",
            ),
        ]

        try:
            await asyncio.wait_for(session_closed, timeout=SESSION_TIMEOUT_SECONDS)
        except asyncio.TimeoutError:
            slog.system("session_timeout", timeout_sec=SESSION_TIMEOUT_SECONDS)
        finally:
            for task in watchdog_tasks:
                task.cancel()
            await asyncio.gather(*watchdog_tasks, return_exceptions=True)

    except Exception as e:  # noqa: BLE001 — top-level session catch; surface via slog + Sentry so the worker doesn't crash
        slog.system("session_error", error_type=type(e).__name__, error=str(e))
        logger.exception("VOICE: session error: %s", e)

    finally:
        duration = time.monotonic() - start_time
        fields_collected = len(state.collected_this_session) if state else 0
        profile_complete = state.profile_saved if state else False
        # Session is successful if any fields were collected OR profile is complete
        success = profile_complete or fields_collected > 0

        slog.set_fields_collected(fields_collected)
        slog.set_success(success)
        slog.system(
            "session_end",
            duration_sec=round(duration, 1),
            fields_collected=fields_collected,
            profile_complete=profile_complete,
            success=success,
            transcript_lines=transcript.line_count if transcript else 0,
        )

        # P1.4: Pull usage from AgentSession and persist cost.
        # session.usage is an AgentSessionUsage with model_usage list; each
        # entry is an LLMModelUsage pydantic model with input/output token counts.
        # Pipeline mode: no session_duration (Realtime-only field).
        if cost_tracker is not None:
            try:
                if session is not None:
                    try:
                        usage = session.usage
                        for model_usage in usage.model_usage or []:
                            in_tokens = getattr(model_usage, "input_tokens", 0) or 0
                            cached_tokens = getattr(model_usage, "input_cached_tokens", 0) or 0
                            out_tokens = getattr(model_usage, "output_tokens", 0) or 0

                            cost_tracker.add_input_tokens(
                                max(in_tokens - cached_tokens, 0), cached=False
                            )
                            if cached_tokens:
                                cost_tracker.add_input_tokens(cached_tokens, cached=True)
                            cost_tracker.add_output_tokens(out_tokens)
                            # Pipeline mode: no session_duration (Realtime-only field).
                            # LLM cost captured via token counts above.
                            # STT/TTS cost is small and tracked separately if needed.
                    except Exception as usage_err:  # noqa: BLE001 — best-effort cost telemetry; never block session finalization on a usage-stat parse failure
                        slog.system("cost_usage_read_failed", error=str(usage_err))

                await cost_tracker.finalize_and_persist()
                slog.system(
                    "cost_persisted",
                    cost_usd=round(cost_tracker.estimated_cost_usd, 4),
                    tokens_in=cost_tracker.input_tokens,
                    tokens_out=cost_tracker.output_tokens,
                    audio_sec=round(
                        cost_tracker.audio_input_seconds + cost_tracker.audio_output_seconds, 1
                    ),
                )
            except Exception as cost_err:  # noqa: BLE001 — best-effort cost finalize; session-end cleanup must always complete
                slog.system("cost_finalize_failed", error=str(cost_err))
                logger.warning("VOICE: cost finalize failed: %s", cost_err)

        # Flush logs
        slog.flush()

        # Run post-session tasks with timeout (prevent process kill)
        if state and transcript and state.user_id and transcript.transcript_text:
            try:
                await asyncio.wait_for(
                    _run_post_session_tasks(
                        user_id=state.user_id,
                        session_id=ctx.room.name,
                        transcript_text=transcript.transcript_text,
                        state=state,
                        slog=slog,
                    ),
                    timeout=30,  # 30s outer timeout (tasks have 12s each internally)
                )
            except asyncio.TimeoutError:
                slog.system("post_session_timeout", timeout_sec=30)
                logger.warning("VOICE: post-session tasks timed out after 30s")


if __name__ == "__main__":
    agents.cli.run_app(server)
