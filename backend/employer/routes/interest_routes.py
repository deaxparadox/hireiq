"""
E-MVP-2 Interest routes — Story 11.

POST /api/employer/interest/express       Employer expresses interest in candidate
GET  /api/candidate/interest/{id}         Candidate views interest (no login required)
POST /api/candidate/interest/{id}/respond Candidate consents or declines
"""

import logging
import secrets
from typing import Optional

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field
from config.settings import settings

from employer.services.anonymization_service import _make_candidate_hash
from employer.services.org_service import OrgService
from employer.services.role_service import RoleService
from middleware.auth import AuthenticatedUser, require_employer
from utils.db_auth import db_auth_manager
from fastapi import Depends

logger = logging.getLogger(__name__)

router = APIRouter(tags=["employer-interest"])

# Anti-spam: max interests per org per day
_MAX_INTERESTS_PER_DAY = 10

DECLINE_REASONS = {
    "compensation_mismatch",
    "not_interested_role_type",
    "not_actively_looking",
    "location_doesnt_work",
    "prefer_not_to_say",
}


# ── Request / response models ─────────────────────────────────────────────────

class ExpressInterestRequest(BaseModel):
    role_id: str
    candidate_hash: str


class ExpressInterestResponse(BaseModel):
    interest_id: str
    status: str
    message: str


class RespondToInterestRequest(BaseModel):
    response: str = Field(..., pattern="^(consented|declined)$")
    decline_reason: Optional[str] = None


# ── Helpers ───────────────────────────────────────────────────────────────────

def _generate_consent_token() -> str:
    return secrets.token_urlsafe(32)


async def _check_daily_limit(db, org_id: str) -> bool:
    """Return True if org is under the daily interest limit."""
    try:
        from datetime import datetime, timezone, timedelta
        today_start = datetime.now(timezone.utc).replace(
            hour=0, minute=0, second=0, microsecond=0
        ).isoformat()
        result = await (
            db.table("employer_interests")
            .select("id", count="exact")
            .eq("org_id", org_id)
            .gte("expressed_at", today_start)
            .limit(1)
            .execute()
        )
        count = result.count or 0
        return count < _MAX_INTERESTS_PER_DAY
    except Exception as e:
        logger.warning("_check_daily_limit failed: %s", e)
        return True  # fail open — don't block on counter error


async def _send_candidate_notification(
    interest_id: str,
    consent_token: str,
    candidate_email: str,
    candidate_name: str,
    role_title: str,
    org_name: str,
    base_url: str,
) -> bool:
    """Send Resend email to candidate with consent link. Returns success bool."""
    consent_url = f"{base_url}/interest/{interest_id}?token={consent_token}"

    subject = f"A company is interested in you for a {role_title} role"
    body_html = f"""
<div style="font-family: sans-serif; max-width: 600px; margin: 0 auto; padding: 24px;">
  <h2 style="color: #111; font-size: 20px; margin-bottom: 8px;">
    You have a new opportunity
  </h2>
  <p style="color: #444; font-size: 15px; line-height: 1.6;">
    A verified company on Trajectry has reviewed your anonymised profile and
    would like to introduce themselves for a <strong>{role_title}</strong> role.
  </p>
  <p style="color: #444; font-size: 15px; line-height: 1.6;">
    No personal details were shared. You decide whether to connect.
  </p>
  <div style="margin: 32px 0;">
    <a href="{consent_url}"
       style="background: #2589C9; color: white; text-decoration: none;
              padding: 12px 24px; border-radius: 6px; font-size: 15px; font-weight: 600;">
      View opportunity &rarr;
    </a>
  </div>
  <p style="color: #888; font-size: 13px;">
    This link expires in 7 days. If you did not expect this, you can safely ignore it.
  </p>
</div>
"""
    try:
        from services.email.email_service import EmailService
        svc = EmailService()
        result = await svc.send_email(
            user_id="system",
            user_name="Trajectry",
            user_email="noreply@trajectry.com",
            to_email=candidate_email,
            subject=subject,
            body_html=body_html,
        )
        return result.success
    except Exception as e:
        logger.error("_send_candidate_notification failed: %s", e)
        return False


