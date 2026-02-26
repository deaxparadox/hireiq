# backend/routes/portfolio_routes.py

import logging
import hashlib
import json
from datetime import datetime, timedelta
from fastapi import APIRouter, HTTPException, Request
from typing import Optional, Dict, Any
from models.portfolio_schemas import PortfolioRequest, PortfolioResponse, PortfolioTemplate, FIELD_DISPLAY_MAP
from services.user.portfolio_service import portfolio_service
from utils.db_auth import get_user_profile

# FIXED: Import the authentication helper like main.py does
from middleware.auth import get_current_user
from middleware.rate_limit import limiter

logger = logging.getLogger(__name__)

# Simple in-memory cache for portfolios
portfolio_cache: Dict[str, Dict[str, Any]] = {}
CACHE_EXPIRY_HOURS = 168  # 7 days

def get_cache_key(user_id: str, profile_data: Dict[str, Any]) -> str:
    """Generate cache key based on user ID and profile hash"""
    profile_json = json.dumps(profile_data, sort_keys=True)
    profile_hash = hashlib.md5(profile_json.encode()).hexdigest()[:8]
    return f"portfolio_{user_id}_{profile_hash}"

def get_cached_portfolio(cache_key: str) -> Optional[PortfolioResponse]:
    """Get cached portfolio if not expired"""
    if cache_key not in portfolio_cache:
        logger.info(f"📭 No cache entry found for: {cache_key}")
        return None
    
    cached_data = portfolio_cache[cache_key]
    cached_at = datetime.fromisoformat(cached_data['cached_at'])
    expiry_time = cached_at + timedelta(hours=CACHE_EXPIRY_HOURS)
    
    if datetime.now() > expiry_time:
        logger.info(f"⏰ Cache expired for: {cache_key}")
        del portfolio_cache[cache_key]
        return None
    
    logger.info(f"✅ Cache hit for: {cache_key}")
    # Convert dict back to PortfolioResponse
    try:
        from models.portfolio_schemas import PortfolioResponse
        return PortfolioResponse(**cached_data['portfolio'])
    except Exception as e:
        logger.warning(f"Failed to deserialize cached portfolio: {e}")
        del portfolio_cache[cache_key]
        return None

def cache_portfolio(cache_key: str, portfolio: PortfolioResponse) -> None:
    """Cache portfolio response"""
    portfolio_cache[cache_key] = {
        'portfolio': portfolio.dict(),
        'cached_at': datetime.now().isoformat()
    }
    logger.info(f"💾 Cached portfolio: {cache_key}")

router = APIRouter(prefix="/portfolio", tags=["portfolio"])

@router.post("/generate", response_model=PortfolioResponse)
@limiter.limit("5/minute")
async def generate_portfolio(
    portfolio_request: PortfolioRequest,
    request: Request
):
    """
    Generate a structured portfolio presentation from profile data.
    
    This endpoint:
    1. Checks if user is authenticated (via get_current_user)
    2. If authenticated, fetches their saved profile from database
    3. Merges database profile with any provided data
    4. Analyzes the profile to detect persona/profession
    5. Selects appropriate template (engineer, designer, etc.)
    6. Generates structured sections with field ordering
    7. Creates professional narrative summary
    8. Returns complete portfolio schema for frontend rendering
    """
    
    try:
        logger.info(f"📋 Portfolio generation requested")
        logger.info(f"📊 Request has {len(portfolio_request.profile_data)} fields provided")
        
        profile_data = portfolio_request.profile_data or {}
        
        # FIXED: Use the same authentication pattern as main.py
        current_user = get_current_user(request)
        
        if current_user:
            # Authenticated user - get their data
            user_id = current_user.id
            user_email = current_user.email
            
            logger.info(f"👤 Authenticated user: {user_email} (ID: {user_id})")
            
            # Fetch profile from database
            try:
                db_profile = await get_user_profile(user_id)
                
                if db_profile:
                    logger.info(f"📊 Found database profile with {len(db_profile)} fields")
                    
                    # Remove metadata fields that shouldn't be in portfolio
                    metadata_fields = ['id', 'user_id', 'created_at', 'updated_at', 'email']
                    for field in metadata_fields:
                        db_profile.pop(field, None)
                    
                    # Log what we found
                    filled_db_fields = [k for k, v in db_profile.items() if v]
                    logger.info(f"📊 Database has {len(filled_db_fields)} filled fields: {filled_db_fields[:5]}...")
                    
                    # Merge: database profile as base, request data overwrites
                    profile_data = {**db_profile, **profile_data}
                    logger.info(f"🔄 Merged profile has {len(profile_data)} total fields")
                else:
                    logger.info("📭 No database profile found for user")
                    
            except Exception as e:
                logger.warning(f"⚠️ Could not fetch database profile: {e}")
                # Continue with just the provided data
        else:
            # Anonymous/unauthenticated request
            logger.info("📭 Anonymous/unauthenticated portfolio request")
            logger.info("   Using only provided profile data")
        
        # Log final profile composition
        filled_fields = [k for k, v in profile_data.items() if v]
        logger.info(f"📊 Final profile composition:")
        logger.info(f"   - Total fields: {len(profile_data)}")
        logger.info(f"   - Filled fields: {len(filled_fields)}")
        logger.info(f"   - Key fields: {filled_fields[:10]}")
        
        # Check cache first (only for authenticated users)
        portfolio = None
        if current_user:
            cache_key = get_cache_key(current_user.id, profile_data)
            portfolio = get_cached_portfolio(cache_key)
        
        if not portfolio:
            # Generate portfolio using the service
            logger.info("🚀 Generating new portfolio...")
            portfolio = await portfolio_service.generate_portfolio(
                profile_data=profile_data,
                include_narrative=portfolio_request.include_narrative,
                template_override=portfolio_request.template_override
            )
            
            # Cache the result (only for authenticated users)
            if current_user:
                cache_portfolio(cache_key, portfolio)
        
        logger.info(f"✅ Portfolio generated successfully:")
        logger.info(f"   - Template: {portfolio.template}")
        logger.info(f"   - Persona: {portfolio.persona}")
        logger.info(f"   - Sections: {len(portfolio.sections)}")
        logger.info(f"   - Confidence: {portfolio.confidence:.2f}")
        logger.info(f"   - Completion: {portfolio.metadata.get('completion_percentage', 0):.1f}%")
        
        return portfolio
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Portfolio generation failed: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Failed to generate portfolio: {str(e)}"
        )

