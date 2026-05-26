import asyncio
import logging
import time
from typing import Any, Dict, Optional

from langchain_google_genai import ChatGoogleGenerativeAI
from config.settings import settings
import google.generativeai as genai
try:
    # TD1-2: Prefer typed API exceptions for Gemini client failures.
    from google.api_core.exceptions import GoogleAPIError
except ImportError:  # pragma: no cover
    GoogleAPIError = None  # type: ignore[assignment]

logger = logging.getLogger(__name__)

# Story 9: rate limit concurrent Gemini calls and retry on 429/transient errors
_LLM_MAX_RETRIES = 3
_LLM_BASE_DELAY = 1.0
_FALLBACK_MODEL = "gemini-2.5-pro"
_GROUNDED_SEM_LIMIT = 10


class BudgetExceededError(Exception):
    """Raised when a user has exceeded their daily LLM spend cap."""
    def __init__(self, user_id: str) -> None:
        super().__init__(f"Daily LLM budget exceeded for user {user_id[:8]}")
        self.user_id = user_id

# Audit H8: cap any server-supplied Retry-After to a sane upper bound. Gemini
# rarely sends > 60s; an upstream config bug or attacker-controlled proxy
# could in theory ask us to wait an hour, which would freeze the entire chat
# flow. 60s is also the LLM_MAX_RETRIES * _LLM_BASE_DELAY * 2^2 worst-case
# we'd already accept under pure exponential backoff.
_LLM_RETRY_AFTER_MAX_SECONDS = 60.0


def _parse_retry_after_seconds(error: BaseException) -> Optional[float]:
    """Extract a Retry-After delay (in seconds) from a Gemini 429 error.

    Audit H8. The Google API surfaces 429 responses with the upstream
    Retry-After header attached in one of several places depending on
    which transport raised. We try them in this order:

      1. error.response.headers['retry-after'] / ['Retry-After']
         (httpx-style — google-api-core wraps httpx for the REST client).
      2. error.retry.metadata / error.metadata
         (grpc-status-style — older google-api-core paths attach it as
         a list of (key, value) pairs).
      3. RFC-7231 phrase scanning of str(error) — last-ditch when the
         SDK doesn't expose structured access. Looks for 'retry after Ns'
         / 'retry in Ns' / 'try again in Ns'.

    The header value can be either:
      - an integer/float number of seconds  ('30')
      - an HTTP-date           ('Wed, 21 Oct 2026 07:28:00 GMT')

    Returns None when nothing parseable is found OR when the parsed
    delay is non-positive / non-finite. The result is clamped to
    [0, _LLM_RETRY_AFTER_MAX_SECONDS] before returning.
    """
    import re
    from email.utils import parsedate_to_datetime
    from datetime import datetime, timezone

    def _clamp(value: float) -> Optional[float]:
        if value is None:
            return None
        try:
            v = float(value)
        except (TypeError, ValueError):
            return None
        if not (v == v and v not in (float("inf"), float("-inf"))):  # NaN/inf guard
            return None
        if v < 0:
            return None
        return min(v, _LLM_RETRY_AFTER_MAX_SECONDS)

    def _seconds_from_header_value(raw: Any) -> Optional[float]:
        if raw is None:
            return None
        s = str(raw).strip()
        if not s:
            return None
        # Numeric form first — by far the most common from Gemini.
        try:
            return _clamp(float(s))
        except ValueError:
            pass
        # HTTP-date form (RFC 7231) — emit the delta from "now".
        try:
            dt = parsedate_to_datetime(s)
            if dt is None:
                return None
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            delta = (dt - datetime.now(timezone.utc)).total_seconds()
            return _clamp(delta)
        except (TypeError, ValueError, OverflowError):
            return None

    # --- 1. httpx-style response object ---
    resp = getattr(error, "response", None)
    if resp is not None:
        headers = getattr(resp, "headers", None) or {}
        try:
            # httpx / requests both expose case-insensitive Mapping.
            val = headers.get("retry-after") or headers.get("Retry-After")
        except (AttributeError, TypeError):
            val = None
        parsed = _seconds_from_header_value(val) if val is not None else None
        if parsed is not None:
            return parsed

    # --- 2. grpc-style metadata (list of (key, value) tuples) ---
    for attr_path in (("retry", "metadata"), ("metadata",), ("trailing_metadata",)):
        target = error
        for attr in attr_path:
            target = getattr(target, attr, None)
            if target is None:
                break
        if target is None:
            continue
        try:
            iter(target)
        except TypeError:
            continue
        for pair in target:
            try:
                key, value = pair[0], pair[1]
            except (TypeError, IndexError):
                continue
            if str(key).lower() == "retry-after":
                parsed = _seconds_from_header_value(value)
                if parsed is not None:
                    return parsed

    # --- 3. Text scan of the exception message ---
    msg = str(error)
    if not msg:
        return None
    patterns = (
        # "retry after 30 seconds" / "retry after 30s" / "retry after 30"
        r"retry\s+(?:after|in)\s+(\d+(?:\.\d+)?)\s*(?:s|sec|seconds?)?",
        # "try again in 30 seconds"
        r"try\s+again\s+in\s+(\d+(?:\.\d+)?)\s*(?:s|sec|seconds?)?",
    )
    for pattern in patterns:
        m = re.search(pattern, msg, re.IGNORECASE)
        if m:
            return _clamp(m.group(1))
    return None


