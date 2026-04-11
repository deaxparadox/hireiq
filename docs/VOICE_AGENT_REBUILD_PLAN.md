# Voice Agent Rebuild Plan

Date: 2026-04-11
Branch: fix/voice-chatbot
Approach: B -- Rebuild agent core with modular structure, keep LiveKit + OpenAI Realtime stack

## Problem Summary

The current voice agent (`backend/agents/voice_agent.py`, 1,585 lines) has a 3% success rate across 30 real sessions. Issues at every layer:

- 43% of sessions produce no audio (empty transcripts, immediate disconnect)
- Transcription hallucinates wrong languages on accented English (gpt-4o-mini model)
- Agent assumes/invents values from garbled input instead of confirming
- No runtime tracking of collected fields -- missing-fields list frozen at session start
- No tool to read current profile -- user can't verify what's saved
- `insert_user_information` requires all 10 mandatory params, forcing hallucination
- Agent ignores user questions, doesn't handle goodbye, monologues into silence
- Returning session misclassification (CV-upload users treated as returning)
- Cost tracker accumulators never called (dead code)
- Sync DB calls block async event loop
- Duplicate transcript entries (no dedup)

## Goals

1. Agent can hold a natural conversation -- answer questions, handle corrections, steer toward profile completion
2. Agent confirms what it heard before saving ("I heard X -- is that right?")
3. Agent tracks collected vs missing fields in real time
4. User can ask "what do you know about me?" and get an accurate answer
5. User can say "that's wrong" and correct information
6. User can say goodbye and have the session actually end
7. Greeting adapts to user type (new / CV-prefill / returning)
8. Returning users get context from previous sessions
9. Transcription works for UK English (primary audience)
10. Session success rate above 70% (from current 3%)

## Constraints

- Keep LiveKit + OpenAI Realtime stack
- Keep existing frontend components (AkiraOnboarding, AkiraFloatingVoiceButton, useLiveKit hook, livekitApi)
- Keep existing Dockerfile.voice-agent deployment model
- Keep validators.py, background_assessment.py, post_voice_tasks.py (working code)
- Cost is not a constraint right now -- use gpt-4o-realtime-preview
- Primary audience: UK English speakers

---

## Module Structure

```
backend/agents/
  voice_agent.py            REWRITE  Entry point, LiveKit session handler (~150 lines)
  conversation_state.py     NEW      Runtime state tracker
  agent_tools.py            NEW      3 agent tools (read profile, save fields, platform info)
  prompts.py                NEW      Prompt templates + dynamic prompt builder
  greeting.py               NEW      Greeting logic by user type
  transcript_handler.py     NEW      Transcript extraction + dedup
  session_logger.py         NEW      Dual-stream logging (system JSONL + conversation transcript)

  # Keep and fix:
  database.py               FIX      Add async DB methods
  validators.py             KEEP     Input validation (no changes)
  cost_tracker.py           FIX      Wire up accumulators, create conversation_sessions row
  background_assessment.py  KEEP     Post-session scoring (no changes)
  post_voice_tasks.py       KEEP     Post-session persona/LMR (no changes)
```

---

## Module 1: conversation_state.py

### Purpose
Track the state of the conversation in real time. This is the single source of truth for what the agent knows, what's been collected, and what's missing.

### Class: ConversationState

```python
class ConversationState:
    user_id: str | None
    session_id: str
    session_mode: SessionMode          # NEW, CV_PREFILL, RETURNING
    profile: dict[str, Any]            # current profile from DB (refreshable)
    collected_this_session: dict[str, Any]  # fields confirmed this session
    pending_confirmation: dict[str, Any]    # fields heard but not yet confirmed
    conversation_turns: int
    profile_saved: bool
    profile_saved_at: float | None
    last_user_utterance: str           # for dedup and context
```

### Key Methods

