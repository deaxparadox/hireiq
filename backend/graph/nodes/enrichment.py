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
from services.positioning_advice_service import generate_positioning_advice_for_company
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
        
        # PERFORMANCE OPTIMIZATION: Build comprehensive context once for all companies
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

        logger.info(f"[{thread_id}] 🚀 Starting PARALLEL enrichment for {len(companies)} companies")

        # PERFORMANCE OPTIMIZATION: Process all companies in parallel using asyncio.gather()
        # This reduces enrichment time from ~25s (10 × 2.5s) to ~5-8s (parallel execution)
        async def enrich_single_company(company: Dict, index: int) -> Dict:
            """Enrich a single company with match reasons, positioning advice, relevance score, and insights."""
            enriched_company = company.copy()
            company_name = company.get("name", "Unknown")

            try:
                # PHASE 2 FIX: Ensure consistent industry field for UI display
                if not enriched_company.get("industry") and enriched_company.get("industries"):
                    industries_array = enriched_company.get("industries", [])
                    if industries_array and len(industries_array) > 0:
                        enriched_company["industry"] = industries_array[0]

                # Generate match reasons (LLM call - this is the bottleneck we're parallelizing)
                match_reasons = await _generate_match_reasons(company, comprehensive_context)
                enriched_company["match_reasons"] = match_reasons

                # Generate positioning advice (NEW: tells user HOW to position themselves)
                # This is distinct from match_reasons which explain WHY they match
                target_role = extracted_fields.get("target_role") or fresh_db_profile.get("target_role", "")
                positioning_advice = await generate_positioning_advice_for_company(
                    company=company,
                    user_profile=fresh_db_profile,
                    target_role=target_role
                )
                enriched_company["positioning_advice"] = positioning_advice

                logger.info(f"[{thread_id}] ✨ {index+1}/{len(companies)} {company_name}: {len(match_reasons)} reasons, {len(positioning_advice)} positioning tips")

            except Exception as e:
                logger.error(f"[{thread_id}] ❌ Failed enrichment for {company_name}: {e}")
                enriched_company["match_reasons"] = [f"Good match based on your search criteria"]
                enriched_company["positioning_advice"] = []

            # Calculate relevance score (fast, synchronous)
            relevance_score = _calculate_relevance_score(company, search_params, profile)
            enriched_company["relevance_score"] = relevance_score

            # Add insights (fast, synchronous)
            insights = _generate_company_insights(company, profile)
            enriched_company["insights"] = insights

            return enriched_company

        # Create all enrichment tasks
        enrichment_tasks = [
            enrich_single_company(company, i)
            for i, company in enumerate(companies)
        ]

        # Execute all enrichments in parallel
        import asyncio
        enriched = await asyncio.gather(*enrichment_tasks)

        logger.info(f"[{thread_id}] ✅ PARALLEL enrichment complete for {len(enriched)} companies")

        # Sort with database/grounded_search companies first, then by relevance within each group
        # Include "grounded_search" as a valid database source
        db_companies = [c for c in enriched if c.get("source") in ["database", "grounded_search", "supabase"]]
        llm_companies = [c for c in enriched if c.get("source") == "llm_generated"]
        other_companies = [c for c in enriched if c.get("source") not in ["database", "grounded_search", "supabase", "llm_generated"]]

        # Sort each group by relevance score
        db_companies.sort(key=lambda x: x.get("relevance_score", 0), reverse=True)
        llm_companies.sort(key=lambda x: x.get("relevance_score", 0), reverse=True)
        other_companies.sort(key=lambda x: x.get("relevance_score", 0), reverse=True)

        # Combine: database companies first, then LLM companies, then others
        enriched = db_companies + llm_companies + other_companies
        
        state["enriched_results"] = enriched
        
        # Add workflow state marker
        state["enrichment_completed"] = True
        state["workflow_step"] = "enrichment_complete"

        # Safe logging - check if enriched list is not empty before accessing first element
        if enriched:
            logger.info(f"[{thread_id}] Enrichment complete - top relevance: {enriched[0].get('relevance_score', 0):.2f}")
        else:
            logger.info(f"[{thread_id}] Enrichment complete - no companies enriched")
        
        return state
        
    except Exception as e:
        error_id = error_handler.capture_error(e, thread_id=thread_id)
        logger.error(f"[{thread_id}] Enrichment error: {error_id}")
        
        # Fallback - use parallel processing for performance
        logger.info(f"[{thread_id}] Applying PARALLEL fallback enrichment to {len(companies)} companies")

        # Build context once
        comprehensive_context = {
            "profile": fresh_db_profile,
            "current_message": current_message,
            "extracted_fields": extracted_fields,
            "search_params": search_params,
            "normalized_fields": state.get("normalized_fields", {}),
            "dimensions": state.get("dimensions", {}),
            "conversation_context": conversation_context,
            "active_context": state.get("active_context", {}),
            "semantic_analysis": state.get("semantic_analysis", {}),
            "trajectory": state.get("trajectory", {})
        }

        async def fallback_enrich_company(company: Dict) -> Dict:
            """Fallback enrichment for a single company."""
            company_copy = company.copy()

            # PHASE 2 FIX: Ensure consistent industry field
            if not company_copy.get("industry") and company_copy.get("industries"):
                industries_array = company_copy.get("industries", [])
                if industries_array and len(industries_array) > 0:
                    company_copy["industry"] = industries_array[0]

            try:
                match_reasons = await _generate_match_reasons(company, comprehensive_context)
                company_copy["match_reasons"] = match_reasons

                # Generate positioning advice in fallback as well
                target_role = extracted_fields.get("target_role") or fresh_db_profile.get("target_role", "")
                positioning_advice = await generate_positioning_advice_for_company(
                    company=company,
                    user_profile=fresh_db_profile,
                    target_role=target_role
                )
                company_copy["positioning_advice"] = positioning_advice
            except Exception as fallback_error:
                logger.error(f"[{thread_id}] Fallback failed for {company.get('name', 'Unknown')}: {fallback_error}")
                company_copy["match_reasons"] = ["Matches your search criteria"]
                company_copy["positioning_advice"] = []

            return company_copy

        # Parallel fallback processing
        import asyncio
        fallback_tasks = [fallback_enrich_company(company) for company in companies]
        enriched_fallback = await asyncio.gather(*fallback_tasks)

        state["enriched_results"] = enriched_fallback
        return state

