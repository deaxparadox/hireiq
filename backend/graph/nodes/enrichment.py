# backend/graph/nodes/enrichment.py
"""
Enhanced enrichment with intelligent insights generation and explainability
"""

from graph.state import ConversationState
from core.llm import llm
from core.metrics import track_node_execution
from middleware.error_handler import get_error_handler
from utils.workflow_monitor import track_node
from utils.db_auth import get_user_profile
from typing import Dict, List, Optional
import logging

logger = logging.getLogger(__name__)
error_handler = get_error_handler("enrichment")

@track_node_execution("enrichment")
async def enrich_results(state: ConversationState) -> ConversationState:
    """Enhanced result enrichment with intelligent insights"""
    
    thread_id = state.get("thread_id", "unknown")
    companies = state.get("query_results", {}).get("companies", [])
    search_params = state.get("query_results", {}).get("search_params", {})
    profile = state.get("profile", {})
    
    # Get comprehensive user context for intelligent matching
    conversation_context = state.get("conversation_context", {})
    current_message = conversation_context.get("current_message", "")
    extracted_fields = state.get("extracted_fields", {})
    
    # SECURITY FIX: Fetch fresh user profile from database for personalized matching
    user_id = state.get("user_id")
    authenticated = state.get("authenticated", False)
    fresh_db_profile = {}
    
    if authenticated and user_id:
        try:
            fresh_db_profile = await get_user_profile(user_id) or {}
            logger.info(f"[{thread_id}] 💾 Fetched fresh profile from database: {len(fresh_db_profile)} fields")
            logger.info(f"[{thread_id}] 💾 Database profile keys: {list(fresh_db_profile.keys())}")
        except Exception as e:
            logger.warning(f"[{thread_id}] ⚠️ Failed to fetch user profile from database: {e}")
            fresh_db_profile = {}
    else:
        logger.info(f"[{thread_id}] 👤 No authentication - using conversation state profile")
        fresh_db_profile = profile  # Fallback to conversation state for anonymous users
    
    logger.info(f"🚨🚨🚨 ENRICHMENT FUNCTION CALLED: Thread {thread_id}, Companies: {len(companies)}")
    
    # Track enrichment execution
    track_node(thread_id, "enrichment", "started", {"companies_count": len(companies)})
    
    logger.info(f"🔥🔥🔥 ENRICHMENT NODE CALLED: Thread {thread_id}")
    logger.info(f"[{thread_id}] Enriching {len(companies)} companies")
    logger.info(f"[{thread_id}] Conversation profile keys: {list(profile.keys()) if profile else 'Empty'}")
    logger.info(f"[{thread_id}] Fresh database profile keys: {list(fresh_db_profile.keys()) if fresh_db_profile else 'Empty'}")
    logger.info(f"[{thread_id}] Search params: {search_params}")
    
    try:
        if not companies:
            state["enriched_results"] = []
            # Add workflow state marker even for empty results
            state["enrichment_completed"] = True
            state["workflow_step"] = "enrichment_complete_empty"
            logger.info(f"[{thread_id}] Enrichment complete - no companies to enrich")
            return state
        
        enriched = []
        
        logger.info(f"[{thread_id}] 🔄 Starting enrichment loop for {len(companies)} companies")
        for i, company in enumerate(companies):
            logger.info(f"[{thread_id}] 🔄 Processing company {i+1}/{len(companies)}")
            enriched_company = company.copy()
            
            # DEBUG: Verify company doesn't already have match reasons
            existing_match_reasons = company.get("match_reasons")
            company_name = company.get("name", "Unknown")
            logger.info(f"[{thread_id}] 🔍 Company {i+1}: {company_name}")
            
            if existing_match_reasons:
                logger.warning(f"[{thread_id}] ⚠️ Company {company_name} already has match reasons: {existing_match_reasons}")
            else:
                logger.info(f"[{thread_id}] ✅ Company {company_name} ready for enrichment (no existing match_reasons)")
            
            # PHASE 2 FIX: Ensure consistent industry field for UI display
            if not enriched_company.get("industry") and enriched_company.get("industries"):
                # Database companies might use "industries" array - take first one for UI consistency
                industries_array = enriched_company.get("industries", [])
                if industries_array and len(industries_array) > 0:
                    enriched_company["industry"] = industries_array[0]
                    logger.info(f"[{thread_id}] 🏭 Fixed industry field for {company_name}: {enriched_company['industry']}")
            
            # Add match reasons with comprehensive user context
            try:
                logger.info(f"[{thread_id}] 🔧 Generating match reasons for {company_name}...")
                
                # Build comprehensive user context with normalized/semantic data
                comprehensive_context = {
                    "profile": fresh_db_profile,  # SECURITY FIX: Use fresh database profile
                    "current_message": current_message,
                    "extracted_fields": extracted_fields,
                    "search_params": search_params,
                    # PHASE 2 ENHANCEMENT: Add rich normalized/semantic data
                    "normalized_fields": state.get("normalized_fields", {}),
                    "dimensions": state.get("dimensions", {}),
                    "conversation_context": conversation_context,
                    "active_context": state.get("active_context", {}),
                    "semantic_analysis": state.get("semantic_analysis", {}),
                    "trajectory": state.get("trajectory", {})
                }
                
                match_reasons = await _generate_match_reasons(company, comprehensive_context)
                enriched_company["match_reasons"] = match_reasons
                
                # DEBUG: Log enhanced match reasons for verification
                logger.info(f"[{thread_id}] ✨ ENHANCED MATCH REASONS for {company_name}: {match_reasons}")
            except Exception as e:
                logger.error(f"[{thread_id}] ❌ Failed to generate match reasons for {company_name}: {e}")
                enriched_company["match_reasons"] = [f"Good match based on your search criteria"]
                
            logger.info(f"[{thread_id}] ✅ Company {company_name} enrichment complete")
            
            # Calculate relevance score
            relevance_score = _calculate_relevance_score(company, search_params, profile)
            enriched_company["relevance_score"] = relevance_score
            
            # Add insights
            insights = _generate_company_insights(company, profile)
            enriched_company["insights"] = insights
            
            enriched.append(enriched_company)
        
        # Sort with database companies first, then by relevance within each group
        db_companies = [c for c in enriched if c.get("source") == "database"]
        llm_companies = [c for c in enriched if c.get("source") == "llm_generated"]
        
        # Sort each group by relevance score
        db_companies.sort(key=lambda x: x.get("relevance_score", 0), reverse=True)
        llm_companies.sort(key=lambda x: x.get("relevance_score", 0), reverse=True)
        
        # Combine: database companies first, then LLM companies
        enriched = db_companies + llm_companies
        
        state["enriched_results"] = enriched
        
        # Add workflow state marker
        state["enrichment_completed"] = True
        state["workflow_step"] = "enrichment_complete"
        
        logger.info(f"[{thread_id}] Enrichment complete - top relevance: {enriched[0].get('relevance_score', 0):.2f}")
        
        return state
        
    except Exception as e:
        error_id = error_handler.capture_error(e, thread_id=thread_id)
        logger.error(f"[{thread_id}] Enrichment error: {error_id}")
        
        # Fallback - return companies without enrichment but add basic match reasons
        logger.info(f"[{thread_id}] Applying fallback enrichment to {len(companies)} companies")
        
        enriched_fallback = []
        for company in companies:
            company_copy = company.copy()
            
            # PHASE 2 FIX: Ensure consistent industry field for UI display (fallback section)
            if not company_copy.get("industry") and company_copy.get("industries"):
                # Database companies might use "industries" array - take first one for UI consistency
                industries_array = company_copy.get("industries", [])
                if industries_array and len(industries_array) > 0:
                    company_copy["industry"] = industries_array[0]
                    logger.info(f"[{thread_id}] 🏭 FALLBACK: Fixed industry field for {company.get('name', 'Unknown')}: {company_copy['industry']}")
            
            # Generate basic match reasons using fallback function
            try:
                comprehensive_context = {
                    "profile": fresh_db_profile,  # SECURITY FIX: Use fresh database profile
                    "current_message": current_message,
                    "extracted_fields": extracted_fields,
                    "search_params": search_params,
                    # PHASE 2 ENHANCEMENT: Add rich normalized/semantic data
                    "normalized_fields": state.get("normalized_fields", {}),
                    "dimensions": state.get("dimensions", {}),
                    "conversation_context": conversation_context,
                    "active_context": state.get("active_context", {}),
                    "semantic_analysis": state.get("semantic_analysis", {}),
                    "trajectory": state.get("trajectory", {})
                }
                match_reasons = await _generate_match_reasons(company, comprehensive_context)
                company_copy["match_reasons"] = match_reasons
                logger.info(f"[{thread_id}] 🔄 FALLBACK MATCH REASONS for {company.get('name', 'Unknown')}: {match_reasons}")
            except Exception as fallback_error:
                logger.error(f"[{thread_id}] Even fallback failed for {company.get('name', 'Unknown')}: {fallback_error}")
                # Last resort - provide generic reason
                company_copy["match_reasons"] = ["Matches your search criteria"]
            
            enriched_fallback.append(company_copy)
        
        state["enriched_results"] = enriched_fallback
        return state

