# backend/routes/chat_routes.py
"""
Chat endpoints — non-streaming JSON (/chat) for backward compat with internal
test suites, and SSE streaming (/chat/stream) for the live frontend.
"""
import asyncio
import json
import logging
import os
import uuid
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from middleware.auth import optional_auth, AuthenticatedUser
from middleware.rate_limit import limiter
from utils.background_tasks import safe_create_task
from utils.db_auth import get_user_profile, log_user_interaction
from graph.workflow.graph import get_enhanced_workflow

logger = logging.getLogger(__name__)

router = APIRouter(tags=["chat"])

# rank_and_filter against the LLM commonly takes 12–18s on a hot search,
# leaving little headroom for response generation under a 30s cap. 60s gives
# search queries enough room while still bounding runaway requests.
CHAT_TIMEOUT_SECONDS = float(os.getenv("CHAT_TIMEOUT_SECONDS", "60"))


class ChatRequest(BaseModel):
    message: str
    thread_id: Optional[str] = None


class ChatResponse(BaseModel):
    """Non-streaming /chat response. panel_data shape is described in
    services/chat/response_builder; extra='allow' so adding fields
    (search_context echo, follow-up suggestions) doesn't break callers."""

    class Config:
        extra = "allow"

    message: str
    panel_data: Dict[str, Any] = Field(default_factory=dict)
    thread_id: str


@router.post("/chat", response_model=ChatResponse)
@limiter.limit("20/minute")
async def chat(
    request: Request,
    body: ChatRequest,
    current_user: Optional[AuthenticatedUser] = Depends(optional_auth),
):
    thread_id = body.thread_id or str(uuid.uuid4())
    is_guest = current_user is None
    user_id = current_user.id if current_user else f"guest_{thread_id}"

    # Budget check only for authenticated users — guests are rate-limited by IP (20/min via @limiter)
    if not is_guest:
        from core.llm import check_user_daily_text_budget, PER_USER_DAILY_TEXT_CAP_USD
        if not await check_user_daily_text_budget(user_id):
            from fastapi import HTTPException
            logger.warning("CHAT_BUDGET_BLOCKED user=%s", user_id[:8])
            raise HTTPException(
                status_code=429,
                detail=(
                    f"Daily chat usage limit reached "
                    f"(${PER_USER_DAILY_TEXT_CAP_USD:.2f}/day). Resets at midnight UTC."
                ),
            )

    profile = (await get_user_profile(user_id) or {}) if not is_guest else {}

    workflow = await get_enhanced_workflow()
    config = {"configurable": {"thread_id": thread_id}}

    existing_state = await workflow.aget_state(config)
    existing_values = existing_state.values if existing_state and existing_state.values else {}

    history = existing_values.get("messages", [])
    shown_company_ids = existing_values.get("shown_company_ids", []) or []

    input_state = {
        "thread_id": thread_id,
        "user_id": user_id,
        "current_message": body.message,
        "messages": history,
        "profile": profile,
        "shown_company_ids": shown_company_ids,
        "response": "",
        "panel_data": {},
        "search_context": existing_values.get("search_context", {}),
    }

    try:
        result_state = await asyncio.wait_for(
            workflow.ainvoke(input_state, config),
            timeout=30.0,
        )
    except asyncio.TimeoutError:
        logger.warning("chat ainvoke timed out after 30s for thread=%s", thread_id)
        return {
            "message": "The request took too long to process. Please try again.",
            "panel_data": {},
            "thread_id": thread_id,
        }

    new_history = list(history) + [
        {"role": "user", "content": body.message},
        {"role": "assistant", "content": result_state.get("response", "")},
    ]
    await workflow.aupdate_state(config, {"messages": new_history})

    turn_number = len(history) // 2 + 1
    companies_returned = len((result_state.get("panel_data") or {}).get("companies") or [])
    safe_create_task(
        log_user_interaction(
            thread_id,
            user_id,
            {
                "interaction_type": "chat_turn",
                "turn_number": turn_number,
                "user_message": body.message,
                "bot_response": result_state.get("response", ""),
                "companies_returned": companies_returned,
            },
        ),
        name="log_user_interaction:chat_turn",
    )

    return {
        "message": result_state.get("response", ""),
        "panel_data": result_state.get("panel_data", {}),
        "thread_id": thread_id,
    }