# ── Endpoints ─────────────────────────────────────────────────────────────────

@router.post("/api/employer/interest/express", response_model=ExpressInterestResponse)
async def express_interest(
    body: ExpressInterestRequest,
    request: Request,
    user: AuthenticatedUser = Depends(require_employer),
):
    """
    Employer expresses interest in an anonymised candidate.

    Creates employer_interests row, sends consent email to candidate,
    sets status to candidate_notified.
    Anti-spam: max 10 interests per org per day.
    """
    db = db_auth_manager.supabase

    org = await OrgService().get_org_for_user(user.id)
    if org is None:
        raise HTTPException(status_code=400, detail="No org found")

    if org.verification_status != "verified":
        raise HTTPException(
            status_code=403,
            detail="Account verification required before expressing interest in candidates.",
        )

    role = await RoleService().get_role(body.role_id)
    if role is None or role.org_id != org.id:
        raise HTTPException(status_code=404, detail="Role not found")

    # Anti-spam check
    if not await _check_daily_limit(db, org.id):
        raise HTTPException(
            status_code=429,
            detail=f"Daily interest limit reached ({_MAX_INTERESTS_PER_DAY}/day). Try again tomorrow.",
        )

    # O(1) lookup via candidate_hash_lookup (populated by discovery_search)
    candidate_user_id: Optional[str] = None
    candidate_email: Optional[str] = None
    try:
        lookup = await (
            db_auth_manager.supabase
            .table("candidate_hash_lookup")
            .select("user_id")
            .eq("candidate_hash", body.candidate_hash)
            .eq("org_id", org.id)
            .limit(1)
            .execute()
        )
        if lookup.data:
            candidate_user_id = lookup.data[0]["user_id"]
            email_row = await (
                db_auth_manager.supabase
                .table("user_profiles")
                .select("resume_email")
                .eq("user_id", candidate_user_id)
                .limit(1)
                .execute()
            )
            if email_row.data:
                candidate_email = email_row.data[0].get("resume_email")
    except Exception as _le:
        logger.warning("express_interest: hash lookup failed: %s", _le)

    if not candidate_user_id:
        raise HTTPException(status_code=404, detail="Candidate not found")

    # Check for duplicate interest
    existing = await (
        db.table("employer_interests")
        .select("id, status")
        .eq("org_id", org.id)
        .eq("role_id", body.role_id)
        .eq("candidate_hash", body.candidate_hash)
        .limit(1)
        .execute()
    )
    if existing.data:
        row = existing.data[0]
        return ExpressInterestResponse(
            interest_id=row["id"],
            status=row["status"],
            message="Interest already expressed for this candidate.",
        )

    # Create interest row
    from datetime import datetime, timezone
    consent_token = _generate_consent_token()
    now = datetime.now(timezone.utc).isoformat()

    insert_result = await (
        db.table("employer_interests")
        .insert({
            "org_id": org.id,
            "role_id": body.role_id,
            "candidate_hash": body.candidate_hash,
            # candidate_id intentionally omitted — raw user_id must not be stored
            # in employer-accessible tables (BUG-09). candidate_hash is the identifier.
            "status": "interested",
            "expressed_at": now,
            "consent_token": consent_token,
        })
        .execute()
    )
    if not insert_result.data:
        raise HTTPException(status_code=500, detail="Failed to create interest record")

    interest_id = insert_result.data[0]["id"]

    # S2-08: Record first_interest_at on the role for time-to-first-intro tracking
    try:
        await (
            db_auth_manager.supabase
            .table("employer_roles")
            .update({"first_interest_at": now})
            .eq("id", body.role_id)
            .is_("first_interest_at", "null")
            .execute()
        )
    except Exception:
        pass  # best-effort timestamp — never block the main flow

    # Send notification email if we have candidate email
    email_sent = False
    if candidate_email:
        base_url = settings.FRONTEND_URL.rstrip("/")
        email_sent = await _send_candidate_notification(
            interest_id=interest_id,
            consent_token=consent_token,
            candidate_email=candidate_email,
            candidate_name="there",
            role_title=role.title,
            org_name=org.name,
            base_url=base_url,
        )

    # Update status
    final_status = "candidate_notified" if email_sent else "interested"
    if email_sent:
        await (
            db.table("employer_interests")
            .update({"status": "candidate_notified", "notified_at": now})
            .eq("id", interest_id)
            .execute()
        )

    logger.info(
        "INTEREST_EXPRESSED org=%s role=%s hash=%s email_sent=%s",
        org.id[:8], body.role_id[:8], body.candidate_hash[:12], email_sent,
    )

    return ExpressInterestResponse(
        interest_id=interest_id,
        status=final_status,
        message=(
            "Interest expressed and candidate notified by email."
            if email_sent else
            "Interest expressed. Candidate will be notified when contact details are available."
        ),
    )


