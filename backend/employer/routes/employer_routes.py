import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from employer.models.employer import (
    EmployerOrg,
    EmployerRole,
    EmployerSignupRequest,
    EmployerSignupResponse,
    HiringBriefRequest,
    JDGapAnalysis,
    RolePatchRequest,
)
from employer.services.org_service import OrgService
from employer.services.role_service import RoleService
from middleware.auth import require_employer, AuthenticatedUser

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/employer", tags=["employer"])


@router.get("/health")
async def employer_health():
    return {"status": "ok", "context": "employer"}


@router.post("/signup", response_model=EmployerSignupResponse)
async def employer_signup(body: EmployerSignupRequest):
    """
    Create an employer account.

    Flow:
    1. Anon sign_up → creates user AND sends confirmation email (same as candidate flow)
    2. Admin update → sets app_metadata.role = "employer" (requires service role key)
    3. Create employer_orgs + employer_team_members rows
    4. Return without access_token — user must confirm email before logging in
    """
    import asyncio
    from utils.db_auth import get_shared_supabase_service_role
    from config.settings import settings
    from supabase import create_client

    db, err = await get_shared_supabase_service_role()
    if err or db is None:
        logger.error("employer_signup: service role client unavailable: %s", err)
        raise HTTPException(status_code=503, detail="Signup service temporarily unavailable")

    # anon_client is sync SyncClient — asyncio.to_thread is correct
    anon_client = create_client(settings.supabase_url, settings.supabase_key)

    # 1. Create user via anon sign_up — this sends the confirmation email
    try:
        sign_up_result = await asyncio.to_thread(
            lambda: anon_client.auth.sign_up({
                "email": body.email,
                "password": body.password,
                "options": {
                    "data": {
                        "org_name": body.org_name,
                        "industry": body.industry,
                        "company_size": body.company_size,
                    }
                },
            })
        )
    except Exception as e:
        logger.warning("employer_signup: user creation failed: %s", e)
        msg = str(e).lower()
        if "already registered" in msg or "already exists" in msg or "duplicate" in msg:
            raise HTTPException(status_code=409, detail="An account with this email already exists")
        raise HTTPException(status_code=400, detail="Could not create account. Check your email and password.")

    user_id = sign_up_result.user.id

    # 2. Set employer role via admin — app_metadata requires service role key
    # Non-fatal: require_employer dual-checks user_metadata.role as fallback
    try:
        await db.auth.admin.update_user_by_id(user_id, {
            "app_metadata": {"role": "employer"},
        })
    except Exception as e:
        logger.error("employer_signup: app_metadata update failed for user=%s: %s", user_id[:8], e)

    # 3. Domain collision check (skip for generic email providers + force_create)
    GENERIC_DOMAINS = {"gmail.com", "yahoo.com", "hotmail.com", "outlook.com", "icloud.com", "protonmail.com"}
    domain = body.email.split("@")[-1].lower().strip()
    if not body.force_create and domain not in GENERIC_DOMAINS:
        existing = await OrgService().find_org_by_domain(domain)
        if existing:
            # Create join request server-side — identity is from Supabase auth, not client body
            try:
                await db_auth_manager.supabase.table("employer_join_requests").insert({
                    "org_id": existing.id,
                    "requesting_email": body.email,
                    "requesting_user_id": user_id,
                    "status": "pending",
                }).execute()
                # Notify org owner
                owner = await db_auth_manager.supabase \
                    .table("employer_team_members") \
                    .select("user_id") \
                    .eq("org_id", existing.id) \
                    .eq("role", "owner") \
                    .limit(1) \
                    .execute()
                if owner.data:
                    from employer.services.notification_service import create_employer_notification
                    await create_employer_notification(
                        org_id=existing.id,
                        user_id=owner.data[0]["user_id"],
                        notification_type="join_request",
                        role_id=None,
                        role_title=f"{body.email} wants to join {existing.name} on Trajectry",
                    )
            except Exception as _je:
                logger.warning("employer_signup: join_request insert failed: %s", _je)

            access_token = sign_up_result.session.access_token if sign_up_result.session else None
            logger.info("employer_signup_domain_collision user=%s domain=%s existing_org=%s", user_id[:8], domain, existing.id[:8])
            # Return only domain_collision flag — do not expose org name/id to avoid enumeration
            return EmployerSignupResponse(
                access_token=access_token,
                user_id=user_id,
                org_id="",
                domain_collision=True,
            )

    # 4. Create org and add owner
    try:
        org = await OrgService().create_org(
            user_id=user_id,
            name=body.org_name,
            industry=body.industry,
            company_size=body.company_size,
        )
        # Store domain + trigger async company enrichment
        if domain not in GENERIC_DOMAINS:
            try:
                await db.table("employer_orgs").update({"verified_domain": domain}).eq("id", org.id).execute()
            except Exception as _de:
                logger.warning("employer_signup: domain store failed: %s", _de)
            import asyncio
            from employer.services.company_enrichment_service import enrich_org_by_domain
            asyncio.ensure_future(enrich_org_by_domain(org.id, domain))
    except Exception as e:
        logger.error("employer_signup: org creation failed for user=%s: %s", user_id[:8], e)
        try:
            await db.auth.admin.delete_user(user_id)
        except Exception:
            pass
        raise HTTPException(status_code=500, detail="Account created but org setup failed. Please contact support.")

    # If Supabase project has email confirmations disabled, sign_up returns a session
    # immediately (auto-confirmed). Return the token so the frontend can redirect to
    # dashboard. If confirmations are enabled, session is None → frontend shows
    # "Check your email" screen.
    access_token = sign_up_result.session.access_token if sign_up_result.session else None
    logger.info("employer_signup_complete user=%s org=%s confirmed=%s", user_id[:8], org.id, access_token is not None)
    return EmployerSignupResponse(
        access_token=access_token,
        user_id=user_id,
        org_id=org.id,
    )


