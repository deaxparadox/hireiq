"""
Companies routes - CRUD operations for saved companies and company discovery.

Extracted from main.py as part of route modularization.
Contains 7 endpoints:
- POST /api/companies/save - Save company from chat to CRM
- GET /api/companies/saved - Get user's saved companies
- GET /api/companies/browse - Browse companies with filtering
- GET /api/companies/matches - Profile-driven company matches
- PATCH /api/companies/saved/{company_id}/status - Update status (kanban)
- DELETE /api/companies/saved/remove - Remove saved company
- POST /api/companies/{company_name}/jobs - Get jobs for a company
"""

import json
import logging
from datetime import datetime
from typing import Any, Dict, List, Optional

import httpx
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field
from postgrest.exceptions import APIError as PostgrestAPIError

from config.settings import settings
from middleware.auth import get_current_user
from models.api_response import ApiListResponse
from models.profile import get_candidate_and_brief_from_profile
from utils.db_auth import get_user_profile
from utils.enrichment_cache import EnrichmentCache

logger = logging.getLogger(__name__)

# Initialize router
router = APIRouter(tags=["companies"])

# Initialize enrichment cache for browse endpoint (24-hour TTL)
enrichment_cache = EnrichmentCache(ttl_hours=24)
logger.info("🗂️  Companies routes: Enrichment cache initialized (24h TTL)")


# ============================================
# REQUEST MODELS
# ============================================

class SaveCompanyRequest(BaseModel):
    company_data: Dict[str, Any] = Field(..., description="Complete company card data as JSON")
    chat_id: str = Field(..., description="Chat conversation ID for context")
    search_context: Dict[str, Any] = Field(..., description="Search context: {query, intent, filters}")
    status: str = Field(default="interested", description="Application status")
    source: str = Field(..., description="Source: 'db' or 'llm'")
    company_id: Optional[str] = Field(None, description="Database company ID if source is 'db'")


class JobsRequest(BaseModel):
    search_context: Dict[str, Any] = Field(..., description="Original search context: {query, intent, filters}")


# ============================================
# CRM: SAVE COMPANY ENDPOINT
# ============================================

