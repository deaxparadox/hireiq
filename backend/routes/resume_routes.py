# backend/routes/resume_routes.py
"""Sprint 3 Story 15: GDPR-safe resume upload + merge-after-review."""

import logging
from typing import Annotated, Any, Dict, Optional

from fastapi import APIRouter, File, HTTPException, Request, Response, UploadFile
from pydantic import BaseModel, Field

from middleware.auth import get_current_user
from middleware.rate_limit import limiter
from services.resume_parser import (
    ALLOWED_EXTENSIONS,
    MAX_FILE_SIZE_BYTES,
    extract_text_from_docx,
    extract_text_from_pdf,
    parse_resume_with_gemini,
)
from utils.cv_pii import detect_pii, extract_contact_pii, redact_pii
from utils.db_auth import apply_resume_merge_and_save, is_database_available, get_user_profile

logger = logging.getLogger(__name__)

router = APIRouter(tags=["user"])


class ApplyResumeMergeBody(BaseModel):
    candidate_profile: Dict[str, Any] = Field(default_factory=dict)
    raw_cv_text: str = Field(default="", description="Raw extracted CV text for cover letter generation")
    raw_cv_filename: str = Field(default="", description="Original uploaded filename")


class UploadResumeResult(BaseModel):
    """Parsed CV + confidence scores. PII (name/email/phone) is already
    redacted from raw_cv_text before this response is built."""

    class Config:
        extra = "allow"

    parsed_profile: Dict[str, Any] = Field(default_factory=dict)
    confidence: Dict[str, Any] = Field(default_factory=dict)
    raw_text_length: int = 0
    raw_cv_text: str = ""
    raw_cv_filename: str = ""
    email_mismatch: bool = False
    resume_email: Optional[str] = None


class ApplyResumeMergeResult(BaseModel):
    success: bool


@router.post("/user/upload-resume", response_model=UploadResumeResult)
@limiter.limit("5/minute")  # SEC-9: File parsing is CPU-intensive
async def upload_resume(
    request: Request,
    file: Annotated[UploadFile, File(description="Resume file (PDF or DOCX)")],
):
    """
    Parse PDF/DOCX resume: local PII extract + redact, then Gemini structural extraction.
    Does not persist; client reviews then calls /user/apply-resume-merge.
    """
    user = get_current_user(request)
    if not user:
        raise HTTPException(status_code=401, detail="Authentication required")

    name = (file.filename or "").lower()
    ext = name[name.rfind(".") :] if "." in name else ""
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid file type. Allowed: {', '.join(sorted(ALLOWED_EXTENSIONS))}",
        )

    raw_bytes = await file.read()
    if len(raw_bytes) > MAX_FILE_SIZE_BYTES:
        raise HTTPException(status_code=400, detail="File too large (max 5 MB)")
    if not raw_bytes:
        raise HTTPException(status_code=400, detail="Empty file")

    try:
        if ext == ".pdf":
            raw_text = extract_text_from_pdf(raw_bytes)
        else:
            raw_text = extract_text_from_docx(raw_bytes)
    except (ValueError, TypeError, RuntimeError) as e:
        # TD1-2: Avoid blind exception handling; text extraction failures are expected for malformed documents.
        logger.warning("resume upload: text extraction failed: %s", type(e).__name__)
        raise HTTPException(status_code=422, detail="Could not read document text") from e

    if not raw_text or not raw_text.strip():
        raise HTTPException(status_code=422, detail="No text extracted from document")

    # Do not log raw CV body
    logger.info(
        "resume upload: user=%s ext=%s bytes=%s text_len=%s",
        getattr(user, "id", "?"),
        ext,
        len(raw_bytes),
        len(raw_text),
    )

    pii = detect_pii(raw_text)
    contact = extract_contact_pii(raw_text)
    redacted = redact_pii(raw_text, pii)

    ai_fields, confidence = await parse_resume_with_gemini(redacted)

    parsed_profile: Dict[str, Any] = {
        "resume_full_name": contact.get("resume_full_name"),
        "resume_email": contact.get("resume_email"),
        "current_role": ai_fields.get("current_role"),
        "resume_education": ai_fields.get("resume_education") or [],
        "resume_work_experience": ai_fields.get("resume_work_experience") or [],
        "resume_skills": ai_fields.get("resume_skills") or [],
        "quantified_achievements": ai_fields.get("quantified_achievements") or [],
        "working_language_pref": ai_fields.get("working_language_pref"),
        "candidate_location": ai_fields.get("candidate_location"),
    }

    user_email = (getattr(user, "email", "") or "").strip().lower()
    resume_email = (contact.get("resume_email") or "").strip().lower()
    email_mismatch = bool(resume_email and user_email and resume_email != user_email)

    return {
        "parsed_profile": parsed_profile,
        "confidence": confidence,
        "raw_text_length": len(raw_text),
        "raw_cv_text": raw_text,
        "raw_cv_filename": file.filename or "",
        "email_mismatch": email_mismatch,
        "resume_email": resume_email or None,
    }


@router.post("/user/apply-resume-merge", response_model=ApplyResumeMergeResult)
async def apply_resume_merge(request: Request, body: ApplyResumeMergeBody):
    """Persist reviewed candidate_profile fields using merge rules; warm matches in background."""
    user = get_current_user(request)
    if not user:
        raise HTTPException(status_code=401, detail="Authentication required")
    if not is_database_available():
        raise HTTPException(status_code=503, detail="Database unavailable")

    ok = await apply_resume_merge_and_save(
        user.id,
        user.email,
        body.candidate_profile or {},
        raw_cv_text=body.raw_cv_text,
        raw_cv_filename=body.raw_cv_filename,
    )
    if not ok:
        raise HTTPException(status_code=500, detail="Failed to save profile")

    return {"success": True}


@router.get("/user/raw-cv")
async def download_raw_cv(request: Request):
    """Download stored raw CV text as a plain-text file."""
    user = get_current_user(request)
    if not user:
        raise HTTPException(status_code=401, detail="Authentication required")

    profile = await get_user_profile(user.id)
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found")

    raw_cv_text = str(profile.get("raw_cv_text") or "").strip()
    if not raw_cv_text:
        raise HTTPException(status_code=404, detail="No raw CV is available for download")

    filename = str(profile.get("raw_cv_filename") or "resume").strip() or "resume"
    safe_base = filename.rsplit(".", 1)[0].strip() or "resume"
    download_name = f"{safe_base}-raw.txt"

    return Response(
        content=raw_cv_text,
        media_type="text/plain; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="{download_name}"',
        },
    )
