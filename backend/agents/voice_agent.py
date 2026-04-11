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
from livekit.plugins import openai, noise_cancellation
from openai.types.beta.realtime.session import TurnDetection

from agents.conversation_state import ConversationState
from agents.agent_tools import AkiraAgent
from agents.prompts import build_prompt
from agents.greeting import build_greeting
from agents.transcript_handler import TranscriptHandler
from agents.session_logger import SessionLogger

logger = logging.getLogger(__name__)
logging.getLogger("hpack").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)
logging.getLogger("httpx").setLevel(logging.WARNING)

# ---------------------------------------------------------------------------
# Configuration (env-overridable)
# ---------------------------------------------------------------------------

REALTIME_MODEL = os.getenv("AKIRA_REALTIME_MODEL", "gpt-4o-realtime-preview")
VOICE = os.getenv("AKIRA_VOICE", "ash")
VAD_THRESHOLD = float(os.getenv("AKIRA_VAD_THRESHOLD", "0.5"))
VAD_PREFIX_PADDING_MS = int(os.getenv("AKIRA_VAD_PREFIX_MS", "300"))
VAD_SILENCE_DURATION_MS = int(os.getenv("AKIRA_VAD_SILENCE_MS", "500"))

SESSION_TIMEOUT_SECONDS = 15 * 60      # 15 min hard cap
IDLE_AFTER_SAVE_TIMEOUT = 60            # disconnect 60s after profile save
WALL_CLOCK_CAP_FIRST = 5 * 60          # 5 min for new users
WALL_CLOCK_CAP_RETURN = 4 * 60         # 4 min for returning users

VOICE_SESSION_LOG_DIR = BASE_DIR.parent / "logs" / "voice_sessions"

# Farewell detection
_FAREWELL_PHRASES = frozenset([
    "goodbye", "good luck", "take care", "bye", "best of luck",
    "talk soon", "all the best", "have a great", "see you",
])


def _is_farewell(text: str) -> bool:
    lower = text.lower()
    return any(phrase in lower for phrase in _FAREWELL_PHRASES)


# ---------------------------------------------------------------------------
# Participant detection (fixes the 43% empty session problem)
# ---------------------------------------------------------------------------

async def _wait_for_participant(ctx: agents.JobContext, timeout: float = 10) -> Optional[str]:
    """Wait for a remote participant and return their identity (user_id).

    Checks existing participants first, then waits for a new one.
    Returns None if no participant connects within timeout.
    """
    # Check already-connected participants
    for rp in ctx.room.remote_participants.values():
        if rp.identity:
            return rp.identity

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

    return user_id_ref[0]


# ---------------------------------------------------------------------------
# Watchdogs
# ---------------------------------------------------------------------------

async def _idle_watchdog(
    ctx: agents.JobContext,
    state: ConversationState,
    slog: SessionLogger,
) -> None:
    """Disconnect 60s after profile save if session hasn't ended."""
    while True:
        await asyncio.sleep(10)
        if state.profile_saved and state.profile_saved_at is not None:
            idle = time.monotonic() - state.profile_saved_at
            if idle >= IDLE_AFTER_SAVE_TIMEOUT:
                slog.system("idle_watchdog", idle_sec=round(idle))
                await ctx.room.disconnect()
                return


async def _wall_clock_watchdog(
    ctx: agents.JobContext,
    wall_clock_cap: float,
    state: ConversationState,
    slog: SessionLogger,
) -> None:
    """Force-disconnect at wall-clock cap regardless of state."""
    warn_at = wall_clock_cap - 30
    if warn_at > 0:
        await asyncio.sleep(warn_at)
        if not state.profile_saved:
            slog.system("wall_clock_warning", remaining_sec=30, profile_saved=False)
        await asyncio.sleep(30)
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

    # Background assessment (lightweight: only uses openai + supabase)
    try:
        from agents.background_assessment import run_background_assessment
        await run_background_assessment(user_id, transcript_text)
        slog.system("background_task_completed", task="assessment")
    except Exception as e:
        slog.system("background_task_error", task="assessment", error=str(e))

    # Session summary (lightweight: uses openai directly, stores in supabase)
    try:
        await _persist_session_summary_lightweight(user_id, session_id, transcript_text, slog)
    except Exception as e:
        slog.system("session_summary_error", error=str(e))

    # NOTE: post_voice_tasks (persona, LMR) intentionally NOT run here.
    # They import core.llm -> ontology_cache -> knowledge_graph (10+ sec, 800MB).
    # Those tasks will run when the user next accesses their profile via the main backend.


