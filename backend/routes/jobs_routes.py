"""
Jobs routes - Job shortlist and networking guidance endpoints.

Extracted from main.py as part of route modularization.
Contains 5 endpoints:
- POST /api/jobs/shortlist - Add job to shortlist
- GET /api/jobs/shortlist - Get shortlisted jobs
- DELETE /api/jobs/shortlist/{job_id} - Remove specific job
- DELETE /api/jobs/shortlist - Bulk delete (clear all)
- POST /api/jobs/connect-engage - Generate networking guidance
"""

import asyncio
import logging
from typing import Any, Dict, List, Optional

import httpx
from postgrest.exceptions import APIError as PostgrestAPIError
from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel, Field

from config.settings import settings
from middleware.auth import get_current_user
from middleware.rate_limit import limiter
from models.api_response import ApiListResponse

# Import ontology system for profession detection (used by helper functions)
try:
    from ontologies.schema_manager import CrossIndustrySchemaManager
    schema_manager = CrossIndustrySchemaManager()
    ONTOLOGY_AVAILABLE = True
except (ImportError, RuntimeError, ValueError, TypeError, KeyError) as e:
    # TD1-2: Avoid blind exception handling; ontology may be unavailable/misconfigured at runtime.
    ONTOLOGY_AVAILABLE = False
    schema_manager = None

logger = logging.getLogger(__name__)

# Initialize router
router = APIRouter(tags=["jobs"])


# ---- Response models ---- #

class ShortlistAddResult(BaseModel):
    """POST /jobs/shortlist."""
    message: str
    job_id: str
    shortlist_id: str


class ShortlistRemoveResult(BaseModel):
    """DELETE /jobs/shortlist/{job_id}."""
    message: str
    job_id: str
    removed_count: int = Field(..., ge=0)


class ShortlistClearAllResult(BaseModel):
    """DELETE /jobs/shortlist (bulk clear)."""
    message: str
    deleted_count: int = Field(..., ge=0)


class IntentTrackResult(BaseModel):
    """POST /jobs/track-intent. pipeline_id present only when the
    job_pipeline table exists; error present only on the fallback path."""

    class Config:
        extra = "allow"

    message: str
    job_id: str
    intent_type: Optional[str] = None
    pipeline_id: Optional[str] = None
    error: Optional[str] = None


class ShortlistJobRequest(BaseModel):
    job_id: str = Field(..., description="Frontend-generated unique job identifier")
    job_data: Dict[str, Any] = Field(..., description="Complete job data from frontend")
    company_name: str = Field(..., description="Company name for the job")
    company_id: Optional[str] = Field(None, description="Database company ID if source is 'db'")
    chat_id: str = Field(..., description="Chat session ID for context")
    search_context: Dict[str, Any] = Field(..., description="Search context when job was found")
    source: str = Field(..., description="Source type: 'db' or 'llm'")

class BulkDeleteRequest(BaseModel):
    action: str = Field(..., description="Action type: 'clear_all'")

# ============================================
# CONNECT & ENGAGE DATA MODELS (NEW)
# ============================================

class ConnectEngageRequest(BaseModel):
    shortlisted_job_ids: List[str] = Field(..., description="List of shortlisted job IDs to generate networking guidance for")

class NetworkingGuidance(BaseModel):
    target_connections: List[str] = Field(default=[], description="List of specific people from the target company to connect with (with names and titles)")
    target_roles: List[str] = Field(..., description="List of Dutch recruiters and headhunters specializing in this industry")
    connection_strategies: List[str] = Field(..., description="List of connection strategies and contact methods")
    industry_events: List[str] = Field(..., description="List of relevant industry events and networking opportunities")

class ConnectEngageResponse(BaseModel):
    job_id: str = Field(..., description="Job ID this guidance is for")
    job_title: str = Field(..., description="Job title")
    company: str = Field(..., description="Company name")
    industry: str = Field(..., description="Industry/sector")
    networking_guidance: NetworkingGuidance = Field(..., description="Structured networking guidance")


@router.post("/jobs/shortlist", response_model=ShortlistAddResult)
async def add_job_to_shortlist(shortlist_request: ShortlistJobRequest, request: Request):
    """Add a job to user's persistent shortlist"""
    try:
        # Extract user information
        current_user = get_current_user(request)
        if not current_user:
            raise HTTPException(status_code=401, detail="Authentication required to shortlist jobs")
        
        user_id = current_user.id
        
        from utils.db_auth import db_auth_manager
        
        if not db_auth_manager.is_available():
            raise HTTPException(status_code=503, detail="Database service unavailable")
        
        # Check if job already shortlisted
        existing = await db_auth_manager.supabase.table('shortlisted_jobs').select('*').eq(
            'user_id', user_id
        ).eq('job_id', shortlist_request.job_id).execute()
        
        if existing.data:
            raise HTTPException(status_code=409, detail="Job already shortlisted")
        
        # Insert new shortlisted job
        shortlist_data = {
            'user_id': user_id,
            'job_id': shortlist_request.job_id,
            'job_data': shortlist_request.job_data,
            'company_name': shortlist_request.company_name,
            'company_id': shortlist_request.company_id,
            'chat_id': shortlist_request.chat_id,
            'search_context': shortlist_request.search_context,
            'source': shortlist_request.source
        }
        
        result = await db_auth_manager.supabase.table('shortlisted_jobs').insert(shortlist_data).execute()
        
        if result.data:
            logger.info(f"✅ SHORTLIST_ADD: Added job {shortlist_request.job_id} for user {user_id}")
            return {
                "message": "Job added to shortlist successfully",
                "job_id": shortlist_request.job_id,
                "shortlist_id": result.data[0]['id']
            }
        else:
            raise HTTPException(status_code=500, detail="Failed to add job to shortlist")
            
    except HTTPException:
        raise
    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; shortlist writes can fail for expected transport/DB issues.
        logger.exception("SHORTLIST_ADD_ERROR")
        raise HTTPException(status_code=500, detail="Failed to add job to shortlist")

