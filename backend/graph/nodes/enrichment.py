# backend/graph/nodes/enrichment.py
"""
Enhanced enrichment with intelligent insights generation
"""

from graph.state import ConversationState
from core.llm import llm
from core.metrics import track_node_execution
from middleware.error_handler import get_error_handler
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
    
    logger.info(f"[{thread_id}] Enriching {len(companies)} companies")
    
    try:
        if not companies:
            state["enriched_results"] = []
            return state
        
        enriched = []
        
        for company in companies:
            enriched_company = company.copy()
            
            # Add match reasons
            match_reasons = _generate_match_reasons(company, search_params, profile)
            enriched_company["match_reasons"] = match_reasons
            
            # Calculate relevance score
            relevance_score = _calculate_relevance_score(company, search_params, profile)
            enriched_company["relevance_score"] = relevance_score
            
            # Add insights
            insights = _generate_company_insights(company, profile)
            enriched_company["insights"] = insights
            
            enriched.append(enriched_company)
        
        # Sort by relevance
        enriched.sort(key=lambda x: x.get("relevance_score", 0), reverse=True)
        
        state["enriched_results"] = enriched
        
        logger.info(f"[{thread_id}] Enrichment complete - top relevance: {enriched[0].get('relevance_score', 0):.2f}")
        
        return state
        
    except Exception as e:
        error_id = error_handler.capture_error(e, thread_id=thread_id)
        logger.error(f"[{thread_id}] Enrichment error: {error_id}")
        
        # Fallback - return companies without enrichment
        state["enriched_results"] = companies
        return state

def _generate_match_reasons(company: Dict, search_params: Dict, profile: Dict) -> List[str]:
    """Generate reasons why this company matches"""
    
    reasons = []
    filters = search_params.get("filters", {})
    
    # Industry match
    if filters.get("industry") and company.get("industry"):
        if filters["industry"].lower() in company["industry"].lower():
            reasons.append(f"Matches your interest in {filters['industry']}")
    
    # Location match
    if filters.get("location") and company.get("location"):
        if filters["location"].lower() in company["location"].lower():
            reasons.append(f"Located in {filters['location']}")
    
    # Company type match
    if filters.get("company_type") and company.get("company_type"):
        if filters["company_type"] == company["company_type"]:
            reasons.append(f"{company['company_type'].title()} company as preferred")
    
    # Skills match
    if profile.get("skills") and company.get("required_skills"):
        matching_skills = set(profile["skills"]) & set(company.get("required_skills", []))
        if matching_skills:
            reasons.append(f"Matches your skills: {', '.join(list(matching_skills)[:3])}")
    
    # Default reason
    if not reasons:
        reasons.append("Relevant opportunity in your field")
    
    return reasons

def _calculate_relevance_score(company: Dict, search_params: Dict, profile: Dict) -> float:
    """Calculate relevance score for ranking"""
    
    score = 0.5  # Base score
    filters = search_params.get("filters", {})
    
    # Industry match (40% weight)
    if filters.get("industry") and company.get("industry"):
        if filters["industry"].lower() == company["industry"].lower():
            score += 0.4
        elif filters["industry"].lower() in company["industry"].lower():
            score += 0.3
    
    # Location match (30% weight)
    if filters.get("location") and company.get("location"):
        if filters["location"].lower() in company["location"].lower():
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
    industry = company.get("industry", "").lower()
    if any(term in industry for term in ["sustainability", "cleantech", "renewable"]):
        insights.append("Contributing to environmental impact")
    
    # Location insights
    if company.get("location", "").lower() == "remote":
        insights.append("Offers location flexibility")
    
    return insights