async def _generate_match_reasons(company: Dict, user_context: Dict) -> List[str]:
    """Generate intelligent, specific reasons why this company matches the user"""
    
    # Extract all user context components
    profile = user_context.get("profile", {})
    current_message = user_context.get("current_message", "")
    extracted_fields = user_context.get("extracted_fields", {})
    search_params = user_context.get("search_params", {})
    filters = search_params.get("filters", {})
    
    reasons = []
    company_name = company.get("name", "Unknown")
    
    # SMART ROUTING: Use appropriate matching method based on company source
    company_source = company.get("source", "database")

    if company_source == "llm_generated":
        # For LLM-generated companies, use LLM-based matching (since we're already making LLM calls)
        try:
            reasons = await _generate_enhanced_fallback_reasons(company, user_context)
            if reasons:
                return reasons[:2]
        except Exception as e:
            logger.warning(f"LLM-based matching failed for {company_name}: {e}")

    else:
        # For DATABASE companies, use structured data matching (58 columns of rich data!)
        reasons = _generate_structural_match_reasons(company, user_context)
        if reasons:
            return reasons[:2]
    
    # Legacy fallback functions removed - replaced with configuration-driven approach
    
    # Ensure we always have at least one reason
    if not reasons:
        reasons = [f"Strong match with {company_name} based on your career interests"]
    
    return reasons

# All legacy _analyze_*() functions removed - replaced with configuration-driven approach

