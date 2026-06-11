"""
Employer Arika Voice Agent — LiveKit entry point.

Runs as a separate long-running process (WorkerAgent).
Build fresh from candidate voice_agent.py — do NOT import from backend/agents/.

Launch:
  python backend/employer/services/arika_voice_agent.py dev
"""

import asyncio
import json
import logging
import os
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from dotenv import load_dotenv

# Ensure backend root is on path
BASE_DIR = Path(__file__).resolve().parent
if str(BASE_DIR.parent.parent) not in sys.path:
    sys.path.insert(0, str(BASE_DIR.parent.parent))

_project_root = Path(__file__).resolve().parent.parent.parent.parent
load_dotenv(_project_root / ".env")

from livekit import agents, rtc
from livekit.agents import AgentServer, AgentSession, room_io, function_tool
from livekit.plugins import openai, cartesia, deepgram, noise_cancellation, silero, turn_detector

from employer.services.arika_state import ArikaConversationState, ArikaIntakeBranch
from employer.services.arika_branch_detector import detect_branch
from employer.services.arika_prompts import BRANCH_SYSTEM_PROMPTS, BRANCH_GREETINGS, build_has_jd_prompt, build_brief_context, build_enriched_org_context


# ---------------------------------------------------------------------------
# ArikaEmployerAgent — Agent subclass with function tools (S1-03)
# ---------------------------------------------------------------------------

class ArikaEmployerAgent(agents.Agent):
    """Arika employer intake agent with real-time save tools."""

    def __init__(self, state: ArikaConversationState, instructions: str) -> None:
        super().__init__(instructions=instructions)
        self._state = state

    @function_tool()
    async def save_requirement(self, field: str, value: str) -> str:
        """Save a confirmed role requirement during the intake conversation.
        Call this immediately after the employer confirms a value.
        field: requirement name (e.g. 'title', 'location', 'required_skills',
               'employment_type', 'remote_policy', 'seniority_level',
               'required_experience_years', 'dealbreakers', 'first_90_days')
        value: the confirmed value as a string"""
        if not field or not value:
            return '{"status": "error", "message": "field and value required"}'
        # Update in-memory state (post-session extractor uses this as base)
        if self._state.enriched_jd is None:
            self._state.enriched_jd = {}
        self._state.enriched_jd[field] = value
        # Best-effort partial DB write so data survives connection drops
        try:
            from utils.db_auth import db_auth_manager
            if db_auth_manager.is_available() and self._state.role_id:
                current = await (
                    db_auth_manager.supabase
                    .table("employer_roles")
                    .select("enriched_jd")
                    .eq("id", self._state.role_id)
                    .limit(1)
                    .execute()
                )
                existing = {}
                if current.data and current.data[0].get("enriched_jd"):
                    existing = current.data[0]["enriched_jd"]
                existing[field] = value
                await (
                    db_auth_manager.supabase
                    .table("employer_roles")
                    .update({"enriched_jd": existing})
                    .eq("id", self._state.role_id)
                    .execute()
                )
        except Exception as e:
            logger.warning("save_requirement DB write failed field=%s: %s", field, e)
        logger.info("arika_save_requirement field=%s role=%s", field, self._state.role_id)
        return f'{{"status": "saved", "field": "{field}"}}'

    @function_tool()
    async def mark_jd_complete(self) -> str:
        """Mark the role JD as complete once all requirements are confirmed.
        Call this when the intake conversation is finished and all key fields
        have been collected."""
        self._state.jd_complete = True
        logger.info("arika_jd_marked_complete role=%s", self._state.role_id)
        return '{"status": "complete"}'

logger = logging.getLogger(__name__)
logging.getLogger("hpack").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)
logging.getLogger("httpx").setLevel(logging.WARNING)

# ---------------------------------------------------------------------------
# Pipeline config (env-overridable)
# ---------------------------------------------------------------------------