@router.post("/api/companies/save")
async def save_company(request: SaveCompanyRequest, http_request: Request):
    """
    Save company from chat interface for CRM tracking
    Saves complete card data as JSON to handle both DB and LLM companies
    """
    try:
        # Extract user information
        current_user = get_current_user(http_request)
        if not current_user:
            raise HTTPException(status_code=401, detail="Authentication required to save companies")
        
        user_id = current_user.id
        
        logger.info(f"💾 SAVE_COMPANY: Starting save for user {current_user.email}")
        logger.info(f"   - Company: {request.company_data.get('name', 'Unknown')}")
        logger.info(f"   - Source: {request.source}")
        logger.info(f"   - Chat ID: {request.chat_id}")
        logger.info(f"   - Company ID: {request.company_id}")
        logger.info(f"   - Company Data Keys: {list(request.company_data.keys())}")
        logger.info(
            f"   - match_quality: {request.company_data.get('match_quality', 'N/A')} "
            f"(internal tier not logged in API contract)"
        )
        logger.info(f"   - Is Verified: {request.company_data.get('is_verified', 'N/A')}")
        logger.info(f"   - Has Matching Jobs: {request.company_data.get('has_matching_jobs', 'N/A')}")
        logger.info(f"   - Matching Job Count: {request.company_data.get('matching_job_count', 'N/A')}")
        
        # Note: diagnostic logging for save-company payload shape
        if request.source == "db":
            logger.info(f"🔍 SAVE_COMPANY DB: Full company_data: {request.company_data}")
            if not request.company_id:
                logger.error(f"❌ SAVE_COMPANY DB: Missing company_id for database company!")
            else:
                logger.info(f"✅ SAVE_COMPANY DB: Valid company_id: {request.company_id}")
        
        # Validate required fields in company_data
        company_name = request.company_data.get('name')
        company_industry = request.company_data.get('industry')
        
        if not company_name:
            raise HTTPException(status_code=400, detail="Company data must include 'name' field")

        # Persist internal tier for DB/refresh jobs when client only sends public match_quality
        from services.search.apply_now_contract import internal_tier_from_public_match_quality

        mq = request.company_data.get("match_quality")
        if mq and not request.company_data.get("tier"):
            request.company_data["tier"] = internal_tier_from_public_match_quality(str(mq))
        
        # FIX: Handle database companies that have 'industries' array instead of 'industry' string
        if not company_industry and request.company_data.get('industries'):
            # Database companies use 'industries' array - take first element
            industries_array = request.company_data.get('industries', [])
            if industries_array and len(industries_array) > 0:
                request.company_data['industry'] = industries_array[0]
                company_industry = industries_array[0]
                logger.info(f"   - Converted industries array to industry: {company_industry}")
        
        # Graceful fallback: populate industry from search context if still missing
        if not company_industry:
            search_filters = request.search_context.get('filters', {})
            fallback_industry = search_filters.get('industry') or search_filters.get('target_industry')
            if fallback_industry:
                request.company_data['industry'] = fallback_industry
                logger.info(f"   - Industry fallback applied: {fallback_industry}")
        
        # Validate search_context
        if not request.search_context.get('query'):
            raise HTTPException(status_code=400, detail="Search context must include 'query' field")
        if not request.search_context.get('intent'):
            raise HTTPException(status_code=400, detail="Search context must include 'intent' field")
        
        # Validate status (Phase 1 tracking: expanded status set with 'contacted')
        allowed_statuses = ['interested', 'contacted', 'applied', 'interviewing', 'offer', 'rejected', 'withdrawn', 'accepted']
        if request.status not in allowed_statuses:
            raise HTTPException(status_code=400, detail=f"Status must be one of: {allowed_statuses}")
        
        # Validate source
        if request.source not in ['db', 'llm']:
            raise HTTPException(status_code=400, detail="Source must be 'db' or 'llm'")
        
        # Import database manager
        from utils.db_auth import db_auth_manager
        
        if not db_auth_manager.is_available():
            raise HTTPException(status_code=500, detail="Database not available")
        
        # Check for existing save (prevent duplicates)
        # FIX: Don't require chat_id match - a user shouldn't have duplicate companies
        # regardless of which chat session they saved from
        existing_query = db_auth_manager.supabase.table('saved_companies').select('*').eq('user_id', user_id)

        # For DB companies with company_id, use company_id as primary identifier
        if request.source == 'db' and request.company_id:
            existing_query = existing_query.eq('company_id', str(request.company_id))
            logger.info(f"   - Duplicate check: company_id='{request.company_id}'")

        existing_result = existing_query.execute()

        # Filter by company name in Python (catches all duplicates regardless of source/chat_id)
        if existing_result.data:
            existing_result.data = [
                item for item in existing_result.data
                if item.get('company_data', {}).get('name') == company_name
            ]
            if existing_result.data:
                logger.info(f"   - Found existing save for '{company_name}' (will update instead of creating duplicate)")
        
        if existing_result.data:
            logger.info(f"   - Company already saved, updating status")
            existing_id = existing_result.data[0]['id']
            
            # Update existing entry
            update_data = {
                'status': request.status,
                'status_updated_at': datetime.utcnow().isoformat(),
                'company_data': request.company_data,  # Update company data
                'search_context': request.search_context  # Update search context
            }
            
            result = db_auth_manager.supabase.table('saved_companies').update(update_data).eq('id', existing_id).execute()
            
            if result.data:
                logger.info(f"✅ Company updated successfully: {company_name}")
                return {
                    "success": True,
                    "message": f"Updated {company_name} status to {request.status}",
                    "action": "updated",
                    "company_name": company_name,
                    "status": request.status
                }
            else:
                raise HTTPException(status_code=500, detail="Failed to update saved company")
        
        # Create new save entry
        save_data = {
            'user_id': user_id,
            'company_id': str(request.company_id) if request.source == 'db' and request.company_id else None,
            'company_data': request.company_data,
            'chat_id': request.chat_id,
            'search_context': request.search_context,
            'status': request.status,
            'source': request.source,
            'saved_at': datetime.utcnow().isoformat(),
            'status_updated_at': datetime.utcnow().isoformat()
        }
        
        logger.info(f"   - Inserting new save record")
        logger.info(f"   - Save data structure: user_id={type(save_data['user_id'])}, company_id={type(save_data.get('company_id'))}, source={save_data['source']}")
        
        try:
            result = db_auth_manager.supabase.table('saved_companies').insert(save_data).execute()
        except (PostgrestAPIError, httpx.HTTPError, TimeoutError, ValueError, TypeError) as db_error:
            # TD1-2: Restrict DB error handling to expected request/transport failures.
            logger.error(f"❌ Database insert error: {str(db_error)}")
            logger.error(f"   - Error type: {type(db_error).__name__}")
            logger.error(f"   - Save data: {json.dumps({k: str(v)[:100] if v else v for k, v in save_data.items()})}")
            
            # Provide more helpful error message
            if "violates check constraint" in str(db_error).lower():
                if "valid_company_data" in str(db_error).lower():
                    raise HTTPException(status_code=400, detail="Company data must include 'name' and 'industry' fields")
                elif "valid_search_context" in str(db_error).lower():
                    raise HTTPException(status_code=400, detail="Search context must include 'query' and 'intent' fields")
            
            raise HTTPException(status_code=500, detail=f"Database error: {str(db_error)}")
        
        if result.data:
            logger.info(f"✅ Company saved successfully: {company_name}")
            return {
                "success": True,
                "message": f"Saved {company_name} to your list",
                "action": "saved",
                "company_name": company_name,
                "status": request.status,
                "id": result.data[0]['id']
            }
        else:
            raise HTTPException(status_code=500, detail="Failed to save company")
            
    except HTTPException:
        raise
    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling in request path; keep failures actionable.
        logger.error(f"❌ SAVE_COMPANY FAILED: {str(e)}")
        logger.error(f"❌ SAVE_COMPANY ERROR TYPE: {type(e).__name__}")
        import traceback
        traceback.print_exc()
        # Return more detailed error information
        error_detail = f"Save failed: {type(e).__name__}: {str(e)}"
        raise HTTPException(status_code=500, detail=error_detail)


# SC-11: Refresh stale saved-company snapshots from live companies table
_REFRESH_FIELDS = [
    "name", "description", "description_short", "location", "location_data",
    "employees_min", "employees_max", "funding_stage", "funding_amount",
    "specialties", "logo_url", "website", "company_type", "founded_year",
    "revenue_range", "social_url",
]


def _refresh_saved_company_snapshots(
    saved_companies: List[Dict[str, Any]],
    supabase,
) -> List[Dict[str, Any]]:
    refreshable_ids = [
        sc["company_id"] for sc in saved_companies
        if sc.get("company_id") and sc.get("source") != "llm"
    ]
    if not refreshable_ids:
        return saved_companies

    result = supabase.table("companies").select(
        "id, name, description, description_short, location, location_data, "
        "employees_min, employees_max, funding_stage, funding_amount, "
        "specialties, logo_url, website, company_type, founded_year, "
        "revenue_range, social_url, has_active_jobs"
    ).in_("id", refreshable_ids).execute()

    fresh_by_id = {c["id"]: c for c in (result.data or [])}

    refreshed_count = 0
    for sc in saved_companies:
        cid = sc.get("company_id")
        if not cid or cid not in fresh_by_id:
            continue
        fresh = fresh_by_id[cid]
        company_data = sc.get("company_data") or {}
        for field in _REFRESH_FIELDS:
            if fresh.get(field) is not None:
                company_data[field] = fresh[field]
        if fresh.get("has_active_jobs") is not None:
            company_data["has_open_jobs"] = fresh["has_active_jobs"]
        sc["company_data"] = company_data
        refreshed_count += 1

    if refreshed_count:
        logger.info(f"   - SC-11: Refreshed {refreshed_count}/{len(saved_companies)} saved company snapshots")

    return saved_companies