# Configuration-driven field mappings for structural matching
FIELD_MAPPINGS = {
    "technical_skills": {
        "company_fields": ["tech_stack", "required_skills", "programming_languages"],
        "weight": 0.30,
        "similarity_func": "array_overlap_score",
        "priority": 1,
        "emoji": "🎯"
    },
    "experience_level": {
        "company_fields": ["experience_range", "seniority_level"],
        "weight": 0.25,
        "similarity_func": "experience_compatibility_score",
        "priority": 2,
        "emoji": "📈"
    },
    "company_stage": {
        "company_fields": ["company_type", "funding_status", "founded", "size"],
        "weight": 0.20,
        "similarity_func": "company_stage_score",
        "priority": 3,
        "emoji": "📈"
    },
    "industry_domain": {
        "company_fields": ["industry", "industries", "product_area"],
        "weight": 0.15,
        "similarity_func": "industry_alignment_score",
        "priority": 4,
        "emoji": "🎯"
    },
    "compensation": {
        "company_fields": ["salary_ranges", "employee_benefits", "equity_offered"],
        "weight": 0.10,
        "similarity_func": "compensation_alignment_score",
        "priority": 5,
        "emoji": "💰"
    }
}

def _generate_structural_match_reasons(company: Dict, user_context: Dict) -> List[str]:
    """Generate intelligent match reasons using structured database columns with dynamic field-based scoring"""
    
    # Extract user context - prioritize normalized_fields > extracted_fields > profile
    profile = user_context.get("profile", {})
    current_message = user_context.get("current_message", "")
    extracted_fields = user_context.get("extracted_fields", {})
    search_params = user_context.get("search_params", {})
    filters = search_params.get("filters", {})
    
    # PHASE 2 ENHANCEMENT: Extract rich normalized/semantic data
    normalized_fields = user_context.get("normalized_fields", {})
    dimensions = user_context.get("dimensions", {})
    active_context = user_context.get("active_context", {})
    semantic_analysis = user_context.get("semantic_analysis", {})
    
    # Build comprehensive user profile from normalized data (highest priority), then extracted, then profile
    user_profile = {
        "skills": normalized_fields.get("skills", extracted_fields.get("skills", profile.get("skills", []))),
        "current_role": normalized_fields.get("current_role", extracted_fields.get("current_role", profile.get("current_role", ""))),
        "years_experience": normalized_fields.get("years_experience", extracted_fields.get("years_experience", profile.get("years_experience", ""))),
        "career_goal": normalized_fields.get("career_goal", extracted_fields.get("career_goal", profile.get("career_goal", ""))),
        "target_industry": normalized_fields.get("target_industry", extracted_fields.get("target_industry", profile.get("target_industry", ""))),
        "target_company_type": normalized_fields.get("target_company_type", extracted_fields.get("target_company_type", profile.get("target_company_type", ""))),
        "location": normalized_fields.get("location", extracted_fields.get("location", profile.get("location_preference", ""))),
        "salary_expectation": profile.get("salary_expectation", ""),
        "work_preferences": profile.get("work_preferences", []),
        # PHASE 2: Add rich semantic fields
        "semantic_intent": semantic_analysis.get("intent", ""),
        "semantic_entities": semantic_analysis.get("entities", []),
        "conversation_context": active_context.get("active_filters", {}),
        "shown_companies": active_context.get("shown_companies", []),
        "dimensions_scores": dimensions
    }
    
    reasons = []
    company_name = company.get("name", "Unknown")
    
    # Calculate scores for each field mapping
    scored_matches = []
    
    for field_name, config in FIELD_MAPPINGS.items():
        try:
            score_result = _calculate_field_score(
                field_name, config, company, user_profile, current_message, filters
            )
            if score_result:
                scored_matches.append(score_result)
        except Exception as e:
            logger.warning(f"Field scoring failed for {field_name}: {e}")
            continue
    
    # Sort by score and priority, take top 2
    scored_matches.sort(key=lambda x: (x["score"], x["priority"]), reverse=True)
    
    # Generate reasons from top matches
    for match in scored_matches[:2]:
        if match["reason"]:
            reasons.append(match["reason"])
    
    # Fallback if no good matches found
    if not reasons:
        if company.get("industry") and user_profile.get("target_industry"):
            reasons = [f"🎯 Industry alignment: Active in {company.get('industry')} matching your interests"]
        else:
            reasons = [f"🏢 Company profile aligns with your search criteria"]
    
    return reasons

def _calculate_field_score(field_name: str, config: Dict, company: Dict, user_profile: Dict, current_message: str, filters: Dict) -> Dict:
    """Calculate score for a specific field mapping"""
    
    similarity_func = config["similarity_func"]
    company_fields = config["company_fields"]
    weight = config["weight"]
    priority = config["priority"]
    emoji = config["emoji"]
    
    # Get similarity function and calculate score
    if similarity_func == "array_overlap_score":
        score, reason = _array_overlap_score(field_name, company_fields, company, user_profile, current_message, emoji)
    elif similarity_func == "experience_compatibility_score":
        score, reason = _experience_compatibility_score(field_name, company_fields, company, user_profile, emoji)
    elif similarity_func == "company_stage_score":
        score, reason = _company_stage_score(field_name, company_fields, company, user_profile, emoji)
    elif similarity_func == "industry_alignment_score":
        score, reason = _industry_alignment_score(field_name, company_fields, company, user_profile, filters, emoji)
    elif similarity_func == "compensation_alignment_score":
        score, reason = _compensation_alignment_score(field_name, company_fields, company, user_profile, current_message, emoji)
    else:
        return None
    
    if score > 0:
        return {
            "field_name": field_name,
            "score": score * weight,  # Apply weight to final score
            "reason": reason,
            "priority": priority
        }
    return None