STT_MODEL = os.getenv("ARIKA_EMPLOYER_STT_MODEL", "nova-3")
LLM_MODEL_VOICE = os.getenv("ARIKA_EMPLOYER_LLM_MODEL", "gpt-4o-mini")
CARTESIA_TTS_MODEL = os.getenv("ARIKA_EMPLOYER_CARTESIA_MODEL", "sonic-3")
CARTESIA_VOICE_ID = os.getenv("ARIKA_EMPLOYER_CARTESIA_VOICE_ID", "f786b574-daa5-4673-aa0c-cbe3e8534c02")

# Lower threshold (0.4) so speech is detected more easily locally.
# The silero "slower than realtime" warning means frames are dropped at 0.7.
VAD_THRESHOLD = float(os.getenv("ARIKA_EMPLOYER_VAD_THRESHOLD", "0.4"))
VAD_SILENCE_DURATION_MS = float(os.getenv("ARIKA_EMPLOYER_VAD_SILENCE_MS", "600"))
VAD_PREFIX_PADDING_MS = float(os.getenv("ARIKA_EMPLOYER_VAD_PREFIX_MS", "300"))

# Room prefix that this worker handles — never collides with candidate rooms
ROOM_PREFIX = "employer-"

# Wall-clock cap per session (seconds)
WALL_CLOCK_CAP = int(os.getenv("ARIKA_EMPLOYER_SESSION_CAP_SEC", "1800"))  # 30 min


# ---------------------------------------------------------------------------
# EnrichedJDExtractor
# ---------------------------------------------------------------------------

class EnrichedJDExtractor:
    """Single structured_llm call on the full message list → validated EnrichedJD."""

    _PROMPT = """\
You are extracting a structured job description from an employer intake conversation.

Conversation:
{transcript}

Return ONLY a valid JSON object — no markdown, no code fences, no comments, no trailing commas.
Use JSON null (not None), JSON true/false (not True/False).

{{
  "title": "string",
  "seniority_level": "junior|mid|senior|lead|head",
  "employment_type": "full_time|part_time|contract",
  "location": "string",
  "remote_policy": "onsite|hybrid|remote",
  "required_skills": [],
  "preferred_skills": [],
  "required_experience_years": 0,
  "required_industries": [],
  "salary_range": null,
  "key_responsibilities": [],
  "dealbreakers": [],
  "culture_signals": [],
  "team_context": null,
  "first_90_days": null,
  "what_great_looks_like": null,
  "intake_branch": "{intake_branch}",
  "confidence": 0.0
}}

Rules:
- Extract only what was explicitly stated. Do not infer or embellish.
- confidence: 1.0 = all required fields present and clear; 0.0 = almost nothing known
- required_experience_years must be an integer, 0 if not mentioned
- salary_range must be {{"min": number, "max": number, "currency": "USD"}} or null
- All list fields must be arrays even if empty
- Return the JSON object only, starting with {{ and ending with }}
"""

    def _placeholder(self, state: ArikaConversationState):
        from employer.models.employer import EnrichedJD
        return EnrichedJD(
            title=state.enriched_jd.get("title", "Unknown") if state.enriched_jd else "Unknown",
            seniority_level="mid",
            employment_type="full_time",
            location="Unknown",
            remote_policy="onsite",
            required_skills=[],
            preferred_skills=[],
            required_experience_years=0,
            required_industries=[],
            key_responsibilities=[],
            intake_branch=state.intake_branch or "unknown",
            confidence=0.0,
        )

    async def extract(self, state: ArikaConversationState):
        from employer.models.employer import EnrichedJD
        from core.llm import structured_llm

        user_words = sum(
            len(m["content"].split()) for m in state.messages if m["role"] == "user"
        )
        if user_words < 15:
            logger.warning(
                "arika_jd_extractor: skipping extraction — too short user_words=%d role=%s",
                user_words, state.role_id,
            )
            return self._placeholder(state)

        transcript_lines = [
            f"{m['role'].upper()}: {m['content']}"
            for m in state.messages
        ]
        transcript = "\n".join(transcript_lines)

        prompt = self._PROMPT.format(
            transcript=transcript[:12000],
            intake_branch=state.intake_branch or "unknown",
        )

        try:
            response = await structured_llm.ainvoke(prompt, called_from="arika_voice")
            content = response.content.strip()

            data = self._parse_json(content)

            # Merge in fields already saved by tool calls during session —
            # tool-saved values take precedence over LLM extraction (confirmed by employer)
            if state.enriched_jd:
                for k, v in state.enriched_jd.items():
                    if v is not None and v != "" and v != []:
                        data[k] = v

            # Ensure intake_branch is set from state if LLM omits it
            if not data.get("intake_branch"):
                data["intake_branch"] = state.intake_branch or "unknown"

            # required_experience_years must be int
            if "required_experience_years" in data:
                try:
                    data["required_experience_years"] = int(data["required_experience_years"] or 0)
                except (TypeError, ValueError):
                    data["required_experience_years"] = 0

            return EnrichedJD(**data)

        except Exception as e:
            logger.error("arika_jd_extractor: extraction failed: %s", e)
            return self._placeholder(state)

    @staticmethod
    def _parse_json(content: str) -> dict:
        """Robust JSON extraction — handles fences, Python literals, comments, trailing commas."""
        # 1. Strip markdown fences
        m = re.search(r'```(?:json)?\s*\n?(.*?)\n?```', content, re.DOTALL)
        if m:
            content = m.group(1).strip()

        # 2. Extract outermost {...} block
        m = re.search(r'\{.*\}', content, re.DOTALL)
        if m:
            content = m.group(0)

        # 3. Fix common LLM mistakes
        content = re.sub(r':\s*None\b', ': null', content)      # Python None → null
        content = re.sub(r':\s*True\b', ': true', content)       # Python True → true
        content = re.sub(r':\s*False\b', ': false', content)     # Python False → false
        content = re.sub(r'//[^\n]*', '', content)               # Strip // comments
        content = re.sub(r',(\s*[}\]])', r'\1', content)         # Trailing commas

        return json.loads(content)