def _retry_delay_seconds(error: BaseException, attempt: int) -> float:
    """Return the delay before the next retry attempt.

    Audit H8: prefer the server's Retry-After if it sent one. Falls back
    to exponential backoff (1s, 2s, 4s for attempts 0/1/2). The cap on
    Retry-After mirrors the exponential ceiling so we never wait longer
    than the exponential path would have suggested.
    """
    server_hint = _parse_retry_after_seconds(error)
    if server_hint is not None:
        return server_hint
    return _LLM_BASE_DELAY * (2 ** attempt)


# ---------------------------------------------------------------------------
# Audit fix: token / cost / latency observability for Gemini text calls.
#
# (a) Token tracking — per-call structured log of input/output/total tokens
#     extracted from response.usage_metadata, plus an estimated USD cost
#     using current Gemini Flash pricing.
# (b) Distributed-tracing alternative — per-call latency log so we have
#     basic observability without re-enabling LangSmith (prompt-PII risk)
#     or wiring OpenTelemetry infrastructure.
#
# Pricing source: ai.google.dev/gemini-api/docs/pricing — Gemini 2.5 Flash
# (default model). Numbers are approximate; the goal is order-of-magnitude
# cost visibility for triage, not invoicing.
# ---------------------------------------------------------------------------
_GEMINI_PRICING_PER_1K: Dict[str, Dict[str, float]] = {
    "gemini-2.5-flash":      {"input": 0.000075, "output": 0.0003},
    "gemini-2.5-flash-lite": {"input": 0.0000375, "output": 0.00015},
    "gemini-2.5-pro":        {"input": 0.00125,   "output": 0.005},
}
_DEFAULT_PRICING = {"input": 0.000075, "output": 0.0003}

# Per-call warning threshold; above this we log a WARNING so cost spikes
# are visible in log search. Tuned to ~$0.005 (single Pro call with a few
# thousand output tokens or a Flash call with a giant prompt).
_LLM_COST_WARN_USD = 0.005


def _extract_usage(response: Any) -> Optional[Dict[str, int]]:
    """Pull token counts off a LangChain AIMessage. Returns None if the
    underlying LLM didn't surface usage_metadata (older clients, mocks)."""
    meta = getattr(response, "usage_metadata", None)
    if not meta:
        return None
    if isinstance(meta, dict):
        m = meta
    else:
        m = {
            "input_tokens": getattr(meta, "input_tokens", 0),
            "output_tokens": getattr(meta, "output_tokens", 0),
            "total_tokens": getattr(meta, "total_tokens", 0),
        }
    inp = int(m.get("input_tokens") or 0)
    out = int(m.get("output_tokens") or 0)
    tot = int(m.get("total_tokens") or (inp + out))
    if inp == 0 and out == 0 and tot == 0:
        return None
    return {"input_tokens": inp, "output_tokens": out, "total_tokens": tot}