@router.get("/me")
async def employer_me(user: AuthenticatedUser = Depends(require_employer)):
    org = await OrgService().get_org_for_user(user.id)
    return {
        "user_id": user.id,
        "email": user.email,
        "org": org.model_dump() if org else None,
    }


# ─── Team management (Story 1) ───────────────────────────────────────────────

class InviteTeamMemberRequest(BaseModel):
    email: str
    role: str = "member"


@router.get("/team")
async def get_team(user: AuthenticatedUser = Depends(require_employer)):
    """GET /api/employer/team — list team members."""
    org = await OrgService().get_org_for_user(user.id)
    if org is None:
        raise HTTPException(status_code=400, detail="No org found")
    from utils.db_auth import db_auth_manager
    result = await (
        db_auth_manager.supabase
        .table("employer_team_members")
        .select("id, user_id, email, role, joined_at, invited_by")
        .eq("org_id", org.id)
        .execute()
    )
    return result.data or []


@router.post("/team/invite")
async def invite_team_member(
    body: InviteTeamMemberRequest,
    user: AuthenticatedUser = Depends(require_employer),
):
    """POST /api/employer/team/invite — invite by email, creates pending member row."""
    import secrets
    from datetime import datetime, timezone, timedelta
    from utils.db_auth import db_auth_manager

    org = await OrgService().get_org_for_user(user.id)
    if org is None:
        raise HTTPException(status_code=400, detail="No org found")

    token = secrets.token_urlsafe(32)
    expires = (datetime.now(timezone.utc) + timedelta(days=7)).isoformat()

    result = await (
        db_auth_manager.supabase
        .table("employer_team_members")
        .insert({
            "org_id": org.id,
            "user_id": f"pending-{token[:8]}",
            "email": body.email,
            "role": body.role,
            "invited_by": user.id,
            "invite_token": token,
            "invite_expires_at": expires,
        })
        .execute()
    )
    if not result.data:
        raise HTTPException(status_code=500, detail="Failed to create invite")

    logger.info("TEAM_INVITE org=%s email=%s", org.id[:8], body.email)
    return {"ok": True, "message": f"Invite sent to {body.email}", "invite_token": token}


@router.post("/auth/accept-invite/{token}")
async def accept_invite(token: str, user: AuthenticatedUser = Depends(require_employer)):
    """Accept a team invite — link the authenticated user to the pending invite."""
    from datetime import datetime, timezone
    from utils.db_auth import db_auth_manager

    now = datetime.now(timezone.utc).isoformat()
    result = await (
        db_auth_manager.supabase
        .table("employer_team_members")
        .select("id, invite_expires_at")
        .eq("invite_token", token)
        .limit(1)
        .execute()
    )
    if not result.data:
        raise HTTPException(status_code=404, detail="Invite not found or already used")

    row = result.data[0]
    expires = row.get("invite_expires_at")
    if expires and expires < now:
        raise HTTPException(status_code=410, detail="Invite has expired")

    await (
        db_auth_manager.supabase
        .table("employer_team_members")
        .update({"user_id": user.id, "accepted_at": now, "invite_token": None})
        .eq("id", row["id"])
        .execute()
    )
    return {"ok": True, "message": "You have joined the team"}


@router.get("/org/profile", response_model=EmployerOrg)
async def get_org_profile(user: AuthenticatedUser = Depends(require_employer)):
    """GET /api/employer/org/profile — Story 1 spec endpoint."""
    org = await OrgService().get_org_for_user(user.id)
    if org is None:
        raise HTTPException(status_code=404, detail="Org not found")
    return org


