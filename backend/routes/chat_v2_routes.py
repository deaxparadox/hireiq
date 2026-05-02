# backend/routes/chat_v2_routes.py
"""
v2 chat endpoint using Gemini tool calling.
Runs ALONGSIDE /api/chat (v1) — both endpoints work simultaneously.

ROLLBACK: Remove this router from main.py to revert to v1 only.
"""
import logging
import uuid
from typing import Optional

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel

from middleware.auth import require_auth, AuthenticatedUser
from utils.db_auth import get_user_profile
from services.chat.chat_agent import handle_chat_message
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
    """
    v2 chat endpoint using Gemini tool calling instead of LangGraph pipeline.
    Returns JSON: {"message": str, "panel_data": dict, "thread_id": str}
    """
    user_id = current_user.id
    thread_id = body.thread_id or str(uuid.uuid4())

    profile = await get_user_profile(user_id) or {}

    history = []
    shown_company_ids = []
    try:
        workflow = await get_enhanced_workflow()
        config = {"configurable": {"thread_id": thread_id}}
        existing_state = await workflow.aget_state(config)
        if existing_state and existing_state.values:
            raw_messages = existing_state.values.get("messages", [])
            for m in raw_messages:
                if isinstance(m, dict):
                    history.append(m)
                elif hasattr(m, "content"):
                    role = "user" if m.__class__.__name__ == "HumanMessage" else "assistant"
                    history.append({"role": role, "content": m.content})
            shown_company_ids = existing_state.values.get("shown_company_ids", []) or []
    except Exception as e:
        logger.warning(f"Could not load state for thread {thread_id}: {e}")

    result = await handle_chat_message(
        message=body.message,
        history=history,
        profile=profile,
        thread_id=thread_id,
        shown_company_ids=shown_company_ids,
    )

    new_history = history + [
        {"role": "user", "content": body.message},
        {"role": "assistant", "content": result.get("response", "")},
    ]
    new_shown = list(shown_company_ids)
    for company in result.get("companies", []):
        cid = company.get("id") or company.get("company_id")
        if cid and cid not in new_shown:
            new_shown.append(cid)

    try:
        workflow = await get_enhanced_workflow()
        config = {"configurable": {"thread_id": thread_id}}
        await workflow.aupdate_state(config, {
            "messages": new_history,
            "shown_company_ids": new_shown,
            "search_context": result.get("search_context", {}),
            "response": result.get("response", ""),
            "panel_data": result.get("panel_data", {}),
        })
    except Exception as e:
        logger.warning(f"Could not persist state for thread {thread_id}: {e}")

    return {
        "message": result.get("response", ""),
        "panel_data": result.get("panel_data", {}),
        "thread_id": thread_id,
    }
