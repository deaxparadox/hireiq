import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request

from employer.models.employer import (
    EmployerOrg,
    EmployerSignupRequest,
    EmployerSignupResponse,
)
from employer.services.org_service import OrgService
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
