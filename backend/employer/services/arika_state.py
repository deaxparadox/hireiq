from dataclasses import dataclass, field
from typing import Optional


@dataclass
class ArikaConversationState:
    session_id: str               # LiveKit room name (ctx.room.name)
    employer_user_id: str         # JWT sub
    org_id: str                   # from OrgService.get_org_for_user()
    role_id: Optional[str]        # set before session starts from frontend context
    intake_branch: Optional[str] = None    # set after branch detection
    enriched_jd: Optional[dict] = None     # built up during session
    turn_count: int = 0
    branch_detected: bool = False
    jd_complete: bool = False
    messages: list[dict] = field(default_factory=list)  # [{"role": "user"|"assistant", "content": str}]
