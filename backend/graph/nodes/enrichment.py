# backend/graph/nodes/enrichment.py
"""
Enhanced enrichment with intelligent insights generation and explainability
"""

from graph.state import ConversationState
from core.llm import llm
from core.metrics import track_node_execution
from middleware.error_handler import get_error_handler
from services.explainability_service import get_explainability_engine
from typing import Dict, List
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
    
    logger.info(f"🔥🔥🔥 ENRICHMENT NODE CALLED: Thread {thread_id}")
    logger.info(f"[{thread_id}] Enriching {len(companies)} companies")
    logger.info(f"[{thread_id}] Profile keys: {list(profile.keys()) if profile else 'Empty'}")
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
        
        # Get explainability engine
        explainability_engine = get_explainability_engine()
        
        for company in companies:
            enriched_company = company.copy()
            
            # DEBUG: Verify company doesn't already have match reasons
            existing_match_reasons = company.get("match_reasons")
            company_name = company.get("name", "Unknown")
            if existing_match_reasons:
                logger.warning(f"[{thread_id}] ⚠️ Company {company_name} already has match reasons: {existing_match_reasons}")
            else:
                logger.info(f"[{thread_id}] ✅ Company {company_name} ready for enrichment (no existing match_reasons)")
            
            try:
                # Use sophisticated explainability service for match reasons
                conversation_context = state.get("conversation_context", {})
                
                # Generate comprehensive match explanation using the explainability engine
                explanation = explainability_engine.generate_match_explanation(
                    company, profile, conversation_context
                )
                
                # Extract match reasons from explanation
                match_reasons = explanation.get("primary_reasons", [])
                if not match_reasons:
                    # Fallback to basic match reasons if explainability fails
                    match_reasons = _generate_match_reasons(company, search_params, profile)
                
                enriched_company["match_reasons"] = match_reasons
                
                # Add full explanation metadata for debugging
                enriched_company["explanation_metadata"] = {
                    "quality_score": explanation.get("quality_score", 0.0),
                    "confidence_factors": explanation.get("confidence_factors", {}),
                    "method": "explainability_engine"
                }
                
                logger.info(f"[{thread_id}] 🧠 EXPLAINABILITY ENGINE - {company_name}: {match_reasons}")
                
            except Exception as e:
                logger.warning(f"[{thread_id}] Explainability engine failed for {company_name}: {e}")
                
                # Fallback to basic match reasons
                match_reasons = _generate_match_reasons(company, search_params, profile)
                enriched_company["match_reasons"] = match_reasons
                enriched_company["explanation_metadata"] = {"method": "fallback"}
                
                logger.info(f"[{thread_id}] 📝 FALLBACK REASONS - {company_name}: {match_reasons}")
            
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
        
        # Fallback - return companies without enrichment
        state["enriched_results"] = companies
        return state

def _generate_match_reasons(company: Dict, search_params: Dict, profile: Dict) -> List[str]:
    """Generate intelligent, specific reasons why this company matches the user"""
    
    reasons = []
    filters = search_params.get("filters", {})
    
    # Skills-based matching (highest priority)
    skill_reasons = _analyze_skill_match(company, profile)
    reasons.extend(skill_reasons)
    
    # Career progression matching
    career_reasons = _analyze_career_progression(company, profile)
    reasons.extend(career_reasons)
    
    # Company culture and stage fit
    culture_reasons = _analyze_company_culture_fit(company, profile, filters)
    reasons.extend(culture_reasons)
    
    # Industry and domain alignment
    domain_reasons = _analyze_domain_alignment(company, profile, filters)
    reasons.extend(domain_reasons)
    
    # Growth opportunity indicators
    growth_reasons = _analyze_growth_opportunities(company, profile)
    reasons.extend(growth_reasons)
    
    # Limit to top 3 most relevant reasons
    if len(reasons) > 3:
        reasons = reasons[:3]
    
    # Fallback if no specific reasons found
    if not reasons:
        reasons = _generate_fallback_reasons(company, filters)
    
    return reasons