# ---------------------------------------------------------------------------
# Post-session handler
# ---------------------------------------------------------------------------

async def handle_session_end(state: ArikaConversationState) -> None:
    """Run EnrichedJD extraction and persist results."""
    if not state.role_id or not state.messages:
        logger.warning(
            "arika_session_end: skipping extraction role_id=%s messages=%d",
            state.role_id, len(state.messages),
        )
        return

    from employer.services.role_service import RoleService
    from utils.db_auth import get_shared_supabase_service_role

    try:
        # 1. Extract EnrichedJD from full conversation
        # If LLM extraction fails but tools saved data during the session,
        # build the EnrichedJD from tool data rather than a blank placeholder.
        enriched_jd = await EnrichedJDExtractor().extract(state)

        if enriched_jd.confidence == 0.0 and state.enriched_jd:
            # Extraction failed or returned placeholder — use tool-saved data
            from employer.models.employer import EnrichedJD
            tool_data = state.enriched_jd
            try:
                enriched_jd = EnrichedJD(
                    title=tool_data.get("title", "Unknown"),
                    seniority_level=tool_data.get("seniority_level", "mid"),
                    employment_type=tool_data.get("employment_type", "full_time"),
                    location=tool_data.get("location", "Unknown"),
                    remote_policy=tool_data.get("remote_policy", "onsite"),
                    required_skills=tool_data.get("required_skills", []) if isinstance(tool_data.get("required_skills"), list)
                        else [s.strip() for s in str(tool_data.get("required_skills", "")).split(",") if s.strip()],
                    preferred_skills=tool_data.get("preferred_skills", []),
                    required_experience_years=int(tool_data.get("required_experience_years", 0) or 0),
                    required_industries=tool_data.get("required_industries", []) if isinstance(tool_data.get("required_industries"), list)
                        else [i.strip() for i in str(tool_data.get("required_industries", "")).split(",") if i.strip()],
                    key_responsibilities=tool_data.get("key_responsibilities", []) if isinstance(tool_data.get("key_responsibilities"), list)
                        else [tool_data.get("key_responsibilities", "")],
                    intake_branch=state.intake_branch or "unknown",
                    confidence=0.6,  # tool-confirmed data — reasonably confident
                )
                logger.info("arika_jd_built_from_tools role=%s fields=%d", state.role_id, len(tool_data))
            except Exception as build_err:
                logger.warning("arika_jd_tool_build_failed role=%s: %s", state.role_id, build_err)

        logger.info(
            "arika_jd_extracted role=%s confidence=%.2f",
            state.role_id, enriched_jd.confidence,
        )

        # 2. Write enriched_jd + intake_branch + status atomically (ISSUE-06)
        await RoleService().update_enriched_jd(state.role_id, enriched_jd)

        # 3. Extract role narrative before GDPR cleanup (narrative needs the messages)
        try:
            from employer.services.role_narrative_extractor import extract_role_narrative
            await extract_role_narrative(state.role_id, state.messages, state.session_id or "")
        except Exception as e:
            logger.warning("arika_role_narrative_failed role=%s: %s", state.role_id, e)

        # 4. Mark session row as extracted, clear transcript (GDPR Art 5(1)(e))
        db, err = await get_shared_supabase_service_role()
        if db and not err:
            await db.table("employer_voice_sessions").update({
                "enriched_jd_extracted": True,
                "transcript_text": None,
                "transcript_cleaned_at": datetime.now(timezone.utc).isoformat(),
            }).eq("id", state.session_id).execute()
            logger.info("arika_transcript_cleaned session=%s", state.session_id)

    except Exception as e:
        logger.error("arika_session_end: failed role=%s: %s", state.role_id, e)