@router.put("/org/profile", response_model=EmployerOrg)
async def update_org_profile(
    body: dict,
    user: AuthenticatedUser = Depends(require_employer),
):
    """PUT /api/employer/org/profile — Story 1 spec endpoint."""
    from utils.db_auth import db_auth_manager
    org = await OrgService().get_org_for_user(user.id)
    if org is None:
        raise HTTPException(status_code=404, detail="Org not found")

    allowed = {"name", "domain", "industry", "company_size", "website",
               "logo_url", "location", "contact_email", "culture_signals"}
    update_data = {k: v for k, v in body.items() if k in allowed}
    if not update_data:
        raise HTTPException(status_code=400, detail="No valid fields to update")

    result = await (
        db_auth_manager.supabase
        .table("employer_orgs")
        .update(update_data)
        .eq("id", org.id)
        .execute()
    )
    if not result.data:
        raise HTTPException(status_code=500, detail="Update failed")

    updated = await OrgService().get_org_for_user(user.id)
    return updated


# ---------------------------------------------------------------------------
# Role endpoints
# ---------------------------------------------------------------------------

class CreateRoleRequest(BaseModel):
    title: str = Field(..., min_length=1)


@router.post("/roles", response_model=EmployerRole)
async def create_role(
    body: CreateRoleRequest,
    user: AuthenticatedUser = Depends(require_employer),
):
    org = await OrgService().get_org_for_user(user.id)
    if org is None:
        raise HTTPException(status_code=400, detail="No org found for this employer account")
    return await RoleService().create_role(org_id=org.id, user_id=user.id, title=body.title)


class CreateRoleFromJDRequest(BaseModel):
    raw_jd: str
    title: Optional[str] = None


@router.post("/roles/from-jd", response_model=EmployerRole)
async def create_role_from_jd(
    body: CreateRoleFromJDRequest,
    user: AuthenticatedUser = Depends(require_employer),
):
    """Story 2: Create a role by pasting an existing JD. Arika parses it in-session."""
    org = await OrgService().get_org_for_user(user.id)
    if org is None:
        raise HTTPException(status_code=400, detail="No org found")
    title = body.title or "New role (from JD)"
    role = await RoleService().create_role(org_id=org.id, user_id=user.id, title=title)
    # Store raw JD so Arika can parse it during intake (HAS_JD branch)
    from utils.db_auth import db_auth_manager
    await (
        db_auth_manager.supabase
        .table("employer_roles")
        .update({"raw_jd": body.raw_jd, "intake_branch": "has_jd"})
        .eq("id", role.id)
        .execute()
    )
    role.raw_jd = body.raw_jd
    return role


@router.post("/roles/clone/{source_role_id}", response_model=EmployerRole)
async def clone_role(
    source_role_id: str,
    user: AuthenticatedUser = Depends(require_employer),
):
    """Story 2: Clone an existing role — Arika asks 'what's different?'."""
    org = await OrgService().get_org_for_user(user.id)
    source = await RoleService().get_role(source_role_id)
    if source is None or (org and source.org_id != org.id):
        raise HTTPException(status_code=404, detail="Source role not found")
    cloned_title = f"{source.title} (copy)"
    new_role = await RoleService().create_role(org_id=org.id, user_id=user.id, title=cloned_title)
    # Copy enriched_jd from source so Arika has context (RETURNING branch)
    if source.enriched_jd:
        from utils.db_auth import db_auth_manager
        await (
            db_auth_manager.supabase
            .table("employer_roles")
            .update({
                "enriched_jd": source.enriched_jd.model_dump(),
                "source_role_id": source_role_id,
                "intake_branch": "returning",
            })
            .eq("id", new_role.id)
            .execute()
        )
    logger.info("ROLE_CLONED source=%s new=%s", source_role_id[:8], new_role.id[:8])
    return new_role


@router.get("/roles", response_model=list[EmployerRole])
async def list_roles(user: AuthenticatedUser = Depends(require_employer)):
    org = await OrgService().get_org_for_user(user.id)
    if org is None:
        return []
    return await RoleService().get_roles_for_org(org.id)


@router.get("/roles/{role_id}", response_model=EmployerRole)
async def get_role(role_id: str, user: AuthenticatedUser = Depends(require_employer)):
    org = await OrgService().get_org_for_user(user.id)
    role = await RoleService().get_role(role_id)
    if role is None or org is None or role.org_id != org.id:
        raise HTTPException(status_code=404, detail="Role not found")
    return role