@router.get("/jobs/shortlist", response_model=ApiListResponse)
async def get_shortlisted_jobs(
    request: Request,
    limit: int = Query(50, ge=1, le=500, description="Max rows to return (1-500)."),
    offset: int = Query(0, ge=0, description="Zero-based offset for pagination."),
):
    """Get user's shortlisted jobs with e-commerce cart persistence.

    Audit E4: paginated. `count` in the response is the FULL total for the
    user (not just the returned slice) so clients can render a true
    "X of Y" indicator.
    """
    try:
        # Extract user information
        current_user = get_current_user(request)
        if not current_user:
            raise HTTPException(status_code=401, detail="Authentication required to view shortlisted jobs")

        user_id = current_user.id

        from utils.db_auth import db_auth_manager

        if not db_auth_manager.is_available():
            raise HTTPException(status_code=503, detail="Database service unavailable")

        # Get a page of shortlisted jobs for user, ordered by most recent first.
        # PostgREST `.range(start, end)` is INCLUSIVE on both ends, so we pass
        # offset .. offset + limit - 1. count='exact' returns the total.
        result = await db_auth_manager.supabase.table('shortlisted_jobs').select(
            '*', count='exact'
        ).eq(
            'user_id', user_id
        ).order('shortlisted_at', desc=True).range(offset, offset + limit - 1).execute()
        total_count = result.count if result.count is not None else len(result.data or [])

        shortlisted_jobs = []
        for item in result.data:
            # Convert database record to frontend format
            job = {
                "id": item['job_id'],
                "title": item['job_data'].get('title', 'Position Available'),
                "description": item['job_data'].get('description', ''),
                "company": item['company_name'],
                "requirements": item['job_data'].get('requirements', ''),
                "location": item['job_data'].get('location', ''),
                "application_url": item['job_data'].get('application_url', ''),
                "relevance_reason": item['job_data'].get('relevance_reason', ''),
                "shortlisted_at": item['shortlisted_at'],
                "shortlist_id": item['id']  # Database ID for deletion
            }
            shortlisted_jobs.append(job)
        
        logger.info(
            "SHORTLIST_GET: returned=%d total=%d offset=%d limit=%d user=%s",
            len(shortlisted_jobs), total_count, offset, limit, user_id[:8],
        )

        # TD1-7: Standardize list endpoints to {data, count}.
        # count = total available for the user (across all pages), not the page size.
        return ApiListResponse(data=shortlisted_jobs, count=total_count)
        
    except HTTPException:
        raise
    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; shortlist reads can fail for expected transport/DB issues.
        logger.exception("SHORTLIST_GET_ERROR")
        raise HTTPException(status_code=500, detail="Failed to retrieve shortlisted jobs")

@router.delete("/jobs/shortlist/{job_id}", response_model=ShortlistRemoveResult)
async def remove_job_from_shortlist(job_id: str, request: Request):
    """Remove a specific job from user's shortlist"""
    try:
        # Extract user information
        current_user = get_current_user(request)
        if not current_user:
            raise HTTPException(status_code=401, detail="Authentication required to remove shortlisted jobs")
        
        user_id = current_user.id
        
        from utils.db_auth import db_auth_manager
        
        if not db_auth_manager.is_available():
            raise HTTPException(status_code=503, detail="Database service unavailable")
        
        logger.info(f"🔍 SHORTLIST_REMOVE: Attempting to remove job_id='{job_id}' for user_id='{user_id}'")

        # First, check if the job exists in the user's shortlist
        existing = await db_auth_manager.supabase.table('shortlisted_jobs').select('*').eq(
            'user_id', user_id
        ).eq('job_id', job_id).execute()

        if not existing.data:
            logger.warning(f"⚠️ SHORTLIST_REMOVE: Job {job_id} not found in shortlist for user {user_id}")

            # Check if job exists for ANY user (debugging)
            all_jobs = await db_auth_manager.supabase.table('shortlisted_jobs').select('job_id, user_id').eq(
                'job_id', job_id
            ).execute()

            if all_jobs.data:
                logger.info(f"🔍 DEBUG: Job {job_id} exists for other users: {[item['user_id'] for item in all_jobs.data]}")
            else:
                logger.info(f"🔍 DEBUG: Job {job_id} not found in any shortlist")

            raise HTTPException(status_code=404, detail="Job not found in shortlist")

        # Delete the specific job for this user
        result = await db_auth_manager.supabase.table('shortlisted_jobs').delete().eq(
            'user_id', user_id
        ).eq('job_id', job_id).execute()

        if result.data:
            logger.info(f"✅ SHORTLIST_REMOVE: Successfully removed job {job_id} for user {user_id}")
            return {
                "message": "Job removed from shortlist successfully",
                "job_id": job_id,
                "removed_count": len(result.data)
            }
        else:
            logger.error(f"❌ SHORTLIST_REMOVE: Delete operation returned no data for job {job_id}, user {user_id}")
            raise HTTPException(status_code=500, detail="Delete operation failed unexpectedly")
            
    except HTTPException:
        raise
    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; shortlist deletes can fail for expected transport/DB issues.
        logger.exception("SHORTLIST_REMOVE_ERROR")
        raise HTTPException(status_code=500, detail="Failed to remove job from shortlist")

@router.delete("/jobs/shortlist", response_model=ShortlistClearAllResult)
async def bulk_delete_shortlisted_jobs(bulk_request: BulkDeleteRequest, request: Request):
    """Bulk delete operations for shortlisted jobs"""
    try:
        # Extract user information
        current_user = get_current_user(request)
        if not current_user:
            raise HTTPException(status_code=401, detail="Authentication required to clear shortlisted jobs")
        
        user_id = current_user.id
        
        from utils.db_auth import db_auth_manager
        
        if not db_auth_manager.is_available():
            raise HTTPException(status_code=503, detail="Database service unavailable")
        
        if bulk_request.action != "clear_all":
            raise HTTPException(status_code=400, detail="Invalid action. Only 'clear_all' is supported")
        
        # Delete all shortlisted jobs for this user
        result = await db_auth_manager.supabase.table('shortlisted_jobs').delete().eq('user_id', user_id).execute()
        
        deleted_count = len(result.data) if result.data else 0
        
        logger.info(f"✅ SHORTLIST_CLEAR_ALL: Removed {deleted_count} jobs for user {user_id}")
        
        return {
            "message": f"Cleared all shortlisted jobs successfully",
            "deleted_count": deleted_count
        }
        
    except HTTPException:
        raise
    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; shortlist bulk deletes can fail for expected transport/DB issues.
        logger.exception("SHORTLIST_CLEAR_ALL_ERROR")
        raise HTTPException(status_code=500, detail="Failed to clear shortlisted jobs")