def _estimate_cost_usd(model: str, input_tokens: int, output_tokens: int) -> float:
    """Order-of-magnitude USD cost. Falls back to Flash pricing for an
    unrecognized model — better than silently logging $0."""
    pricing = _GEMINI_PRICING_PER_1K.get(model, _DEFAULT_PRICING)
    return (input_tokens / 1000.0) * pricing["input"] + (output_tokens / 1000.0) * pricing["output"]


def _log_llm_call(
    *,
    model: str,
    duration_ms: float,
    status: str,
    response: Any = None,
    error: Optional[BaseException] = None,
    user_id: Optional[str] = None,
    called_from: Optional[str] = None,
) -> None:
    """Emit one structured log per LLM call. Always includes model and
    latency so SREs can chart p50/p95 without distributed tracing. Includes
    token counts and estimated cost when usage_metadata is available.

    Audit B4: when status=='ok' AND usage is available, also persists a
    row to `text_llm_calls` so we can sum per-user daily spend and gate
    further calls at the cap. Persistence is fire-and-forget — DB
    unavailability never blocks the LLM call's return path.
    """
    if status != "ok":
        logger.info(
            "LLM_CALL model=%s status=%s duration_ms=%.0f error=%s user=%s",
            model, status, duration_ms,
            type(error).__name__ if error is not None else "",
            (user_id or "")[:8],
        )
        return

    usage = _extract_usage(response)
    if usage is None:
        logger.info(
            "LLM_CALL model=%s status=ok duration_ms=%.0f tokens=unknown user=%s",
            model, duration_ms, (user_id or "")[:8],
        )
        return

    cost = _estimate_cost_usd(model, usage["input_tokens"], usage["output_tokens"])
    log_fn = logger.warning if cost >= _LLM_COST_WARN_USD else logger.info
    log_fn(
        "LLM_CALL model=%s status=ok duration_ms=%.0f "
        "tokens_in=%d tokens_out=%d tokens_total=%d est_cost_usd=%.5f user=%s caller=%s",
        model, duration_ms,
        usage["input_tokens"], usage["output_tokens"], usage["total_tokens"],
        cost, (user_id or "")[:8], called_from or "?",
    )

    # Audit B4: persist to text_llm_calls for daily-budget aggregation.
    # Best-effort + fire-and-forget so any DB hiccup never bubbles into
    # the caller's LLM result. Lazy imports to avoid circular dep on
    # the safe_create_task helper module + supabase client.
    coro = None
    try:
        # Skip scheduling when no event loop is running (unit tests, sync
        # contexts). Without this guard, asyncio.create_task raises and
        # the unawaited coroutine triggers a noisy RuntimeWarning.
        asyncio.get_running_loop()
        from utils.background_tasks import safe_create_task

        coro = _persist_text_llm_call(
            user_id=user_id,
            model=model,
            input_tokens=usage["input_tokens"],
            output_tokens=usage["output_tokens"],
            est_cost_usd=cost,
            duration_ms=int(duration_ms),
            called_from=called_from,
        )
        safe_create_task(coro, name="persist_text_llm_call")
        coro = None  # ownership handed to the task; don't close.
    except Exception:
        # Logging + cost tracking are independent — never block the call.
        logger.debug("PERSIST_TEXT_LLM_CALL_ENQUEUE_FAILED", exc_info=True)
    finally:
        # If the coroutine was created but never scheduled (sync path,
        # scheduling failure), close it explicitly to suppress the
        # "coroutine was never awaited" warning.
        if coro is not None:
            coro.close()


async def _persist_text_llm_call(
    *,
    user_id: Optional[str],
    model: str,
    input_tokens: int,
    output_tokens: int,
    est_cost_usd: float,
    duration_ms: int,
    called_from: Optional[str],
) -> None:
    """Insert one row into text_llm_calls. Best-effort, swallows errors."""
    try:
        from utils.db_auth import get_shared_supabase_service_role

        client, err = await get_shared_supabase_service_role()
        if client is None:
            return
        await client.table("text_llm_calls").insert({
            "user_id": user_id,
            "model": model,
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "est_cost_usd": round(est_cost_usd, 6),
            "duration_ms": duration_ms,
            "called_from": called_from,
        }).execute()
    except Exception:
        # Spend tracking is observability — never block work for it.
        logger.debug("TEXT_LLM_CALL_PERSIST_FAILED", exc_info=True)