@router.patch("/roles/{role_id}", response_model=EmployerRole)
async def patch_role(
    role_id: str,
    body: RolePatchRequest,
    user: AuthenticatedUser = Depends(require_employer),
):
    org = await OrgService().get_org_for_user(user.id)
    role = await RoleService().get_role(role_id)
    if role is None or org is None or role.org_id != org.id:
        raise HTTPException(status_code=404, detail="Role not found")
    try:
        return await RoleService().patch_role(role_id, body)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/roles/{role_id}/extract-jd", response_model=EmployerRole)
async def extract_jd_for_role(
    role_id: str,
    user: AuthenticatedUser = Depends(require_employer),
):
    """
    Extract structured EnrichedJD from the role's stored raw_jd via LLM.
    Activates the role if confidence >= 0.7. No voice session required.
    """
    org = await OrgService().get_org_for_user(user.id)
    role = await RoleService().get_role(role_id)
    if role is None or org is None or role.org_id != org.id:
        raise HTTPException(status_code=404, detail="Role not found")
    if not role.raw_jd:
        raise HTTPException(status_code=400, detail="Role has no raw_jd — paste a JD first")

    from employer.services.jd_extraction_service import extract_enriched_jd_from_text
    enriched_jd = await extract_enriched_jd_from_text(role.raw_jd, title=role.title)
    return await RoleService().update_enriched_jd(role_id, enriched_jd)


@router.patch("/roles/{role_id}/brief", response_model=EmployerRole)
async def save_hiring_brief(
    role_id: str,
    body: HiringBriefRequest,
    user: AuthenticatedUser = Depends(require_employer),
):
    """Store pre-role hiring context (reason, type, priority, salary band, urgency note)."""
    from utils.db_auth import db_auth_manager
    org = await OrgService().get_org_for_user(user.id)
    role = await RoleService().get_role(role_id)
    if role is None or org is None or role.org_id != org.id:
        raise HTTPException(status_code=404, detail="Role not found")
    brief = {k: v for k, v in body.model_dump().items() if v is not None}
    await (
        db_auth_manager.supabase
        .table("employer_roles")
        .update({"hiring_brief": brief})
        .eq("id", role_id)
        .execute()
    )
    role.hiring_brief = brief
    return role


# ─── Role lifecycle (Story 15) ────────────────────────────────────────────────

class MarkFilledRequest(BaseModel):
    hired_candidate_hash: Optional[str] = None
    final_salary: Optional[int] = None


class CloseRoleRequest(BaseModel):
    reason: Optional[str] = None


@router.post("/roles/{role_id}/fill", response_model=EmployerRole)
async def mark_role_filled(
    role_id: str,
    body: MarkFilledRequest,
    user: AuthenticatedUser = Depends(require_employer),
):
    """Mark a role as filled — optionally capture which candidate and final salary."""
    org = await OrgService().get_org_for_user(user.id)
    role = await RoleService().get_role(role_id)
    if role is None or org is None or role.org_id != org.id:
        raise HTTPException(status_code=404, detail="Role not found")

    from utils.db_auth import db_auth_manager
    from datetime import datetime, timezone
    update: dict = {"status": "filled", "updated_at": datetime.now(timezone.utc).isoformat()}
    if body.hired_candidate_hash:
        update["metadata"] = {"hired_candidate_hash": body.hired_candidate_hash,
                              "final_salary": body.final_salary}

    result = await (
        db_auth_manager.supabase
        .table("employer_roles")
        .update(update)
        .eq("id", role_id)
        .execute()
    )
    if not result.data:
        raise HTTPException(status_code=500, detail="Failed to mark role as filled")
    logger.info("ROLE_FILLED role=%s org=%s", role_id[:8], org.id[:8] if org else "")
    return await RoleService().get_role(role_id)


@router.post("/roles/{role_id}/close", response_model=EmployerRole)
async def close_role(
    role_id: str,
    body: CloseRoleRequest,
    user: AuthenticatedUser = Depends(require_employer),
):
    """Close a role without a hire — capture reason."""
    org = await OrgService().get_org_for_user(user.id)
    role = await RoleService().get_role(role_id)
    if role is None or org is None or role.org_id != org.id:
        raise HTTPException(status_code=404, detail="Role not found")

    from utils.db_auth import db_auth_manager
    from datetime import datetime, timezone
    update: dict = {"status": "closed", "updated_at": datetime.now(timezone.utc).isoformat()}
    if body.reason:
        update["metadata"] = {"close_reason": body.reason}

    result = await (
        db_auth_manager.supabase
        .table("employer_roles")
        .update(update)
        .eq("id", role_id)
        .execute()
    )
    if not result.data:
        raise HTTPException(status_code=500, detail="Failed to close role")
    logger.info("ROLE_CLOSED role=%s org=%s reason=%s", role_id[:8],
                org.id[:8] if org else "", body.reason or "")
    return await RoleService().get_role(role_id)