@router.get("/api/companies/saved")
async def get_saved_companies(request: Request, limit: int = 100):
    """
    Get user's saved companies for CRM dashboard
    Returns companies organized by status with complete data
    """
    try:
        # Extract user information
        current_user = get_current_user(request)
        if not current_user:
            raise HTTPException(status_code=401, detail="Authentication required to view saved companies")
        
        user_id = current_user.id
        
        logger.info(f"📊 GET_SAVED_COMPANIES: Fetching for user {current_user.email}")
        logger.info(f"   - Limit: {limit}")
        
        # Import database manager
        from utils.db_auth import db_auth_manager
        
        if not db_auth_manager.is_available():
            raise HTTPException(status_code=500, detail="Database not available")
        
        # Query saved companies for user
        result = db_auth_manager.supabase.table('saved_companies').select('*').eq('user_id', user_id).order('saved_at', desc=True).limit(limit).execute()

        companies = result.data or []

        logger.info(f"   - Found: {len(companies)} saved companies")

        # SC-11: Refresh stale snapshots from live companies table
        companies = _refresh_saved_company_snapshots(companies, db_auth_manager.supabase)

        # Ensure tier contract fields exist on all saved companies (backfill for pre-tiering saves)
        # This guarantees the frontend always receives complete tier data
        # NOTE: This is READ-ONLY - we modify in-memory only, never write back to DB.
        # DB rows remain unchanged; backfill is applied on every retrieval.
        legacy_count = 0
        for company in companies:
            company_data = company.get('company_data', {})
            if company_data and 'tier' not in company_data:
                legacy_count += 1
                # Infer tier from source and company_id
                source = company.get('source', 'db')
                has_company_id = bool(company.get('company_id') or company_data.get('id') or company_data.get('company_id'))

                # Apply tier defaults for legacy saved companies
                # TIER INVARIANT: Without job matching data, we can't assign Tier A or B.
                # Conservative: assign Tier C. DB companies are still "verified" but
                # have unknown job status until re-tiered.
                if source == 'db' or has_company_id:
                    # Was a verified company when saved, but we don't know matching status
                    # Tier C because we can't claim skills-matching jobs without data
                    company_data['tier'] = 'C'
                    company_data['is_verified'] = True  # Still verified (in our DB)
                    company_data['source'] = 'db'
                else:
                    # Was an LLM-sourced company
                    company_data['tier'] = 'C'
                    company_data['is_verified'] = False
                    company_data['source'] = 'llm'

                # Common defaults for legacy data
                company_data['has_matching_jobs'] = False
                company_data['matching_job_count'] = 0
                company_data['has_open_jobs'] = False  # Unknown, assume false
                company_data['origin'] = 'matches'  # Most saved were from browse

                # Contract assertion: use shared function to ensure consistency
                from services.tiering.company_tiering_service import assert_tier_contract
                assert_tier_contract(company_data)

        if legacy_count > 0:
            logger.info(f"   - Applied tier defaults to {legacy_count} legacy saved companies")

        # Group by status for dashboard
        status_counts = {}
        for company in companies:
            status = company.get('status', 'interested')
            status_counts[status] = status_counts.get(status, 0) + 1

        from services.search.apply_now_contract import (
            compute_match_quality_breakdown_saved,
            saved_company_row_for_public_api,
            sort_key_public_match_quality,
        )

        # Sort by public match quality (role_match → skills_match → explore); stable within bucket
        companies.sort(
            key=lambda c: sort_key_public_match_quality(c.get("company_data") or {})
        )
        logger.info("   - Sorted by match_quality: role_match, skills_match, explore")

        breakdown = compute_match_quality_breakdown_saved(
            [c.get("company_data") or {} for c in companies]
        )
        logger.info(f"   - Match quality breakdown: {breakdown}")

        public_rows = [saved_company_row_for_public_api(c) for c in companies]

        # TD1-7: Standardize list endpoints to {data, count}.
        return ApiListResponse(data=public_rows, count=len(public_rows))
        
    except HTTPException:
        raise
    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling in request path; keep failures actionable.
        logger.error(f"❌ GET_SAVED_COMPANIES FAILED: {str(e)}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Failed to get saved companies: {str(e)}")

@router.get("/api/companies/browse")
async def browse_companies(
    request: Request,
    limit: int = 10,
    sort: Optional[str] = "best_match",
    industry: Optional[str] = None,
    search: Optional[str] = None,
    enrich: bool = False  # Sprint 3b Story 4: default lazy (no LLM); set True for legacy batch enrich
):
    """
    Browse companies from the database (public endpoint for discovery)
    Returns a list of companies from Supabase with filtering and sorting

    MIGRATED: Delegates to BrowseService for logic.

    Query params:
    - limit: Max number of companies to return (default 10)
    - sort: Sort mode - 'best_match', 'trending', 'newest' (default 'best_match')
    - industry: Filter by industry category (e.g., 'technology', 'finance')
    - search: Search query to filter by company name or description
    - enrich: If True, run LLM enrichment for every row (legacy). Default False — use
      GET /api/companies/{company_id}/enrichment on card expand (Story 4).
    """
    from services.user.browse_service import get_browse_service

    try:
        logger.info(f"🔍 BROWSE_COMPANIES: Fetching companies from database")
        logger.info(f"   - Params: limit={limit}, sort={sort}, industry={industry}, search={search}, enrich={enrich}")

        # Get user profile for personalized scoring/enrichment
        user_profile = None
        current_user = get_current_user(request)
        user_id = None

        if current_user:
            user_id = current_user.id
            try:
                user_profile = await get_user_profile(current_user.id)
                if user_profile:
                    logger.info(f"   - User profile found for best_match scoring")
            except (PostgrestAPIError, httpx.HTTPError, TimeoutError, ValueError, TypeError, KeyError) as e:
                # TD1-2: Profile fetch is optional; only suppress expected DB/transport failures.
                logger.warning(f"   - Could not fetch user profile: {e}")

        # Story 7: browse receives only Candidate + SearchBrief (never PrivateFactSheet)
        profile_for_browse = get_candidate_and_brief_from_profile(user_profile or {}) if user_profile else None

        # Call BrowseService
        service = get_browse_service()
        result = await service.browse_companies(
            limit=limit,
            sort=sort,
            industry=industry,
            search=search,
            user_profile=profile_for_browse,
            enrich=enrich,
            user_id=user_id,
            enrichment_cache=enrichment_cache
        )

        if not result.success:
            raise HTTPException(status_code=500, detail=f"Browse failed: {result.error_id}")

        effective_industry = industry if industry is not None else result.normalized_term

        # Build response from service result
        logger.info(f"   - Found: {result.total} companies (after Apply Now filtering)")
        ad = result.apply_now_distribution
        logger.info(
            f"   - Apply Now distribution: role_match={ad.get('role_match', 0)}, "
            f"skills_match={ad.get('skills_match', 0)}"
        )

        # TD1-7: Standardize list endpoints to {data, count}.
        return ApiListResponse(data=result.companies, count=int(result.total or len(result.companies)))

    except HTTPException:
        raise
    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling in request path; keep failures actionable.
        logger.error(f"❌ BROWSE_COMPANIES FAILED: {str(e)}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Failed to browse companies: {str(e)}")


