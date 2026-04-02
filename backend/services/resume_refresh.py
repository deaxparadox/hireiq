# backend/services/resume_refresh.py
"""Sprint 3 Story 15: persist saved-company tier refresh + browse warm after resume merge."""

from __future__ import annotations

import asyncio
import logging

from services.saved_companies_refresh import refresh_saved_companies_after_profile_update
from services.user.browse_service import BrowseService
from utils.db_auth import get_user_profile

logger = logging.getLogger(__name__)


async def warm_matches_after_resume_update(user_id: str) -> None:
    try:
        # Sprint doc: re-run matching so saved CRM rows reflect the richer profile (DB write).
        await refresh_saved_companies_after_profile_update(user_id)

        profile = await get_user_profile(user_id)
        if not profile:
            return
        svc = BrowseService()
        await svc.browse_companies(limit=12, user_profile=profile, user_id=user_id, enrich=False)
    except (RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Warm task is best-effort; suppress expected runtime/shape failures.
        logger.debug("resume match warm skipped: %s", e)


def schedule_match_warm(user_id: str) -> None:
    try:
        asyncio.get_running_loop().create_task(warm_matches_after_resume_update(user_id))
    except RuntimeError:
        pass