```python
async def load_profile(self) -> None
    """Fetch fresh profile from DB. Called at start and after saves."""

def get_missing_required_fields(self) -> list[str]
    """Return required fields not yet in profile or collected_this_session."""

def get_missing_optional_fields(self) -> list[str]
    """Return optional fields not yet in profile or collected_this_session."""

def get_profile_summary(self) -> dict
    """Return what's on file + what's been collected this session (merged)."""

def mark_confirmed(self, field: str, value: Any) -> None
    """Move a field from pending to confirmed."""

def mark_pending(self, field: str, value: Any) -> None
    """Store a heard-but-unconfirmed value."""

def is_profile_complete(self) -> bool
    """True when all required fields are present."""

def get_greeting_context(self) -> dict
    """Return data needed for greeting: user_name, target_role, missing fields, etc."""
```

### Session Mode Detection

Fix the current misclassification:

```python
class SessionMode(Enum):
    NEW = "NEW"                # No profile OR profile exists but never had a voice session
    CV_PREFILL = "CV_PREFILL"  # Has CV data but no voice session yet
    RETURNING = "RETURNING"    # Has had at least one voice session with meaningful interaction

def determine_session_mode(profile: dict | None, session_summaries: list) -> SessionMode:
    # RETURNING: must have prior voice session summaries (not just CV data)
    if session_summaries and len(session_summaries) > 0 and profile:
        return SessionMode.RETURNING
    # CV_PREFILL: has resume data but no voice history
    if profile and has_cv_data(profile):
        return SessionMode.CV_PREFILL
    # NEW: everything else
    return SessionMode.NEW
```

Key change: RETURNING requires actual prior voice session summaries, not just profile data.

### Required Fields

```python
REQUIRED_FIELDS = [
    "resume_full_name",
    "resume_email",
    "current_role",
    "target_role",
    "target_industry",
    "target_location",
    "remote_preference",
    "deal_breakers",
]

OPTIONAL_FIELDS = [
    "target_company_type",
    "availability_to_start",
    "visa_sponsorship_required",
    "working_language_pref",
    "min_salary_fulltime",
    "target_salary",
    "career_priority",
    "resume_skills",
]
```

Note: reduced required fields from 13 to 8. Fields like `target_company_type`, `visa_sponsorship_required`, `working_language_pref` are useful but not essential for matching. Collecting fewer required fields means fewer failed sessions.

---

## Module 2: agent_tools.py

### Purpose
Three tools the agent can call during conversation. Replace the current 2-tool setup (insert_user_information + update_profile_fields) with a cleaner set.

### Tool 1: get_profile_status

```python
@function_tool()
async def get_profile_status(self) -> str:
    """Check what information is saved for this user and what's still missing.
    Call this when the user asks about their profile or you need to check progress.
    Returns: saved fields, missing required fields, missing optional fields."""
```

This solves: user can ask "what do you know about me?" and agent can give accurate answer. Agent can also check its own progress mid-conversation.

Implementation: reads from `ConversationState.get_profile_summary()` (which merges DB state + session state).

### Tool 2: save_profile_fields

```python
@function_tool()
async def save_profile_fields(self, **kwargs) -> str:
    """Save confirmed profile fields. Only call this AFTER confirming with the user.
    Pass only the fields you want to save. Example: save_profile_fields(target_role="Software Engineer", target_industry="Fintech")
    Returns: what was saved, what's still missing."""
```

This replaces BOTH `update_profile_fields` and `insert_user_information`. Key differences:
- All fields are optional keyword arguments -- no mandatory params that force hallucination
- After save, refreshes ConversationState from DB
- Returns updated missing-fields list so the prompt stays current
- Runs validation and normalization (reuses existing validators.py)

### Tool 3: get_platform_info

```python
@function_tool()
async def get_platform_info(self, question: str) -> str:
    """Answer questions about the Trajectry platform, job matching, how the service works.
    Call this when the user asks about the platform rather than providing profile information."""
```

Implementation: returns canned responses for common questions (what is Trajectry, how does matching work, what happens after onboarding, how is my data used). This is a lookup, not an LLM call -- fast and cheap.

---

## Module 3: prompts.py

### Purpose
All prompt text in one place. Dynamic prompt builder that regenerates based on current state.

### Structure