@router.get("/api/companies/{company_id}/enrichment")
async def get_company_lazy_enrichment(request: Request, company_id: str):
    """
    Sprint 3b Story 4: on-demand LLM enrichment for one company (lazy browse).

    Requires authentication. Uses the same prompts as batch browse enrichment.
    """
    from services.enrichment.company_enrichment_service import (
        CompanyEnrichmentService,
        fetch_company_bundle_for_lazy_enrichment,
    )

    current_user = get_current_user(request)
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required for enrichment")

    cid = str(company_id).strip()
    if not cid:
        raise HTTPException(status_code=400, detail="Invalid company_id")

    try:
        user_profile = await get_user_profile(current_user.id)
        if not user_profile:
            raise HTTPException(status_code=404, detail="User profile not found")

        profile_for_enrich = get_candidate_and_brief_from_profile(user_profile)

        bundle = fetch_company_bundle_for_lazy_enrichment(cid)
        if not bundle:
            raise HTTPException(status_code=404, detail="Company not found")

        service = CompanyEnrichmentService()
        result = await service.get_full_enrichment(
            company=bundle,
            user_profile=profile_for_enrich,
            target_role=profile_for_enrich.get("target_role"),
            user_id=current_user.id,
            cache=enrichment_cache,
        )

        return {
            "success": True,
            "company_id": cid,
            "match_reasons": result.get("match_reasons"),
            "positioning_advice": result.get("positioning_advice"),
            "career_intelligence": result.get("career_intelligence"),
        }
    except HTTPException:
        raise
    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling in request path; keep failures actionable.
        logger.error("LAZY_ENRICH failed for %s: %s", company_id, e)
        raise HTTPException(status_code=500, detail="Enrichment failed") from e