# ============================================
def _determine_seniority_level(current_role: str, target_role: str) -> str:
    """Determine appropriate seniority level for connection targeting

    CRITICAL: This function determines the filtering level based on TARGET ROLE PRIMARILY.
    The target role (job being applied for) should determine connection level, not user's current role.
    This ensures that when a Director applies for a Manager role, they get Manager-level connections.
    """
    current_role_lower = current_role.lower() if current_role else ""
    target_role_lower = target_role.lower() if target_role else ""

    # 🚨 CRITICAL: Check for C-suite/Executive keywords with word boundaries to prevent false matches
    # PRIORITY: TARGET ROLE determines connection level - what level should this position connect with?
    import re

    c_suite_keywords = ["ceo", "cto", "cfo", "coo", "cco", "chief operating", "chief technology", "chief financial", "chief commercial"]
    executive_keywords = ["president", "co-founder", "founder", "co-ceo", "vice president", "vp"]

    # Use word boundaries to prevent false matches like "cto" in "direcTOr"
    def has_executive_keyword(text: str, keywords: list) -> bool:
        for keyword in keywords:
            # For single words like "ceo", use word boundaries; for phrases like "chief operating", use exact match
            if " " in keyword:
                if keyword in text:
                    return True
            else:
                if re.search(r'\b' + re.escape(keyword) + r'\b', text):
                    return True
        return False

    # 🎯 PRIORITY 1: TARGET ROLE analysis comes FIRST - this is the job they're applying for
    # If TARGET role contains C-suite or top executive terms, it's definitely executive level
    if has_executive_keyword(target_role_lower, c_suite_keywords + executive_keywords):
        return "executive"

    # 🎯 PRIORITY 2: EXPLICITLY handle all Manager roles as MID-LEVEL (not executive!)
    # This must come BEFORE director checks to prevent Director→Manager being classified as executive
    manager_keywords = ["program manager", "project manager", "product manager", "group manager", "team manager", "area manager", "regional manager", "account manager", "business manager"]
    if any(keyword in target_role_lower for keyword in manager_keywords):
        return "mid_level"

    # 🎯 PRIORITY 3: Director level in TARGET role
    director_keywords = ["director", "head of"]
    if any(keyword in target_role_lower for keyword in director_keywords):
        return "executive"

    # 🎯 PRIORITY 4: Senior management roles in TARGET role
    senior_manager_keywords = ["senior manager", "principal manager", "operations manager", "department manager"]
    if any(keyword in target_role_lower for keyword in senior_manager_keywords):
        return "manager"

    # 🎯 PRIORITY 5: Mid-level management roles in TARGET role
    mid_manager_keywords = ["manager", "team lead", "group lead", "lead", "supervisor", "coordinator"]
    if any(keyword in target_role_lower for keyword in mid_manager_keywords):
        return "mid_level"

    # 🎯 PRIORITY 6: Senior individual contributors in TARGET role
    senior_keywords = ["senior", "staff", "principal", "architect", "specialist"]
    if any(keyword in target_role_lower for keyword in senior_keywords):
        return "senior"

    # 🔄 FALLBACK: Only consider CURRENT role if TARGET role is truly generic/vague
    # CRITICAL: Target role should ALWAYS take priority unless it's completely generic

    # Generic target roles that should use current role for guidance
    generic_targets = ["professional", "consultant", "employee", "specialist", "expert", "individual contributor"]
    is_generic_target = any(generic in target_role_lower for generic in generic_targets)

    # Only use current role fallback for truly generic target roles
    if is_generic_target:
        # If CURRENT role is C-suite, and target is generic, use executive level
        if has_executive_keyword(current_role_lower, c_suite_keywords + executive_keywords):
            return "executive"

        # Check current role patterns as fallback
        if any(keyword in current_role_lower for keyword in manager_keywords):
            return "mid_level"

        if any(keyword in current_role_lower for keyword in director_keywords):
            return "executive"

        if any(keyword in current_role_lower for keyword in senior_manager_keywords):
            return "manager"

        if any(keyword in current_role_lower for keyword in mid_manager_keywords):
            return "mid_level"

        if any(keyword in current_role_lower for keyword in senior_keywords):
            return "senior"

    # Default to mid-level
    return "mid_level"

def _filter_inappropriate_connections(guidance_data: dict, seniority_level: str, job_title: str, company_name: str) -> dict:
    """
    🚨 CRITICAL VALIDATION: Filter out inappropriate C-suite connections for mid/senior level roles
    This is a last-resort validation to catch LLM failures to follow prompt instructions
    """
    logger.info(f"🔥 FILTERING CONNECTIONS: Validating connections for '{job_title}' (seniority: {seniority_level})")

    # Define prohibited titles for mid_level and senior roles
    prohibited_c_suite = [
        'ceo', 'cto', 'cfo', 'coo', 'cco', 'crco', 'chro', 'cpo', 'cmo',
        'chief executive', 'chief operating', 'chief technology', 'chief financial',
        'chief commercial', 'chief revenue', 'chief human resources', 'chief product',
        'chief marketing', 'chief strategy', 'chief risk', 'chief compliance',
        'chief information', 'chief data', 'chief innovation', 'chief digital',
        'co-ceo', 'co-founder', 'founder', 'president',
        'executive vice president', 'evp', 'vice president', 'vp',
        'board member', 'board of directors', 'supervisory board', 'member of the board',
        'member of the supervisory board', 'board of supervisors',
        'chairman', 'chairwoman', 'chair', 'board chair', 'chairman of the board', 'chairperson'
    ]

    # Filter target_connections
    original_connections = guidance_data.get('target_connections', [])
    filtered_connections = []
    blocked_count = 0

    for connection in original_connections:
        connection_lower = connection.lower()
        is_prohibited = any(prohibited in connection_lower for prohibited in prohibited_c_suite)

        if is_prohibited:
            blocked_count += 1
            logger.warning(f"🚫 BLOCKED INAPPROPRIATE CONNECTION: '{connection}' (contains C-suite title)")
        else:
            filtered_connections.append(connection)
            logger.info(f"✅ APPROVED CONNECTION: '{connection}'")

    # Filter target_roles similarly
    original_roles = guidance_data.get('target_roles', [])
    filtered_roles = []

    for role in original_roles:
        role_lower = role.lower()
        is_prohibited = any(prohibited in role_lower for prohibited in prohibited_c_suite)

        if is_prohibited:
            blocked_count += 1
            logger.warning(f"🚫 BLOCKED INAPPROPRIATE ROLE: '{role}' (contains C-suite title)")
        else:
            filtered_roles.append(role)
            logger.info(f"✅ APPROVED ROLE: '{role}'")

    # Update guidance data with filtered results
    guidance_data['target_connections'] = filtered_connections
    guidance_data['target_roles'] = filtered_roles

    logger.info(f"🎯 FILTERING COMPLETE: Blocked {blocked_count} inappropriate suggestions for {job_title}")

    # Add replacement connections if we filtered out too many
    if len(filtered_connections) < 3:
        safe_replacements = [
            f"Senior Manager - Operations at {company_name}",
            f"Team Lead - {job_title.split()[0]} at {company_name}",
            f"Group Manager - Technology at {company_name}",
            f"Senior Analyst - Operations at {company_name}",
            f"Principal Consultant at {company_name}"
        ]

        needed = min(3 - len(filtered_connections), len(safe_replacements))
        guidance_data['target_connections'].extend(safe_replacements[:needed])
        logger.info(f"🔄 ADDED {needed} safe replacement connections")

    return guidance_data