```python
SYSTEM_IDENTITY = """You are Akira, a career advisor at Trajectry. ..."""

CONVERSATION_RULES = """
CRITICAL RULES:
- When you hear something unclear, say "I didn't quite catch that, could you say that again?"
- ALWAYS confirm what you heard before saving: "I heard [value] -- is that right?"
- NEVER invent or assume values. If you're not sure, ask.
- When the user says goodbye, wrap up and end the session.
- Answer platform questions briefly, then steer back to missing profile fields.
- ONE question at a time. Never stack questions.
- Keep responses to 1-2 sentences unless the user asks for detail.
"""

TOOL_INSTRUCTIONS = """..."""

FIRST_SESSION_OBJECTIVE = """..."""
CV_PREFILL_OBJECTIVE = """..."""
RETURNING_OBJECTIVE = """..."""

def build_prompt(state: ConversationState) -> str:
    """Build the full prompt from current state. Called at session start AND
    can be refreshed mid-session after significant state changes."""
```

### Key Prompt Changes

1. **Remove "80% confidence" rule** -- this caused hallucination. Replace with: "If you are not certain what the user said, ask them to repeat."

2. **Remove "Infer information from context"** -- replace with: "Only record values the user explicitly stated and you confirmed."

3. **Add confirmation instruction**: "Before calling save_profile_fields, always say 'I heard [field: value] -- is that right?' and wait for confirmation."

4. **Add unclear audio instruction**: "If the transcription seems garbled or in a language the user isn't speaking, say 'Sorry, I didn't catch that. Could you repeat?' Do NOT proceed with unclear input."

5. **Add goodbye detection instruction**: "When the user says goodbye, thanks you and wants to leave, or says 'stop' -- summarize what was saved, mention what's still missing, say a warm goodbye, and end."

6. **Add dynamic state injection**: The prompt includes a CURRENT PROFILE STATE section that shows exactly what's saved and what's missing, rebuilt from ConversationState each time.

---

## Module 4: greeting.py

### Purpose
Generate the right opening message based on user type.

### Greetings

```python
def build_greeting(state: ConversationState) -> str:
    if state.session_mode == SessionMode.NEW:
        return new_user_greeting()
    elif state.session_mode == SessionMode.CV_PREFILL:
        return cv_prefill_greeting(state)
    else:
        return returning_greeting(state)
```

**New User:**
> "Welcome to Trajectry! I'm Akira, your career advisor. I'm here to understand what you're looking for so we can match you with the right companies and roles. Let's start -- what do you currently do for work?"

**CV Prefill:**
> "Welcome to Trajectry! I'm Akira, your career advisor. I've had a look at your CV -- I can see you're a {current_role} with experience in {skills_summary}. Now I'd like to understand what you're looking for next. What kind of role are you targeting?"

**Returning:**
> "Welcome back, {first_name}! Last time we discussed {target_role} roles in {target_industry}. {missing_context}. What would you like to talk about today?"

Where `missing_context` is either:
- "We still need your [missing fields] to complete your profile" (if incomplete)
- "Your profile looks complete" (if all required fields present)

---

## Module 5: transcript_handler.py

### Purpose
Extract and deduplicate transcript lines from LiveKit events.

### Dedup Logic

```python
class TranscriptHandler:
    _last_user_text: str = ""
    _last_agent_text: str = ""
    _transcript_lines: list[str]
    _event_lines: list[str]

    def handle_user_input(self, event) -> str | None:
        """Extract user text, skip if duplicate of last utterance."""
        text = extract_text(event)
        if not text or text == self._last_user_text:
            return None  # dedup
        self._last_user_text = text
        self._transcript_lines.append(f"User: {text}")
        return text

    def handle_agent_output(self, event) -> str | None:
        """Extract agent text, skip if duplicate."""
        text = extract_text(event)
        if not text or text == self._last_agent_text:
            return None  # dedup
        self._last_agent_text = text
        self._transcript_lines.append(f"Akira: {text}")
        return text
```

Fixes: duplicate user messages in CV_PREFILL mode.

---

## Module 6: session_logger.py

### Purpose
Dual-stream logging for voice sessions. Every entry tagged with session ID so system logs and conversation transcripts can be correlated.

### Two Log Streams