def _analyze_skill_match(company: Dict, profile: Dict) -> List[str]:
    """Analyze and describe skill matching"""
    reasons = []
    
    user_skills = profile.get("skills", [])
    company_skills = company.get("required_skills", [])
    
    if user_skills and company_skills:
        # Convert to lowercase for comparison, handling None values
        user_skills_lower = [(skill or "").lower() for skill in user_skills if skill]
        company_skills_lower = [(skill or "").lower() for skill in company_skills if skill]
        
        matching_skills = []
        for user_skill in user_skills:
            if user_skill:  # Skip None/empty skills
                for company_skill in company_skills:
                    if company_skill and (user_skill or "").lower() == (company_skill or "").lower():
                        matching_skills.append(user_skill)
                        break
        
        if matching_skills:
            skill_count = len(matching_skills)
            total_required = len(company_skills)
            
            if skill_count >= 3:
                reasons.append(f"✅ Strong skill match: Your {', '.join(matching_skills[:3])} experience directly aligns with their tech requirements")
            elif skill_count == 2:
                reasons.append(f"✅ Good skill match: Your {' and '.join(matching_skills)} skills match {skill_count} of their key requirements")
            elif skill_count == 1:
                reasons.append(f"✅ Skill match: Your {matching_skills[0]} expertise is one of their core requirements")
        
        # Check for complementary skills
        tech_domains = {
            'frontend': ['react', 'vue', 'angular', 'javascript', 'typescript', 'html', 'css'],
            'backend': ['python', 'java', 'node.js', 'go', 'ruby', 'php', 'scala'],
            'data': ['sql', 'python', 'r', 'pandas', 'numpy', 'machine learning', 'data science'],
            'cloud': ['aws', 'azure', 'gcp', 'docker', 'kubernetes'],
            'mobile': ['swift', 'kotlin', 'react native', 'flutter']
        }
        
        user_domains = set()
        company_domains = set()
        
        for skill in user_skills_lower:
            for domain, domain_skills in tech_domains.items():
                if any(domain_skill in skill for domain_skill in domain_skills):
                    user_domains.add(domain)
        
        for skill in company_skills_lower:
            for domain, domain_skills in tech_domains.items():
                if any(domain_skill in skill for domain_skill in domain_skills):
                    company_domains.add(domain)
        
        complementary_domains = user_domains & company_domains
        if complementary_domains and not matching_skills:
            domain_name = list(complementary_domains)[0]
            reasons.append(f"🎯 Domain alignment: Your {domain_name} expertise complements their technology focus")
    
    return reasons

def _analyze_career_progression(company: Dict, profile: Dict) -> List[str]:
    """Analyze career progression fit"""
    reasons = []
    
    current_role = (profile.get("current_role") or "").lower()
    target_role = (profile.get("target_role") or "").lower()
    career_goal = (profile.get("career_goal") or "").lower()
    years_exp = profile.get("years_experience")
    company_type = company.get("company_type", "")
    
    # Role progression analysis
    if current_role and ("senior" in current_role or "lead" in current_role):
        if company_type in ["startup", "scaleup"]:
            reasons.append(f"📈 Career advancement: {company_type.title()} environment ideal for senior professionals seeking leadership opportunities")
    
    elif years_exp:
        if 2 <= years_exp <= 4 and company_type == "scaleup":
            reasons.append(f"📈 Perfect timing: Your {years_exp} years of experience aligns with scaleup growth phase")
        elif years_exp >= 5 and company_type == "startup":
            reasons.append(f"📈 Senior opportunity: Your {years_exp}+ years of experience valued in startup environment")
    
    # Career goal alignment
    if career_goal:
        if "impact" in career_goal and company_type in ["startup", "scaleup"]:
            reasons.append(f"🎯 Mission alignment: Early-stage company where you can create significant impact")
        elif "scale" in career_goal or "growth" in career_goal:
            if company_type == "scaleup":
                reasons.append(f"🎯 Growth opportunity: Scaling company matches your interest in building and growing products")
    
    return reasons

def _analyze_company_culture_fit(company: Dict, profile: Dict, filters: Dict) -> List[str]:
    """Analyze company culture and work preference fit"""
    reasons = []
    
    work_preferences = profile.get("work_preferences", [])
    company_location = (company.get("location") or "").lower()
    company_size = (company.get("size") or "").lower()
    company_type = company.get("company_type", "")
    
    # Remote work preferences
    if "remote" in work_preferences or "flexible" in work_preferences:
        if "remote" in company_location or company_location == "remote":
            reasons.append(f"🏠 Work flexibility: Remote-first culture matches your location preferences")
    
    # Company size preferences
    if company_size:
        if "small" in company_size or company_type == "startup":
            reasons.append(f"🤝 Team impact: Small team environment where you can make direct contributions")
        elif "large" in company_size or company_type == "enterprise":
            reasons.append(f"🏢 Scale opportunity: Large organization offering structured career growth")
    
    # Company stage alignment
    target_company_type = profile.get("target_company_type", "")
    if target_company_type and target_company_type == company_type:
        stage_benefits = {
            "startup": "high-impact early-stage experience",
            "scaleup": "proven product-market fit with growth potential", 
            "enterprise": "established resources and career development programs"
        }
        benefit = stage_benefits.get(company_type, "company stage alignment")
        reasons.append(f"🎯 Stage fit: {company_type.title()} stage offers {benefit}")
    
    return reasons