@router.get("/api/companies/matches")
async def get_profile_matches(request: Request, limit: int = 10):
    """
    Profile-driven company matches endpoint.

    Returns companies matching the authenticated user's profile:
    - target_industry (strict match - no expansion)
    - target_location
    - target_company_type

    All companies are from Supabase DB (company_id guaranteed).
    Enrichment is always applied for authenticated users.

    Response includes:
    - enriched=true
    - request_id (UUID for debugging)
    - apply_now_distribution (role_match / skills_match counts)
    """
    import uuid as uuid_module
    request_id = str(uuid_module.uuid4())

    try:
        logger.info(f"🎯 PROFILE_MATCHES [{request_id}]: Starting profile-driven company search")

        # 1. AUTH GUARD - require authentication
        current_user = get_current_user(request)
        if not current_user:
            raise HTTPException(status_code=401, detail="Authentication required for profile matches")

        user_id = current_user.id
        logger.info(f"   - User: {current_user.email}")

        # 2. LOAD PROFILE from database
        profile = await get_user_profile(user_id)
        if not profile:
            raise HTTPException(
                status_code=404,
                detail="User profile not found. Please complete your profile to see matches."
            )

        # 3. VALIDATE PROFILE - require target_industry for meaningful matches
        target_industry = profile.get("target_industry")
        if not target_industry:
            raise HTTPException(
                status_code=400,
                detail="Profile missing target_industry. Please update your profile to see matches."
            )

        target_location = profile.get("target_location")
        target_company_type = profile.get("target_company_type")
        target_role = profile.get("target_role")
        # Additional profile fields for full key-based scoring
        career_level = None  # Derived at runtime, not a DB column
        working_languages = profile.get("working_language_pref") or []
        # SCHEMA: user_profiles.resume_skills contains user's skills (NOT "skills")
        profile_skills = profile.get("resume_skills") or []

        logger.info(f"   - Profile filters: industry='{target_industry}', location='{target_location}', company_type='{target_company_type}'")
        logger.info(f"   - Additional: career_level='{career_level}', languages={len(working_languages) if working_languages else 0}, skills={len(profile_skills) if profile_skills else 0}")

        # 3.5 ONTOLOGY NORMALIZATION (same as chat endpoint)
        # Normalize profile fields to get canonical keys for key-based retrieval
        from core.ontology_cache import get_ontology_cache
        ontology_cache = get_ontology_cache()

        normalized_keys = {}
        normalization_metadata = {}

        # Normalize industry → industry_key
        if target_industry:
            normalized_industry, industry_meta = ontology_cache.normalize_term(target_industry, "industry")
            industry_key = industry_meta.get("key")
            normalized_keys["target_industry"] = industry_key
            normalization_metadata["industry"] = {
                "original": target_industry,
                "normalized": normalized_industry,
                "key": industry_key,
                "confidence": industry_meta.get("confidence", 0.5),
                "method": industry_meta.get("method", "passthrough"),
            }
            if industry_key:
                logger.info(f"🔑 MATCHES: Normalized '{target_industry}' → key='{industry_key}' (confidence={industry_meta.get('confidence', 0):.2f})")
            else:
                logger.info(f"⚠️ MATCHES: No industry_key for '{target_industry}', will use label fallback")

        # Story 4: location key removed from normalized_keys contract.
        if target_location:
            normalized_location, location_meta = ontology_cache.normalize_term(target_location, "location")
            normalization_metadata["location"] = {
                "original": target_location,
                "normalized": normalized_location,
                "key": location_meta.get("key"),
                "confidence": location_meta.get("confidence", 0.5),
                "method": location_meta.get("method", "passthrough"),
            }
            if location_meta.get("key"):
                logger.info(f"🔑 MATCHES: Normalized '{target_location}' (value normalized; key not stored)")

        # Normalize target_role → profession key (canonical name for scoring alignment)
        if target_role:
            normalized_role, role_meta = ontology_cache.normalize_term(target_role, "profession")
            role_key = role_meta.get("key")
            # Use "profession" as canonical key to align with scoring.py expectations
            normalized_keys["profession"] = role_key
            normalized_keys["target_role"] = role_key  # Keep for backward compat
            if role_key:
                logger.info(f"🔑 MATCHES: Normalized role '{target_role}' → profession key='{role_key}'")

        # Normalize career_level → career_level key
        if career_level:
            normalized_level, level_meta = ontology_cache.normalize_term(career_level, "career_level")
            level_key = level_meta.get("key")
            normalized_keys["career_level"] = level_key
            if level_key:
                logger.info(f"🔑 MATCHES: Normalized career_level '{career_level}' → key='{level_key}'")

        # Normalize working_languages → language keys (list)
        if working_languages:
            language_keys = []
            for lang in working_languages:
                if isinstance(lang, str) and lang.strip():
                    normalized_lang, lang_meta = ontology_cache.normalize_term(lang.strip(), "language")
                    lang_key = lang_meta.get("key")
                    if lang_key:
                        language_keys.append(lang_key)
            if language_keys:
                normalized_keys["language"] = language_keys
                logger.info(f"🔑 MATCHES: Normalized languages → keys={language_keys}")

        # Normalize skills → skill_ids (list)
        if profile_skills:
            skill_ids = []
            for skill in profile_skills:
                if isinstance(skill, str) and skill.strip():
                    normalized_skill, skill_meta = ontology_cache.normalize_term(skill.strip(), "skill")
                    skill_id = skill_meta.get("key")
                    if skill_id:
                        skill_ids.append(skill_id)
            if skill_ids:
                normalized_keys["skills"] = skill_ids
                logger.info(f"🔑 MATCHES: Normalized skills → {len(skill_ids)} skill_ids")

        # 4. BUILD STATE for canonical search pipeline
        # Populate state as if fields were extracted/normalized from user message
        state = {
            "thread_id": request_id,
            "profile": profile,
            "normalized_fields": {
                "target_industry": normalization_metadata.get("industry", {}).get("normalized", target_industry),
                "location": normalization_metadata.get("location", {}).get("normalized", target_location),
                "target_company_type": target_company_type,
                "target_role": target_role,
            },
            "extracted_fields": {
                "target_industry": target_industry,
                "location": target_location,
                "target_company_type": target_company_type,
            },
            "extraction_metadata": {
                "intent": "search_companies",
                "confidence": 1.0,  # Profile data is explicit
            },
            "conversation_context": {},
            "normalization_metadata": normalization_metadata,
            # KEY-BASED RETRIEVAL: normalized_keys for industry_key filtering
            "normalized_keys": normalized_keys,
        }

        # 5. CALL CANONICAL SEARCH PIPELINE
        from graph.components.search.companies import search_companies, gather_search_context, build_search_parameters

        # Gather context from state (uses normalized_fields, extracted_fields, profile)
        search_context = gather_search_context(state)

        # CANONICAL STRICTNESS: Set strict_industry=True BEFORE build_search_parameters
        # Profile industry is explicit user choice - no semantic expansion allowed
        search_context["strict_industry"] = True

        # Build search parameters from context (will inherit strict_industry from context)
        # FIX (2025-01-06): Pass mode="browse" for matches endpoint
        # Profile industry/location are hard filters, other fields are soft
        search_params = build_search_parameters(search_context, state, request_id, mode="browse")

        # Increase limit for tiering buffer
        search_params["limit"] = limit * 3

        # Log final derived filters actually used by DB query
        logger.info(f"🔍 MATCHES_FILTERS [{request_id}]: {search_params.get('filters')} | strict_industry={search_params.get('strict_industry')}")

        # Execute search via canonical entrypoint
        search_results = await search_companies(state, search_context, search_params, request_id)
        companies = search_results.get("companies", [])

        logger.info(f"   - Search returned {len(companies)} companies")

        # 6. APPLY TIERING
        from services.tiering.company_tiering_service import compute_company_tiers

        matching_context = {
            "origin": "matches",
            "user_profile": profile,
            "filters": search_params.get("filters", {}),
        }

        tiered_companies = await compute_company_tiers(
            companies=companies,
            matching_context=matching_context,
            max_companies=limit * 2
        )

        # Sprint 3b Story 1: Apply Now only — no Tier C fallback in profile matches
        apply_now_companies = [c for c in tiered_companies if c.get("tier") in ("A", "B")]
        final_companies = apply_now_companies[:limit]

        logger.info(f"   - After Apply Now filter: {len(final_companies)} companies")

        # DEV ASSERTION: Prove DB-first for Matches
        if final_companies and settings.debug:
            assert all(c.get("company_id") for c in final_companies), \
                "MATCHES CONTRACT VIOLATION: Apply Now companies must have company_id"
            logger.info(f"   - DB-first assertion passed: {len(final_companies)} companies have company_id")

        # 7. APPLY ENRICHMENT (always on for authenticated users)
        from services.enrichment.company_enrichment_service import CompanyEnrichmentService
        # enrichment_cache is a global defined at module level (line 94)

        enrichment_service = CompanyEnrichmentService()
        enriched_companies = await enrichment_service.enrich_companies_for_browse(
            companies=final_companies,
            user_profile=profile,
            target_role=target_role,
            user_id=user_id,
            cache=enrichment_cache
        )

        logger.info(f"   - Enriched {len(enriched_companies)} companies")

        # 8. BUILD RESPONSE (public contract: no internal `tier` field)
        from services.search.apply_now_contract import (
            compute_apply_now_distribution,
            sanitize_companies_for_public_api,
        )

        public_companies = sanitize_companies_for_public_api(enriched_companies)
        apply_now_distribution = compute_apply_now_distribution(public_companies)

        # TD1-7: Standardize list endpoints to {data, count}.
        response = ApiListResponse(data=public_companies, count=len(public_companies))

        logger.info(f"✅ PROFILE_MATCHES [{request_id}]: Returning {len(enriched_companies)} enriched companies")
        return response

    except HTTPException:
        raise
    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling in request path; keep failures actionable.
        logger.error(f"❌ PROFILE_MATCHES [{request_id}] FAILED: {str(e)}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Failed to get profile matches: {str(e)}")


