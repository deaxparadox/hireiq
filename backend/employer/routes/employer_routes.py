from fastapi import APIRouter, Depends, Request
from middleware.auth import require_employer, AuthenticatedUser

router = APIRouter(prefix="/api/employer", tags=["employer"])


@router.get("/health")
async def employer_health():
    return {"status": "ok", "context": "employer"}


@router.get("/me")
async def employer_me(user: AuthenticatedUser = Depends(require_employer)):
    meta = user.raw_claims.get("user_metadata", {})
    return {
        "user_id": user.id,
        "email": user.email,
        "org_name": meta.get("org_name"),
        "industry": meta.get("industry"),
        "company_size": meta.get("company_size"),
    }