async def _persist_session_summary_lightweight(
    user_id: str,
    session_id: str,
    transcript_text: str,
    slog: SessionLogger,
) -> None:
    """Generate and store a session summary using OpenAI directly (not core.llm).

    This avoids importing the full Gemini/LangGraph stack into the voice worker.
    Stores the summary in the user_profiles table as a simple JSON field update.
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

    # Store summary in supabase (lightweight, no graph.store dependency)
    from agents.database import supabase_client
    from datetime import datetime, timezone
    import json

    summary_entry = {
        "type": "session_summary",
        "summary": summary_text,
        "session_id": session_id,
        "source": "voice",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }

    # Append to voice_session_summaries JSON array on user_profiles
    # If the column doesn't exist, just log and move on
    try:
        # Read existing summaries
        result = supabase_client.table("user_profiles").select(
            "voice_session_summaries"
        ).eq("user_id", user_id).execute()

        existing = []
        if result.data and result.data[0].get("voice_session_summaries"):
            raw = result.data[0]["voice_session_summaries"]
            if isinstance(raw, list):
                existing = raw
            elif isinstance(raw, str):
                existing = json.loads(raw)

        # Keep last 5 summaries
        existing.append(summary_entry)
        existing = existing[-5:]

        supabase_client.table("user_profiles").update(
            {"voice_session_summaries": json.dumps(existing)}
        ).eq("user_id", user_id).execute()

        slog.system("session_summary_persisted", summary_len=len(summary_text))
    except Exception as e:
        # Column may not exist yet -- log the summary to disk at least
        slog.system("session_summary_db_fallback", error=str(e), summary=summary_text[:200])
        logger.info("VOICE: session summary (not persisted to DB): %s", summary_text[:300])


# ---------------------------------------------------------------------------
# Main session handler
# ---------------------------------------------------------------------------

server = AgentServer()


@server.rtc_session()
async def my_agent(ctx: agents.JobContext) -> None:
    start_time = time.monotonic()
    slog = SessionLogger(session_id=ctx.room.name, log_dir=VOICE_SESSION_LOG_DIR)
    state: Optional[ConversationState] = None
    transcript: Optional[TranscriptHandler] = None

    try:
        # 1. Connect and identify user
        await ctx.connect()
        user_id = await _wait_for_participant(ctx, timeout=10)

        slog.set_user_id(user_id or "anonymous")
        slog.system("session_start", user_id=(user_id or "")[:8], participant_found=bool(user_id))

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
        wall_clock_cap = WALL_CLOCK_CAP_RETURN if state.session_mode == SessionMode.RETURNING else WALL_CLOCK_CAP_FIRST

        # 5. Create session with gpt-4o-realtime-preview
        session = AgentSession(
            llm=openai.realtime.RealtimeModel(
                model=REALTIME_MODEL,
                voice=VOICE,
                turn_detection=TurnDetection(
                    type="server_vad",
                    threshold=VAD_THRESHOLD,
                    prefix_padding_ms=VAD_PREFIX_PADDING_MS,
                    silence_duration_ms=VAD_SILENCE_DURATION_MS,
                    create_response=True,
                    interrupt_response=False,
                ),
            ),
            preemptive_generation=False,
        )

        # 6. Wire up transcript events
        @session.on("user_input_transcribed")
        def _on_user_input(event: Any) -> None:
            text = transcript.handle_user_input(event)
            if text:
                state.conversation_turns += 1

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

                asyncio.create_task(_delayed_disconnect())

        # Track session close
        session_closed = asyncio.get_running_loop().create_future()

        @session.on("close")
        def _on_close(event: Any) -> None:
            reason = getattr(getattr(event, "reason", None), "value", None) or str(getattr(event, "reason", "unknown"))
            slog.system("session_close", reason=reason)
            if not session_closed.done():
                session_closed.set_result(reason)

        # 7. Start agent session
        greeting = build_greeting(state)
        slog.system("greeting_sent", mode=state.session_mode.value)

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

        # Generate initial greeting reply
        await session.generate_reply(
            instructions=prompt,
            allow_interruptions=True,
        )

        # 8. Start watchdogs and wait for session to end
        watchdog_tasks = [
            asyncio.create_task(_idle_watchdog(ctx, state, slog)),
            asyncio.create_task(_wall_clock_watchdog(ctx, wall_clock_cap, state, slog)),
        ]

        try:
            await asyncio.wait_for(session_closed, timeout=SESSION_TIMEOUT_SECONDS)
        except asyncio.TimeoutError:
            slog.system("session_timeout", timeout_sec=SESSION_TIMEOUT_SECONDS)
        finally:
            for task in watchdog_tasks:
                task.cancel()
            await asyncio.gather(*watchdog_tasks, return_exceptions=True)

    except Exception as e:
        slog.system("session_error", error_type=type(e).__name__, error=str(e))
        logger.exception("VOICE: session error: %s", e)

    finally:
        duration = time.monotonic() - start_time
        fields_collected = len(state.collected_this_session) if state else 0
        success = state.profile_saved if state else False

        slog.set_fields_collected(fields_collected)
        slog.set_success(success)
        slog.system(
            "session_end",
            duration_sec=round(duration, 1),
            fields_collected=fields_collected,
            success=success,
            transcript_lines=transcript.line_count if transcript else 0,
        )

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
                    timeout=15,  # 15s max for all post-session work
                )
            except asyncio.TimeoutError:
                slog.system("post_session_timeout", timeout_sec=15)
                logger.warning("VOICE: post-session tasks timed out after 15s")


if __name__ == "__main__":
    agents.cli.run_app(server)