def _extract_profession_category(user_profile: dict, skills: list, education: list) -> tuple[str, list[str]]:
    """
    Extract user's profession category using comprehensive ontology system.
    Returns (profession_key, primary_industries) for intelligent recruiter matching.
    """
    if not ONTOLOGY_AVAILABLE or not schema_manager:
        # Fallback to legacy hardcoded approach if ontology unavailable
        return _extract_profession_fallback(user_profile, skills, education)

    # Combine all text sources for analysis
    combined_text = _build_profession_analysis_text(user_profile, skills, education)

    try:
        # Get all available profession mappings from ontology
        profession_mappings = schema_manager.profession_to_industries.get('mappings', {})

        best_match = None
        best_score = 0.0

        # Analyze each profession category for relevance
        for profession_key, profession_data in profession_mappings.items():
            score = _calculate_profession_match_score(combined_text, profession_key, profession_data)

            if score > best_score:
                best_score = score
                best_match = profession_key

        # If we found a good match (confidence > 0.3), use it
        if best_match and best_score > 0.3:
            # Get primary industries for this profession
            industry_data = schema_manager.get_profession_industry_data(best_match)
            primary_industries = [
                industry['industry']
                for industry in industry_data.get('primary_industries', [])[:3]  # Top 3 industries
            ]

            logger.info(f"🎯 Profession analysis: {best_match} (score: {best_score:.2f}) -> industries: {primary_industries}")
            return best_match, primary_industries

        # Enhanced debugging for profession matching failure
        logger.info(f"🤔 No strong profession match found (best: {best_match} with score {best_score:.2f}), using fallback")

        # Show detailed profession analysis for troubleshooting
        logger.debug("\n🔍 PROFESSION DETECTION DEBUGGING:")
        logger.debug("   - Combined text: '%s...'", combined_text[:200])
        logger.debug("   - Available professions: %d", len(profession_mappings))
        logger.debug("   - Best match: %s (score: %.2f)", best_match, best_score)
        logger.debug("   - Score threshold: 0.3")

        # Show top 5 matches for debugging
        top_matches = []
        for profession_key, profession_data in profession_mappings.items():
            score = _calculate_profession_match_score(combined_text, profession_key, profession_data)
            top_matches.append((profession_key, score))

        top_matches.sort(key=lambda x: x[1], reverse=True)
        logger.debug("   - Top 5 matches:")
        for i, (prof_key, score) in enumerate(top_matches[:5]):
            logger.debug("     %d. %s: %.2f", i + 1, prof_key, score)

        return _extract_profession_fallback(user_profile, skills, education)

    except (RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; profession extraction should degrade on expected shape errors.
        logger.error(f"❌ Error in profession extraction: {e}")
        return _extract_profession_fallback(user_profile, skills, education)

def _build_profession_analysis_text(user_profile: dict, skills: list, education: list) -> str:
    """Build combined text for profession analysis"""
    text_parts = []

    if user_profile.get('current_role'):
        text_parts.append(user_profile['current_role'].lower())
    if user_profile.get('target_industry'):
        text_parts.append(user_profile['target_industry'].lower())
    if user_profile.get('target_role'):
        text_parts.append(user_profile['target_role'].lower())

    if skills:
        text_parts.extend([str(skill).lower() for skill in skills])
    if education:
        text_parts.extend([str(edu).lower() for edu in education])

    return " ".join(text_parts)

def _calculate_profession_match_score(combined_text: str, profession_key: str, profession_data: dict) -> float:
    """Calculate how well user profile matches a profession category"""
    score = 0.0

    # Get profession metadata
    canonical_name = profession_data.get('canonical_name', '').lower()
    description = profession_data.get('description', '').lower()

    # Check for direct profession name matches
    profession_terms = profession_key.replace('_', ' ').split()
    for term in profession_terms:
        if len(term) > 3 and term in combined_text:
            score += 0.3

    # Check canonical name
    if canonical_name:
        name_terms = canonical_name.replace(',', '').split()
        for term in name_terms:
            if len(term) > 3 and term in combined_text:
                score += 0.2

    # Check industry distribution for context
    industry_dist = profession_data.get('industry_distribution', {})
    primary_industries = industry_dist.get('primary_industries', [])
    for industry_info in primary_industries[:2]:  # Check top 2 industries
        industry = industry_info.get('industry', '').lower()
        industry_terms = industry.split()
        for term in industry_terms:
            if len(term) > 4 and term in combined_text:
                score += 0.1

    return min(score, 1.0)  # Cap at 1.0

def _extract_profession_fallback(user_profile: dict, skills: list, education: list) -> tuple[str, list[str]]:
    """Fallback profession extraction when ontology is unavailable"""
    combined_text = _build_profession_analysis_text(user_profile, skills, education)

    # Basic fallback mapping with default industries
    fallback_mappings = {
        'software_developers': (['software', 'programming', 'developer', 'backend', 'frontend', 'devops'],
                               ['Technology', 'Professional Services']),
        'engineers': (['electrical', 'mechanical', 'hardware', 'engineering', 'circuit', 'automotive'],
                     ['Manufacturing', 'Professional Services']),
        'financial_analysts': (['finance', 'financial', 'banking', 'investment', 'accounting'],
                              ['Finance & Insurance', 'Professional Services']),
        'health_professionals': (['health', 'medical', 'doctor', 'nurse', 'healthcare', 'clinical'],
                                ['Healthcare', 'Social Assistance']),
        'teaching_professionals': (['teacher', 'education', 'professor', 'academic', 'training'],
                                  ['Education', 'Government']),
        'sales_workers': (['sales', 'marketing', 'business development', 'account manager'],
                         ['Retail', 'Professional Services']),
    }

    for profession_key, (keywords, industries) in fallback_mappings.items():
        if any(keyword in combined_text for keyword in keywords):
            return profession_key, industries

    return 'general_professional', ['Professional Services']

def _generate_profession_specific_search_terms(profession_key: str, primary_industries: list[str], location: str) -> dict:
    """Generate profession-specific search terms for recruiter matching"""

    # Map profession categories to recruiter search strategies
    search_mappings = {
        'software_developers': {
            'specific_searches': [
                f"site:linkedin.com recruiter software engineering {location}",
                f"site:linkedin.com headhunter tech developer {location}",
                f"site:linkedin.com recruiter programming {location}"
            ],
            'recruiting_firms': "Focus on firms specializing in tech/software recruiting",
            'profession_display': "Software Engineering"
        },
        'web_developers': {
            'specific_searches': [
                f"site:linkedin.com recruiter web development {location}",
                f"site:linkedin.com headhunter frontend backend {location}",
                f"site:linkedin.com recruiter javascript react {location}"
            ],
            'recruiting_firms': "Focus on firms specializing in web development recruiting",
            'profession_display': "Web Development"
        },
        'data_scientists': {
            'specific_searches': [
                f"site:linkedin.com recruiter data science {location}",
                f"site:linkedin.com headhunter machine learning AI {location}",
                f"site:linkedin.com recruiter analytics {location}"
            ],
            'recruiting_firms': "Focus on firms specializing in data science/AI recruiting",
            'profession_display': "Data Science & Analytics"
        },
        'ai_specialists': {
            'specific_searches': [
                f"site:linkedin.com recruiter artificial intelligence {location}",
                f"site:linkedin.com headhunter machine learning {location}",
                f"site:linkedin.com recruiter AI specialist {location}"
            ],
            'recruiting_firms': "Focus on firms specializing in AI/ML recruiting",
            'profession_display': "Artificial Intelligence"
        },
        'cybersecurity_specialists': {
            'specific_searches': [
                f"site:linkedin.com recruiter cybersecurity {location}",
                f"site:linkedin.com headhunter security specialist {location}",
                f"site:linkedin.com recruiter information security {location}"
            ],
            'recruiting_firms': "Focus on firms specializing in cybersecurity recruiting",
            'profession_display': "Cybersecurity"
        },
        'engineers': {
            'specific_searches': [
                f"site:linkedin.com recruiter engineering {location}",
                f"site:linkedin.com headhunter technical engineering {location}",
                f"site:linkedin.com recruiter hardware engineering {location}"
            ],
            'recruiting_firms': "Focus on firms specializing in engineering recruiting",
            'profession_display': "Engineering"
        },
        'financial_analysts': {
            'specific_searches': [
                f"site:linkedin.com recruiter financial analyst {location}",
                f"site:linkedin.com headhunter finance banking {location}",
                f"site:linkedin.com recruiter investment {location}"
            ],
            'recruiting_firms': "Focus on firms specializing in financial services recruiting",
            'profession_display': "Financial Services"
        },
        'health_professionals': {
            'specific_searches': [
                f"site:linkedin.com recruiter healthcare medical {location}",
                f"site:linkedin.com headhunter health professionals {location}",
                f"site:linkedin.com recruiter clinical {location}"
            ],
            'recruiting_firms': "Focus on firms specializing in healthcare recruiting",
            'profession_display': "Healthcare & Medical"
        },
        'teaching_professionals': {
            'specific_searches': [
                f"site:linkedin.com recruiter education teaching {location}",
                f"site:linkedin.com headhunter academic university {location}",
                f"site:linkedin.com recruiter professor {location}"
            ],
            'recruiting_firms': "Focus on firms specializing in education/academic recruiting",
            'profession_display': "Education & Academia"
        },
        'legal_professionals': {
            'specific_searches': [
                f"site:linkedin.com recruiter legal lawyer {location}",
                f"site:linkedin.com headhunter law firms {location}",
                f"site:linkedin.com recruiter attorney {location}"
            ],
            'recruiting_firms': "Focus on firms specializing in legal recruiting",
            'profession_display': "Legal Services"
        },
        'sales_workers': {
            'specific_searches': [
                f"site:linkedin.com recruiter sales {location}",
                f"site:linkedin.com headhunter business development {location}",
                f"site:linkedin.com recruiter account manager {location}"
            ],
            'recruiting_firms': "Focus on firms specializing in sales/business development recruiting",
            'profession_display': "Sales & Business Development"
        },
        'digital_marketers': {
            'specific_searches': [
                f"site:linkedin.com recruiter digital marketing {location}",
                f"site:linkedin.com headhunter marketing specialist {location}",
                f"site:linkedin.com recruiter social media {location}"
            ],
            'recruiting_firms': "Focus on firms specializing in marketing/advertising recruiting",
            'profession_display': "Digital Marketing"
        },
        'product_managers': {
            'specific_searches': [
                f"site:linkedin.com recruiter product manager {location}",
                f"site:linkedin.com headhunter product management {location}",
                f"site:linkedin.com recruiter product owner {location}"
            ],
            'recruiting_firms': "Focus on firms specializing in product management recruiting",
            'profession_display': "Product Management"
        },
        'project_managers': {
            'specific_searches': [
                f"site:linkedin.com recruiter project manager {location}",
                f"site:linkedin.com headhunter project management {location}",
                f"site:linkedin.com recruiter program manager {location}"
            ],
            'recruiting_firms': "Focus on firms specializing in project management recruiting",
            'profession_display': "Project Management"
        },
        'ux_designers': {
            'specific_searches': [
                f"site:linkedin.com recruiter UX designer {location}",
                f"site:linkedin.com headhunter user experience {location}",
                f"site:linkedin.com recruiter design {location}"
            ],
            'recruiting_firms': "Focus on firms specializing in design/UX recruiting",
            'profession_display': "UX/UI Design"
        },
        'product_designers': {
            'specific_searches': [
                f"site:linkedin.com recruiter product designer {location}",
                f"site:linkedin.com headhunter design specialist {location}",
                f"site:linkedin.com recruiter creative design {location}"
            ],
            'recruiting_firms': "Focus on firms specializing in product design recruiting",
            'profession_display': "Product Design"
        },
        'industrial_designers': {
            'specific_searches': [
                f"site:linkedin.com recruiter industrial designer {location}",
                f"site:linkedin.com headhunter design engineering {location}",
                f"site:linkedin.com recruiter manufacturing design {location}"
            ],
            'recruiting_firms': "Focus on firms specializing in industrial design recruiting",
            'profession_display': "Industrial Design"
        },
        'chief_executives': {
            'specific_searches': [
                f"site:linkedin.com recruiter executive search {location}",
                f"site:linkedin.com headhunter C-level {location}",
                f"site:linkedin.com recruiter senior executive {location}"
            ],
            'recruiting_firms': "Focus on executive search firms specializing in C-level recruiting",
            'profession_display': "Executive Leadership"
        },
        'administrative_managers': {
            'specific_searches': [
                f"site:linkedin.com recruiter operations manager {location}",
                f"site:linkedin.com headhunter administrative {location}",
                f"site:linkedin.com recruiter business operations {location}"
            ],
            'recruiting_firms': "Focus on firms specializing in operations/administrative recruiting",
            'profession_display': "Operations & Administration"
        }
    }

    # Get specific mapping or create generic one
    mapping = search_mappings.get(profession_key, {
        'specific_searches': [
            f"site:linkedin.com recruiter {profession_key.replace('_', ' ')} {location}",
            f"site:linkedin.com headhunter {profession_key.replace('_', ' ')} {location}"
        ],
        'recruiting_firms': f"Focus on firms specializing in {profession_key.replace('_', ' ')} recruiting",
        'profession_display': profession_key.replace('_', ' ').title()
    })

    # Add industry-specific searches if we have primary industries
    if primary_industries:
        for industry in primary_industries[:2]:  # Top 2 industries
            mapping['specific_searches'].append(f"site:linkedin.com recruiter {industry.lower()} {location}")

    return mapping

# ============================================
# CONNECT & ENGAGE ENDPOINTS (NEW)
@router.post("/jobs/connect-engage", response_model=List[ConnectEngageResponse])
@limiter.limit("5/minute")
async def generate_networking_guidance(request: Request, connect_request: ConnectEngageRequest):
    """Generate networking guidance for shortlisted jobs.

    Rate limit: 5/minute per IP — Gemini grounded-search call cost guard.
    """
    try:
        # Extract user information
        current_user = get_current_user(request)
        if not current_user:
            raise HTTPException(status_code=401, detail="Authentication required")

        user_id = current_user.id
        logger.info(f"🎯 CONNECT_ENGAGE: Generating guidance for user {user_id[:8]}")
        logger.info(f"   - Job IDs: {connect_request.shortlisted_job_ids}")

        from utils.db_auth import db_auth_manager

        if not db_auth_manager.is_available():
            raise HTTPException(status_code=503, detail="Database service unavailable")

        # Get user profile for context
        user_profile = {}
        try:
            profile_result = await db_auth_manager.supabase.table('user_profiles').select('*').eq(
                'user_id', user_id
            ).execute()

            if profile_result.data:
                user_profile = profile_result.data[0]
                logger.info(f"📋 Retrieved user profile: {user_profile.get('current_role', 'Unknown')} in {user_profile.get('target_industry', 'Unknown')}")
        except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
            # TD1-2: Avoid blind exception handling; profile fetch is best-effort.
            logger.warning(f"Could not fetch user profile: {e}")

        # Get shortlisted jobs data
        if not connect_request.shortlisted_job_ids:
            return []

        # Fetch job details in a single query (avoids N+1 per job_id)
        job_ids = list(connect_request.shortlisted_job_ids)
        result = await db_auth_manager.supabase.table('shortlisted_jobs').select('*').eq(
            'user_id', user_id
        ).in_('job_id', job_ids).execute()
        shortlisted_jobs = result.data or []

        if not shortlisted_jobs:
            logger.warning(f"⚠️ No shortlisted jobs found for user {user_id}")
            return []

        # Use centralized grounded search client (already configured in core/llm.py)
        from core.llm import grounded_search_client, grounded_search_config, grounded_search_model

        # Check if we have the new client or need to use legacy model
        if grounded_search_client and grounded_search_config:
            use_new_client = True
            client = grounded_search_client
            config = grounded_search_config
        else:
            use_new_client = False
            model = grounded_search_model

        responses = []

        for job_data in shortlisted_jobs:
            job_info = job_data.get('job_data', {})
            company_name = job_info.get('company', 'Unknown Company')
            job_title = job_info.get('title', 'Unknown Position')

            # Phase 1: Extract signals from job description (logging only)
            job_description = job_info.get('description', '')
            if job_description:
                try:
                    from services.contacts.job_signals import get_job_signal_extractor

                    extractor = get_job_signal_extractor()
                    signals = await extractor.extract_signals(
                        job_id=job_data['job_id'],
                        job_description=job_description,
                        job_title=job_title,
                    )
                    logger.info(
                        f"JOB_SIGNALS_EXTRACTED job_id={job_data['job_id']} "
                        f"team={signals.team_name} function={signals.function} "
                        f"reports_to={signals.reports_to_role} "
                        f"hiring_manager={signals.hiring_manager_name} "
                        f"role_domain={signals.role_domain} "
                        f"has_any_signal={signals.has_any_signal}"
                    )
                except (httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
                    # TD1-2: Avoid blind exception handling; signal extraction failures should be explicit and best-effort.
                    # Signal extraction failures never block the flow
                    logger.warning(f"JOB_SIGNALS_EXTRACTION_ERROR job_id={job_data['job_id']}: {e}")

            # Extract industry context from search context or infer from company
            search_context = job_data.get('search_context', {})
            industry = search_context.get('filters', {}).get('industry', 'Technology')

            # Enhanced location extraction with fallback hierarchy
            # SCHEMA: user_profiles.target_location contains user's target location (NOT "location")
            location = (
                search_context.get('filters', {}).get('location') or
                search_context.get('location') or
                user_profile.get('target_location') or
                'Netherlands'
            )

            # Build comprehensive context for intelligent recruiter identification
            user_current_role = user_profile.get('current_role', 'Professional')
            user_current_industry = user_profile.get('target_industry', 'Technology')
            user_target_role = user_profile.get('target_role', job_title)
            # SCHEMA: user_profiles.resume_skills contains user's skills (NOT "skills")
            user_skills = user_profile.get('resume_skills', [])
            user_education = user_profile.get('resume_education', [])
            user_technical_background = ''

            # Determine seniority level for appropriate connection targeting
            seniority_level = _determine_seniority_level(user_current_role, job_title)

            # 🚨 DEBUG: Log seniority detection for Team Lead troubleshooting
            logger.info(f"🎯 SENIORITY DEBUG for '{job_title}' at {company_name}:")
            logger.info(f"   Current Role: '{user_current_role}' | Target Role: '{job_title}'")
            logger.info(f"   Detected Seniority Level: '{seniority_level}'")
            logger.info(f"   Should exclude C-suite: {seniority_level in ['mid_level', 'senior', 'manager']}")

            # Extract profession category using comprehensive ontology system
            profession_key, primary_industries = _extract_profession_category(user_profile, user_skills, user_education)

            # Generate profession-specific search terms for recruiter matching
            search_terms = _generate_profession_specific_search_terms(profession_key, primary_industries, location)

            # Build simplified example-driven prompt for intelligent networking guidance
            prompt = f"""You are an expert career coach for InterestInk. Your mission is to provide realistic, actionable, and seniority-appropriate networking guidance. Your response must be a single, valid JSON object and nothing else.

You will follow the logic demonstrated in the example below to map the user's target job seniority to the correct level of professional contacts.

---
### EXAMPLE

**Input Context:**
{{
  "job_title": "Sustainability Risk Officer",
  "company_name": "Adyen",
  "seniority_level": "mid_level",
  "profession_display": "Risk Management",
  "location": "Netherlands"
}}

**Perfect JSON Output:**
{{
  "target_connections": [
    "Senior Manager, Risk & Compliance at Adyen",
    "Team Lead, Sustainability Programs at Adyen",
    "Head of ESG Strategy at Adyen",
    "Operations Manager, Risk Assessment at Adyen"
  ],
  "target_roles": [
    "Senior Technology Recruiter at Hays Netherlands - Focus: Risk Management (Mid-Senior level)",
    "Principal Consultant at Robert Walters Amsterdam - Focus: Financial Services (Mid-level)",
    "Recruitment Partner at Spencer Stuart Netherlands - Focus: Operations & Risk (Senior level)",
    "Talent Acquisition Specialist at Randstad Netherlands - Focus: Compliance & Risk (Mid-level)"
  ],
  "connection_strategies": [
    "Engage with their content on LinkedIn to build familiarity before reaching out",
    "Reference a specific company initiative (like a recent sustainability report) in your connection request to show genuine interest",
    "Ask for a brief 'virtual coffee chat' to learn more about their team's work and company culture"
  ],
  "industry_events": [
    "Netherlands Risk & Compliance Summit: March 12-13, 2026, Amsterdam",
    "Sustainable Finance Conference: April 8-9, 2026, Rotterdam",
    "Dutch Fintech Week: May 15-19, 2026, Amsterdam",
    "ESG Leadership Forum: June 10-11, 2026, The Hague"
  ]
}}

---

### YOUR TASK

**Input Context:**
{{
  "job_title": "{job_title}",
  "company_name": "{company_name}",
  "industry": "{industry}",
  "location": "{location}",
  "seniority_level": "{seniority_level}",
  "profession_display": "{search_terms['profession_display']}",
  "user_skills": "{', '.join(user_skills[:3]) if user_skills else 'Not specified'}"
}}

**Required JSON Output (follow the example pattern exactly):**
"""

            try:
                # Log prompt simplification for monitoring
                logger.info(f"📝 SIMPLIFIED PROMPT: Using example-driven approach for {job_title} at {company_name}")
                logger.info(f"📝 Seniority level: {seniority_level} (will be matched to appropriate connection level)")

                # Enable web search for finding real LinkedIn profiles
                logger.info(f"🔍 Using web search to find real LinkedIn profiles for {job_title} at {company_name}")

                try:
                    if use_new_client:
                        # Use new official Google genai client
                        response = await asyncio.to_thread(
                            client.models.generate_content,
                            model=settings.llm_model,
                            contents=prompt,
                            config=config,
                        )
                        guidance_text = response.text
                        logger.info(f"✅ Grounded search successful using new client for networking guidance")
                    else:
                        # Use legacy GenerativeModel approach
                        response = await asyncio.to_thread(
                            model.generate_content, prompt
                        )
                        guidance_text = response.text
                        logger.info(f"✅ Grounded search successful using legacy model for networking guidance")

                    # Inspect networking guidance response object
                    logger.debug("\n🔍 NETWORKING RESPONSE DEBUGGING for %s:", company_name)
                    logger.debug("   - Response type: %s", type(response))
                    logger.debug("   - Response attributes: %s", dir(response))

                    # Check for various possible grounding metadata attributes
                    grounding_found = False
                    grounding_attrs = ['grounding_metadata', 'grounding_support', 'search_metadata', 'grounding_data']

                    for attr in grounding_attrs:
                        if hasattr(response, attr):
                            attr_value = getattr(response, attr)
                            logger.debug("   - Found %s: %s", attr, attr_value)
                            if attr_value:
                                grounding_found = True
                                logger.info(f"✅ Web search was used for networking guidance (via {attr})")
                                break

                    if not grounding_found:
                        logger.debug("   - No grounding metadata found in networking response")
                        logger.warning(f"⚠️ Web search may not have been used for networking - no grounding metadata detected")

                        # Additional debugging for new Google genai client
                        if hasattr(response, '_result') and response._result:
                            logger.debug("   - Response._result type: %s", type(response._result))
                            logger.debug("   - Response._result attributes: %s", dir(response._result))
                    else:
                        logger.info(f"✅ Web search was used for networking guidance")

                except (httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as grounded_error:
                    # TD1-2: Avoid blind exception handling; grounded search failures are best-effort.
                    # Fallback to regular LLM without grounded search
                    logger.warning(f"⚠️ Grounded search failed for networking guidance: {grounded_error}")
                    logger.info(f"🔄 Falling back to regular LLM for networking guidance")

                    # Use regular LLM from core/llm.py
                    from core.llm import llm

                    # Modify prompt to indicate no web search available
                    fallback_prompt = prompt.replace(
                        "Use web search capabilities",
                        "Based on your knowledge"
                    ).replace(
                        "Search LinkedIn for REAL employees",
                        "Suggest typical employees that would likely work"
                    )

                    # Add disclaimer to the prompt
                    fallback_prompt += "\n\nNOTE: This guidance is based on general knowledge rather than live web search. Recommend the user search LinkedIn directly for current employees."

                    fallback_response = await llm.ainvoke(fallback_prompt)
                    guidance_text = fallback_response.content if hasattr(fallback_response, 'content') else str(fallback_response)
                    logger.info(f"✅ Fallback LLM successful for networking guidance")

                # Parse JSON response
                import json
                json_start = guidance_text.find('{')
                json_end = guidance_text.rfind('}') + 1

                if json_start != -1 and json_end > json_start:
                    json_text = guidance_text[json_start:json_end]
                    guidance_data = json.loads(json_text)

                    # 🚨 CRITICAL VALIDATION: Filter out C-suite executives for non-executive level roles
                    if seniority_level in ['mid_level', 'senior', 'manager']:
                        guidance_data = _filter_inappropriate_connections(guidance_data, seniority_level, job_title, company_name)

                    networking_guidance = NetworkingGuidance(
                        target_connections=guidance_data.get('target_connections', []),
                        target_roles=guidance_data.get('target_roles', []),
                        connection_strategies=guidance_data.get('connection_strategies', []),
                        industry_events=guidance_data.get('industry_events', [])
                    )

                    response_data = ConnectEngageResponse(
                        job_id=job_data['job_id'],
                        job_title=job_title,
                        company=company_name,
                        industry=industry,
                        networking_guidance=networking_guidance
                    )

                    responses.append(response_data)
                    logger.info(f"✅ Generated networking guidance for {job_title} at {company_name}")

            except (httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
                # TD1-2: Avoid blind exception handling; per-job guidance generation should fail closed on expected LLM/shape issues.
                logger.error(f"❌ Failed to generate guidance for job {job_data['job_id']}: {e}")
                # Create fallback guidance with generic but helpful information
                fallback_guidance = NetworkingGuidance(
                    target_connections=[
                        f"Search LinkedIn for: '{job_title} {company_name}'",
                        f"Look for: VP of Engineering, Director of Operations at {company_name}",
                        f"Target: Senior managers in {industry} departments"
                    ],
                    target_roles=[
                        f"Search LinkedIn for: 'recruiter {industry} Netherlands'",
                        f"Contact recruiters at: Hays Netherlands, Spencer Stuart Netherlands",
                        f"Look for: Technology recruiters specializing in {industry}"
                    ],
                    connection_strategies=[
                        f"Use LinkedIn search: site:linkedin.com {company_name}",
                        f"Check company careers page and leadership team",
                        f"Join {industry} professional groups on LinkedIn"
                    ],
                    industry_events=[
                        f"Search for: '{industry} conference Netherlands 2025'",
                        f"Look for: Technology meetups in Amsterdam/Rotterdam",
                        f"Check: Professional associations in {industry}"
                    ]
                )

                response_data = ConnectEngageResponse(
                    job_id=job_data['job_id'],
                    job_title=job_title,
                    company=company_name,
                    industry=industry,
                    networking_guidance=fallback_guidance
                )
                responses.append(response_data)

        logger.info(f"✅ Generated {len(responses)} networking guidance responses")
        return responses

    except HTTPException:
        raise
    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; connect-engage can fail for expected transport/DB/LLM issues.
        logger.exception("CONNECT_ENGAGE_ERROR")
        raise HTTPException(status_code=500, detail="Failed to generate networking guidance")


# ============================================
# JOB INTENT TRACKING (GTM Pipeline)
# ============================================

class TrackIntentRequest(BaseModel):
    job_id: str = Field(..., description="Job identifier")
    job_title: str = Field(..., description="Job title")
    company_name: str = Field(..., description="Company name")
    company_id: Optional[str] = Field(None, description="Database company ID if available")
    intent_type: str = Field(..., description="Type of intent: 'apply', 'connect', 'save_alert'")
    job_url: Optional[str] = Field(None, description="External job URL if available")


@router.post("/jobs/track-intent", response_model=IntentTrackResult)
async def track_job_intent(intent_request: TrackIntentRequest, request: Request):
    """
    Track user intent for a job (apply, connect, save for alerts).
    This is part of the GTM Pipeline redesign - capturing user actions for the MY PIPELINE view.
    """
    try:
        # Extract user information
        current_user = get_current_user(request)
        if not current_user:
            raise HTTPException(status_code=401, detail="Authentication required to track job intent")

        user_id = current_user.id

        from utils.db_auth import db_auth_manager

        if not db_auth_manager.is_available():
            # Log intent locally even if database is unavailable
            logger.info(f"📝 INTENT_TRACK (offline): user={user_id}, job={intent_request.job_id}, type={intent_request.intent_type}")
            return {
                "message": "Intent logged (offline mode)",
                "job_id": intent_request.job_id,
                "intent_type": intent_request.intent_type
            }

        # Check if job_pipeline table exists, create intent record
        try:
            intent_data = {
                'user_id': user_id,
                'job_id': intent_request.job_id,
                'job_title': intent_request.job_title,
                'company_name': intent_request.company_name,
                'company_id': intent_request.company_id,
                'intent_type': intent_request.intent_type,
                'job_url': intent_request.job_url,
                'status': 'active' if intent_request.intent_type == 'apply' else 'pending'
            }

            # Try to insert into job_pipeline table
            result = await db_auth_manager.supabase.table('job_pipeline').insert(intent_data).execute()

            if result.data:
                logger.info(f"✅ INTENT_TRACK: {intent_request.intent_type} for {intent_request.job_title} at {intent_request.company_name}")
                return {
                    "message": f"Intent tracked successfully",
                    "job_id": intent_request.job_id,
                    "intent_type": intent_request.intent_type,
                    "pipeline_id": result.data[0].get('id')
                }

        except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as db_error:
            # TD1-2: Avoid blind exception handling; optional pipeline table writes are best-effort.
            # Table might not exist yet - log and continue
            logger.warning(f"⚠️ job_pipeline table may not exist: {db_error}")
            logger.info(f"📝 INTENT_TRACK (fallback): user={user_id}, job={intent_request.job_id}, type={intent_request.intent_type}")

        return {
            "message": "Intent logged",
            "job_id": intent_request.job_id,
            "intent_type": intent_request.intent_type
        }

    except HTTPException:
        raise
    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; intent tracking is best-effort and should not fail the request.
        logger.exception("INTENT_TRACK_ERROR")
        # Don't fail the request - intent tracking is not critical
        return {
            "message": "Intent logging failed but request succeeded",
            "job_id": intent_request.job_id,
            "error": "Intent tracking failed"
        }

