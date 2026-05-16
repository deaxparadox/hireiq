"""
Per-session cost estimation for the Akira voice agent. (M0d VC-1, VC-7)

Tracks token usage and audio duration to estimate OpenAI Realtime cost,
persists metrics to conversation_sessions at session end, and provides
daily budget checking to gate LiveKit token issuance.

Usage:
    tracker = SessionCostTracker(user_id, session_id)
    tracker.add_input_tokens(count)
    tracker.add_audio_seconds(seconds, direction="output")
    await tracker.finalize_and_persist()

Budget gate (VC-7):
    if not await check_user_daily_budget(user_id):
        raise HTTPException(429, "Daily voice session limit reached.")
"""

import logging
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import List

logger = logging.getLogger(__name__)

# OpenAI Realtime pricing (as of 2026-04, USD)
REALTIME_AUDIO_PER_SECOND = 0.0006     # ~$0.04/min speech-to-speech (both in and out)
REALTIME_TEXT_INPUT_PER_1K = 0.001     # text context tokens (input)
REALTIME_TEXT_OUTPUT_PER_1K = 0.002    # text output tokens
CACHED_INPUT_DISCOUNT = 0.5            # 50% off for prompt-cached prefix (VC-3)

# VC-7: Cost guardrails
PER_SESSION_COST_CAP_USD = 0.50
PER_USER_DAILY_CAP_USD = 1.00
COST_ALERT_THRESHOLD_USD = 0.30        # log warning when session hits this mid-call