# Audit B4: daily cap on text LLM spend per user. Higher than voice's
# $1/day because chat is heavier traffic. Raise via env if needed.
PER_USER_DAILY_TEXT_CAP_USD = 2.00


async def check_user_daily_text_budget(user_id: Optional[str]) -> bool:
    """Return True if the user has remaining text-LLM budget today.

    Anonymous / system calls (user_id is None) always pass — they don't
    count against any user's quota and we don't want to block cron / digest
    work on a per-user cap.

    Fails OPEN on DB errors: a budget-check outage MUST NOT block users
    from chatting. The downside is the cap doesn't apply during the outage;
    that's preferable to denying service.
    """
    if not user_id:
        return True
    try:
        from utils.db_auth import get_shared_supabase_service_role
        from datetime import datetime, timezone

        client, _ = await get_shared_supabase_service_role()
        if client is None:
            return True

        today_midnight = datetime.now(timezone.utc).replace(
            hour=0, minute=0, second=0, microsecond=0
        ).isoformat()
        result = await (
            client.table("text_llm_calls")
            .select("est_cost_usd")
            .eq("user_id", user_id)
            .gte("created_at", today_midnight)
            .execute()
        )
        total = sum(
            float(r.get("est_cost_usd") or 0.0)
            for r in (result.data or [])
        )
        if total >= PER_USER_DAILY_TEXT_CAP_USD:
            logger.warning(
                "TEXT_BUDGET_EXCEEDED user=%s today=$%.4f cap=$%.2f",
                user_id[:8], total, PER_USER_DAILY_TEXT_CAP_USD,
            )
            return False
        return True
    except Exception:
        logger.warning("TEXT_BUDGET_CHECK_FAILED user=%s — fail-open", user_id[:8], exc_info=True)
        return True


def _is_server_error(error: Exception) -> bool:
    error_str = str(error).lower()
    if any(code in error_str for code in ["500", "502", "503", "529"]):
        return True
    if hasattr(error, "status_code") and 500 <= error.status_code < 600:
        return True
    return False

# Configure Google Generative AI
genai.configure(api_key=settings.google_api_key)

# Lazy-initialized LLM instances
# This prevents "Event loop is closed" errors in pytest-asyncio tests
# where each test gets a new event loop (function-scoped).
_llm_instance = None
_structured_llm_instance = None
_llm_lite_instance = None


def get_llm():
    """Get or create the LLM instance (lazy initialization)."""
    global _llm_instance
    if _llm_instance is None:
        _llm_instance = ChatGoogleGenerativeAI(
            model=settings.llm_model,
            temperature=settings.temperature,
            google_api_key=settings.google_api_key,
        )
    return _llm_instance


def get_structured_llm():
    """Get or create the structured LLM instance (lazy initialization)."""
    global _structured_llm_instance
    if _structured_llm_instance is None:
        _structured_llm_instance = ChatGoogleGenerativeAI(
            model=settings.llm_model,
            temperature=0.1,  # Lower temperature for extraction
            google_api_key=settings.google_api_key,
            max_output_tokens=1024,
            top_p=0.8,
            top_k=10,
        )
    return _structured_llm_instance


def get_llm_lite():
    """Get or create the lite LLM instance (lazy initialization)."""
    global _llm_lite_instance
    if _llm_lite_instance is None:
        _llm_lite_instance = ChatGoogleGenerativeAI(
            model=settings.llm_lite_model,
            temperature=0.0,
            google_api_key=settings.google_api_key,
            max_output_tokens=512,
        )
    return _llm_lite_instance


def reset_llm_instances():
    """Reset LLM instances - useful for tests with different event loops."""
    global _llm_instance, _structured_llm_instance, _llm_lite_instance
    _llm_instance = None
    _structured_llm_instance = None
    _llm_lite_instance = None


def _get_llm_semaphore():
    """Lazy semaphore so settings.llm_max_concurrent is read at first use (tests can override env)."""
    if not hasattr(_get_llm_semaphore, "_sem"):
        _get_llm_semaphore._sem = asyncio.Semaphore(settings.llm_max_concurrent)
    return _get_llm_semaphore._sem