def _analyze_domain_alignment(company: Dict, profile: Dict, filters: Dict) -> List[str]:
    """Analyze industry and domain alignment"""
    reasons = []
    
    target_industry = (profile.get("target_industry") or "").lower()
    company_industry = (company.get("industry") or "").lower()
    product_area = (company.get("product_or_technology_area") or "").lower()
    
    # Specific industry expertise
    if target_industry and company_industry:
        if target_industry in company_industry or company_industry in target_industry:
            # Make it more specific than just "matches your interest"
            specific_alignments = {
                "fintech": "financial technology expertise",
                "healthtech": "healthcare technology experience",
                "edtech": "education technology background",
                "clean technology": "sustainability and climate tech focus",
                "artificial intelligence": "AI and machine learning specialization"
            }
            
            alignment_desc = specific_alignments.get(target_industry, f"{target_industry} industry knowledge")
            reasons.append(f"🎯 Domain expertise: Your {alignment_desc} directly applies to their business")
    
    # Product/technology area alignment
    if product_area:
        career_goal = (profile.get("career_goal") or "").lower()
        if career_goal:
            # Look for keyword matches between career goal and product area
            career_keywords = career_goal.split()
            product_keywords = product_area.split()
            
            matches = set(career_keywords) & set(product_keywords)
            if matches and len(matches) > 0:
                reasons.append(f"🔧 Product focus: Building {product_area} aligns with your career interests")
    
    return reasons

def _analyze_growth_opportunities(company: Dict, profile: Dict) -> List[str]:
    """Analyze growth and learning opportunities"""
    reasons = []
    
    founded = company.get("founded")
    company_type = company.get("company_type")
    tags = company.get("tags", [])
    
    # Company age and growth stage
    if founded:
        current_year = 2025  # Update as needed
        company_age = current_year - founded
        
        if company_age <= 3 and company_type in ["startup", "scaleup"]:
            reasons.append(f"🚀 High growth phase: Founded in {founded}, company is in rapid expansion stage")
        elif 3 < company_age <= 7 and company_type == "scaleup":
            reasons.append(f"⚡ Proven growth: {company_age}-year track record with continued scaling opportunities")
    
    # Tags-based opportunities
    if tags:
        growth_indicators = ["expanding", "hiring", "series-b", "series-c", "funding", "international"]
        relevant_tags = [tag for tag in tags if any(indicator in tag.lower() for indicator in growth_indicators)]
        
        if relevant_tags:
            reasons.append(f"📊 Expansion opportunity: Company growth indicators suggest strong career development potential")
    
    return reasons

def _generate_fallback_reasons(company: Dict, filters: Dict) -> List[str]:
    """Generate fallback reasons when specific matching fails"""
    reasons = []
    
    # Use search context for more specific fallbacks
    if filters.get("industry"):
        industry = filters["industry"]
        reasons.append(f"Industry match: Active in {industry} sector as you requested")
    
    if filters.get("location"):
        location = filters["location"]
        reasons.append(f"Location preference: Based in {location} region")
    
    if filters.get("company_type"):
        comp_type = filters["company_type"]
        reasons.append(f"Company stage: {comp_type.title()} organization matching your preferences")
    
    # Final fallback
    if not reasons:
        reasons.append("Relevant opportunity: Company profile aligns with your search criteria")
    
    return reasons

def _calculate_relevance_score(company: Dict, search_params: Dict, profile: Dict) -> float:
    """Calculate relevance score for ranking"""
    
    score = 0.5  # Base score
    filters = search_params.get("filters", {})
    
    # Industry match (40% weight)
    if filters.get("industry") and company.get("industry"):
        filter_industry = (filters["industry"] or "").lower()
        company_industry = (company.get("industry") or "").lower()
        if filter_industry == company_industry:
            score += 0.4
        elif filter_industry in company_industry:
            score += 0.3
    
    # Location match (30% weight)
    if filters.get("location") and company.get("location"):
        filter_location = (filters["location"] or "").lower()
        company_location = (company.get("location") or "").lower()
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