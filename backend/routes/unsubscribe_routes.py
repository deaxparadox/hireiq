"""
Public unsubscribe endpoint for email compliance.
"""

import hashlib
from datetime import datetime, timezone

from fastapi import APIRouter, Query
from fastapi.responses import HTMLResponse

import httpx
from postgrest.exceptions import APIError as PostgrestAPIError
from utils.db_auth import db_auth_manager, get_shared_supabase_service_role
from utils.tokens import decode_unsubscribe_token

router = APIRouter(prefix="/unsubscribe", tags=["unsubscribe"])


@router.get("", response_class=HTMLResponse)
async def unsubscribe(token: str = Query(..., description="Signed unsubscribe token")):
    """Mark contact as unsubscribed using signed token payload."""
    email = decode_unsubscribe_token(token)
    if not email:
        return HTMLResponse("<h3>Invalid or expired unsubscribe link.</h3>", status_code=400)

    if not db_auth_manager.is_available():
        return HTMLResponse("<h3>Unsubscribe temporarily unavailable. Please try later.</h3>", status_code=503)

    service_client, _ = await get_shared_supabase_service_role()
    if service_client is None:
        return HTMLResponse("<h3>Unsubscribe temporarily unavailable. Please try later.</h3>", status_code=503)

    email_hash = hashlib.sha256(email.encode("utf-8")).hexdigest()
    now = datetime.now(timezone.utc).isoformat()

    try:
        await service_client.table("suppression_list").upsert(
            {
                "email_hash": email_hash,
                "reason": "user_unsubscribe",
                "source": "unsubscribe_link",
                "created_at": now,
            },
            on_conflict="email_hash",
        ).execute()

        await service_client.table("company_contacts").update(
            {
                "email_status": "unsubscribed",
                "updated_at": now,
            }
        ).eq("email", email).execute()

        return HTMLResponse("<h3>You have been unsubscribed successfully.</h3>", status_code=200)
    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError):
        # TD1-2: Avoid blind exception handling; unsubscribe should fail safely on expected transport/DB errors.
        return HTMLResponse("<h3>We could not process your request right now.</h3>", status_code=500)

