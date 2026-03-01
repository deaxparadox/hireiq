"""
Graph Insights routes — 5 KnowledgeGraph-powered career intelligence cards.

Endpoints:
- GET /api/graph-insights — Returns skill_gap, hidden_roles, transition_paths,
                            industry_fit, upskilling_roi for the authenticated user.
"""

import logging
from typing import Any, Dict, Optional

from fastapi import APIRouter, HTTPException, Query, Request

from middleware.auth import get_current_user
from services.intelligence.graph_insights_service import (
    get_graph_insights_service,
    _normalize_key,
)
from utils.db_auth import get_user_profile

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["graph-insights"])


@router.get("/graph-insights")
async def get_graph_insights(
    request: Request,
    target_role: Optional[str] = Query(
        None, description="Override target role (defaults to profile's target_role)"
    ),
) -> Dict[str, Any]:
    """Return 5 career intelligence cards derived from KnowledgeGraph traversal.

    Each card is null when its required input data is missing from the user profile.
    For example, transition_paths requires current_role; industry_fit requires
    both current_role and target_industry.
    """
    current_user = get_current_user(request)
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")

    profile = await get_user_profile(current_user.id)
    if not profile:
        raise HTTPException(status_code=404, detail="User profile not found")

    svc = get_graph_insights_service()
    ctx = svc._build_person_context(profile)

    # Allow query-param override for target_role
    effective_target_role = (
        _normalize_key(target_role) if target_role else ctx["target_role_key"]
    )

    skill_keys = ctx["skill_keys"]
    current_role_key = ctx["current_role_key"]
    target_industry_key = ctx["target_industry_key"]

    # Card 1: Skill Gap — requires target_role + skills
    skill_gap_result = None
    if effective_target_role and skill_keys:
        try:
            skill_gap_result = svc.skill_gap(skill_keys, effective_target_role)
        except Exception as e:
            logger.error("skill_gap failed: %s", e)

    # Card 2: Hidden Roles — requires skills
    hidden_roles_result = None
    if skill_keys:
        exclude = [r for r in [current_role_key, effective_target_role] if r]
        try:
            hidden_roles_result = svc.hidden_roles(skill_keys, exclude_roles=exclude)
        except Exception as e:
            logger.error("hidden_roles failed: %s", e)

    # Card 3: Transition Paths — requires current_role
    transition_paths_result = None
    if current_role_key:
        try:
            transition_paths_result = svc.transition_paths(
                current_role_key, skill_keys
            )
        except Exception as e:
            logger.error("transition_paths failed: %s", e)

    # Card 4: Industry Fit — requires current_role + target_industry
    industry_fit_result = None
    if current_role_key and target_industry_key:
        try:
            industry_fit_result = svc.industry_fit(
                current_role_key, target_industry_key
            )
        except Exception as e:
            logger.error("industry_fit failed: %s", e)

    # Card 5: Upskilling ROI — uses skill_gap missing_skills as candidates
    upskilling_roi_result = None
    if skill_gap_result and skill_gap_result.get("missing_skills"):
        candidate_ids = [s["skill_id"] for s in skill_gap_result["missing_skills"]]
        try:
            upskilling_roi_result = svc.upskilling_roi(candidate_ids, skill_keys)
        except Exception as e:
            logger.error("upskilling_roi failed: %s", e)

    return {
        "skill_gap": skill_gap_result,
        "hidden_roles": hidden_roles_result,
        "transition_paths": transition_paths_result,
        "industry_fit": industry_fit_result,
        "upskilling_roi": upskilling_roi_result,
    }
