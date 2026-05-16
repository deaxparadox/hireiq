"""
diff_saved_search handler. Audit D4.

Cron enqueues one of these per active saved_search per day. The handler:

  1. Loads the saved_search row.
  2. Re-runs the search via the same core_search_service the /browse and
     /chat endpoints use, so the result set is consistent with what the
     user would see if they opened the app right now.
  3. Compares the new company-ID set to saved_searches.last_match_ids.
     Anything new becomes a notification row of type 'new_match'.
  4. Writes the updated last_match_ids + last_run_at back to the row.

Failure semantics: any unexpected error bubbles up so the queue retries
with exponential backoff. Idempotency at the notification table is
guaranteed by the UNIQUE index in 037_job_alerts.sql — re-running the
same diff within the same minute is a safe no-op at the DB level.

Payload:
  { "saved_search_id": "<uuid>" }
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Set

from services.job_queue import register_handler

logger = logging.getLogger(__name__)


@register_handler("diff_saved_search")
async def handle_diff_saved_search(
    payload: Dict[str, Any],
    user_id: Optional[str],
) -> None:
    saved_search_id = payload.get("saved_search_id")
    if not saved_search_id:
        raise ValueError("diff_saved_search payload missing 'saved_search_id'")

    from utils.db_auth import get_shared_supabase_service_role

    client, err = await get_shared_supabase_service_role()
    if client is None:
        # Pre-D1 we'd fail silently; the new queue wants observable failure.
        raise RuntimeError(f"service-role client unavailable: {err}")

    # 1. Load the saved search row. RLS is bypassed by service-role.
    load = await (
        client.table("saved_searches")
        .select("id, user_id, name, query_text, filters, is_active, last_match_ids")
        .eq("id", saved_search_id)
        .limit(1)
        .execute()
    )
    if not load.data:
        # Caller probably deleted it between cron enqueue and worker pickup.
        # Treat as success (don't retry forever).
        logger.info("DIFF_SAVED_SEARCH_MISSING saved_search_id=%s", saved_search_id)
        return
    saved = load.data[0]
    if not saved.get("is_active"):
        logger.info("DIFF_SAVED_SEARCH_INACTIVE saved_search_id=%s", saved_search_id)
        return

    owner_id = saved["user_id"]
    if user_id and user_id != owner_id:
        # Defensive guard — should not happen because the cron enqueues with
        # user_id = saved.user_id. If it does, fail loud so we notice.
        raise RuntimeError(
            f"diff_saved_search owner mismatch user_id={user_id} owner={owner_id}"
        )

    # 2. Re-run the search. Filters are passed as raw_fields so the
    # normalizer maps them through the same pipeline /chat uses.
    from services.search.core_search_service import (
        CoreSearchInput,
        execute_core_search,
    )

    filters_raw: Dict[str, Any] = saved.get("filters") or {}
    raw_fields: Dict[str, Any] = {}
    explicit_fields: Set[str] = set()
    for k in ("target_role", "target_industry", "location", "skills"):
        v = filters_raw.get(k)
        if v not in (None, "", []):
            raw_fields[k] = v
            explicit_fields.add(k)
    # Treat the free-text query as another role/industry hint when the
    # filters didn't cover it.
    query_text = (saved.get("query_text") or "").strip()
    if query_text and "target_role" not in explicit_fields:
        raw_fields["target_role"] = query_text
        explicit_fields.add("target_role")

    search_input = CoreSearchInput(
        raw_fields=raw_fields,
        explicit_fields=explicit_fields,
    )

    # User profile improves ranking but isn't required. Best-effort fetch.
    profile: Optional[Dict[str, Any]] = None
    try:
        from utils.db_auth import get_user_profile
        profile = await get_user_profile(owner_id)
    except Exception:
        logger.warning(
            "DIFF_SAVED_SEARCH_PROFILE_FETCH_FAILED owner=%s — proceeding without profile",
            owner_id[:8],
        )

    result = await execute_core_search(
        search_input=search_input,
        mode="browse",
        user_profile=profile,
        limit=20,  # Bound the diff result set; alerts shouldn't carry hundreds.
        thread_id=f"diff:{saved_search_id}",
        use_profile_fallback=True,
    )

    if not result.success:
        # Transient — let the queue retry.
        raise RuntimeError(f"core_search failed: {result.error}")

    new_ids = _company_id_set(result.companies)
    previous_ids: Set[str] = set(saved.get("last_match_ids") or [])
    delta_ids = new_ids - previous_ids
    # Bound at 20 even if the search returned more — alert spam is worse
    # than missing one or two matches; the user can open the app to see all.
    delta_ids_list = sorted(delta_ids)[:20]

    now_iso = datetime.now(timezone.utc).isoformat()

    # 3. Insert notification row if we found new matches. The UNIQUE index
    # on (user_id, type, saved_search_id, minute) makes this a no-op if we
    # somehow run twice in the same minute (e.g. re-claimed job).
    if delta_ids_list:
        try:
            await client.table("notifications").insert({
                "user_id": owner_id,
                "notification_type": "new_match",
                "payload": {
                    "saved_search_id": saved_search_id,
                    "saved_search_name": saved.get("name"),
                    "match_ids": delta_ids_list,
                    "match_count": len(delta_ids_list),
                },
            }).execute()
            logger.info(
                "DIFF_SAVED_SEARCH_NOTIFIED owner=%s search=%s new=%d total=%d",
                owner_id[:8], saved_search_id, len(delta_ids_list), len(new_ids),
            )
        except Exception as e:
            # Idempotency collision on a re-claim is fine; log and continue
            # so we still update last_match_ids.
            err_str = str(e).lower()
            if "23505" in err_str or "duplicate" in err_str or "unique" in err_str:
                logger.info(
                    "DIFF_SAVED_SEARCH_NOTIFY_IDEMPOTENT_SKIP saved_search_id=%s",
                    saved_search_id,
                )
            else:
                raise
    else:
        logger.info(
            "DIFF_SAVED_SEARCH_NO_NEW owner=%s search=%s total=%d",
            owner_id[:8], saved_search_id, len(new_ids),
        )

    # 4. Persist the snapshot so the NEXT diff knows the baseline.
    await client.table("saved_searches").update({
        "last_match_ids": sorted(new_ids),
        "last_run_at": now_iso,
    }).eq("id", saved_search_id).execute()


def _company_id_set(companies: List[Dict[str, Any]]) -> Set[str]:
    """Pull every stable company UUID from a result set. Drops anything
    without an id (LLM-only / synthetic rows that can't be alerted on)."""
    out: Set[str] = set()
    for c in companies:
        cid = c.get("id") or c.get("company_id")
        if cid:
            out.add(str(cid))
    return out