@router.get("/api/candidate/interest/{interest_id}")
async def get_interest(interest_id: str, token: str = ""):
    """
    Candidate views interest details. No login required — token auth.
    Returns role title, company name, match reasons (anonymous).
    """
    db = db_auth_manager.supabase

    result = await (
        db.table("employer_interests")
        .select("id, role_id, org_id, status, consent_token, candidate_hash")
        .eq("id", interest_id)
        .limit(1)
        .execute()
    )
    if not result.data:
        raise HTTPException(status_code=404, detail="Interest not found")

    row = result.data[0]

    # Validate consent token
    if not token or token != row.get("consent_token"):
        raise HTTPException(status_code=403, detail="Invalid or missing token")

    if row["status"] in ("consented", "declined"):
        return {"id": interest_id, "status": row["status"], "already_responded": True}

    # Fetch role details (title only — no org details revealed unless consented)
    role_result = await (
        db.table("employer_roles")
        .select("title, enriched_jd")
        .eq("id", row["role_id"])
        .limit(1)
        .execute()
    )
    role_title = ""
    role_location = ""
    role_work_mode = ""
    if role_result.data:
        role_row = role_result.data[0]
        role_title = role_row.get("title", "")
        jd = role_row.get("enriched_jd") or {}
        if isinstance(jd, dict):
            role_location = jd.get("location", "")
            role_work_mode = jd.get("remote_policy", "")

    return {
        "id": interest_id,
        "status": row["status"],
        "role_title": role_title,
        "role_location": role_location,
        "role_work_mode": role_work_mode,
        "already_responded": False,
    }