def _array_overlap_score(field_name: str, company_fields: List[str], company: Dict, user_profile: Dict, current_message: str, emoji: str) -> tuple:
    """Calculate overlap score for array fields like skills, tech stack"""
    
    # PHASE 2 ENHANCEMENT: Get user skills from normalized data + semantic entities
    user_skills = set()
    
    # Priority 1: Normalized skills (highest quality)
    if user_profile.get("skills"):
        skills = user_profile["skills"]
        # Handle both string and list cases safely
        if isinstance(skills, list):
            user_skills.update([str(skill).lower().strip() for skill in skills if skill and isinstance(skill, (str, int, float))])
        elif isinstance(skills, str):
            user_skills.add(skills.lower().strip())
    
    # Priority 2: Semantic entities (extracted by NLP)
    semantic_entities = user_profile.get("semantic_entities", [])
    if semantic_entities:
        for entity in semantic_entities:
            if isinstance(entity, dict) and entity.get("type") == "skill":
                user_skills.add(entity.get("text", "").lower().strip())
            elif isinstance(entity, str):
                user_skills.add(entity.lower().strip())
    
    # Priority 3: Extract tech skills from current message (fallback)
    if current_message:
        tech_keywords = ["python", "rust", "javascript", "js", "react", "kubernetes", "aws", "docker", 
                        "blockchain", "devops", "architect", "cto", "engineering", "ai", "web3", "node",
                        "typescript", "go", "java", "c++", "machine learning", "data science", "vue", "angular"]
        for keyword in tech_keywords:
            if keyword in current_message.lower():
                user_skills.add(keyword)
    
    # Priority 4: Use dimension scores for enhanced matching
    dimensions_scores = user_profile.get("dimensions_scores", {})
    if dimensions_scores and "technical_skills" in dimensions_scores:
        dimension_skills = dimensions_scores.get("technical_skills", {}).get("extracted_values", [])
        if dimension_skills:
            # Handle both string and list cases safely
            user_skills.update([str(skill).lower().strip() for skill in dimension_skills if skill and isinstance(skill, (str, int, float))])
    
    if not user_skills:
        return 0, ""
    
    # Check each company field for matches
    best_matches = []
    best_field = ""
    
    for field in company_fields:
        company_values = company.get(field, [])
        if not company_values:
            continue
            
        matches = []
        for value in company_values:
            if value and value.lower().strip() in user_skills:
                matches.append(value)
        
        if len(matches) > len(best_matches):
            best_matches = matches
            best_field = field
    
    if not best_matches:
        return 0, ""
    
    # Calculate score based on number and quality of matches
    match_count = len(best_matches)
    if match_count >= 3:
        score = 1.0
        reason = f"{emoji} Perfect tech alignment: Your {', '.join(best_matches[:3])} expertise directly matches their {best_field.replace('_', ' ')}"
    elif match_count == 2:
        score = 0.8
        reason = f"{emoji} Strong tech match: Your {' and '.join(best_matches)} skills align with their {best_field.replace('_', ' ')}"
    elif match_count == 1:
        score = 0.6
        reason = f"{emoji} Key technology fit: Your {best_matches[0]} expertise matches their {best_field.replace('_', ' ')}"
    else:
        return 0, ""
    
    return score, reason

def _experience_compatibility_score(field_name: str, company_fields: List[str], company: Dict, user_profile: Dict, emoji: str) -> tuple:
    """Calculate experience level compatibility score"""
    
    user_years = user_profile.get("years_experience", "")
    user_role = str(user_profile.get("current_role", "")).lower()
    
    # Convert user years to int
    user_years_int = 0
    if user_years:
        try:
            user_years_int = int(str(user_years).replace("+", "").strip())
        except:
            pass
    
    if user_years_int == 0 and not user_role:
        return 0, ""
    
    # Check experience_range
    exp_range = company.get("experience_range", "")
    if exp_range and user_years_int > 0:
        if "+" in exp_range:
            min_exp = int(exp_range.replace("+", "").replace("years", "").strip())
            if user_years_int >= min_exp:
                score = 1.0
                reason = f"{emoji} Experience match: Your {user_years_int} years perfectly fits their {exp_range} requirement"
                return score, reason
        elif "-" in exp_range:
            try:
                min_exp, max_exp = [int(x.strip()) for x in exp_range.replace("years", "").split("-")]
                if min_exp <= user_years_int <= max_exp:
                    score = 1.0
                    reason = f"{emoji} Perfect experience fit: Your {user_years_int} years aligns with their {exp_range} range"
                    return score, reason
            except:
                pass
    
    # Check seniority level
    seniority_level = str(company.get("seniority_level", "")).lower()
    if seniority_level and user_role:
        senior_keywords = ["senior", "lead", "principal", "staff", "director", "vp", "cto", "architect"]
        mid_keywords = ["mid", "intermediate"]
        
        user_is_senior = any(keyword in user_role for keyword in senior_keywords)
        user_is_mid = any(keyword in user_role for keyword in mid_keywords)
        
        if "senior" in seniority_level and user_is_senior:
            score = 0.9
            reason = f"{emoji} Seniority alignment: Your {user_role} experience matches their senior-level requirements"
            return score, reason
        elif "mid" in seniority_level and (user_is_mid or (user_years_int >= 2 and user_years_int <= 5)):
            score = 0.8
            reason = f"{emoji} Level match: Your experience level aligns with their mid-level position requirements"
            return score, reason
        elif "junior" in seniority_level and user_years_int <= 2:
            score = 0.7
            reason = f"{emoji} Career stage fit: Perfect entry-level opportunity for your experience level"
            return score, reason
    
    return 0, ""