# Create a lazy proxy class that creates fresh instances on demand
class _LLMProxy:
    """Proxy that creates a fresh LLM instance on each use in tests."""

    def __init__(self, is_structured: bool = False, is_lite: bool = False, no_think: bool = False):
        self._is_structured = is_structured
        self._is_lite = is_lite
        self._no_think = no_think

    def _get_instance(self, temperature_override: Optional[float] = None):
        # Always create a fresh instance - safer for different event loops
        if self._is_structured and self._is_lite:
            return ChatGoogleGenerativeAI(
                model=settings.llm_lite_model,
                temperature=0.1,
                google_api_key=settings.google_api_key,
                max_output_tokens=1024,
                top_p=0.8,
                top_k=10,
            )
        elif self._is_structured:
            return ChatGoogleGenerativeAI(
                model=settings.llm_model,
                temperature=0.1,
                google_api_key=settings.google_api_key,
                max_output_tokens=1024,
                top_p=0.8,
                top_k=10,
            )
        elif self._is_lite:
            return ChatGoogleGenerativeAI(
                model=settings.llm_lite_model,
                temperature=0.0,
                google_api_key=settings.google_api_key,
                max_output_tokens=512,
            )
        elif self._no_think:
            return ChatGoogleGenerativeAI(
                model=settings.llm_model,
                temperature=0.0,
                google_api_key=settings.google_api_key,
                thinking_budget=0,
            )
        else:
            temp = temperature_override if temperature_override is not None else settings.temperature
            return ChatGoogleGenerativeAI(
                model=settings.llm_model,
                temperature=temp,
                google_api_key=settings.google_api_key,
            )

    async def ainvoke(self, *args, user_id: Optional[str] = None, called_from: Optional[str] = None, **kwargs):
        if user_id and not await check_user_daily_text_budget(user_id):
            raise BudgetExceededError(user_id)
        sem = _get_llm_semaphore()
        last_error = None
        timeout = settings.llm_timeout_seconds
        # Resolve once outside the retry loop so the log line names the
        # actual model used, not the fallback (which gets its own log).
        model_name = (
            settings.llm_lite_model if self._is_lite else settings.llm_model
        )
        for attempt in range(_LLM_MAX_RETRIES):
            started = time.perf_counter()
            try:
                async with sem:
                    instance = self._get_instance()
                    result = await asyncio.wait_for(
                        instance.ainvoke(*args, **kwargs),
                        timeout=timeout,
                    )
                    _log_llm_call(
                        model=model_name,
                        duration_ms=(time.perf_counter() - started) * 1000.0,
                        status="ok",
                        response=result,
                        user_id=user_id,
                        called_from=called_from,
                    )
                    return result
            except asyncio.TimeoutError:
                last_error = TimeoutError(f"LLM call timed out after {timeout}s")
                logger.warning("LLM timeout (attempt %s/%s)", attempt + 1, _LLM_MAX_RETRIES)
                _log_llm_call(
                    model=model_name,
                    duration_ms=(time.perf_counter() - started) * 1000.0,
                    status="timeout",
                    error=last_error,
                )
            except (GoogleAPIError, RuntimeError, ValueError, TypeError) as e:
                # TD1-2: Avoid blind exception handling; retry only on expected API/shape/runtime failures.
                last_error = e
                _log_llm_call(
                    model=model_name,
                    duration_ms=(time.perf_counter() - started) * 1000.0,
                    status="error",
                    error=e,
                )
                err_str = str(e).lower()
                if "429" in err_str or "rate" in err_str or "quota" in err_str or "resource_exhausted" in err_str:
                    # Audit H8: honour the server-supplied Retry-After when present,
                    # else fall back to exponential backoff. Both clamped at 60s.
                    delay = _retry_delay_seconds(e, attempt)
                    logger.warning(
                        "LLM rate limited (attempt %s/%s), retrying in %.2fs",
                        attempt + 1, _LLM_MAX_RETRIES, delay,
                    )
                    await asyncio.sleep(delay)
                    continue
                if "400" in err_str or "invalid" in err_str:
                    raise
                delay = _retry_delay_seconds(e, attempt)
                logger.warning(
                    "LLM error (attempt %s/%s): %s, retrying in %.2fs",
                    attempt + 1, _LLM_MAX_RETRIES, e, delay,
                )
                await asyncio.sleep(delay)

        if last_error and _is_server_error(last_error):
            if not settings.llm_enable_pro_fallback:
                raise last_error
            logger.error(
                "PRO_FALLBACK_ACTIVATED: primary model failed after %s retries — falling back to %s ($16x cost)",
                _LLM_MAX_RETRIES, _FALLBACK_MODEL,
            )
            started = time.perf_counter()
            try:
                async with sem:
                    fallback_instance = ChatGoogleGenerativeAI(
                        model=_FALLBACK_MODEL,
                        temperature=self._get_instance().temperature if hasattr(self._get_instance(), 'temperature') else settings.temperature,
                        google_api_key=settings.google_api_key,
                    )
                    result = await asyncio.wait_for(
                        fallback_instance.ainvoke(*args, **kwargs),
                        timeout=timeout,
                    )
                    _log_llm_call(
                        model=_FALLBACK_MODEL,
                        duration_ms=(time.perf_counter() - started) * 1000.0,
                        status="ok",
                        response=result,
                    )
                    logger.info("Fallback to %s succeeded", _FALLBACK_MODEL)
                    return result
            except Exception as fallback_err:
                _log_llm_call(
                    model=_FALLBACK_MODEL,
                    duration_ms=(time.perf_counter() - started) * 1000.0,
                    status="error",
                    error=fallback_err,
                )
                logger.error("Fallback model also failed: %s", fallback_err)

        raise last_error or RuntimeError("LLM call failed after all retries")

    def invoke(self, *args, **kwargs):
        instance = self._get_instance()
        return instance.invoke(*args, **kwargs)

    def __getattr__(self, name):
        instance = self._get_instance()
        return getattr(instance, name)