# ---------------------------------------------------------------------------
# Room metadata parser
# ---------------------------------------------------------------------------

def _parse_room_name(room_name: str) -> tuple[Optional[str], Optional[str]]:
    """Extract org_id and role_id from room name: employer-{org_id}-{role_id}.

    Supabase UUIDs are 36 chars (8-4-4-4-12) and contain dashes, so naive
    split("-", 1) would break the org_id. Parse by position when the segment
    after the prefix looks like a UUID.
    """
    if not room_name.startswith(ROOM_PREFIX):
        return None, None
    rest = room_name[len(ROOM_PREFIX):]
    UUID_LEN = 36
    if len(rest) > UUID_LEN and rest[UUID_LEN] == "-":
        # rest = "{36-char-uuid}-{role_id}"
        org_id = rest[:UUID_LEN]
        role_id = rest[UUID_LEN + 1:]
        return org_id, role_id if role_id else None
    if len(rest) == UUID_LEN:
        return rest, None
    # Fallback for short non-UUID ids (e.g. unit tests)
    parts = rest.split("-", 1)
    if len(parts) == 2:
        return parts[0], parts[1]
    return parts[0] if parts else None, None


# ---------------------------------------------------------------------------
# Main agent entrypoint
# ---------------------------------------------------------------------------