def _company_stage_score(field_name: str, company_fields: List[str], company: Dict, user_profile: Dict, emoji: str) -> tuple:
    """Calculate company stage alignment score"""
    
    target_company_type = str(user_profile.get("target_company_type", "")).lower()
    user_career_goal = str(user_profile.get("career_goal", "")).lower()
    
    # Check company type alignment
    company_type = str(company.get("company_type", "")).lower()
    if company_type and target_company_type:
        if company_type == target_company_type:
            stage_benefits = {
                "startup": "high-impact early-stage experience with significant equity potential",
                "scaleup": "proven product-market fit with rapid growth opportunities",
                "enterprise": "established resources and structured career development"
            }
            benefit = stage_benefits.get(company_type, f"{company_type} stage alignment")
            score = 1.0
            reason = f"{emoji} Perfect stage match: {company_type.title()} environment offers {benefit}"
            return score, reason
    
    # Check funding status for growth-oriented users
    funding_status = company.get("funding_status", {})
    if isinstance(funding_status, dict) and funding_status:
        funding_stage = str(funding_status.get("stage", "")).lower()
        if funding_stage and any(keyword in user_career_goal for keyword in ["growth", "scale", "equity", "leadership"]):
            growth_indicators = {
                "series a": "early growth phase with strong leadership opportunities",
                "series b": "scaling phase perfect for senior technical leadership",
                "series c": "mature growth stage with substantial equity upside potential"
            }
            if funding_stage in growth_indicators:
                score = 0.8
                reason = f"{emoji} Growth opportunity: {funding_stage.title()} funding indicates {growth_indicators[funding_stage]}"
                return score, reason
    
    # Check company age for startup/early stage preferences
    founded = company.get("founded")
    if founded and isinstance(founded, int):
        company_age = 2025 - founded
        if company_age <= 2 and "startup" in target_company_type:
            score = 0.9
            reason = f"{emoji} Early stage opportunity: Founded in {founded}, perfect timing to shape company direction"
            return score, reason
        elif 3 <= company_age <= 7 and any(keyword in target_company_type for keyword in ["scaleup", "growth"]):
            score = 0.7
            reason = f"{emoji} Scaling phase: {company_age}-year track record with continued high-growth potential"
            return score, reason
    
    return 0, ""

def _industry_alignment_score(field_name: str, company_fields: List[str], company: Dict, user_profile: Dict, filters: Dict, emoji: str) -> tuple:
    """Calculate industry alignment score"""
    
    # PHASE 2 ENHANCEMENT: Use normalized industry data + semantic context
    target_industry = str(user_profile.get("target_industry", "")).lower()
    search_industry_raw = filters.get("industry", "")
    # Handle both string and list cases safely
    if isinstance(search_industry_raw, list):
        search_industry = str(search_industry_raw[0]).lower() if search_industry_raw else ""
    else:
        search_industry = str(search_industry_raw).lower()
    
    # Get semantic intent for industry preferences
    semantic_intent = user_profile.get("semantic_intent", "")
    conversation_context = user_profile.get("conversation_context", {})
    
    # Extract industry preferences from dimensions if available
    dimensions_scores = user_profile.get("dimensions_scores", {})
    preferred_industries = []
    if dimensions_scores and "industry_domain" in dimensions_scores:
        dimension_industries = dimensions_scores.get("industry_domain", {}).get("extracted_values", [])
        if dimension_industries:
            preferred_industries.extend([ind.lower().strip() for ind in dimension_industries if ind])
    
    # Check primary industry
    company_industry = str(company.get("industry", "")).lower()
    if company_industry:
        if target_industry and target_industry in company_industry:
            score = 1.0
            reason = f"{emoji} Industry expertise: Direct experience in {company.get('industry')} aligns with your career focus"
            return score, reason
        elif search_industry and search_industry in company_industry:
            score = 0.8
            reason = f"{emoji} Sector match: Active in {company.get('industry')} sector as requested"
            return score, reason
    
    # Check multiple industries
    industries = company.get("industries", [])
    if industries and target_industry:
        matching_industries = [ind for ind in industries if target_industry in ind.lower()]
        if matching_industries:
            score = 0.9
            reason = f"{emoji} Multi-sector opportunity: Operations in {', '.join(matching_industries[:2])} matching your interests"
            return score, reason
    
    # Check product area
    product_area = str(company.get("product_area", "")).lower()
    if product_area and target_industry:
        if target_industry in product_area or any(keyword in product_area for keyword in target_industry.split()):
            score = 0.7
            reason = f"{emoji} Product focus: {company.get('product_area')} directly aligns with your {target_industry} interests"
            return score, reason
    
    return 0, ""

