# backend/routes/portfolio_routes.py

import logging
from fastapi import APIRouter, HTTPException, Request
from typing import Optional
from models.portfolio_schemas import PortfolioRequest, PortfolioResponse, PortfolioTemplate, FIELD_DISPLAY_MAP
from services.portfolio_service import portfolio_service
from utils.db_auth import get_user_profile

# FIXED: Import the authentication helper like main.py does
from middleware.auth import get_current_user

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/portfolio", tags=["portfolio"])

@router.post("/generate", response_model=PortfolioResponse)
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
        
        # Generate portfolio using the service
        portfolio = await portfolio_service.generate_portfolio(
            profile_data=profile_data,
            include_narrative=portfolio_request.include_narrative,
            template_override=portfolio_request.template_override
        )
        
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