**Stream 1: System Log (structured, JSON-lines `.jsonl`)**
Machine-parseable. For debugging agent internals, measuring success rates, finding patterns.

```json
{"sid": "voice-175...", "ts": "2026-04-11T14:23:01Z", "event": "session_start", "mode": "RETURNING", "user_id": "3cb40cf2"}
{"sid": "voice-175...", "ts": "2026-04-11T14:23:01Z", "event": "profile_loaded", "fields_present": 8, "fields_missing": 4}
{"sid": "voice-175...", "ts": "2026-04-11T14:23:02Z", "event": "greeting_sent", "mode": "RETURNING"}
{"sid": "voice-175...", "ts": "2026-04-11T14:23:15Z", "event": "tool_called", "tool": "save_profile_fields", "fields": ["target_role"], "result": "success"}
{"sid": "voice-175...", "ts": "2026-04-11T14:23:16Z", "event": "confirmation_requested", "field": "target_role", "value": "Software Engineer"}
{"sid": "voice-175...", "ts": "2026-04-11T14:23:45Z", "event": "unclear_audio", "action": "asked_to_repeat"}
{"sid": "voice-175...", "ts": "2026-04-11T14:24:30Z", "event": "farewell_detected", "profile_saved": true}
{"sid": "voice-175...", "ts": "2026-04-11T14:24:32Z", "event": "session_end", "reason": "farewell", "duration_sec": 91, "fields_collected": 5, "success": true}
```

System events tracked:
- `session_start` -- mode, user_id, participant detection result
- `profile_loaded` -- fields present/missing count, mode decision
- `greeting_sent` -- which greeting type was used
- `tool_called` -- which tool, arguments, success/error result
- `field_saved` -- which field, value (PII-masked)
- `confirmation_requested` -- field name, proposed value
- `confirmation_result` -- accepted / corrected / rejected
- `unclear_audio` -- agent asked user to repeat
- `farewell_detected` -- profile_saved state at farewell time
- `session_end` -- reason, duration, fields collected count, success boolean
- `error` -- error type, message, context

**Stream 2: Conversation Log (human-readable `.log`)**
For reading through conversations and debugging quality.

```
SESSION: voice-1775645629326-upj45
USER: 3cb40cf2 (Ritesh)
MODE: RETURNING
STARTED: 2026-04-11T14:23:01Z

[14:23:02] Akira: Welcome back, Ritesh! Last time we discussed Software Engineer roles...
[14:23:08] User: "Yes, still looking at that"
[14:23:10] Akira: Great. Do you have a salary range in mind?
[14:23:15] User: "Around 80k"
[14:23:16] Akira: I heard 80,000 -- is that your target or your minimum?
[14:23:20] User: "That's my minimum"
[14:23:21] Akira: Got it, minimum salary 80k. [SAVED: min_salary_fulltime=80000]
[14:23:25] User: [unclear audio]
[14:23:26] Akira: Sorry, I didn't catch that. Could you repeat?

RESULT: 5 fields collected, profile saved
DURATION: 91 seconds
```

Adds timestamps (current logs have none). Marks tool calls inline with `[SAVED: ...]`. Marks unclear audio.

### File Output

```
backend/logs/voice_sessions/
  20260411-142301-voice-175...-system.jsonl
  20260411-142301-voice-175...-conversation.log
```

### Class: SessionLogger

```python
class SessionLogger:
    """Dual-stream logger for voice sessions. All entries tagged with session_id."""

    def __init__(self, session_id: str, user_id: str | None, log_dir: Path):
        self.session_id = session_id
        self.user_id = user_id
        self.log_dir = log_dir
        self._system_events: list[dict] = []
        self._conversation_lines: list[str] = []
        self._start_time = time.time()

    def system(self, event: str, **data) -> None:
        """Write structured JSON event to system log buffer."""
        entry = {
            "sid": self.session_id,
            "ts": datetime.now(timezone.utc).isoformat(),
            "event": event,
            **data,
        }
        self._system_events.append(entry)
        # Also emit to Python logging for stdout/Railway
        logger.info("VOICE [%s] %s %s", self.session_id[:20], event, data or "")

    def conversation(self, speaker: str, text: str) -> None:
        """Write timestamped conversation line to transcript buffer."""
        ts = datetime.now(timezone.utc).strftime("%H:%M:%S")
        self._conversation_lines.append(f"[{ts}] {speaker}: {text}")

    def flush(self) -> None:
        """Write both log files to disk. Called at session end."""
        # Write system JSONL
        # Write conversation log with header and summary
```