def _compensation_alignment_score(field_name: str, company_fields: List[str], company: Dict, user_profile: Dict, current_message: str, emoji: str) -> tuple:
    """Calculate compensation alignment score"""
    
    # Check for compensation mentions in user message
    wants_high_comp = any(keyword in current_message.lower() for keyword in ["500k", "1m", "500-1m", "high salary", "competitive salary"])
    wants_equity = any(keyword in current_message.lower() for keyword in ["equity", "stock", "options", "ownership", "tokens"])
    wants_benefits = any(keyword in current_message.lower() for keyword in ["benefits", "health", "learning", "budget"])
    
    if not (wants_high_comp or wants_equity or wants_benefits):
        return 0, ""
    
    # Check salary ranges
    salary_ranges = company.get("salary_ranges", {})
    if isinstance(salary_ranges, dict) and wants_high_comp:
        for role, salary_range in salary_ranges.items():
            if salary_range and isinstance(salary_range, dict):
                max_salary = salary_range.get("max", 0)
                if max_salary >= 500000:
                    score = 1.0
                    reason = f"{emoji} Compensation match: {role} salary range reaches ${max_salary:,}, aligning with your expectations"
                    return score, reason
    
    # Check employee benefits
    employee_benefits = company.get("employee_benefits", {})
    if isinstance(employee_benefits, dict):
        if wants_equity and employee_benefits.get("stock_options", False):
            score = 0.9
            reason = f"{emoji} Equity opportunity: Company offers stock options and equity participation"
            return score, reason
        
        learning_budget = employee_benefits.get("learning_budget", 0)
        if wants_benefits and learning_budget and learning_budget > 2000:
            score = 0.7
            reason = f"{emoji} Development investment: ${learning_budget:,} annual learning budget supports continuous growth"
            return score, reason
    
    # Check equity offered
    equity_offered = company.get("equity_offered", {})
    if isinstance(equity_offered, dict) and wants_equity:
        equity_range = equity_offered.get("range", "")
        if equity_range:
            score = 0.8
            reason = f"{emoji} Equity package: Competitive equity range of {equity_range} for early employees"
            return score, reason
    
    return 0, ""

# Legacy hardcoded functions removed - now using configuration-driven approach above

# All legacy hardcoded structural functions removed - using configuration-driven approach

# All legacy _analyze_*_alignment() functions removed - replaced with configuration-driven approach

