from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, Optional


class ArikaIntakeBranch(str, Enum):
    HAS_JD      = "has_jd"       # HM pasted an existing JD — parse first, 2-3 gap questions
    RETURNING   = "returning"    # cloned a previous role — ask "what's different?"
    NEW_ROLE    = "new_role"     # org context known — 4-5 questions
    COLD_START  = "cold_start"   # first time, no context — full 5-7 questions


@dataclass
class ArikaConversationState:
    session_id: str               # LiveKit room name (ctx.room.name)
    employer_user_id: str         # JWT sub
    org_id: str                   # from OrgService.get_org_for_user()
    role_id: Optional[str]        # set before session starts from frontend context
    intake_branch: Optional[ArikaIntakeBranch] = None
    enriched_jd: Optional[dict] = None     # built up during session
    turn_count: int = 0
    branch_detected: bool = False
    jd_complete: bool = False
    messages: list[dict] = field(default_factory=list)
    # Pre-loaded context (populated by load_org_context / load_market_context)
    org_context: Optional[Dict[str, Any]] = None
    market_context: Optional[Dict[str, Any]] = None


async def load_org_context(org_id: str) -> Dict[str, Any]:
    """
    Load org context before Arika speaks — previous roles, team size, culture.
    Returns dict for prompt injection. Never raises.
    """
    try:
        from utils.db_auth import db_auth_manager
        if not db_auth_manager.is_available():
            return {}
        roles_result = await (
            db_auth_manager.supabase
            .table("employer_roles")
            .select("title, status, enriched_jd")
            .eq("org_id", org_id)
            .in_("status", ["active", "filled"])
            .limit(5)
            .execute()
        )
        org_result = await (
            db_auth_manager.supabase
            .table("employer_orgs")
            .select("name, industry, company_size, location, culture_signals, enriched_company")
            .eq("id", org_id)
            .limit(1)
            .execute()
        )
        org = org_result.data[0] if org_result.data else {}
        return {
            "org_name": org.get("name", ""),
            "industry": org.get("industry", ""),
            "company_size": org.get("company_size", ""),
            "location": org.get("location", ""),
            "culture_signals": org.get("culture_signals", []),
            "enriched_company": org.get("enriched_company") or {},
            "previous_roles": [r.get("title") for r in (roles_result.data or [])],
        }
    except Exception:
        return {}


async def load_market_context(role_title: str, industry: str) -> Dict[str, Any]:
    """
    Load market context (hiring signals) before Arika speaks.
    Returns brief summary for prompt injection. Never raises.
    """
    try:
        from services.hiring_signals_service import get_hiring_signals_service
        svc = await get_hiring_signals_service()
        if svc is None:
            return {}
        signals = await svc.compute_market_signals(
            target_role=role_title,
            target_industry=industry,
        )
        return {
            "market_activity": signals.get("activity", "no_data"),
            "job_count_90d": signals.get("job_count_90d", 0),
            "employer_count": signals.get("employer_count"),
            "fill_speed": signals.get("fill_speed"),
        }
    except Exception:
        return {}