# ---------------------------------------------------------------------------
# Notification preferences (Story 16 / U3)
# ---------------------------------------------------------------------------

_NOTIF_EVENT_TYPES = frozenset({
    "candidate_accepted",
    "candidate_declined",
    "pipeline_stale",
    "role_matches_ready",
})

_DEFAULT_PREFS = {"email": True, "in_app": True}


class NotifPrefUpdate(BaseModel):
    email: Optional[bool] = None
    in_app: Optional[bool] = None


@router.get("/notification-preferences")
async def get_notification_preferences(
    user: AuthenticatedUser = Depends(require_employer),
):
    """Return this user's per-event notification preferences. Missing rows default to all-on."""
    org = await OrgService().get_org_for_user(user.id)
    if org is None:
        raise HTTPException(status_code=400, detail="No org found")

    from utils.db_auth import db_auth_manager
    result = await (
        db_auth_manager.supabase
        .table("employer_notification_preferences")
        .select("event_type, email_enabled, in_app_enabled")
        .eq("user_id", user.id)
        .execute()
    )
    stored = {row["event_type"]: row for row in (result.data or [])}

    return {
        event: {
            "email": stored[event]["email_enabled"] if event in stored else True,
            "in_app": stored[event]["in_app_enabled"] if event in stored else True,
        }
        for event in sorted(_NOTIF_EVENT_TYPES)
    }


@router.patch("/notification-preferences")
async def update_notification_preferences(
    body: dict,
    user: AuthenticatedUser = Depends(require_employer),
):
    """Upsert per-event notification preferences. Body: {event_type: {email?, in_app?}}."""
    org = await OrgService().get_org_for_user(user.id)
    if org is None:
        raise HTTPException(status_code=400, detail="No org found")

    from utils.db_auth import db_auth_manager
    from datetime import datetime, timezone

    now = datetime.now(timezone.utc).isoformat()
    rows = []
    for event_type, prefs in body.items():
        if event_type not in _NOTIF_EVENT_TYPES:
            continue
        if not isinstance(prefs, dict):
            continue
        row: dict = {
            "org_id": org.id,
            "user_id": user.id,
            "event_type": event_type,
            "updated_at": now,
        }
        if "email" in prefs:
            row["email_enabled"] = bool(prefs["email"])
        if "in_app" in prefs:
            row["in_app_enabled"] = bool(prefs["in_app"])
        rows.append(row)

    if rows:
        await (
            db_auth_manager.supabase
            .table("employer_notification_preferences")
            .upsert(rows, on_conflict="user_id,event_type")
            .execute()
        )

    return {"ok": True, "updated": len(rows)}


# ---------------------------------------------------------------------------
# LiveKit token endpoint (employer-specific, no budget gate — ISSUE-04)
# ---------------------------------------------------------------------------

class EmployerLiveKitTokenRequest(BaseModel):
    role_id: str


class EmployerLiveKitTokenResponse(BaseModel):
    token: str
    room: str


@router.post("/livekit/token", response_model=EmployerLiveKitTokenResponse)
async def employer_livekit_token(
    body: EmployerLiveKitTokenRequest,
    user: AuthenticatedUser = Depends(require_employer),
):
    from datetime import timedelta
    from config.settings import settings
    try:
        from livekit import api
    except ImportError:
        raise HTTPException(status_code=503, detail="LiveKit not configured")

    if not settings.LIVEKIT_API_KEY or not settings.LIVEKIT_API_SECRET:
        raise HTTPException(status_code=503, detail="LiveKit credentials not configured")

    org = await OrgService().get_org_for_user(user.id)
    if org is None:
        raise HTTPException(status_code=400, detail="No org found for this employer account")

    role = await RoleService().get_role(body.role_id)
    if role is None or role.org_id != org.id:
        raise HTTPException(status_code=404, detail="Role not found")

    room_name = f"employer-{org.id}-{body.role_id}"

    # Explicitly dispatch the Arika agent to this room so it joins when the
    # employer connects. Without this, LiveKit never knows to send Arika.
    try:
        from livekit.api import LiveKitAPI, CreateAgentDispatchRequest
        async with LiveKitAPI(
            url=settings.LIVEKIT_URL,
            api_key=settings.LIVEKIT_API_KEY,
            api_secret=settings.LIVEKIT_API_SECRET,
        ) as lk:
            await lk.agent_dispatch.create_dispatch(
                CreateAgentDispatchRequest(
                    agent_name="arika",
                    room=room_name,
                )
            )
        logger.info("employer_livekit_token: arika dispatched to room=%s", room_name)
    except Exception as e:
        # Log but don't block token issuance — agent may already be in room
        logger.warning("employer_livekit_token: dispatch failed room=%s: %s", room_name, e)

    token = (
        api.AccessToken(settings.LIVEKIT_API_KEY, settings.LIVEKIT_API_SECRET)
        .with_identity(user.id)
        .with_name(user.email or user.id)
        .with_ttl(timedelta(minutes=30))
        .with_grants(
            api.VideoGrants(
                room_join=True,
                room=room_name,
                can_publish=True,
                can_subscribe=True,
                can_update_own_metadata=False,
                can_publish_data=False,
            )
        )
        .to_jwt()
    )
    logger.info("employer_livekit_token issued user=%s role=%s room=%s", user.id[:8], body.role_id, room_name)
    return EmployerLiveKitTokenResponse(token=token, room=room_name)