async def _generate_enhanced_fallback_reasons(company: Dict, user_context: Dict) -> List[str]:
    """PHASE 2 ENHANCED: Use structural matching for LLM companies with rich data, fallback to LLM generation"""
    
    company_name = company.get("name", "Unknown")
    
    # PHASE 2 IMPROVEMENT: Try structural matching first since LLM companies now have rich structured data
    # Check if company has sufficient structured data for structural matching
    has_rich_structured_data = (
        company.get("tech_stack") or 
        company.get("required_skills") or 
        company.get("seniority_level") or 
        company.get("experience_range")
    )
    
    if has_rich_structured_data:
        # Use the same structural matching logic as database companies!
        structural_reasons = _generate_structural_match_reasons(company, user_context)
        if structural_reasons:
            return structural_reasons[:2]
    
    # FALLBACK: If no structured data, use LLM-based matching (legacy approach)
    # Extract user context components
    profile = user_context.get("profile", {})
    current_message = user_context.get("current_message", "")
    extracted_fields = user_context.get("extracted_fields", {})
    search_params = user_context.get("search_params", {})
    filters = search_params.get("filters", {})
    
    # Build comprehensive context for LLM analysis
    company_info = {
        "name": company_name,
        "description": company.get("description", "")[:300],  # Extended description
        "industry": company.get("industry") or (company.get("industries", []) and company.get("industries", [])[0]),
        "location": company.get("location", ""),
        "company_type": company.get("company_type", ""),
        "tech_stack": company.get("tech_stack", [])[:8],  # More tech stack info
        "size": company.get("size", ""),
        "founded": company.get("founded", None),
        "required_skills": company.get("required_skills", [])
    }
    
    # Build comprehensive user profile prioritizing extracted data from current message
    complete_user_profile = {
        # PRIORITY: From extracted fields (current message analysis)
        "skills": extracted_fields.get("skills", profile.get("skills", [])),
        "current_role": extracted_fields.get("current_role", profile.get("current_role", "")),
        "target_role": extracted_fields.get("target_role", profile.get("target_role", "")),
        "years_experience": extracted_fields.get("years_experience", profile.get("years_experience", "")),
        "career_goal": extracted_fields.get("career_goal", profile.get("career_goal", "")),
        "target_industry": extracted_fields.get("target_industry", profile.get("target_industry", "")),
        "target_company_type": extracted_fields.get("target_company_type", profile.get("target_company_type", "")),
        "location": extracted_fields.get("location", profile.get("location_preference", "")),

        # SECONDARY: From sidebar profile (if available)
        "soft_skills": profile.get("soft_skills", []),
        "work_preferences": profile.get("work_preferences", []),
        "education": profile.get("education", []),
        "certifications": profile.get("certifications", []),
        "salary_expectation": profile.get("salary_expectation", ""),

        # CAREER PRIORITIES (1-5 ratings)
        "priorities": {
            "purpose_culture": profile.get("purpose_culture_priority"),
            "diversity_inclusion": profile.get("diversity_inclusion_priority"),
            "career_growth": profile.get("career_growth_priority"),
            "work_life_balance": profile.get("work_life_balance_priority"),
            "tech_stack": profile.get("tech_stack_priority"),
            "location_flexibility": profile.get("location_flexibility_priority")
        },

        # CONTEXT: From current message and search
        "current_message": current_message,
        "search_focus": {
            "industry": filters.get("industry", ""),
            "location": filters.get("location", ""),
            "company_type": filters.get("company_type", "")
        }
    }
    
    try:
        # Generate intelligent match reasons using LLM
        
        # Build priority context string
        priorities = complete_user_profile.get('priorities', {})
        priority_text = ""
        priority_labels = {
            'purpose_culture': 'Purpose & Culture',
            'diversity_inclusion': 'Diversity & Inclusion',
            'career_growth': 'Career Growth',
            'work_life_balance': 'Work-Life Balance',
            'tech_stack': 'Tech Stack & Innovation',
            'location_flexibility': 'Location Flexibility'
        }

        top_priorities = []
        for key, value in priorities.items():
            if value and value >= 4:  # High priority (4 or 5)
                label = priority_labels.get(key, key)
                top_priorities.append(f"{label} (rated {value}/5)")

        if top_priorities:
            priority_text = f"\nTop Career Priorities: {', '.join(top_priorities)}"

        # Use LLM to generate intelligent match reasons with comprehensive context
        match_prompt = f"""You are an expert career advisor analyzing company-candidate fit.

COMPANY PROFILE:
Name: {company_info['name']}
Industry: {company_info['industry']}
Type: {company_info['company_type']} | Size: {company_info['size']}
Location: {company_info['location']}
Founded: {company_info['founded']}
Tech Stack: {', '.join(company_info['tech_stack']) if company_info['tech_stack'] else 'Not specified'}
Required Skills: {', '.join(company_info['required_skills']) if company_info['required_skills'] else 'Not specified'}
Description: {company_info['description']}

CANDIDATE PROFILE:
Technical Skills: {', '.join(complete_user_profile['skills']) if complete_user_profile['skills'] else 'Not specified'}
Current Role: {complete_user_profile['current_role'] or 'Not specified'}
Target Role: {complete_user_profile['target_role'] or 'Not specified'}
Experience: {complete_user_profile['years_experience']} years
Career Goal: {complete_user_profile['career_goal'] or 'Not specified'}
Target Industry: {complete_user_profile['target_industry'] or 'Not specified'}
Location Preference: {complete_user_profile['location'] or 'Not specified'}{priority_text}

CURRENT SEARCH CONTEXT:
User Query: "{complete_user_profile['current_message']}"
Search Focus: {complete_user_profile['search_focus']['industry']} companies in {complete_user_profile['search_focus']['location']}

TASK: Generate exactly 2 compelling, specific match reasons based on CONCRETE ALIGNMENT between the candidate's profile and this company.
{f"IMPORTANT: Prioritize explaining how this company aligns with the candidate's top priorities: {', '.join(top_priorities)}" if top_priorities else ""}

CRITICAL REQUIREMENTS:
1. Write REAL, PERSONALIZED content - NO placeholder text, NO brackets, NO generic templates
2. When user profile is complete: Reference specific user skills/experience AND specific company attributes
3. When user profile is minimal: Focus on company strengths, industry opportunities, and general career benefits
4. Explain tangible benefits or opportunities 
5. Use these emojis: 🎯 for skills/tech alignment, 📈 for growth/career opportunity
6. Be 1-2 sentences maximum
7. NEVER use placeholder text like [Candidate's Skill] - if no specific skill, focus on company benefits

GOOD EXAMPLES:
🎯 Your experience in audio streaming technology directly aligns with Spotify's platform development needs
📈 As someone interested in music technology, you can contribute to innovative audio solutions in a fast-growing industry

BAD EXAMPLES (DO NOT USE):
🎯 Your [Candidate's Specific Technical Skill] aligns with [Company's needs]
📈 With [Candidate's Years] years of experience in [Field], you are positioned for [Role]

RESPONSE FORMAT:
- Start each reason with the emoji (🎯 or 📈)
- Write actual personalized content, not template placeholders
- Focus on real connections between the candidate and {company_info['name']}
- If candidate details are limited, emphasize industry fit and company opportunities"""
        
        response = await llm.ainvoke(match_prompt)
        generated_reasons = response.content.strip()
        
        # Parse the generated reasons into a list
        reasons = []
        for line in generated_reasons.split('\n'):
            line = line.strip()
            if line and ('🚀' in line or '📈' in line or '💰' in line or '🔧' in line or '🎯' in line):
                reasons.append(line)
        
        # PHASE 2 FIX: Filter out placeholder text and clean up LLM responses
        filtered_reasons = []
        for reason in reasons:
            # Check for placeholder patterns
            if any(placeholder in reason for placeholder in ['[Candidate', '[candidate', 'Candidate\'s Specific', 'Candidate\'s Years']):
                logger.warning(f"Filtering out placeholder text: {reason}")
                continue
            filtered_reasons.append(reason)
        
        reasons = filtered_reasons
        
        # Ensure we have at least one reason
        if not reasons and generated_reasons:
            # Try to extract any lines that look like match reasons
            lines = [line.strip() for line in generated_reasons.split('\n') if line.strip()]
            # Take first 2 non-empty lines and add emojis if missing, but filter placeholders
            for line in lines[:2]:
                # Skip placeholder text
                if any(placeholder in line for placeholder in ['[Candidate', '[candidate', 'Candidate\'s Specific', 'Candidate\'s Years']):
                    continue
                    
                if not any(emoji in line for emoji in ['🚀', '📈', '💰', '🔧', '🎯']):
                    # Add appropriate emoji based on content
                    if any(keyword in line.lower() for keyword in ['skill', 'tech', 'experience', 'expertise']):
                        line = f"🎯 {line}"
                    else:
                        line = f"📈 {line}"
                reasons.append(line)
        return reasons[:2] if reasons else []
        
    except Exception as e:
        logger.error(f"LLM match reason generation failed for {company_name}: {e}")
        
        # PHASE 2 FIX: Enhanced intelligent structural fallback for minimal profiles
        reasons = []
        
        # Industry alignment with specific benefits
        if filters.get("industry") and company_info.get("industry"):
            industry_benefits = {
                "Artificial Intelligence & Machine Learning": "cutting-edge AI innovation and career advancement",
                "Financial Technology": "fintech innovation and financial industry transformation",
                "Technology": "technology innovation and digital transformation"
            }
            benefit = industry_benefits.get(filters['industry'], "industry leadership and professional growth")
            reasons.append(f"🎯 Industry opportunity: Join {company_info['name']} to contribute to {benefit}")
        
        # Company stage and growth alignment
        if company_info.get("company_type"):
            stage = company_info["company_type"]
            size = company_info.get("size", "")
            if stage == "startup" or "startup" in size.lower():
                reasons.append(f"📈 Startup growth: Early-stage opportunity at {company_info['name']} to shape innovative products and gain significant experience")
            elif stage == "enterprise" or "enterprise" in size.lower():
                reasons.append(f"📈 Enterprise scale: Contribute to large-scale impact at {company_info['name']} with established resources and career development")
            elif stage in ["scaleup", "private"]:
                reasons.append(f"📈 Scaling opportunity: Join {company_info['name']} during their growth phase to advance your career while building innovative solutions")
        
        # Location and industry combination
        if not reasons and company_info.get("location") and company_info.get("industry"):
            reasons.append(f"🎯 Strategic location: {company_info['name']} offers excellent {company_info['industry']} opportunities in {company_info['location']}")
        
        # Always ensure we have reasons for any company
        if not reasons:
            reasons.append(f"🎯 Strong opportunity: {company_info['name']} offers excellent career potential in the {company_info.get('industry', 'technology')} sector")
        
        # Legacy stage checking (keeping original logic as backup)
        if company_info.get("company_type"):
            stage = company_info["company_type"]
            if stage in ["startup", "scaleup"] and len(reasons) < 2:
                reasons.append(f"📈 Growth stage: {stage.title()} offering high-impact opportunities")
        
        return reasons[:2] if reasons else ["🏢 Strong alignment with your career interests"]