Replaces the scattered `logger.info("VOICE AGENT: ...")` calls. Python logging still gets a summary per event for stdout, but detailed session data goes to the files.

### What This Enables

- **Debug a bad session**: open the `.jsonl`, see exactly what happened step-by-step
- **Measure success rate**: `grep '"success": true' *.jsonl | wc -l`
- **Find unclear audio patterns**: `grep '"event": "unclear_audio"' *.jsonl`
- **Read the conversation**: open the `.log`, see the human-readable flow with timestamps
- **Correlate both streams**: same session ID prefix on both files

---

## Module 7: voice_agent.py (rewritten entry point)

### Purpose
Thin orchestrator. Connects to LiveKit, sets up the session, runs watchdogs, handles cleanup.

### Flow

```python
@server.rtc_session()
async def my_agent(ctx: agents.JobContext):
    # 1. Connect and identify user
    await ctx.connect()
    user_id = await wait_for_participant(ctx, timeout=10)

    # 2. Build state
    state = ConversationState(user_id=user_id, session_id=ctx.room.name)
    await state.load_profile()
    await state.load_session_summaries()

    # 3. Build agent with tools
    agent = AkiraAgent(state=state)
    transcript = TranscriptHandler()

    # 4. Create session with gpt-4o-realtime-preview
    session = AgentSession(
        llm=openai.realtime.RealtimeModel(
            model="gpt-4o-realtime-preview",
            voice="ash",
            turn_detection=server_vad_config(),
        ),
    )

    # 5. Wire up transcript events
    @session.on("user_input_transcribed")
    def on_user_input(event):
        transcript.handle_user_input(event)

    @session.on("conversation_item_added")
    def on_agent_output(event):
        text = transcript.handle_agent_output(event)
        if text and state.profile_saved and is_farewell(text):
            schedule_disconnect(ctx, delay=2)

    # 6. Start session with greeting
    greeting = build_greeting(state)
    await session.start(room=ctx.room, agent=agent)
    await session.generate_reply(instructions=build_prompt(state))

    # 7. Run watchdogs
    await run_with_watchdogs(ctx, session, state)

    # 8. Cleanup: log transcript, run background tasks
    await cleanup(ctx, state, transcript)
```

### Participant Detection Fix

```python
async def wait_for_participant(ctx, timeout=10) -> str | None:
    """Wait up to timeout seconds for a remote participant. Return user_id or None."""
    # Check existing participants
    for rp in ctx.room.remote_participants.values():
        if rp.identity:
            return rp.identity

    # Wait for participant to connect
    connected = asyncio.Event()
    user_id_ref = [None]

    def on_participant(participant):
        user_id_ref[0] = participant.identity
        connected.set()

    ctx.room.on("participant_connected", on_participant)
    try:
        await asyncio.wait_for(connected.wait(), timeout=timeout)
    except asyncio.TimeoutError:
        logger.warning("No participant connected within %ds", timeout)
    return user_id_ref[0]
```

Fixes: 43% empty sessions caused by race condition in participant detection.

---

## Module 7: database.py (fixes)

### Add Async Methods

```python
import asyncio
from functools import partial

async def async_get_user_profile(user_id: str) -> dict | None:
    """Non-blocking profile fetch."""
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(None, partial(get_user_profile, user_id))

async def async_upsert_profile(user_id: str, data: dict) -> bool:
    """Non-blocking profile save."""
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(None, partial(_sync_upsert_profile, user_id, data))

async def async_get_session_summaries(user_id: str, limit: int = 3) -> list:
    """Non-blocking session summary fetch."""
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(None, partial(_sync_get_session_summaries, user_id, limit))
```