async def _generate_match_reasons(company: Dict, user_context: Dict) -> List[str]:
    """
    Generate intelligent, personalized match reasons using LLM for ALL companies.

    REFACTOR (2025-10-22): Simplified to use LLM for both database and LLM-generated companies.
    Removed 400+ lines of template-based matching code in favor of rich LLM-generated explanations
    that naturally include user priorities (work-life balance, tech stack, etc.).
    """

    company_name = company.get("name", "Unknown")

    try:
        # Use LLM for ALL companies (database + LLM-generated)
        reasons = await _generate_llm_match_reasons(company, user_context)
        if reasons:
            return reasons[:2]
    except Exception as e:
        logger.warning(f"LLM-based matching failed for {company_name}: {e}")

    # Fallback to generic reason if LLM fails
    reasons = [f"Strong match with {company_name} based on your search criteria"]
    return reasons

async def _generate_llm_match_reasons(company: Dict, user_context: Dict) -> List[str]:
    """
    Generate rich, personalized match reasons using LLM for ALL companies.

    REFACTOR (2025-10-22): Simplified from dual-path approach (template vs LLM).
    Now uses LLM for both database and LLM-generated companies for:
    - Richer, more natural explanations
    - Better integration of user priorities
    - Simpler codebase (~400 lines removed)
    """

    company_name = company.get("name", "Unknown")

    # Extract user context components
    profile = user_context.get("profile", {})
    current_message = user_context.get("current_message", "")
    extracted_fields = user_context.get("extracted_fields", {})
    search_params = user_context.get("search_params", {})
    filters = search_params.get("filters", {})
    
    # Build comprehensive context for LLM analysis
    # Safely get industry - handle both string and list formats
    industry = company.get("industry")
    if not industry:
        industries_list = company.get("industries", [])
        industry = industries_list[0] if industries_list else ""

    company_info = {
        "name": company_name,
        "description": company.get("description", "")[:300],  # Extended description
        "industry": industry,
        "location": company.get("location", ""),
        "company_type": company.get("company_type", ""),
        "tech_stack": company.get("tech_stack", [])[:8],  # More tech stack info
        "size": company.get("size", ""),
        "founded": company.get("founded", None),
        "required_skills": company.get("required_skills", []),
        # SCORING DATA: Include dimensional scores for specific, varied match reasons
        # FIX: Access dimensional scores from nested scoring_details object
        "dimension_scores": company.get("scoring_details", {}).get("dimension_scores", {}),
        "overall_score": company.get("multi_dimensional_score", company.get("relevance_score", 0))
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

        # Build dimensional score summary for LLM to reference
        dim_scores = company_info.get('dimension_scores', {})
        top_dimensions = []
        if dim_scores:
            # Extract weighted_alignment score from nested dimension structure
            # dimension_scores format: {"dimension_name": {"weighted_alignment": 0.85, "company_alignment": 0.9, ...}}
            dimension_values = []
            for dim_name, dim_data in dim_scores.items():
                if isinstance(dim_data, dict) and 'weighted_alignment' in dim_data:
                    dimension_values.append((dim_name, dim_data['weighted_alignment']))

            # Get top 4 scoring dimensions (lowered threshold to include more variety)
            sorted_dims = sorted(dimension_values, key=lambda x: x[1], reverse=True)[:4]
            for dim_name, score in sorted_dims:
                if score >= 0.35:  # Include dimensions with meaningful scores (was 0.6, now 0.35 for more variety)
                    dim_label = dim_name.replace('_', ' ').title()
                    top_dimensions.append(f"{dim_label}: {score:.2f}")

        scoring_context = ""
        if top_dimensions:
            scoring_context = f"\n\nKEY SCORING INSIGHTS (use these to create VARIED, SPECIFIC reasons):\n{chr(10).join(f'- {d}' for d in top_dimensions)}\nOverall Match Score: {company_info.get('overall_score', 0):.2f}\n\n⚠️ IMPORTANT: Reference these specific scores in your match reasons to explain WHY this company is a good fit."
            logger.info(f"[{company_name}] 📊 Dimensional scores being sent to LLM: {top_dimensions}")
        else:
            logger.warning(f"[{company_name}] ⚠️  NO dimensional scores available for LLM prompt!")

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
Description: {company_info['description']}{scoring_context}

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

TASK: Generate exactly 2 compelling, VARIED match reasons. Each company should have DIFFERENT reasons based on what they excel at.
{f"IMPORTANT: Prioritize explaining how this company aligns with the candidate's top priorities: {', '.join(top_priorities)}" if top_priorities else ""}

CRITICAL REQUIREMENTS:
1. 🚨 MANDATORY: Reference AT LEAST ONE dimensional score (with numeric value in parentheses) from KEY SCORING INSIGHTS above
2. Focus on what THIS SPECIFIC company excels at based on their highest-scoring dimensions
3. Create VARIED reasons - don't repeat the same pattern for every company
4. Write REAL, PERSONALIZED content - NO placeholder text, NO brackets, NO generic templates
5. Use these emojis: 🎯 for skills/tech alignment, 📈 for growth/career opportunity, 💼 for work-life/culture
6. Be 1-2 sentences maximum
7. If no KEY SCORING INSIGHTS are provided, focus on company attributes and candidate profile alignment

GOOD EXAMPLES (note the variety):
🎯 Strong tech stack alignment (0.92) - they use cutting-edge Python and React frameworks you're proficient in
💼 Exceptional work-life balance score (0.88) - known for flexible remote work and generous PTO policies
📈 High career growth potential (0.85) - rapidly scaling startup with clear advancement opportunities

BAD EXAMPLES (DO NOT USE - too generic):
🎯 Your [Candidate's Specific Technical Skill] aligns with [Company's needs]
📈 With [Candidate's Years] years of experience in [Field], you are positioned for [Role]
🎯 Your operations experience aligns with this company... (too vague, repeated for every company)

RESPONSE FORMAT:
- Start each reason with the emoji (🎯, 📈, or 💼)
- Reference specific scores or company attributes to create VARIETY
- Make each company's reasons unique based on what they score highest in
- Focus on real connections between the candidate and {company_info['name']}"""
        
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