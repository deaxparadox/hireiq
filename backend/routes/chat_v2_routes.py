# backend/routes/chat_v2_routes.py
"""
v2 chat endpoint — invokes simplified LangGraph for state persistence.
ROLLBACK: Change '/api/v2/chat' back to '/api/chat' in Step 10.
"""
import logging
import uuid
from typing import Optional

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel

from middleware.auth import require_auth, AuthenticatedUser
from utils.db_auth import get_user_profile
from graph.workflow.graph import get_enhanced_workflow

logger = logging.getLogger(__name__)

router = APIRouter(tags=["chat-v2"])


class ChatV2Request(BaseModel):
    message: str
    thread_id: Optional[str] = None


@router.post("/api/v2/chat")
async def chat_v2(
    request: Request,
    body: ChatV2Request,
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

    result_state = await workflow.ainvoke(input_state, config)

    new_history = list(history) + [
        {"role": "user", "content": body.message},
        {"role": "assistant", "content": result_state.get("response", "")},
    ]
    await workflow.aupdate_state(config, {"messages": new_history})

    return {
        "message": result_state.get("response", ""),
        "panel_data": result_state.get("panel_data", {}),
        "thread_id": thread_id,
    }