@router.post("/api/candidate/interest/{interest_id}/respond")
async def respond_to_interest(
    interest_id: str,
    body: RespondToInterestRequest,
    token: str = "",
):
    """
    Candidate responds to interest — consented or declined.
    Token auth, no login required.
    Consent reveals PII to employer. Decline stores optional reason.
    """
    from datetime import datetime, timezone

    db = db_auth_manager.supabase

    result = await (
        db.table("employer_interests")
        .select("id, status, consent_token, candidate_id, org_id, role_id")
        .eq("id", interest_id)
        .limit(1)
        .execute()
    )
    if not result.data:
        raise HTTPException(status_code=404, detail="Interest not found")

    row = result.data[0]

    if not token or token != row.get("consent_token"):
        raise HTTPException(status_code=403, detail="Invalid or missing token")

    if row["status"] in ("consented", "declined"):
        raise HTTPException(status_code=409, detail="Already responded")

    if body.response == "declined" and body.decline_reason:
        if body.decline_reason not in DECLINE_REASONS:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid decline_reason. Must be one of: {', '.join(sorted(DECLINE_REASONS))}",
            )

    now = datetime.now(timezone.utc).isoformat()
    update: dict = {"status": body.response}

    if body.response == "consented":
        update["consented_at"] = now
    else:
        update["declined_at"] = now
        if body.decline_reason:
            update["decline_reason"] = body.decline_reason

    await (
        db.table("employer_interests")
        .update(update)
        .eq("id", interest_id)
        .execute()
    )

    logger.info(
        "INTEREST_RESPONSE interest=%s response=%s reason=%s",
        interest_id[:8], body.response, body.decline_reason or "",
    )

    org_id = row.get("org_id", "")
    role_id = row.get("role_id", "")
    candidate_hash = row.get("candidate_hash", "")

    # When consented: auto-add candidate to pipeline as CANDIDATE_ACCEPTED
    if body.response == "consented" and candidate_hash:
        try:
            await (
                db.table("employer_pipeline")
                .upsert(
                    {
                        "org_id": org_id,
                        "role_id": role_id,
                        "candidate_hash": candidate_hash,
                        "stage": "CANDIDATE_ACCEPTED",
                        "moved_at": now,
                    },
                    on_conflict="org_id,role_id,candidate_hash",
                )
                .execute()
            )
            logger.info(
                "INTEREST_RESPONSE: candidate added to pipeline interest=%s",
                interest_id[:8],
            )
        except Exception as pipeline_err:
            logger.warning("INTEREST_RESPONSE: pipeline upsert failed: %s", pipeline_err)

    # Notify the employer who expressed interest
    try:
        from employer.services.notification_service import create_employer_notification

        # Fetch actual role title for the notification
        role_row = await (
            db.table("employer_roles").select("title").eq("id", role_id).limit(1).execute()
        )
        role_title = role_row.data[0]["title"] if role_row.data else "your role"

        members = await (
            db.table("employer_team_members")
            .select("user_id")
            .eq("org_id", org_id)
            .limit(5)
            .execute()
        )
        notif_type = "candidate_accepted" if body.response == "consented" else "candidate_declined"

        # S2-05: On consent, reveal candidate identity (name, email, phone, LinkedIn)
        candidate_name: Optional[str] = None
        pii_reveal: str = ""
        if body.response == "consented" and candidate_hash:
            try:
                id_row = await (
                    db.table("candidate_hash_lookup")
                    .select("user_id")
                    .eq("candidate_hash", candidate_hash)
                    .eq("org_id", org_id)
                    .limit(1)
                    .execute()
                )
                if id_row.data:
                    uid = id_row.data[0]["user_id"]
                    profile_row = await (
                        db.table("user_profiles")
                        .select("resume_full_name, resume_email, phone, linkedin_url")
                        .eq("user_id", uid)
                        .limit(1)
                        .execute()
                    )
                    if profile_row.data:
                        p = profile_row.data[0]
                        candidate_name = p.get("resume_full_name")
                        pii_parts = []
                        if p.get("resume_email"):
                            pii_parts.append(f"Email: {p['resume_email']}")
                        if p.get("phone"):
                            pii_parts.append(f"Phone: {p['phone']}")
                        if p.get("linkedin_url"):
                            pii_parts.append(f"LinkedIn: {p['linkedin_url']}")
                        pii_reveal = " | ".join(pii_parts)
            except Exception as _pe:
                logger.warning("INTEREST_RESPONSE: PII reveal lookup failed: %s", _pe)

        for m in (members.data or []):
            await create_employer_notification(
                org_id=org_id,
                user_id=m["user_id"],
                notification_type=notif_type,
                role_id=role_id,
                role_title=role_title,
                candidate_name=candidate_name or "A candidate",
                pii_reveal=pii_reveal,
            )
    except Exception as notif_err:
        logger.warning("INTEREST_RESPONSE: notification failed: %s", notif_err)

    return {
        "ok": True,
        "response": body.response,
        "message": (
            "Great! The company will be in touch." if body.response == "consented"
            else "No problem — your choice has been recorded."
        ),
    }