def _calculate_relevance_score(company: Dict, search_params: Dict, profile: Dict) -> float:
    """Calculate relevance score for ranking"""
    
    score = 0.5  # Base score
    filters = search_params.get("filters", {})
    
    # Industry match (40% weight)
    if filters.get("industry") and company.get("industry"):
        filter_industry_raw = filters["industry"] or ""
        # Handle both string and list cases safely
        if isinstance(filter_industry_raw, list):
            filter_industry = str(filter_industry_raw[0]).lower() if filter_industry_raw else ""
        else:
            filter_industry = str(filter_industry_raw).lower()
        company_industry = str(company.get("industry") or "").lower()
        if filter_industry == company_industry:
            score += 0.4
        elif filter_industry in company_industry:
            score += 0.3
    
    # Location match (30% weight)
    if filters.get("location") and company.get("location"):
        filter_location_raw = filters["location"] or ""
        # Handle both string and list cases safely
        if isinstance(filter_location_raw, list):
            filter_location = str(filter_location_raw[0]).lower() if filter_location_raw else ""
        else:
            filter_location = str(filter_location_raw).lower()
        company_location = str(company.get("location") or "").lower()
        if filter_location in company_location:
            score += 0.3
    
    # Company type match (20% weight)
    if filters.get("company_type") and company.get("company_type"):
        if filters["company_type"] == company["company_type"]:
            score += 0.2
    
    # Profile alignment (10% weight)
    if profile.get("years_experience") and company.get("experience_range"):
        score += 0.1
    
    return min(score, 1.0)

def _generate_company_insights(company: Dict, profile: Dict) -> List[str]:
    """Generate actionable insights about the company"""
    
    insights = []
    
    # Growth stage insight
    if company.get("company_type") == "startup":
        insights.append("Early-stage company with high growth potential")
    elif company.get("company_type") == "scaleup":
        insights.append("Scaling company with established product-market fit")
    
    # Industry insights
    industry = (company.get("industry") or "").lower()
    if any(term in industry for term in ["sustainability", "cleantech", "renewable"]):
        insights.append("Contributing to environmental impact")
    
    # Location insights
    location = (company.get("location") or "").lower()
    if location == "remote":
        insights.append("Offers location flexibility")
    
    return insights