# ─── Admin: Employer Verification (Story 1-A) ─────────────────────────────────
# Internal endpoint — manually clear or flag employer orgs.
# No automated verification in MVP; first 3 employers are cleared manually.

admin_router = APIRouter(prefix="/api/admin/employer", tags=["admin"])


def _require_admin_key(request: Request) -> None:
    """Guard all admin endpoints with X-Admin-Key header."""
    from config.settings import settings
    key = settings.admin_secret_key
    if not key:
        raise HTTPException(status_code=503, detail="Admin endpoints not configured")
    if request.headers.get("X-Admin-Key") != key:
        raise HTTPException(status_code=403, detail="Invalid admin key")


class AdminCreateEmployerRequest(BaseModel):
    email: str
    password: str
    org_name: str
    industry: str
    company_size: str


class AdminCreateEmployerResponse(BaseModel):
    user_id: str
    org_id: str
    email: str
    verification_status: str


@admin_router.post("/create", response_model=AdminCreateEmployerResponse)
async def admin_create_employer(body: AdminCreateEmployerRequest, request: Request):
    """
    Create a pre-verified employer account without email confirmation.
    Used for manual onboarding of the first employers.
    Requires X-Admin-Key header.
    """
    _require_admin_key(request)

    from utils.db_auth import get_shared_supabase_service_role

    db, err = await get_shared_supabase_service_role()
    if err or db is None:
        raise HTTPException(status_code=503, detail="DB unavailable")

    # 1. Create user via admin API — bypasses email confirmation
    try:
        user_result = await db.auth.admin.create_user({
            "email": body.email,
            "password": body.password,
            "email_confirm": True,
            "app_metadata": {"role": "employer"},
        })
        user_id = user_result.user.id
    except Exception as e:
        msg = str(e).lower()
        if "already" in msg or "duplicate" in msg:
            raise HTTPException(status_code=409, detail="Email already registered")
        logger.error("admin_create_employer: user creation failed: %s", e)
        raise HTTPException(status_code=500, detail="Failed to create user")

    # 2. Create org + team member atomically (SPEC-118 RPC)
    try:
        org = await OrgService().create_org(
            user_id=user_id,
            name=body.org_name,
            industry=body.industry,
            company_size=body.company_size,
        )
    except Exception as e:
        logger.error("admin_create_employer: org creation failed user=%s: %s", user_id[:8], e)
        try:
            await db.auth.admin.delete_user(user_id)
        except Exception:
            pass
        raise HTTPException(status_code=500, detail="Org creation failed")

    # 3. Set verification_status = verified immediately
    try:
        await (
            db.table("employer_orgs")
            .update({"verification_status": "verified"})
            .eq("id", org.id)
            .execute()
        )
    except Exception as e:
        logger.warning("admin_create_employer: verification update failed org=%s: %s", org.id, e)

    logger.info(
        "ADMIN_EMPLOYER_CREATED user=%s org=%s email=%s",
        user_id[:8], org.id[:8], body.email,
    )
    return AdminCreateEmployerResponse(
        user_id=user_id,
        org_id=org.id,
        email=body.email,
        verification_status="verified",
    )


class VerifyOrgRequest(BaseModel):
    status: str = Field(..., description="verified | flagged | pending_review")
    note: Optional[str] = None


class VerifyOrgResponse(BaseModel):
    org_id: str
    verification_status: str
    updated: bool