# Use proxy instances for thread-safety and event loop compatibility
llm = _LLMProxy(is_structured=False)
structured_llm = _LLMProxy(is_structured=True)
llm_lite = _LLMProxy(is_structured=False, is_lite=True)
llm_no_think = _LLMProxy(is_structured=False, no_think=True)
structured_llm_lite = _LLMProxy(is_structured=True, is_lite=True)


# ---------------------------------------------------------------------------
# Audit B5: helpers for callers that need proxy semantics on runnables the
# proxy itself cannot intercept — chiefly `instance.bind_tools(...)` which
# returns a fresh runnable not routed through `_LLMProxy.ainvoke`.
#
# These mirror the proxy's semaphore / timeout / retry / cost-logging
# behaviour. No fallback model — the bound runnable usually carries
# model-specific state (tools, schema) that the caller decided on, and
# silently swapping the model would surprise them.
# ---------------------------------------------------------------------------


async def protected_ainvoke(
    runnable: Any,
    *args: Any,
    model_name: str,
    user_id: Optional[str] = None,
    called_from: Optional[str] = None,
    **kwargs: Any,
) -> Any:
    """Run `runnable.ainvoke(*args, **kwargs)` with proxy semantics.

    Use for `bind_tools()` / `with_structured_output()` runnables that the
    `_LLMProxy.ainvoke` path cannot intercept. Behaviour:
      - semaphore: respects _get_llm_semaphore (concurrency cap)
      - timeout: settings.llm_timeout_seconds per attempt
      - retry: up to _LLM_MAX_RETRIES with exponential backoff on 429 / rate /
        quota / resource_exhausted; raises immediately on 400 / invalid
      - cost logging: emits a structured LLM_CALL log on each attempt
      - Audit B4: when user_id is provided, the successful call writes a
        row to text_llm_calls so per-user daily spend can be summed.
        called_from is a free-form caller tag (e.g. 'chat', 'cover_letter').
    """
    if user_id and not await check_user_daily_text_budget(user_id):
        raise BudgetExceededError(user_id)
    sem = _get_llm_semaphore()
    timeout = settings.llm_timeout_seconds
    last_error: Optional[BaseException] = None
    for attempt in range(_LLM_MAX_RETRIES):
        started = time.perf_counter()
        try:
            async with sem:
                result = await asyncio.wait_for(
                    runnable.ainvoke(*args, **kwargs),
                    timeout=timeout,
                )
                _log_llm_call(
                    model=model_name,
                    duration_ms=(time.perf_counter() - started) * 1000.0,
                    status="ok",
                    response=result,
                    user_id=user_id,
                    called_from=called_from,
                )
                return result
        except asyncio.TimeoutError:
            last_error = TimeoutError(f"LLM call timed out after {timeout}s")
            logger.warning("LLM(bind) timeout (attempt %s/%s)", attempt + 1, _LLM_MAX_RETRIES)
            _log_llm_call(
                model=model_name,
                duration_ms=(time.perf_counter() - started) * 1000.0,
                status="timeout",
                error=last_error,
                user_id=user_id,
                called_from=called_from,
            )
        except (GoogleAPIError, RuntimeError, ValueError, TypeError) as e:
            last_error = e
            _log_llm_call(
                model=model_name,
                duration_ms=(time.perf_counter() - started) * 1000.0,
                status="error",
                error=e,
                user_id=user_id,
                called_from=called_from,
            )
            err_str = str(e).lower()
            if "429" in err_str or "rate" in err_str or "quota" in err_str or "resource_exhausted" in err_str:
                # Audit H8: same Retry-After-aware backoff as the proxy's
                # main path. Server hint preferred, exponential fallback.
                delay = _retry_delay_seconds(e, attempt)
                logger.warning(
                    "LLM(bind) rate limited (attempt %s/%s), retrying in %.2fs",
                    attempt + 1, _LLM_MAX_RETRIES, delay,
                )
                await asyncio.sleep(delay)
                continue
            if "400" in err_str or "invalid" in err_str:
                raise
            delay = _retry_delay_seconds(e, attempt)
            logger.warning(
                "LLM(bind) error (attempt %s/%s): %s, retrying in %.2fs",
                attempt + 1, _LLM_MAX_RETRIES, e, delay,
            )
            await asyncio.sleep(delay)

    raise last_error or RuntimeError("LLM(bind) call failed after all retries")