@router.post("/regenerate", response_model=PortfolioResponse)
@limiter.limit("5/minute")
async def regenerate_portfolio(
    portfolio_request: PortfolioRequest,
    request: Request
):
    """
    Force regeneration of portfolio, bypassing cache.
    Useful when user wants fresh insights or updated analysis.
    """
    
    try:
        logger.info(f"🔄 Portfolio regeneration requested")
        
        profile_data = portfolio_request.profile_data or {}
        
        # Get current user
        current_user = get_current_user(request)
        
        if current_user:
            user_id = current_user.id
            user_email = current_user.email
            
            logger.info(f"👤 Regenerating for user: {user_email} (ID: {user_id})")
            
            # Fetch and merge profile data (same logic as generate)
            try:
                db_profile = await get_user_profile(user_id)
                
                if db_profile:
                    # Remove metadata fields
                    metadata_fields = ['id', 'user_id', 'created_at', 'updated_at', 'email']
                    for field in metadata_fields:
                        db_profile.pop(field, None)
                    
                    # Merge profiles
                    profile_data = {**db_profile, **profile_data}
                    logger.info(f"🔄 Merged profile for regeneration")
                    
            except Exception as e:
                logger.warning(f"⚠️ Could not fetch database profile for regeneration: {e}")
        else:
            logger.info("📭 Anonymous regeneration request")
        
        # Clear any existing cache for this user/profile combination
        if current_user:
            cache_key = get_cache_key(current_user.id, profile_data)
            if cache_key in portfolio_cache:
                del portfolio_cache[cache_key]
                logger.info(f"🗑️ Cleared cache for regeneration: {cache_key}")
        
        # Force fresh generation
        logger.info("🚀 Forcing fresh portfolio generation...")
        portfolio = await portfolio_service.generate_portfolio(
            profile_data=profile_data,
            include_narrative=portfolio_request.include_narrative,
            template_override=portfolio_request.template_override
        )
        
        # Cache the new result
        if current_user:
            cache_portfolio(cache_key, portfolio)
            logger.info("💾 Cached regenerated portfolio")
        
        logger.info(f"✅ Portfolio regenerated successfully:")
        logger.info(f"   - Template: {portfolio.template}")
        logger.info(f"   - Persona: {portfolio.persona}")
        logger.info(f"   - Sections: {len(portfolio.sections)}")
        
        return portfolio
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Portfolio regeneration failed: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Failed to regenerate portfolio: {str(e)}"
        )

@router.get("/templates")
async def get_available_templates():
    """
    Get list of available portfolio templates.
    Useful for UI to show template options.
    """
    
    templates = [
        {
            "id": template.value,
            "name": template.value.replace("_profile", "").replace("_", " ").title(),
            "description": f"Optimized for {template.value.replace('_profile', '').replace('_', ' ').title()} professionals"
        }
        for template in PortfolioTemplate
    ]
    
    return {
        "templates": templates,
        "default": PortfolioTemplate.DYNAMIC.value,
        "count": len(templates)
    }

@router.get("/field-mappings")
async def get_field_mappings():
    """
    Get field display mappings for frontend.
    Returns labels, types, and icons for all profile fields.
    """
    
    return {
        "mappings": FIELD_DISPLAY_MAP,
        "total_fields": len(FIELD_DISPLAY_MAP),
        "categories": {
            "essential": ["current_role", "career_goal", "skills", "years_experience"],
            "experience": ["current_company", "project_experience", "achievements", "certifications"],
            "preferences": ["work_preferences", "target_industry", "target_company_type", "location"],
            "personality": ["communication_style", "teamwork_leadership", "adaptability_creativity", "personality_type"],
            "additional": ["portfolio_links", "published_works", "languages", "interests_hobbies"]
        }
    }

@router.get("/preview/{user_id}")
async def preview_portfolio(user_id: str, request: Request):
    """
    Preview a user's portfolio (requires authentication).
    This endpoint is for viewing other users' portfolios if made public.
    """
    
    # Check if requester is authenticated
    current_user = get_current_user(request)
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")
    
    try:
        # For now, users can only preview their own portfolio
        # In future, add privacy settings check here
        if current_user.id != user_id:
            logger.warning(f"User {current_user.id} attempted to view portfolio of {user_id}")
            raise HTTPException(status_code=403, detail="Cannot view other users' portfolios")
        
        # Get the user's profile
        profile = await get_user_profile(user_id)
        
        if not profile:
            raise HTTPException(status_code=404, detail="Profile not found")
        
        # Remove metadata fields
        metadata_fields = ['id', 'user_id', 'created_at', 'updated_at', 'email']
        for field in metadata_fields:
            profile.pop(field, None)
        
        # Generate portfolio
        portfolio = await portfolio_service.generate_portfolio(
            profile_data=profile,
            include_narrative=True,
            template_override=None
        )
        
        return portfolio
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Portfolio preview failed: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to preview portfolio: {str(e)}")