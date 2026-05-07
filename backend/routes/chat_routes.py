# backend/routes/chat_routes.py
"""
Chat endpoint — invokes simplified LangGraph for state persistence.
"""
import asyncio
import logging
import uuid
from typing import Optional

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel

from middleware.auth import require_auth, AuthenticatedUser
from utils.db_auth import get_user_profile, log_user_interaction
from graph.workflow.graph import get_enhanced_workflow

logger = logging.getLogger(__name__)

router = APIRouter(tags=["chat"])


class ChatRequest(BaseModel):
    message: str
    thread_id: Optional[str] = None


@router.post("/chat")
async def chat(
    request: Request,
    body: ChatRequest,
    current_user: AuthenticatedUser = Depends(require_auth),
):
    user_id = current_user.id
    thread_id = body.thread_id or str(uuid.uuid4())

    profile = await get_user_profile(user_id) or {}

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
    asyncio.create_task(log_user_interaction(
        thread_id,
        user_id,
        {
            "interaction_type": "chat_turn",
            "turn_number": turn_number,
            "user_message": body.message,
            "bot_response": result_state.get("response", ""),
            "companies_returned": companies_returned,
        },
    ))

    return {
        "message": result_state.get("response", ""),
        "panel_data": result_state.get("panel_data", {}),
        "thread_id": thread_id,
    }