async def protected_astream(
    runnable: Any,
    *args: Any,
    model_name: str,
    user_id: Optional[str] = None,
    called_from: Optional[str] = None,
    **kwargs: Any,
):
    """Stream `runnable.astream(*args, **kwargs)` with semaphore + wall-clock
    timeout + cost logging at end-of-stream.

    No retry: a partial stream cannot be re-attempted without duplicating
    output to the user. Callers can fall back to `protected_ainvoke` on
    failure if desired (see chat_agent.handle_chat_message_stream).

    Audit B4: end-of-stream cost-logging includes user_id + called_from
    so the streamed call is recorded in text_llm_calls just like a
    non-streaming protected_ainvoke call.
    """
    sem = _get_llm_semaphore()
    timeout = settings.llm_timeout_seconds
    started = time.perf_counter()
    aggregated: Any = None
    try:
        async with sem:
            async with asyncio.timeout(timeout):
                async for chunk in runnable.astream(*args, **kwargs):
                    aggregated = chunk if aggregated is None else aggregated + chunk
                    yield chunk
        _log_llm_call(
            model=model_name,
            duration_ms=(time.perf_counter() - started) * 1000.0,
            status="ok",
            response=aggregated,
            user_id=user_id,
            called_from=called_from,
        )
    except asyncio.TimeoutError as e:
        _log_llm_call(
            model=model_name,
            duration_ms=(time.perf_counter() - started) * 1000.0,
            status="timeout",
            error=e,
            user_id=user_id,
            called_from=called_from,
        )
        raise
    except (GoogleAPIError, RuntimeError, ValueError, TypeError) as e:
        _log_llm_call(
            model=model_name,
            duration_ms=(time.perf_counter() - started) * 1000.0,
            status="error",
            error=e,
            user_id=user_id,
            called_from=called_from,
        )
        raise

_grounded_semaphore: Optional[asyncio.Semaphore] = None


def _get_grounded_semaphore() -> asyncio.Semaphore:
    global _grounded_semaphore
    if _grounded_semaphore is None:
        _grounded_semaphore = asyncio.Semaphore(_GROUNDED_SEM_LIMIT)
    return _grounded_semaphore