Uses `run_in_executor` to wrap sync Supabase calls without blocking the event loop. This is the pragmatic fix -- a full async Supabase client would be ideal but is a larger change.

Fixes: sync DB calls blocking audio pipeline.

---

## Module 8: cost_tracker.py (fixes)

### Wire Up Accumulators

The `SessionCostTracker` methods exist but are never called. Fix:

1. In `voice_agent.py`, hook into the RealtimeModel's token usage events to call `tracker.add_input_tokens()`, `tracker.add_output_tokens()`, `tracker.add_audio_seconds()`

2. Create a `conversation_sessions` row at session start so `finalize_and_persist()` has something to update:

```python
async def create_session_row(user_id: str, session_id: str) -> None:
    """Create conversation_sessions row at voice session start."""
    supabase_client.table("conversation_sessions").insert({
        "thread_id": session_id,
        "user_id": user_id,
        "started_at": datetime.now(timezone.utc).isoformat(),
        "session_type": "voice",
    }).execute()
```

---

## Model Configuration

```python
REALTIME_MODEL = "gpt-4o-realtime-preview"   # was gpt-4o-mini-realtime-preview
VOICE = "ash"                                  # was "marin" -- ash is clearer for UK English
VAD_THRESHOLD = 0.5                            # was 0.55 -- slightly more sensitive
VAD_SILENCE_DURATION_MS = 500                  # was 450 -- give more time for pauses
VAD_PREFIX_PADDING_MS = 300                    # keep as-is
```

---

## Confirmation Flow

The core behavioral change. Every confirmed value goes through this loop:

```
1. User says something
2. Agent extracts a field value from what it heard
3. Agent confirms: "I heard your target role is Software Engineer -- is that right?"
4. User confirms: "Yes" -> Agent calls save_profile_fields(target_role="Software Engineer")
   User corrects: "No, Frontend Developer" -> Agent re-confirms with corrected value
   User is unclear -> Agent asks again
5. After save, agent checks get_profile_status to decide next question
```

For low-stakes fields (working_language_pref, career_priority), the agent can batch-confirm: "So you prefer remote work in London, and you're targeting fintech -- all correct?"

---

## Implementation Order

### Phase 1: Foundation (do first)
1. Create `session_logger.py` with dual-stream logging (needed by all other modules)
2. Create `conversation_state.py` with ConversationState class
3. Create `prompts.py` with all prompt templates and builder
4. Create `greeting.py` with greeting logic
5. Create `transcript_handler.py` with dedup (integrated with session_logger)

### Phase 2: Tools
6. Create `agent_tools.py` with 3 tools
7. Fix `database.py` with async methods

### Phase 3: Orchestrator
8. Rewrite `voice_agent.py` as thin orchestrator (wires everything together)
9. Fix `cost_tracker.py` to wire accumulators and create session row

### Phase 4: Testing
10. Test with a real LiveKit session -- verify greeting, confirmation flow, profile save
11. Test returning user flow -- verify session memory, greeting context
12. Test edge cases -- goodbye handling, unclear audio, user corrections
13. Compare new session logs against old logs -- verify logging quality

---

## What We Keep (No Changes)

- `validators.py` -- input validation, sanitization, email checks
- `background_assessment.py` -- post-session scoring (runs on transcript)
- `post_voice_tasks.py` -- persona generation, LMR
- `Dockerfile.voice-agent` -- deployment unchanged
- `requirements-voice-agent.txt` -- same dependencies
- `backend/routes/livekit_routes.py` -- token endpoint unchanged
- All frontend voice components -- AkiraOnboarding, AkiraFloatingVoiceButton, useLiveKit, AudioVisualizer, FluidOrb

## What We Delete

- The current `voice_agent.py` (replaced entirely)
- All prompt constants from the old file (moved to `prompts.py`)
- All normalization helpers stay but move to appropriate modules

## Risk Mitigation

- Old `voice_agent.py` is preserved in git history on the `deepanshu-livekit` branch
- New work is on `fix/voice-chatbot` branch
- Frontend is untouched -- if the new agent breaks, reverting is one `git checkout`
- The LiveKit infrastructure, token endpoint, and room management don't change -- only the agent logic inside the room changes
