import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from employer.models.employer import (
    EmployerOrg,
    EmployerRole,
    EmployerSignupRequest,
    EmployerSignupResponse,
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
    Create an employer account via the backend so app_metadata.role can be set
    using the service role key (not forgeable by clients via user_metadata).

    Flow:
    1. Create Supabase auth user with app_metadata: { role: "employer" }
    2. Create employer_orgs row
    3. Create employer_team_members row (role: "owner")
    4. Sign in to get session token → return to frontend
    """
    from utils.db_auth import get_shared_supabase_service_role
    from config.settings import settings

    db, err = await get_shared_supabase_service_role()
    if err or db is None:
        logger.error("employer_signup: service role client unavailable: %s", err)
        raise HTTPException(status_code=503, detail="Signup service temporarily unavailable")

    # 1. Create Supabase auth user
    try:
        import asyncio
        create_result = await asyncio.to_thread(
            lambda: db.auth.admin.create_user({
                "email": body.email,
                "password": body.password,
                "email_confirm": False,
                "app_metadata": {"role": "employer"},
                "user_metadata": {
                    "org_name": body.org_name,
                    "industry": body.industry,
                    "company_size": body.company_size,
                },
            })
        )
    except Exception as e:
        logger.warning("employer_signup: user creation failed: %s", e)
        msg = str(e).lower()
        if "already registered" in msg or "already exists" in msg or "duplicate" in msg:
            raise HTTPException(status_code=409, detail="An account with this email already exists")
        raise HTTPException(status_code=400, detail="Could not create account. Check your email and password.")

    user_id = create_result.user.id

    # 2 + 3. Create org and add owner
    try:
        org = await OrgService().create_org(
            user_id=user_id,
            name=body.org_name,
            industry=body.industry,
            company_size=body.company_size,
        )
    except Exception as e:
        logger.error("employer_signup: org creation failed for user=%s: %s", user_id[:8], e)
        # Clean up auth user so signup can be retried
        try:
            await asyncio.to_thread(lambda: db.auth.admin.delete_user(user_id))
        except Exception:
            pass
        raise HTTPException(status_code=500, detail="Account created but org setup failed. Please contact support.")

    # 4. Sign in to return a session token
    try:
        import asyncio
        from supabase import create_client
        anon_client = create_client(settings.supabase_url, settings.supabase_key)
        sign_in = await asyncio.to_thread(
            lambda: anon_client.auth.sign_in_with_password({
                "email": body.email,
                "password": body.password,
            })
        )
        access_token = sign_in.session.access_token
    except Exception as e:
        logger.error("employer_signup: sign-in after create failed: %s", e)
        # Account and org exist — user can log in manually
        raise HTTPException(
            status_code=201,
            detail="Account created. Please sign in at /employer/auth/login.",
        )

    logger.info("employer_signup_complete user=%s org=%s", user_id[:8], org.id)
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
    if role is None or (org and role.org_id != org.id):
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
    if role is None or (org and role.org_id != org.id):
        raise HTTPException(status_code=404, detail="Role not found")
    try:
        return await RoleService().patch_role(role_id, body)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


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