async def employer_arika_agent(ctx: agents.JobContext) -> None:
    start_time = time.monotonic()

    # Only handle employer rooms (ISSUE-11 pattern — worker stays in its lane)
    if not ctx.room.name.startswith(ROOM_PREFIX):
        logger.info("arika_employer: skipping non-employer room %s", ctx.room.name)
        return

    org_id, role_id = _parse_room_name(ctx.room.name)
    state: Optional[ArikaConversationState] = None
    session: Optional[AgentSession] = None

    try:
        await ctx.connect()

        # UUID validation — rejects LiveKit agent identities (e.g. "agent-AJ_...") which
        # are not valid UUIDs and would crash OrgService.get_org_for_user.
        import re as _re
        _UUID_RE = _re.compile(
            r"^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$",
            _re.IGNORECASE,
        )

        def _is_valid_employer_identity(identity: Optional[str]) -> bool:
            return bool(identity and _UUID_RE.match(identity.strip()))

        # Wait for the real employer participant (must be a UUID, not another agent)
        employer_user_id: Optional[str] = None
        for rp in ctx.room.remote_participants.values():
            if _is_valid_employer_identity(rp.identity):
                employer_user_id = rp.identity
                break

        if not employer_user_id:
            participant_future: asyncio.Future = asyncio.get_running_loop().create_future()

            def _on_connected(participant: rtc.RemoteParticipant) -> None:
                if not participant_future.done() and _is_valid_employer_identity(participant.identity):
                    participant_future.set_result(participant.identity)

            ctx.room.on("participant_connected", _on_connected)
            try:
                employer_user_id = await asyncio.wait_for(participant_future, timeout=10)
            except asyncio.TimeoutError:
                logger.warning("arika_employer: no valid employer participant within 10s, room=%s", ctx.room.name)
                return

        logger.info(
            "arika_employer_session_start room=%s user=%s org=%s role=%s",
            ctx.room.name, (employer_user_id or "")[:8], org_id, role_id,
        )

        # Build org context for branch detection
        from employer.services.org_service import OrgService
        from employer.services.role_service import RoleService
        org = await OrgService().get_org_for_user(employer_user_id) if employer_user_id else None
        role = await RoleService().get_role(role_id) if role_id else None
        org_context = {
            "org_name": org.name if org else "Unknown",
            "industry": org.industry if org else "Unknown",
            "company_size": org.company_size if org else "Unknown",
        }

        # Initialise state
        state = ArikaConversationState(
            session_id=ctx.room.name,
            employer_user_id=employer_user_id or "",
            org_id=org.id if org else (org_id or ""),
            role_id=role_id,
        )

        # Create session row in employer_voice_sessions (ISSUE-01)
        from utils.db_auth import get_shared_supabase_service_role
        db, err = await get_shared_supabase_service_role()
        if db and not err:
            try:
                await db.table("employer_voice_sessions").insert({
                    "id": ctx.room.name,
                    "org_id": state.org_id,
                    "user_id": employer_user_id,
                    "role_id": role_id,
                }).execute()
            except Exception as e:
                logger.warning("arika_employer: session row insert failed: %s", e)

        # Build session with STT + LLM + TTS
        session = AgentSession(
            vad=silero.VAD.load(
                activation_threshold=VAD_THRESHOLD,
                min_silence_duration=VAD_SILENCE_DURATION_MS / 1000,
                prefix_padding_duration=VAD_PREFIX_PADDING_MS / 1000,
            ),
            stt=deepgram.STT(model=STT_MODEL, language="en"),
            llm=openai.LLM(model=LLM_MODEL_VOICE),
            tts=cartesia.TTS(
                model=CARTESIA_TTS_MODEL,
                voice=CARTESIA_VOICE_ID,
                language="en",
            ),
            turn_handling={
                "turn_detection": turn_detector.english.EnglishModel(),
                "interruption": {
                    "mode": "adaptive",
                    "min_duration": 0.2,
                    "false_interruption_timeout": 0.8,
                },
                "endpointing": {
                    "min_delay": 0.5,
                },
            },
        )

        # Wire transcript events — branch detection on first user message
        @session.on("user_input_transcribed")
        def _on_user_input(event: Any) -> None:
            text = getattr(event, "transcript", "") or ""
            if not text:
                return
            state.turn_count += 1
            state.messages.append({"role": "user", "content": text})

            if not state.branch_detected:
                async def _detect() -> None:
                    branch = await detect_branch(text, org_context, role_id)
                    state.intake_branch = branch
                    state.branch_detected = True
                    logger.info("arika_branch_set branch=%s role=%s", branch, role_id)
                asyncio.ensure_future(_detect())

        @session.on("conversation_item_added")
        def _on_agent_output(event: Any) -> None:
            item = getattr(event, "item", None)
            text = ""
            if item and hasattr(item, "text_content"):
                text = item.text_content or ""
            elif item and hasattr(item, "content"):
                text = str(item.content or "")
            if text:
                state.messages.append({"role": "assistant", "content": text})

        session_closed: asyncio.Future = asyncio.get_running_loop().create_future()

        @session.on("close")
        def _on_close(event: Any) -> None:
            if not session_closed.done():
                session_closed.set_result(True)

        # Use raw_jd-aware prompt when manager already pasted a JD
        if role and role.intake_branch == "has_jd" and role.raw_jd:
            initial_prompt = build_has_jd_prompt(role.raw_jd)
            initial_greeting = BRANCH_GREETINGS["has_jd"]
            state.intake_branch = ArikaIntakeBranch.HAS_JD
            state.branch_detected = True
        else:
            initial_prompt = BRANCH_SYSTEM_PROMPTS["new_role"]
            initial_greeting = BRANCH_GREETINGS["new_role"]

        # Inject company enrichment context (from PredictLeads DB lookup)
        if org and getattr(org, 'enriched_company', None):
            enriched_ctx = build_enriched_org_context(org.enriched_company)
            if enriched_ctx:
                initial_prompt += f"\n\n{enriched_ctx}"

        # Inject hiring brief context if manager filled it in pre-session
        if role and role.hiring_brief:
            brief_ctx = build_brief_context(role.hiring_brief)
            if brief_ctx:
                initial_prompt += f"\n\n{brief_ctx}"

        from livekit.agents.llm import ChatMessage

        await session.start(
            room=ctx.room,
            agent=ArikaEmployerAgent(state=state, instructions=initial_prompt),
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

        await session.say(initial_greeting, allow_interruptions=True)

        # Wall-clock cap watchdog
        async def _wall_clock_watchdog() -> None:
            await asyncio.sleep(WALL_CLOCK_CAP)
            if not session_closed.done():
                logger.info("arika_employer: wall-clock cap hit, disconnecting room=%s", ctx.room.name)
                await session.say(
                    "We've reached the session time limit. I'll process what we've discussed.",
                    allow_interruptions=False,
                )
                await asyncio.sleep(3)
                if ctx.room.isconnected():
                    await ctx.room.disconnect()

        watchdog_task = asyncio.ensure_future(_wall_clock_watchdog())

        await session_closed
        watchdog_task.cancel()

    except Exception as e:
        logger.error("arika_employer: unhandled error room=%s: %s", ctx.room.name, e, exc_info=True)

    finally:
        duration = round(time.monotonic() - start_time, 1)
        logger.info(
            "arika_employer_session_end room=%s duration_sec=%s messages=%d",
            ctx.room.name, duration, len(state.messages) if state else 0,
        )

        # Post-session: extract EnrichedJD and persist
        if state and state.messages:
            try:
                await asyncio.wait_for(handle_session_end(state), timeout=30)
            except asyncio.TimeoutError:
                logger.warning("arika_employer: post-session timed out room=%s", ctx.room.name)
            except Exception as e:
                logger.error("arika_employer: post-session failed room=%s: %s", ctx.room.name, e)


# ---------------------------------------------------------------------------
# Server entry
# ---------------------------------------------------------------------------

server = AgentServer()


@server.rtc_session(agent_name="arika")
async def _session_entrypoint(ctx: agents.JobContext) -> None:
    await employer_arika_agent(ctx)


if __name__ == "__main__":
    agents.cli.run_app(server)