def _sse(event: str, data: dict) -> str:
    """Encode an SSE event. Newlines in JSON payloads are safe — json.dumps
    escapes them — so we don't need to split data lines manually."""
    return f"event: {event}\ndata: {json.dumps(data, separators=(',', ':'))}\n\n"


@router.post("/chat/stream")
@limiter.limit("20/minute")
async def chat_stream(
    request: Request,
    body: ChatRequest,
    current_user: Optional[AuthenticatedUser] = Depends(optional_auth),
):
    """
    SSE streaming chat. Bypasses the LangGraph node (which is just a
    state-persistence wrapper) and drives handle_chat_message_stream
    directly so we can forward Gemini tokens to the client as they
    arrive. State persistence happens once at end-of-stream so a
    disconnect mid-stream doesn't corrupt thread history.

    Event types:
      thread_id  — first event; client uses this to track the session
      text       — incremental text chunk(s)
      text_reset — clear any text streamed before a tool call materialized
      panel_data — single payload with company cards / action
      done       — stream finished, full response_text in payload
      error      — terminal failure; client should show a fallback message
    """
    is_guest = current_user is None
    thread_id = body.thread_id or str(uuid.uuid4())
    user_id = current_user.id if current_user else f"guest_{thread_id}"

    if not is_guest:
        from core.llm import check_user_daily_text_budget, PER_USER_DAILY_TEXT_CAP_USD
        if not await check_user_daily_text_budget(user_id):
            from fastapi import HTTPException
            logger.warning("CHAT_STREAM_BUDGET_BLOCKED user=%s", user_id[:8])
            raise HTTPException(
                status_code=429,
                detail=(
                    f"Daily chat usage limit reached "
                    f"(${PER_USER_DAILY_TEXT_CAP_USD:.2f}/day). Resets at midnight UTC."
                ),
            )

    profile = (await get_user_profile(user_id) or {}) if not is_guest else {}
    workflow = await get_enhanced_workflow()
    config = {"configurable": {"thread_id": thread_id}}

    existing_state = await workflow.aget_state(config)
    existing_values = existing_state.values if existing_state and existing_state.values else {}
    history = existing_values.get("messages", [])
    shown_company_ids = existing_values.get("shown_company_ids", []) or []

    async def event_source():
        from services.chat.chat_agent import handle_chat_message_stream

        accumulated_text = ""
        final_panel_data: dict = {}
        final_companies: list = []
        final_search_context: dict = {}
        text_was_reset = False
        client_disconnected = False

        yield _sse("thread_id", {"thread_id": thread_id})

        try:
            stream = handle_chat_message_stream(
                message=body.message,
                history=history,
                profile=profile,
                thread_id=thread_id,
                shown_company_ids=shown_company_ids,
            )

            # Total stream deadline. Per-chunk timeouts would be too aggressive
            # since LLM token gaps can legitimately stall a few seconds.
            async def _run_stream():
                nonlocal accumulated_text, final_panel_data, final_companies
                nonlocal final_search_context, text_was_reset, client_disconnected
                async for event in stream:
                    # Audit H6: if the client closed the SSE connection while
                    # we were waiting on the LLM, stop forwarding events.
                    # Closing `stream` here (via the surrounding try/finally)
                    # cancels the bound astream so we don't keep burning
                    # tokens on a request nobody is listening to anymore.
                    if await request.is_disconnected():
                        client_disconnected = True
                        logger.info(
                            "chat SSE client disconnected mid-stream thread=%s",
                            thread_id,
                        )
                        break
                    etype = event.get("type")
                    if etype == "text":
                        chunk = event.get("chunk", "")
                        accumulated_text += chunk
                        yield _sse("text", {"chunk": chunk})
                    elif etype == "text_reset":
                        text_was_reset = True
                        accumulated_text = ""
                        yield _sse("text_reset", {})
                    elif etype == "panel_data":
                        final_panel_data = event.get("data") or {}
                        final_companies = event.get("companies") or []
                        final_search_context = event.get("search_context") or {}
                        yield _sse("panel_data", {"data": final_panel_data})
                    elif etype == "final":
                        # Trust the generator's final accumulated text — it
                        # may differ from the SSE-streamed chunks if the
                        # generator restarted internally.
                        accumulated_text = event.get("response", accumulated_text)

            try:
                async for sse_chunk in _aiter_with_timeout(_run_stream(), CHAT_TIMEOUT_SECONDS):
                    yield sse_chunk
            except asyncio.TimeoutError:
                logger.warning("chat stream timed out for thread=%s", thread_id)
                yield _sse("error", {"message": "Request took too long. Please try again."})
                return
            finally:
                # Explicitly close the inner generator so the underlying
                # astream is cancelled promptly when we stop consuming it
                # (client disconnect, timeout, or normal completion).
                try:
                    await stream.aclose()
                except Exception:  # noqa: BLE001 — best-effort cleanup
                    pass

            if client_disconnected:
                # Skip state persistence + activity log on disconnect; we
                # don't know what the user actually saw, and a partial
                # turn would pollute thread history.
                return

            # Persist updated state once (atomic at stream end).
            new_history = list(history) + [
                {"role": "user", "content": body.message},
                {"role": "assistant", "content": accumulated_text},
            ]
            new_shown = list(shown_company_ids)
            for c in final_companies:
                cid = c.get("id") or c.get("company_id")
                if cid and cid not in new_shown:
                    new_shown.append(cid)

            try:
                await workflow.aupdate_state(
                    config,
                    {
                        "messages": new_history,
                        "shown_company_ids": new_shown,
                        "search_context": final_search_context,
                        "panel_data": final_panel_data,
                        "response": accumulated_text,
                    },
                    as_node="chat",  # Required by LangGraph 1.0.x for multi-key updates
                )
            except Exception as e:
                logger.warning("chat state persistence failed for thread=%s: %s", thread_id, e)

            # Fire-and-forget interaction logging (same shape as JSON endpoint).
            turn_number = len(history) // 2 + 1
            safe_create_task(
                log_user_interaction(
                    thread_id,
                    user_id,
                    {
                        "interaction_type": "chat_turn",
                        "turn_number": turn_number,
                        "user_message": body.message,
                        "bot_response": accumulated_text,
                        "companies_returned": len(final_companies),
                        "streamed": True,
                    },
                ),
                name="log_user_interaction:chat_turn_streamed",
            )

            yield _sse("done", {
                "response": accumulated_text,
                "thread_id": thread_id,
                "panel_data": final_panel_data,
            })

        except Exception as e:
            logger.exception("chat stream failed for thread=%s: %s", thread_id, e)
            yield _sse("error", {"message": "Something went wrong processing that message."})

    return StreamingResponse(
        event_source(),
        media_type="text/event-stream",
        headers={
            # Disable proxy buffering so chunks reach the browser as they're
            # written. nginx + most CDNs honor X-Accel-Buffering: no.
            "Cache-Control": "no-cache, no-transform",
            "X-Accel-Buffering": "no",
            "Connection": "keep-alive",
        },
    )


async def _aiter_with_timeout(aiter, timeout: float):
    """Yield from an async iterator with an overall timeout. Required because
    asyncio.wait_for doesn't work directly on async generators (it cancels
    the whole iterator on first wait, not after total elapsed time)."""
    import time
    start = time.monotonic()
    iterator = aiter.__aiter__()
    while True:
        remaining = timeout - (time.monotonic() - start)
        if remaining <= 0:
            raise asyncio.TimeoutError()
        try:
            value = await asyncio.wait_for(iterator.__anext__(), timeout=remaining)
        except StopAsyncIteration:
            return
        yield value