@router.patch("/api/companies/saved/{company_id}/status")
async def update_company_status(company_id: str, request: Request):
    """
    Update the status of a saved company (for kanban drag-and-drop)
    """
    try:
        # Extract user information
        current_user = get_current_user(request)
        if not current_user:
            raise HTTPException(status_code=401, detail="Authentication required")
        
        user_id = current_user.id
        
        # Parse request body
        body = await request.json()
        new_status = body.get("status")
        rejection_reason = body.get("rejection_reason")
        rejection_reason_detail = body.get("rejection_reason_detail")
        
        if not new_status:
            raise HTTPException(status_code=400, detail="Status is required")

        # Validate status (Phase 1 tracking: expanded status set with 'contacted')
        allowed_statuses = ['interested', 'contacted', 'applied', 'interviewing', 'offer', 'rejected', 'withdrawn', 'accepted']
        if new_status not in allowed_statuses:
            raise HTTPException(status_code=400, detail=f"Status must be one of: {allowed_statuses}")

        logger.info(f"🔄 UPDATE_COMPANY_STATUS: {company_id} → {new_status}")
        logger.info(f"   - User: {current_user.email}")

        # Import database manager
        from utils.db_auth import db_auth_manager

        if not db_auth_manager.is_available():
            raise HTTPException(status_code=500, detail="Database not available")

        # Build update data
        update_data = {
            'status': new_status,
            'status_updated_at': datetime.utcnow().isoformat(),
            'last_activity_at': datetime.utcnow().isoformat(),
        }

        # Story 13 (reduced): store rejection reason on close-out statuses
        if new_status in ("rejected", "withdrawn"):
            update_data["rejection_reason"] = rejection_reason
            update_data["rejection_reason_detail"] = rejection_reason_detail
            # Set rejected_at the first time we enter a close-out status (idempotent)
            current = db_auth_manager.supabase.table('saved_companies')\
                .select('rejected_at')\
                .eq('id', company_id)\
                .eq('user_id', user_id)\
                .execute()
            if current.data and not current.data[0].get('rejected_at'):
                update_data["rejected_at"] = datetime.utcnow().isoformat()

        # Auto-set contacted_at when status changes to 'contacted' (if not already set)
        if new_status == 'contacted':
            current = db_auth_manager.supabase.table('saved_companies').select('contacted_at').eq('id', company_id).eq('user_id', user_id).execute()
            if current.data and not current.data[0].get('contacted_at'):
                update_data['contacted_at'] = datetime.utcnow().isoformat()
                logger.info(f"   - Auto-setting contacted_at timestamp")

        # Auto-set applied_at when status changes to 'applied' (if not already set)
        if new_status == 'applied':
            # Check current record to see if applied_at is already set
            current = db_auth_manager.supabase.table('saved_companies').select('applied_at').eq('id', company_id).eq('user_id', user_id).execute()
            if current.data and not current.data[0].get('applied_at'):
                update_data['applied_at'] = datetime.utcnow().isoformat()
                logger.info(f"   - Auto-setting applied_at timestamp")

        # Verify ownership and update
        result = db_auth_manager.supabase.table('saved_companies').update(update_data).eq('id', company_id).eq('user_id', user_id).execute()
        
        if result.data:
            logger.info(f"✅ Company status updated successfully")
            return {
                "success": True,
                "message": f"Status updated to {new_status}",
                "company_id": company_id,
                "new_status": new_status
            }
        else:
            logger.error(f"❌ Company not found or access denied")
            raise HTTPException(status_code=404, detail="Company not found or access denied")
            
    except HTTPException:
        raise
    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling in request path; keep failures actionable.
        logger.error(f"❌ UPDATE_COMPANY_STATUS FAILED: {str(e)}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Failed to update status: {str(e)}")