@dataclass
class SessionCostTracker:
    """Accumulates cost signals for one voice session and persists at end."""

    user_id: str
    session_id: str
    start_time: float = field(default_factory=time.time)

    # Token accumulators
    input_tokens: int = 0
    output_tokens: int = 0
    cached_input_tokens: int = 0

    # Audio accumulators
    audio_input_seconds: float = 0.0
    audio_output_seconds: float = 0.0

    # Per-turn latency log (ms)
    latencies: List[float] = field(default_factory=list)

    def add_input_tokens(self, count: int, cached: bool = False) -> None:
        if cached:
            self.cached_input_tokens += count
        else:
            self.input_tokens += count

    def add_output_tokens(self, count: int) -> None:
        self.output_tokens += count

    def add_audio_seconds(self, seconds: float, direction: str = "output") -> None:
        if direction == "input":
            self.audio_input_seconds += seconds
        else:
            self.audio_output_seconds += seconds

    @property
    def duration_seconds(self) -> float:
        return time.time() - self.start_time

    @property
    def estimated_cost_usd(self) -> float:
        text_input = (self.input_tokens / 1000) * REALTIME_TEXT_INPUT_PER_1K
        text_cached = (self.cached_input_tokens / 1000) * REALTIME_TEXT_INPUT_PER_1K * CACHED_INPUT_DISCOUNT
        text_output = (self.output_tokens / 1000) * REALTIME_TEXT_OUTPUT_PER_1K
        audio_in = self.audio_input_seconds * REALTIME_AUDIO_PER_SECOND
        audio_out = self.audio_output_seconds * REALTIME_AUDIO_PER_SECOND
        return text_input + text_cached + text_output + audio_in + audio_out

    def check_session_cap(self) -> bool:
        """Return True if this session has exceeded its cost cap."""
        return self.estimated_cost_usd > PER_SESSION_COST_CAP_USD

    async def create_session_row(self) -> None:
        """Create a conversation_sessions row at session start so finalize has a row to update.

        P1.4: If the conversation_sessions schema is missing voice columns
        (migration 020 not yet applied), this call fails silently. We retry
        with the minimum required columns so the row exists for the later
        UPDATE. Once migration 020 runs, the full insert works.
        """
        from agents.database import _get_supabase_client

        supabase_client = await _get_supabase_client()
        full_payload = {
            "thread_id": self.session_id,
            "user_id": self.user_id,
            "started_at": datetime.now(timezone.utc).isoformat(),
            "session_type": "voice",
        }
        try:
            await supabase_client.table("conversation_sessions").insert(full_payload).execute()
            logger.info("VOICE_COST: session row created session=%s", self.session_id[:20])
            return
        except Exception as e:
            logger.warning(
                "VOICE_COST: full session row insert failed (likely missing columns): %s", e
            )

        # Fallback: minimal insert without schema-dependent columns.
        minimal_payload = {
            "thread_id": self.session_id,
            "user_id": self.user_id,
        }
        try:
            await supabase_client.table("conversation_sessions").insert(minimal_payload).execute()
            logger.info("VOICE_COST: minimal session row created session=%s", self.session_id[:20])
        except Exception as e:
            logger.warning("VOICE_COST: minimal session row insert also failed: %s", e)

    async def finalize_and_persist(self) -> None:
        """Write cost metrics to conversation_sessions at session end."""
        cost = self.estimated_cost_usd
        duration = self.duration_seconds

        logger.info(
            "VOICE_COST user=%s session=%s duration=%.0fs "
            "audio_in=%.1fs audio_out=%.1fs "
            "tokens_in=%d tokens_out=%d cached=%d "
            "est_cost=$%.4f",
            self.user_id, self.session_id, duration,
            self.audio_input_seconds, self.audio_output_seconds,
            self.input_tokens, self.output_tokens, self.cached_input_tokens,
            cost,
        )

        try:
            from agents.database import _get_supabase_client
            supabase_client = await _get_supabase_client()
            result = await supabase_client.table("conversation_sessions").update({
                "voice_cost_usd": round(cost, 6),
                "voice_duration_sec": round(duration, 1),
                "voice_audio_in_sec": round(self.audio_input_seconds, 1),
                "voice_audio_out_sec": round(self.audio_output_seconds, 1),
                "voice_tokens_in": self.input_tokens,
                "voice_tokens_out": self.output_tokens,
            }).eq("thread_id", self.session_id).execute()

            # P1.4: Verify the update actually touched a row. If create_session_row
            # failed silently (e.g. missing columns), the row won't exist and the
            # update matches 0 rows. Log clearly so we don't think cost is persisted
            # when it isn't.
            rows_updated = len(result.data or [])
            if rows_updated == 0:
                logger.warning(
                    "VOICE_COST: update matched 0 rows (no conversation_sessions "
                    "row for session=%s). Run migration 020_add_voice_session_columns.sql.",
                    self.session_id[:20],
                )
            else:
                logger.info(
                    "VOICE_COST: persisted %d row(s) for session=%s cost=$%.4f",
                    rows_updated, self.session_id[:20], cost,
                )
        except Exception as e:
            logger.warning("VOICE_COST: persist failed (non-critical): %s", e)


def _today_start_iso() -> str:
    """ISO timestamp for midnight UTC today."""
    now = datetime.now(timezone.utc)
    return now.replace(hour=0, minute=0, second=0, microsecond=0).isoformat()


async def check_user_daily_budget(user_id: str) -> bool:
    """
    Return True if the user has remaining voice budget for today.

    Fails open on DB errors — never block a user due to a budget-check failure.
    Called by livekit_routes before issuing a token (VC-7).
    """
    try:
        from agents.database import _get_supabase_client
        supabase_client = await _get_supabase_client()
        result = await supabase_client.table("conversation_sessions").select(
            "voice_cost_usd"
        ).eq("user_id", user_id).gte(
            "started_at", _today_start_iso()
        ).execute()

        total_today = sum(
            (r.get("voice_cost_usd") or 0.0) for r in (result.data or [])
        )
        if total_today >= PER_USER_DAILY_CAP_USD:
            logger.warning(
                "VOICE_BUDGET: user=%s daily cap reached total_today=$%.3f cap=$%.2f",
                user_id[:8], total_today, PER_USER_DAILY_CAP_USD,
            )
            return False
        return True
    except Exception as e:
        logger.warning("VOICE_BUDGET: check failed (failing open): %s", e)
        return True  # fail open — never block users on DB errors
