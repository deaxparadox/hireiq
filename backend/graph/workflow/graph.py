# backend/graph/workflow/graph.py
"""
Simplified LangGraph — 1 node, state persistence only.
All chat logic lives in services/chat/chat_agent.py.
"""
import asyncio
import logging

from langgraph.graph import StateGraph, END

from graph.state import ChatState
from services.chat.chat_agent import handle_chat_message

logger = logging.getLogger(__name__)

_compiled_graph = None
_graph_lock = asyncio.Lock()


async def chat_node(state: ChatState) -> dict:
    result = await handle_chat_message(
        message=state["current_message"],
        history=state.get("messages", []),
        profile=state.get("profile", {}),
        thread_id=state["thread_id"],
        shown_company_ids=state.get("shown_company_ids", []),
    )

    new_shown = list(state.get("shown_company_ids", []))
    for company in result.get("companies", []):
        cid = company.get("id") or company.get("company_id")
        if cid and cid not in new_shown:
            new_shown.append(cid)

    return {
        "response": result.get("response", ""),
        "panel_data": result.get("panel_data", {}),
        "shown_company_ids": new_shown,
        "search_context": result.get("search_context", {}),
    }


async def get_enhanced_workflow():
    global _compiled_graph
    if _compiled_graph is not None:
        return _compiled_graph
    async with _graph_lock:
        if _compiled_graph is not None:
            return _compiled_graph
        from graph.memory import create_async_checkpointer
        checkpointer = await create_async_checkpointer()
        graph = StateGraph(ChatState)
        graph.add_node("chat", chat_node)
        graph.set_entry_point("chat")
        graph.add_edge("chat", END)
        _compiled_graph = graph.compile(checkpointer=checkpointer)
        logger.info("Compiled 1-node LangGraph chat graph")
        return _compiled_graph