@router.delete("/api/companies/saved/remove")
async def delete_saved_company(request: Request):
    """
    Delete a saved company from user's dashboard by company name and chat_id
    """
    try:
        # Extract user information
        current_user = get_current_user(request)
        if not current_user:
            raise HTTPException(status_code=401, detail="Authentication required to delete saved companies")
        
        user_id = current_user.id
        
        # Parse request body
        body = await request.json()
        company_name = body.get("company_name")
        chat_id = body.get("chat_id")
        source = body.get("source")
        company_id = body.get("company_id")  # For database companies
        
        if not company_name:
            raise HTTPException(status_code=400, detail="company_name is required")
        
        if not chat_id:
            raise HTTPException(status_code=400, detail="chat_id is required")
        
        logger.info(f"🗑️ DELETE_SAVED_COMPANY: Starting delete for user {current_user.email}")
        logger.info(f"   - Company: {company_name}")
        logger.info(f"   - Chat ID: {chat_id}")
        logger.info(f"   - Source: {source}")
        
        # Import database manager
        from utils.db_auth import db_auth_manager
        
        if not db_auth_manager.is_available():
            raise HTTPException(status_code=503, detail="Database unavailable")
        
        # Find the saved company - try multiple strategies
        # Strategy 1: Exact match with chat_id (original behavior)
        # Strategy 2: Fallback to user_id + company_name only (for cross-session deletes)

        existing_result = None

        # Strategy 1: Try exact match first (user_id + chat_id + source)
        if chat_id and source:
            query = db_auth_manager.supabase.table('saved_companies').select('*').eq('user_id', user_id).eq('chat_id', chat_id).eq('source', source)

            if source == 'db' and company_id:
                query = query.eq('company_id', str(company_id))
                logger.info(f"   - Delete query (exact): source='db', company_id='{company_id}'")

            existing_result = query.execute()

            # Filter by company name
            if existing_result.data:
                existing_result.data = [
                    item for item in existing_result.data
                    if item.get('company_data', {}).get('name') == company_name
                ]

        # Strategy 2: Fallback - find by user_id + company_name only
        if not existing_result or not existing_result.data:
            logger.info(f"   - Exact match failed, trying fallback (user_id + company_name)")
            fallback_result = db_auth_manager.supabase.table('saved_companies').select('*').eq('user_id', user_id).execute()

            if fallback_result.data:
                existing_result = fallback_result
                existing_result.data = [
                    item for item in existing_result.data
                    if item.get('company_data', {}).get('name') == company_name
                ]

        if existing_result and existing_result.data:
            logger.info(f"   - Found saved company to delete: '{company_name}'")

        if not existing_result or not existing_result.data:
            logger.error(f"❌ Saved company not found: {company_name}")
            raise HTTPException(status_code=404, detail=f"Saved company '{company_name}' not found")
        
        saved_company_id = existing_result.data[0]['id']
        
        # Delete the saved company
        result = db_auth_manager.supabase.table('saved_companies').delete().eq('id', saved_company_id).eq('user_id', user_id).execute()
        
        if result.data:
            logger.info(f"✅ Company deleted successfully: {company_name}")
            return {
                "success": True,
                "message": f"Removed {company_name} from saved companies",
                "company_name": company_name,
                "deleted_id": saved_company_id
            }
        else:
            logger.error(f"❌ Failed to delete company")
            raise HTTPException(status_code=500, detail="Failed to delete company")
            
    except HTTPException:
        raise
    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling in request path; keep failures actionable.
        logger.error(f"❌ DELETE_SAVED_COMPANY FAILED: {str(e)}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Failed to delete company: {str(e)}")


# ============================================
# JOBS ENDPOINTS
# ============================================