@admin_router.post("/verify/{org_id}", response_model=VerifyOrgResponse)
async def verify_employer_org(
    org_id: str,
    body: VerifyOrgRequest,
    request: Request,
):
    """
    Manually set verification_status on an employer org.
    Requires X-Admin-Key header.
    """
    _require_admin_key(request)
    allowed = ("verified", "flagged", "pending_review")
    if body.status not in allowed:
        raise HTTPException(
            status_code=400,
            detail=f"status must be one of: {', '.join(allowed)}",
        )

    try:
        from utils.db_auth import db_auth_manager
        if not db_auth_manager.is_available():
            raise HTTPException(status_code=503, detail="DB unavailable")

        result = await (
            db_auth_manager.supabase
            .table("employer_orgs")
            .update({"verification_status": body.status})
            .eq("id", org_id)
            .execute()
        )
        if not result.data:
            raise HTTPException(status_code=404, detail="Org not found")

        logger.info(
            "EMPLOYER_VERIFY org=%s status=%s note=%s",
            org_id[:8], body.status, body.note or "",
        )

        # Send verification email to org owner when status becomes "verified"
        if body.status == "verified":
            try:
                owner = await (
                    db_auth_manager.supabase
                    .table("employer_team_members")
                    .select("user_id")
                    .eq("org_id", org_id)
                    .eq("role", "owner")
                    .limit(1)
                    .execute()
                )
                if owner.data:
                    owner_uid = owner.data[0]["user_id"]
                    user_row = await db_auth_manager.supabase.auth.admin.get_user_by_id(owner_uid)
                    owner_email = user_row.user.email if user_row and user_row.user else None
                    if owner_email:
                        import resend as resend_client
                        from config.settings import settings
                        resend_client.api_key = settings.resend_api_key
                        resend_client.Emails.send({
                            "from": "Trajectry <noreply@trajectry.com>",
                            "to": [owner_email],
                            "subject": "Your Trajectry account is verified",
                            "html": (
                                "<p>Hi,</p>"
                                "<p>Great news — your Trajectry employer account has been verified.</p>"
                                "<p>You can now view matched candidates for your roles. "
                                "<a href='https://amkira.sbs/employer/candidates'>View candidates →</a></p>"
                                "<p>The Trajectry team</p>"
                            ),
                        })
                        logger.info("EMPLOYER_VERIFY_EMAIL_SENT org=%s email=%s", org_id[:8], owner_email[:12])
            except Exception as email_err:
                logger.warning("EMPLOYER_VERIFY_EMAIL_FAILED org=%s: %s", org_id[:8], email_err)

        return VerifyOrgResponse(
            org_id=org_id,
            verification_status=body.status,
            updated=True,
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error("EMPLOYER_VERIFY_ERROR org=%s: %s", org_id[:8], e)
        raise HTTPException(status_code=500, detail="Verification update failed")


class SeedPoolResponse(BaseModel):
    org_id: str
    candidates_seeded: int


@admin_router.post("/seed-pool/{org_id}", response_model=SeedPoolResponse)
async def admin_seed_candidate_pool(org_id: str, request: Request):
    """
    Seed candidate_hash_lookup for all existing candidates against an org.
    Run this before seeding matches so the first employer sees candidates.
    Requires X-Admin-Key header.
    """
    _require_admin_key(request)

    from employer.services.anonymization_service import _make_candidate_hash
    from utils.db_auth import db_auth_manager

    db = db_auth_manager.supabase
    total = 0
    _BATCH = 500
    offset = 0

    while True:
        result = await (
            db.table("user_profiles")
            .select("user_id")
            .range(offset, offset + _BATCH - 1)
            .execute()
        )
        rows = result.data or []
        if not rows:
            break

        lookup_rows = [
            {
                "candidate_hash": _make_candidate_hash(r["user_id"], org_id),
                "org_id": org_id,
                "user_id": r["user_id"],
            }
            for r in rows
        ]
        await (
            db.table("candidate_hash_lookup")
            .upsert(lookup_rows, on_conflict="candidate_hash,org_id")
            .execute()
        )
        total += len(rows)
        if len(rows) < _BATCH:
            break
        offset += _BATCH

    logger.info("ADMIN_SEED_POOL org=%s seeded=%d", org_id[:8], total)
    return SeedPoolResponse(org_id=org_id, candidates_seeded=total)


class SeedMatchesResponse(BaseModel):
    role_id: str
    candidates_matched: int
    cached: bool


@admin_router.post("/seed-matches/{role_id}", response_model=SeedMatchesResponse)
async def admin_seed_role_matches(role_id: str, request: Request):
    """
    Run offline reverse matching for a role and persist to discovery_cache.
    Run after seed-pool. First employer sees candidates on first page load.
    Requires X-Admin-Key header.
    """
    _require_admin_key(request)

    from employer.services.reverse_matching_service import get_reverse_matching_service
    from employer.services.candidate_brief_service import get_candidate_brief_service
    from employer.services.role_service import RoleService
    from employer.services.anonymization_service import anonymize_profile, _make_candidate_hash
    from employer.models.employer import AnonymizedCandidate, CandidateCardData, CandidateBrief
    from utils.db_auth import db_auth_manager
    import asyncio

    db = db_auth_manager.supabase

    role = await RoleService().get_role(role_id)
    if role is None:
        raise HTTPException(status_code=404, detail="Role not found")
    if role.enriched_jd is None:
        raise HTTPException(status_code=400, detail="Role has no enriched JD — complete Arika intake first")

    org_id = role.org_id
    enriched_jd = role.enriched_jd.model_dump()

    try:
        matching_svc = await get_reverse_matching_service()
    except RuntimeError as e:
        raise HTTPException(status_code=503, detail=f"Matching service unavailable: {e}")

    match_results = await matching_svc.score_candidates_for_role(
        role_id=role_id,
        org_id=org_id,
        enriched_jd=enriched_jd,
        limit=20,
        exclude_hashes=[],
        skip_verification=True,  # admin seeding bypasses verification gate
    )

    if not match_results:
        return SeedMatchesResponse(role_id=role_id, candidates_matched=0, cached=False)

    # Fetch profiles for anonymization
    user_ids = [r.user_id for r in match_results]
    profile_map: dict = {}
    _BATCH = 100
    for i in range(0, len(user_ids), _BATCH):
        chunk = user_ids[i:i + _BATCH]
        rows = await db.table("user_profiles").select("*").in_("user_id", chunk).execute()
        for row in (rows.data or []):
            profile_map[row["user_id"]] = row

    anon_map: dict = {}
    for result in match_results:
        profile = profile_map.get(result.user_id)
        if not profile:
            continue
        try:
            anon = anonymize_profile(profile, org_id)
            anon_map[result.candidate_hash] = anon.model_dump()
        except Exception:
            pass

    brief_svc = get_candidate_brief_service()
    briefs = await brief_svc.generate_briefs_bulk(
        enriched_jd=enriched_jd,
        match_results=match_results,
        anonymized_candidates=anon_map,
        role_id=role_id,
    )
    brief_by_hash = {b.candidate_hash: b for b in briefs}

    cards = []
    for result in match_results:
        if result.candidate_hash not in anon_map:
            continue
        anon = AnonymizedCandidate(**anon_map[result.candidate_hash])
        brief = brief_by_hash.get(result.candidate_hash, CandidateBrief(
            candidate_hash=result.candidate_hash, role_id=role_id, why_relevant="", match_score=result.score,
        ))
        cards.append(CandidateCardData(candidate=anon, brief=brief, score=result.score))

    from employer.routes.discovery_routes import DiscoverySearchResponse
    response = DiscoverySearchResponse(role_id=role_id, candidates=cards, total_pool=len(cards))
    cache_data = response.model_dump()
    cache_data["score_components"] = {
        r.candidate_hash: {
            "skill_match": r.skill_match, "experience_fit": r.experience_fit,
            "location_match": r.location_match, "assessment_strength": r.assessment_strength,
            "freshness": r.freshness,
        }
        for r in match_results
    }

    try:
        await db.table("employer_roles").update({
            "discovery_cache": cache_data,
            "discovery_cache_at": "now()",
        }).eq("id", role_id).execute()
        cached = True
    except Exception as ce:
        logger.warning("admin_seed_matches: cache persist failed role=%s: %s", role_id[:8], ce)
        cached = False

    logger.info("ADMIN_SEED_MATCHES role=%s matched=%d cached=%s", role_id[:8], len(cards), cached)
    return SeedMatchesResponse(role_id=role_id, candidates_matched=len(cards), cached=cached)


@router.get("/roles/{role_id}/gap-analysis", response_model=JDGapAnalysis)
async def get_jd_gap_analysis(
    role_id: str,
    user: AuthenticatedUser = Depends(require_employer),
):
    """
    S3-01/02: Analyze a role's raw JD for missing fields and concerns.
    Returns structured gap analysis — missing salary, remote policy, unrealistic requirements, etc.
    Requires enriched_jd to exist (role must have been created via paste-JD or Arika intake).
    Response < 5 seconds.
    """
    org = await OrgService().get_org_for_user(user.id)
    if org is None:
        raise HTTPException(status_code=400, detail="No org found")

    role = await RoleService().get_role(role_id)
    if role is None or role.org_id != org.id:
        raise HTTPException(status_code=404, detail="Role not found")

    try:
        analysis = await RoleService().analyze_jd_gaps(role_id)
        return analysis
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error("gap_analysis failed role=%s: %s", role_id[:8], e)
        raise HTTPException(status_code=500, detail="Gap analysis failed")