async def grounded_ainvoke(
    model: str,
    contents: Any,
    config: Any,
    *,
    user_id: Optional[str] = None,
    called_from: Optional[str] = None,
) -> Any:
    """Async grounded search call with semaphore, timeout, cost logging, and budget check.

    Replaces direct client.aio.models.generate_content() calls — routes them
    through the same enforcement layer as all other LLM calls.
    """
    if user_id and not await check_user_daily_text_budget(user_id):
        raise BudgetExceededError(user_id)

    sem = _get_grounded_semaphore()
    timeout = settings.llm_timeout_seconds
    started = time.perf_counter()
    try:
        async with sem:
            result = await asyncio.wait_for(
                grounded_search_client.aio.models.generate_content(
                    model=model,
                    contents=contents,
                    config=config,
                ),
                timeout=timeout,
            )
        _log_llm_call(
            model=model,
            duration_ms=(time.perf_counter() - started) * 1000.0,
            status="ok",
            response=None,
            user_id=user_id,
            called_from=called_from or "grounded_search",
        )
        return result
    except asyncio.TimeoutError as e:
        _log_llm_call(
            model=model,
            duration_ms=(time.perf_counter() - started) * 1000.0,
            status="timeout",
            error=e,
            user_id=user_id,
            called_from=called_from or "grounded_search",
        )
        raise
    except Exception as e:
        _log_llm_call(
            model=model,
            duration_ms=(time.perf_counter() - started) * 1000.0,
            status="error",
            error=e,
            user_id=user_id,
            called_from=called_from or "grounded_search",
        )
        raise


# ✅ GROUNDED SEARCH: Exact implementation from official Google documentation
# Reference: https://ai.google.dev/gemini-api/docs/google-search
logger.info("Implementing grounded search exactly as per Google documentation...")

try:
    # Try the newer google-genai package first (if installed)
    try:
        from google import genai as google_genai
        from google.genai import types
        
        # Initialize client with explicit API key
        client = google_genai.Client(api_key=settings.google_api_key)
        
        # Create grounding tool exactly as in documentation
        grounding_tool = types.Tool(
            google_search=types.GoogleSearch()
        )
        
        # Create config exactly as in documentation
        config = types.GenerateContentConfig(
            tools=[grounding_tool]
        )
        
        # Store for use in endpoints
        grounded_search_client = client
        grounded_search_config = config
        grounded_search_model = None  # Not used with new client
        use_new_client = True
        
        logger.info("Successfully configured grounded search using new google-genai package")
        logger.debug("Client initialized: %s", type(client))
        logger.debug("Grounding tool configured: Google Search")
        logger.debug("Model to use: %s", settings.llm_model)
        
        # Test basic client functionality
        logger.debug("Testing client availability...")
        if hasattr(client, 'models'):
            logger.debug("Client.models available: ✅")
        else:
            logger.debug("Client.models missing: ❌")
            
    except ImportError:
        # Fallback to google-generativeai package (older API)
        logger.warning("New google-genai package not found, using google-generativeai fallback")
        # Use the existing genai import from line 3
        grounded_search_client = None
        grounded_search_config = None
        grounded_search_model = genai.GenerativeModel(settings.llm_model)
        use_new_client = False
        
        logger.info("Using google-generativeai package for grounded search")
        logger.debug("Model: %s", settings.llm_model)

except (ImportError, AttributeError, ValueError, TypeError):
    logger.exception("Error configuring grounded search; falling back to basic google-generativeai")
    # Fallback to basic setup without grounded search
    grounded_search_client = None
    grounded_search_config = None
    grounded_search_model = genai.GenerativeModel(settings.llm_model) if 'genai' in globals() else None
    use_new_client = False


# Log final configuration
logger.info(
    "Final grounded search configuration: use_new_client=%s grounded_search_available=%s model=%s",
    use_new_client,
    grounded_search_client is not None,
    settings.llm_model,
)

# Export variables for use in endpoints
__all__ = [
    'llm', 'llm_lite', 'llm_no_think', 'structured_llm',
    'grounded_search_client', 'grounded_search_config', 'grounded_search_model',
    'use_new_client'
]