@router.post("/api/companies/{company_name}/jobs")
async def get_company_jobs_with_context(company_name: str, jobs_request: JobsRequest, request: Request):
    """
    Get jobs for a specific company from the database.

    DB-first implementation (2024-12-24):
    1. Resolve company_id from companies table (exact match, fallback to ilike)
    2. Query jobs table for open jobs within last 60 days
    3. Return jobs + count + source="db"
    4. For unverified companies (no company_id): return empty + message

    NOTE: Web-based job search (Gemini/Serper) has been removed.
    """
    try:
        # Extract user information
        current_user = get_current_user(request)
        if not current_user:
            raise HTTPException(status_code=401, detail="Authentication required")

        search_context = jobs_request.search_context
        logger.info(f"🔍 POST_COMPANY_JOBS (DB-first): {company_name}")
        logger.info(f"   - User: {current_user.email}")
        logger.info(f"   - Search context: {search_context}")

        from utils.db_auth import db_auth_manager

        if not db_auth_manager.is_available():
            raise HTTPException(status_code=503, detail="Database service unavailable")

        # Step 1: Resolve company_id from companies table
        # First try exact match, then fallback to case-insensitive partial match
        company_result = None
        company_id = None

        # Try exact match first
        try:
            # Story 7 (Sprint 2c): companies schema uses source-agnostic `social_url` (not `career_page_urls`).
            # Why: align select list with Supabase columns to avoid runtime query failures.
            exact_result = db_auth_manager.supabase.table('companies').select('id, name, website, social_url').eq('name', company_name).limit(1).execute()
            if exact_result.data and len(exact_result.data) > 0:
                company_result = exact_result.data[0]
                company_id = company_result['id']
                logger.info(f"   - Found exact match: {company_result['name']} (id: {company_id})")
        except (PostgrestAPIError, httpx.HTTPError, TimeoutError, ValueError, TypeError, KeyError) as e:
            # TD1-2: Suppress expected DB/transport failures; this path is best-effort matching.
            logger.debug(f"   - Exact match query failed: {e}")

        # Fallback to ilike if no exact match
        if not company_id:
            try:
                # Story 7 (Sprint 2c): select `social_url` instead of removed `career_page_urls`.
                ilike_result = db_auth_manager.supabase.table('companies').select('id, name, website, social_url').ilike('name', f'%{company_name}%').limit(1).execute()
                if ilike_result.data and len(ilike_result.data) > 0:
                    company_result = ilike_result.data[0]
                    company_id = company_result['id']
                    logger.info(f"   - Found ilike match: {company_result['name']} (id: {company_id})")
            except (PostgrestAPIError, httpx.HTTPError, TimeoutError, ValueError, TypeError, KeyError) as e:
                # TD1-2: Suppress expected DB/transport failures; this path is best-effort matching.
                logger.debug(f"   - Ilike match query failed: {e}")

        # Step 2: REJECT unverified companies (Tier C invariant)
        # View Jobs is only available for verified companies in our database
        if not company_id:
            logger.info(f"   - REJECTED: No company found for: {company_name} (unverified/Tier C)")
            raise HTTPException(
                status_code=404,
                detail={
                    "error": "company_not_verified",
                    "message": f"'{company_name}' is not in our verified database. Job listings are only available for verified companies.",
                    "suggestion": "Try visiting their official career page directly."
                }
            )

        # Step 3: Query jobs table for open jobs within last 60 days
        # Calculate 60 days ago from now
        from datetime import timedelta
        cutoff_date = (datetime.utcnow() - timedelta(days=60)).isoformat()

        try:
            # Include required_skills and seniority for job matching (compute_job_relevance_reason expects these)
            # source_url: LinkedIn/external URL for "Apply & Track" button
            # NOTE: Only select columns that exist in jobs table
            # Story 7 (Sprint 2c): align with jobs schema (tags + recruiter_* added; no required_skills/source columns).
            jobs_result = db_auth_manager.supabase.table('jobs').select(
                'id, company_id, title, description, seniority, location, source_url, posted_at, last_seen_at, status, '
                'salary_min, salary_max, salary_currency, salary_time_unit, salary_min_usd, salary_max_usd, '
                'tags, extracted_skills, recruiter_name, recruiter_title, recruiter_contact'
            ).eq('company_id', company_id).eq('status', 'open').gte('last_seen_at', cutoff_date).order('last_seen_at', desc=True).limit(20).execute()

            jobs = jobs_result.data if jobs_result.data else []
            logger.info(f"   - Found {len(jobs)} open jobs for company_id: {company_id}")

        except (PostgrestAPIError, httpx.HTTPError, TimeoutError, ValueError, TypeError, KeyError) as e:
            # TD1-2: Suppress expected DB/transport failures; jobs are optional for this endpoint.
            logger.warning(f"   - Jobs query failed (table may not exist or different schema): {e}")
            # Return empty jobs list if jobs table doesn't exist or query fails
            jobs = []

        # Step 4: Fetch user profile for personalized relevance matching
        user_profile = None
        try:
            from utils.db_auth import get_user_profile
            user_profile = await get_user_profile(current_user.id)
            if user_profile:
                # SCHEMA: user_profiles.resume_skills contains user's skills (NOT "skills")
                logger.info(f"   - User profile loaded: target_role={user_profile.get('target_role', 'N/A')}, skills={len(user_profile.get('resume_skills', []))} skills")
        except (PostgrestAPIError, httpx.HTTPError, TimeoutError, ValueError, TypeError, KeyError) as e:
            # TD1-2: Profile is optional; only suppress expected DB/transport failures.
            logger.debug(f"   - Could not load user profile: {e}")

        # Determine origin from search_context for relevance matching priority
        origin = None
        if search_context:
            origin = search_context.get("origin")
            if not origin and search_context.get("query"):
                origin = "chat"  # Has query, assume chat origin
        # SCHEMA: user_profiles.resume_skills contains user's skills (NOT "skills")
        if not origin and user_profile and (user_profile.get("target_role") or user_profile.get("resume_skills")):
            origin = "matches"  # No query but has profile, assume matches origin

        logger.info(f"   - Relevance matching origin: {origin}")

        # Step 5: Format response with personalized relevance_reason
        from services.search.job_matching_service import compute_job_relevance_reason

        formatted_jobs = []
        for job in jobs:
            # Compute personalized relevance reason (deterministic, no LLM)
            relevance_reason = compute_job_relevance_reason(
                job=job,
                origin=origin,
                search_context=search_context,
                user_profile=user_profile
            )

            formatted_jobs.append({
                "id": job.get("id"),
                "company_id": job.get("company_id"),
                "title": job.get("title", ""),
                "description": job.get("description", ""),
                # SC-1: prefer extracted_skills (real skills from description) for requirements display
                "requirements": ", ".join(job.get("extracted_skills", []) or job.get("tags", []) or []),
                "location": job.get("location", ""),
                "source_url": job.get("source_url", ""),  # LinkedIn/external URL for Apply & Track
                "posting_date": job.get("posted_at", job.get("last_seen_at", "")),
                # Story 7: `source` column not in schema; keep response stable.
                "source": "database",
                "salary_min": job.get("salary_min"),
                "salary_max": job.get("salary_max"),
                "salary_currency": job.get("salary_currency"),
                "salary_time_unit": job.get("salary_time_unit"),
                "salary_min_usd": job.get("salary_min_usd"),
                "salary_max_usd": job.get("salary_max_usd"),
                "tags": job.get("tags"),
                "extracted_skills": job.get("extracted_skills"),  # SC-1: Real skills from description
                "recruiter_name": job.get("recruiter_name"),
                "recruiter_title": job.get("recruiter_title"),
                "recruiter_contact": job.get("recruiter_contact"),
                "relevance_reason": relevance_reason
            })

        # Get career page URL from company data
        career_page = None
        if company_result:
            # Story 7 (Sprint 2c): no `career_page_urls` column; derive from website for UX continuity.
            if company_result.get("website"):
                career_page = f"{company_result['website'].rstrip('/')}/careers"

        structured_jobs = {
            "jobs": formatted_jobs,
            "company_info": {
                "name": company_result.get("name", company_name) if company_result else company_name,
                "career_page": career_page,
                "general_advice": f"Found {len(formatted_jobs)} active job{'s' if len(formatted_jobs) != 1 else ''} at {company_name}." if formatted_jobs else f"No active jobs found for {company_name} in the last 60 days. Check their career page for latest openings.",
                "search_status": f"Found {len(formatted_jobs)} active jobs from database" if formatted_jobs else "No active jobs in database"
            }
        }

        logger.info(f"✅ DB jobs fetched for {company_name}: {len(formatted_jobs)} jobs")

        return {
            "success": True,
            "company_name": company_name,
            "source": "db",
            "structured_jobs": structured_jobs,
            "job_count": len(formatted_jobs),
            "search_context": search_context,
            "timestamp": datetime.utcnow().isoformat()
        }

    except HTTPException:
        raise
    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling in request path; keep failures actionable.
        logger.error(f"Error fetching jobs for {company_name}: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to fetch jobs: {str(e)}")

