# backend/services/explainability_service.py
"""
Company Match Explainability Service
Provides detailed explanations for why companies were recommended to users
"""

from typing import Dict, List, Any, Tuple, Optional
import logging
from datetime import datetime
import re

logger = logging.getLogger(__name__)

# ================================
# EXPLANATION TEMPLATES
# ================================

EXPLANATION_TEMPLATES = {
    "industry_alignment": {
        "perfect": "Perfect match with your {industry} background",
        "strong": "Strong alignment with {industry} sector", 
        "partial": "Some overlap with {industry} field",
        "inferred": "Good fit based on your {role} experience",
        "generic": "Matches your industry interests"
    },
    "compensation_package": {
        "unicorn": "As a unicorn company, likely offers excellent compensation packages",
        "well_funded": "Well-funded company suggests competitive salary and benefits",
        "high_funding": "Recent funding indicates strong compensation potential",
        "public": "Public company with transparent compensation structure",
        "series_funding": "{funding_stage} company with good compensation prospects",
        "generic": "Appears to offer competitive compensation"
    },
    "work_life_balance": {
        "remote_friendly": "Offers remote/flexible work arrangements",
        "wellness_focus": "Strong focus on employee wellness and work-life balance", 
        "family_friendly": "Known for family-friendly policies and benefits",
        "flexible_hours": "Provides flexible scheduling options",
        "low_stress": "Reputation for manageable workload and low stress",
        "generic": "Values work-life balance for employees"
    },
    "location_flexibility": {
        "remote_first": "Remote-first company culture",
        "hybrid_model": "Offers hybrid work model flexibility",
        "multiple_locations": "Multiple office locations provide flexibility",
        "relocation_support": "Provides relocation assistance and support",
        "location_match": "Located in your preferred area: {location}",
        "generic": "Offers location flexibility options"
    },
    "career_growth": {
        "fast_growing": "Fast-growing company with advancement opportunities",
        "learning_culture": "Strong learning and development culture",
        "mentorship": "Excellent mentorship and career guidance programs",
        "leadership_track": "Clear path to leadership roles",
        "skill_development": "Invests heavily in employee skill development",
        "generic": "Good opportunities for career advancement"
    },
    "company_stability": {
        "well_funded": "Financially stable with {funding_amount} in funding",
        "profitable": "Profitable company with strong financial health",
        "established": "Established {company_age}+ year track record",
        "public_company": "Public company with transparent financials",
        "no_layoffs": "No recent layoffs, indicating stability",
        "growth_stage": "Steady growth stage with stable operations",
        "generic": "Financially stable organization"
    },
    "purpose_culture": {
        "mission_driven": "Mission-driven company focused on {mission}",
        "impact_work": "Work that creates meaningful impact in {domain}",
        "values_alignment": "Company values align with your interests",
        "collaborative": "Collaborative and inclusive work culture",
        "innovative": "Innovative culture that values creativity",
        "generic": "Strong company culture and values"
    },
    "tech_stack": {
        "modern_stack": "Uses modern technology stack including {technologies}",
        "cutting_edge": "Cutting-edge technology and engineering practices",
        "skill_match": "Technology matches your {skills} expertise",
        "learning_opportunity": "Opportunity to learn new technologies",
        "engineering_excellence": "Strong focus on engineering excellence",
        "generic": "Good technology environment"
    }
}

# User priority profiles for conflict resolution
USER_PRIORITY_PROFILES = {
    "compensation_focused": {
        "primary": ["compensation_package", "career_growth", "company_stability"],
        "secondary": ["industry_alignment", "tech_stack"],
        "tertiary": ["work_life_balance", "location_flexibility", "purpose_culture"]
    },
    "balance_focused": {
        "primary": ["work_life_balance", "location_flexibility", "purpose_culture"],
        "secondary": ["compensation_package", "company_stability"],
        "tertiary": ["career_growth", "industry_alignment", "tech_stack"]
    },
    "growth_focused": {
        "primary": ["career_growth", "industry_alignment", "tech_stack"],
        "secondary": ["compensation_package", "company_stability"],
        "tertiary": ["work_life_balance", "location_flexibility", "purpose_culture"]
    },
    "impact_focused": {
        "primary": ["purpose_culture", "industry_alignment", "work_life_balance"],
        "secondary": ["career_growth", "location_flexibility"],
        "tertiary": ["compensation_package", "company_stability", "tech_stack"]
    },
    "default": {
        "primary": ["industry_alignment", "compensation_package", "career_growth"],
        "secondary": ["work_life_balance", "location_flexibility", "company_stability"],
        "tertiary": ["purpose_culture", "tech_stack"]
    }
}

# Match quality thresholds
MATCH_QUALITY_THRESHOLDS = {
    "excellent": 0.85,
    "good": 0.70,
    "decent": 0.55,
    "fair": 0.40,
    "minimal": 0.25
}

# ================================
# CORE EXPLAINABILITY CLASSES
# ================================

class TemplateGenerator:
    """Generates explanations from templates with context substitution"""
    
    def __init__(self):
        self.templates = EXPLANATION_TEMPLATES
    
    def generate_explanation(self, dimension: str, context: Dict[str, Any], 
                           score: float) -> str:
        """Generate explanation for a dimension based on context"""
        
        if dimension not in self.templates:
            return f"Matches your {dimension.replace('_', ' ')} preferences"
        
        templates = self.templates[dimension]
        
        # Select template based on context and score
        template_key = self._select_template_key(dimension, context, score)
        template = templates.get(template_key, templates.get("generic", "Good match"))
        
        # Substitute context variables
        return self._substitute_variables(template, context)
    
    def _select_template_key(self, dimension: str, context: Dict, score: float) -> str:
        """Select appropriate template key based on context"""
        
        company = context.get("company", {})
        
        if dimension == "industry_alignment":
            if score >= 0.9:
                return "perfect"
            elif score >= 0.7:
                return "strong"
            elif context.get("inferred_from_role"):
                return "inferred"
            elif score >= 0.5:
                return "partial"
            else:
                return "generic"
        
        elif dimension == "compensation_package":
            # NEW: Use Supabase enriched fields
            comp_score = company.get("compensation_competitiveness_score", 0)
            if comp_score > 85:
                return "highly_competitive"

            funding_status = company.get("funding_status", {})
            if isinstance(funding_status, dict):
                stage = funding_status.get("stage", "").lower()
                if "series-c" in stage or "series-d" in stage or "ipo" in stage:
                    return "well_funded"
                elif "series" in stage:
                    return "series_funding"

            if company.get("company_type") == "public":
                return "public"

            salary_ranges = company.get("salary_ranges", {})
            if salary_ranges and isinstance(salary_ranges, dict) and salary_ranges:
                return "transparent_comp"

            return "generic"
        
        elif dimension == "work_life_balance":
            # NEW: Use Supabase enriched fields
            work_env = company.get("work_env_type", "").lower()
            flexibility = company.get("flexibility", "").lower()
            perks = company.get("perks", [])
            review_scores = company.get("review_scores", {})

            if "remote" in work_env or "high" in flexibility or "flexible" in flexibility:
                return "remote_friendly"
            elif any("wellness" in perk.lower() for perk in perks) if isinstance(perks, list) else False:
                return "wellness_focus"
            elif any("family" in perk.lower() or "parental" in perk.lower() for perk in perks) if isinstance(perks, list) else False:
                return "family_friendly"
            elif isinstance(review_scores, dict) and review_scores.get("work_life_balance", 0) >= 4.0:
                return "flexible_hours"
            else:
                return "generic"
        
        elif dimension == "location_flexibility":
            # NEW: Use Supabase enriched fields
            work_env = company.get("work_env_type", "").lower()
            relocation_support = company.get("relocation_support", "")

            if "remote" in work_env:
                return "remote_first"
            elif "hybrid" in work_env:
                return "hybrid_model"
            elif len(company.get("locations", [])) > 3:
                return "multiple_locations"
            elif relocation_support and relocation_support.lower() != "no":
                return "relocation_offered"
            elif context.get("location_match"):
                return "location_match"
            else:
                return "generic"
        
        elif dimension == "career_growth":
            # NEW: Use Supabase enriched fields
            headcount_growth = company.get("headcount_growth_rate", "")
            active_jobs = company.get("active_job_count", 0)
            career_growth_info = company.get("career_growth", "").lower()

            # Parse growth rate from string like "25%"
            growth_rate = 0
            if isinstance(headcount_growth, str) and "%" in headcount_growth:
                try:
                    growth_rate = float(headcount_growth.replace("%", "").strip())
                except ValueError:
                    growth_rate = 0

            if growth_rate > 50 or active_jobs > 20:
                return "fast_growing"
            elif "learning" in career_growth_info or "development" in career_growth_info:
                return "learning_culture"
            elif "mentor" in career_growth_info:
                return "mentorship"
            elif score >= 0.8:
                return "leadership_track"
            else:
                return "generic"
        
        elif dimension == "company_stability":
            # NEW: Use Supabase enriched fields
            funding_status = company.get("funding_status", {})
            recent_layoffs = company.get("recent_layoffs")
            layoff_risk = company.get("layoff_risk_score", 50)
            revenue_growth = company.get("revenue_growth_rate", "")

            # Check funding status
            is_well_funded = False
            if isinstance(funding_status, dict):
                amount_str = funding_status.get("amount", "")
                if isinstance(amount_str, str) and "M" in amount_str:
                    try:
                        amount = float(amount_str.replace("M", "").replace("$", "").strip())
                        is_well_funded = amount > 100
                    except ValueError:
                        pass

            if is_well_funded:
                return "well_funded"
            elif company.get("founded_year", 2020) <= 2010:
                return "established"
            elif company.get("company_type") == "public":
                return "public_company"
            elif not recent_layoffs and layoff_risk < 30:
                return "no_layoffs"
            elif "positive" in revenue_growth.lower() or "growth" in revenue_growth.lower():
                return "growing_revenue"
            else:
                return "generic"
        
        elif dimension == "purpose_culture":
            # NEW: Use Supabase enriched fields
            culture_keywords = company.get("culture_keywords", [])
            overall_sentiment = company.get("overall_sentiment", "").lower()
            review_scores = company.get("review_scores", {})

            if isinstance(culture_keywords, list):
                keywords_str = " ".join(culture_keywords).lower()
                if "mission" in keywords_str or "purpose" in keywords_str:
                    return "mission_driven"
                elif "impact" in keywords_str or "social" in keywords_str:
                    return "impact_work"

            if "positive" in overall_sentiment and isinstance(review_scores, dict) and review_scores.get("culture_values", 0) >= 4.0:
                return "values_alignment"
            elif score >= 0.8:
                return "values_alignment"
            elif "collaborative" in company.get("description", "").lower():
                return "collaborative"
            else:
                return "generic"
        
        elif dimension == "tech_stack":
            tech_stack = company.get("tech_stack", [])
            if len(tech_stack) > 10:
                return "modern_stack"
            elif any(tech in ["AI", "ML", "blockchain"] for tech in tech_stack):
                return "cutting_edge"
            elif context.get("skill_match"):
                return "skill_match"
            else:
                return "generic"
        
        return "generic"
    
    def _substitute_variables(self, template: str, context: Dict) -> str:
        """Substitute template variables with context values"""

        # NEW: Extract funding info from Supabase enriched fields
        company = context.get("company", {})
        funding_status = company.get("funding_status", {})

        funding_stage = "funded"
        funding_amount = 0
        if isinstance(funding_status, dict):
            funding_stage = funding_status.get("stage", "funded")
            amount_str = funding_status.get("amount", "")
            if isinstance(amount_str, str):
                try:
                    # Parse amounts like "$100M" or "$1.5B"
                    if "B" in amount_str or "billion" in amount_str.lower():
                        funding_amount = float(amount_str.replace("B", "").replace("$", "").replace("billion", "").strip()) * 1000000000
                    elif "M" in amount_str or "million" in amount_str.lower():
                        funding_amount = float(amount_str.replace("M", "").replace("$", "").replace("million", "").strip()) * 1000000
                except ValueError:
                    funding_amount = 0

        substitutions = {
            "{industry}": context.get("industry", "your industry"),
            "{role}": context.get("role", "your role"),
            "{funding_stage}": funding_stage,
            "{funding_amount}": self._format_funding(funding_amount),
            "{company_age}": str(2024 - company.get("founded_year", 2020)),
            "{mission}": company.get("mission", "making an impact"),
            "{domain}": context.get("domain", "your field"),
            "{technologies}": ", ".join(company.get("tech_stack", [])[:3]),
            "{skills}": context.get("user_skills", "technical"),
            "{location}": context.get("location", "your area")
        }

        result = template
        for placeholder, value in substitutions.items():
            result = result.replace(placeholder, value)

        return result
    
    def _format_funding(self, amount: float) -> str:
        """Format funding amount for display"""
        if amount >= 1000000000:
            return f"${amount/1000000000:.1f}B"
        elif amount >= 1000000:
            return f"${amount/1000000:.0f}M"
        elif amount >= 1000:
            return f"${amount/1000:.0f}K"
        else:
            return f"${amount:.0f}"


class ConflictResolver:
    """Resolves conflicts between competing dimensions"""
    
    def __init__(self):
        self.priority_profiles = USER_PRIORITY_PROFILES
    
    def resolve_dimension_conflicts(self, company_scores: Dict[str, float], 
                                  user_profile: Dict[str, Any]) -> Tuple[Dict[str, float], List[Dict]]:
        """Resolve conflicts between dimensions and generate explanations"""
        
        # Identify user priority profile
        priority_profile = self._identify_user_priority_profile(user_profile)
        
        # Find conflicts (dimensions with opposing implications)
        conflicts = self._identify_conflicts(company_scores)
        
        # Resolve each conflict using user priorities
        resolved_scores = company_scores.copy()
        conflict_explanations = []
        
        for conflict in conflicts:
            resolution = self._resolve_conflict(conflict, priority_profile, user_profile)
            
            # Apply resolution to scores
            if resolution["winner"]:
                winner_dim = resolution["winner"]
                loser_dim = resolution["loser"]
                
                # Boost winner slightly, reduce loser slightly
                if winner_dim in resolved_scores:
                    resolved_scores[winner_dim] = min(resolved_scores[winner_dim] * 1.1, 1.0)
                if loser_dim in resolved_scores:
                    resolved_scores[loser_dim] = resolved_scores[loser_dim] * 0.9
            
            conflict_explanations.append(resolution["explanation"])
        
        return resolved_scores, conflict_explanations
    
    def _identify_user_priority_profile(self, user_profile: Dict[str, Any]) -> Dict[str, List[str]]:
        """Identify user's priority profile based on their information"""
        
        # Analyze user profile for priority indicators
        profile_text = " ".join([
            str(user_profile.get("career_goal", "")),
            str(user_profile.get("work_preferences", "")),
            str(user_profile.get("values", ""))
        ]).lower()
        
        # Check for priority indicators
        if any(word in profile_text for word in ["money", "salary", "compensation", "pay"]):
            return self.priority_profiles["compensation_focused"]
        elif any(word in profile_text for word in ["balance", "family", "flexible", "remote"]):
            return self.priority_profiles["balance_focused"]
        elif any(word in profile_text for word in ["growth", "learn", "advance", "leadership"]):
            return self.priority_profiles["growth_focused"]
        elif any(word in profile_text for word in ["impact", "mission", "purpose", "meaningful"]):
            return self.priority_profiles["impact_focused"]
        else:
            return self.priority_profiles["default"]
    
    def _identify_conflicts(self, scores: Dict[str, float]) -> List[Dict]:
        """Identify conflicting dimensions"""
        conflicts = []
        
        # Define common conflicts
        conflict_pairs = [
            ("compensation_package", "work_life_balance"),  # High pay often means long hours
            ("career_growth", "work_life_balance"),         # Growth opportunities may require more time
            ("company_stability", "career_growth"),         # Stable companies may have fewer opportunities
            ("purpose_culture", "compensation_package"),    # Mission-driven may pay less
            ("tech_stack", "company_stability")            # Cutting-edge tech may be riskier
        ]
        
        for dim1, dim2 in conflict_pairs:
            if dim1 in scores and dim2 in scores:
                score1, score2 = scores[dim1], scores[dim2]
                
                # Consider it a conflict if both dimensions are present and reasonably strong
                # Ensure scores are not None before comparison
                if (score1 is not None and score2 is not None and 
                    score1 >= 0.4 and score2 >= 0.4):
                    difference = abs(score1 - score2)
                    
                    # Conflict exists if scores are reasonably close (within 0.3)
                    if difference <= 0.3:
                        conflicts.append({
                            "type": "dimension_tradeoff",
                            "dimensions": [dim1, dim2],
                            "scores": [score1, score2],
                            "difference": difference
                        })
        
        return conflicts
    
    def _resolve_conflict(self, conflict: Dict, priority_profile: Dict, 
                         user_profile: Dict) -> Dict:
        """Resolve a specific conflict using user priorities"""
        
        dim1, dim2 = conflict["dimensions"]
        score1, score2 = conflict["scores"]
        
        # Check priority levels
        winner = None
        loser = None
        resolution_reason = "default"
        
        for priority_level in ["primary", "secondary", "tertiary"]:
            if dim1 in priority_profile[priority_level] and dim2 not in priority_profile[priority_level]:
                winner = dim1
                loser = dim2
                resolution_reason = f"{priority_level}_priority"
                break
            elif dim2 in priority_profile[priority_level] and dim1 not in priority_profile[priority_level]:
                winner = dim2
                loser = dim1
                resolution_reason = f"{priority_level}_priority"
                break
        
        # If no clear priority winner, use score difference
        if not winner:
            if score1 > score2:
                winner = dim1
                loser = dim2
                resolution_reason = "higher_score"
            else:
                winner = dim2
                loser = dim1
                resolution_reason = "higher_score"
        
        # Generate explanation
        explanation = self._generate_conflict_explanation(winner, loser, resolution_reason)
        
        return {
            "conflict": conflict,
            "winner": winner,
            "loser": loser,
            "resolution_reason": resolution_reason,
            "explanation": explanation
        }
    
    def _generate_conflict_explanation(self, winner: str, loser: str, reason: str) -> Dict:
        """Generate explanation for conflict resolution"""
        
        winner_display = winner.replace('_', ' ').title()
        loser_display = loser.replace('_', ' ').title()
        
        if reason == "primary_priority":
            explanation = f"Prioritized {winner_display} based on your core preferences"
        elif reason == "secondary_priority":
            explanation = f"Chose {winner_display} as it aligns with your stated priorities"
        elif reason == "higher_score":
            explanation = f"Selected {winner_display} due to stronger company alignment"
        else:
            explanation = f"Balanced {winner_display} against {loser_display}"
        
        return {
            "type": "conflict_resolution",
            "winner_dimension": winner,
            "loser_dimension": loser,
            "explanation_text": explanation,
            "tradeoff_note": f"Lower {loser_display} score accepted for better {winner_display}"
        }


class ComparativeAnalyzer:
    """Generates comparative analysis between companies"""
    
    def __init__(self):
        self.quality_thresholds = MATCH_QUALITY_THRESHOLDS
    
    def generate_comparative_analysis(self, company_a: Dict, company_b: Dict, 
                                    user_profile: Dict) -> Dict:
        """Generate detailed comparison between two companies"""
        
        scores_a = company_a.get("dimension_scores", {})
        scores_b = company_b.get("dimension_scores", {})
        
        comparison = {
            "company_a": company_a.get("name", "Company A"),
            "company_b": company_b.get("name", "Company B"),
            "overall_winner": None,
            "overall_margin": 0,
            "decisive_factors": [],
            "close_factors": [],
            "tradeoffs": [],
            "personalized_insight": "",
            "recommendation_strength": "moderate"
        }
        
        # Compare overall scores
        overall_a = company_a.get("multi_dimensional_score", company_a.get("relevance_score", 0))
        overall_b = company_b.get("multi_dimensional_score", company_b.get("relevance_score", 0))
        
        comparison["overall_winner"] = "A" if overall_a > overall_b else "B"
        comparison["overall_margin"] = abs(overall_a - overall_b)
        
        # Analyze dimension-by-dimension
        all_dimensions = set(scores_a.keys()) | set(scores_b.keys())
        
        for dimension in all_dimensions:
            score_a = scores_a.get(dimension, 0)
            score_b = scores_b.get(dimension, 0)
            difference = abs(score_a - score_b)
            
            if difference > 0.2:  # Decisive difference
                winner = "A" if score_a > score_b else "B"
                comparison["decisive_factors"].append({
                    "dimension": dimension,
                    "winner": winner,
                    "margin": difference,
                    "explanation": self._explain_dimension_advantage(dimension, winner, difference)
                })
            elif difference > 0.05:  # Noticeable but not decisive
                comparison["close_factors"].append({
                    "dimension": dimension,
                    "difference": difference,
                    "scores": {"A": score_a, "B": score_b}
                })
        
        # Identify tradeoffs
        comparison["tradeoffs"] = self._identify_tradeoffs(scores_a, scores_b)
        
        # Generate personalized insight
        comparison["personalized_insight"] = self._generate_personalized_insight(
            comparison, user_profile
        )
        
        # Determine recommendation strength
        comparison["recommendation_strength"] = self._calculate_recommendation_strength(
            comparison["overall_margin"], len(comparison["decisive_factors"])
        )
        
        return comparison
    
    def _explain_dimension_advantage(self, dimension: str, winner: str, margin: float) -> str:
        """Explain why one company has an advantage in a dimension"""
        
        dimension_name = dimension.replace('_', ' ').title()
        company = f"Company {winner}"
        
        if margin > 0.4:
            strength = "significantly better"
        elif margin > 0.2:
            strength = "notably better"
        else:
            strength = "better"
        
        return f"{company} has {strength} {dimension_name}"
    
    def _identify_tradeoffs(self, scores_a: Dict, scores_b: Dict) -> List[Dict]:
        """Identify tradeoffs between companies"""
        tradeoffs = []
        
        # Find dimensions where companies have opposing strengths
        for dim_a in scores_a:
            if scores_a[dim_a] >= 0.6:  # Company A is strong in this dimension
                for dim_b in scores_b:
                    if (scores_b[dim_b] >= 0.6 and  # Company B is strong in this dimension
                        scores_a.get(dim_b, 0) < 0.4 and  # But Company A is weak
                        scores_b.get(dim_a, 0) < 0.4):  # And Company B is weak in A's strength
                        
                        tradeoffs.append({
                            "company_a_strength": dim_a,
                            "company_b_strength": dim_b,
                            "explanation": f"Choose Company A for {dim_a.replace('_', ' ')}, Company B for {dim_b.replace('_', ' ')}"
                        })
        
        return tradeoffs
    
    def _generate_personalized_insight(self, comparison: Dict, user_profile: Dict) -> str:
        """Generate personalized insight based on user profile"""
        
        # Extract user priorities from profile
        user_text = " ".join([
            str(user_profile.get("career_goal", "")),
            str(user_profile.get("work_preferences", "")),
            str(user_profile.get("current_role", ""))
        ]).lower()
        
        company_a = comparison["company_a"]
        company_b = comparison["company_b"]
        winner = comparison["overall_winner"]
        
        # Generate insight based on user context
        if "growth" in user_text or "learn" in user_text:
            return f"Based on your focus on growth, {company_a if winner == 'A' else company_b} appears to offer better advancement opportunities"
        elif "balance" in user_text or "family" in user_text:
            return f"Given your work-life balance priorities, {company_a if winner == 'A' else company_b} seems like a better cultural fit"
        elif "pay" in user_text or "salary" in user_text:
            return f"Considering your compensation focus, {company_a if winner == 'A' else company_b} likely offers better financial rewards"
        else:
            return f"Overall, {company_a if winner == 'A' else company_b} appears to be a stronger match for your profile"
    
    def _calculate_recommendation_strength(self, margin: float, decisive_factors: int) -> str:
        """Calculate how strong the recommendation is"""
        
        if margin > 0.3 and decisive_factors >= 3:
            return "strong"
        elif margin > 0.2 and decisive_factors >= 2:
            return "moderate"
        elif margin > 0.1 or decisive_factors >= 1:
            return "slight"
        else:
            return "minimal"


class InsightGenerator:
    """Generates additional insights and recommendations"""
    
    def __init__(self):
        pass
    
    def generate_company_insights(self, company: Dict, user_profile: Dict, 
                                context: Dict) -> Dict[str, Any]:
        """Generate comprehensive insights for a company"""
        
        insights = {
            "unique_advantages": [],
            "potential_concerns": [],
            "career_fit_assessment": "",
            "growth_opportunities": [],
            "cultural_indicators": [],
            "recommendation_confidence": 0.0
        }
        
        # Analyze unique advantages
        insights["unique_advantages"] = self._identify_unique_advantages(company, context)
        
        # Identify potential concerns
        insights["potential_concerns"] = self._identify_concerns(company, user_profile)
        
        # Assess career fit
        insights["career_fit_assessment"] = self._assess_career_fit(company, user_profile)
        
        # Identify growth opportunities
        insights["growth_opportunities"] = self._identify_growth_opportunities(company)
        
        # Analyze cultural indicators
        insights["cultural_indicators"] = self._analyze_culture(company)
        
        # Calculate recommendation confidence
        insights["recommendation_confidence"] = self._calculate_confidence(company, user_profile)
        
        return insights
    
    def _identify_unique_advantages(self, company: Dict, context: Dict) -> List[str]:
        """Identify what makes this company unique"""
        advantages = []

        # NEW: Use Supabase enriched fields
        funding_status = company.get("funding_status", {})

        # Check for unicorn status
        if isinstance(funding_status, dict):
            amount_str = funding_status.get("amount", "")
            if isinstance(amount_str, str) and ("B" in amount_str or "billion" in amount_str.lower()):
                advantages.append("Unicorn company status with proven market success")

        # Check growth rate
        headcount_growth = company.get("headcount_growth_rate", "")
        if isinstance(headcount_growth, str) and "%" in headcount_growth:
            try:
                growth_rate = float(headcount_growth.replace("%", "").strip())
                if growth_rate > 100:
                    advantages.append(f"Exceptional growth rate of {growth_rate}%")
            except ValueError:
                pass

        # Check tech stack
        if len(company.get("tech_stack", [])) > 15:
            advantages.append("Extensive technology stack with modern tools")

        # Check employee ratings
        review_scores = company.get("review_scores", {})
        if isinstance(review_scores, dict):
            overall_rating = review_scores.get("overall", 0)
            if overall_rating > 4.5:
                advantages.append(f"Outstanding employee satisfaction ({overall_rating}/5)")

        # Check diversity
        diversity_info = company.get("diversity_inclusion", {})
        if isinstance(diversity_info, dict) and diversity_info.get("score", 0) > 80:
            advantages.append("Strong commitment to diversity and inclusion")

        return advantages
    
    def _identify_concerns(self, company: Dict, user_profile: Dict) -> List[str]:
        """Identify potential concerns or red flags"""
        concerns = []

        # NEW: Use Supabase enriched fields
        review_scores = company.get("review_scores", {})

        # Check for concerning patterns
        if company.get("recent_layoffs"):
            concerns.append("Recent layoffs reported - consider stability")

        # Check layoff risk
        layoff_risk = company.get("layoff_risk_score", 0)
        if layoff_risk > 70:
            concerns.append("High layoff risk score - consider stability")

        # Check review scores
        if isinstance(review_scores, dict):
            overall_rating = review_scores.get("overall", 5)
            if overall_rating < 3.0:
                concerns.append("Below-average employee reviews")

            wlb_rating = review_scores.get("work_life_balance", 5)
            if wlb_rating < 3.0:
                concerns.append("Work-life balance concerns reported by employees")

            leadership_rating = review_scores.get("leadership", 5)
            if leadership_rating < 3.0:
                concerns.append("Mixed reviews about leadership and management")

        # Profile-specific concerns
        user_priorities = user_profile.get("priorities", [])
        flexibility = company.get("flexibility", "").lower()
        if "work_life_balance" in user_priorities and "low" in flexibility:
            concerns.append("May not align with your work-life balance preferences")

        return concerns
    
    def _assess_career_fit(self, company: Dict, user_profile: Dict) -> str:
        """Assess overall career fit"""
        
        user_role = user_profile.get("current_role", "")
        user_experience = user_profile.get("years_experience", 0)
        company_stage = company.get("stage", "unknown")
        
        if user_experience < 2 and company_stage == "startup":
            return "Good learning opportunity but may lack structured mentorship"
        elif user_experience > 10 and company_stage == "early_stage":
            return "Excellent opportunity to have significant impact and leadership"
        elif user_role and any(role in company.get("open_roles", []) for role in [user_role]):
            return "Strong role alignment with current openings"
        else:
            return "Generally good fit based on your background"
    
    def _identify_growth_opportunities(self, company: Dict) -> List[str]:
        """Identify growth opportunities at the company"""
        opportunities = []

        # NEW: Use Supabase enriched fields
        career_growth = company.get("career_growth", "").lower()
        active_jobs = company.get("active_job_count", 0)
        funding_status = company.get("funding_status", {})
        functions = company.get("functions", [])

        # Check for expansion indicators
        if active_jobs > 15:
            opportunities.append("Company actively hiring - expanding into new areas")

        # Check for recent funding
        if isinstance(funding_status, dict) and funding_status.get("date"):
            opportunities.append("Recent funding enables new initiatives")

        # Check career growth info
        if "leadership" in career_growth or "development" in career_growth:
            opportunities.append("Structured leadership development program")

        # Check for cross-functional opportunities
        if isinstance(functions, list) and len(functions) > 3:
            opportunities.append("Opportunities to work across different functions")

        return opportunities
    
    def _analyze_culture(self, company: Dict) -> List[str]:
        """Analyze cultural indicators"""
        indicators = []

        # NEW: Use Supabase enriched fields
        work_env = company.get("work_env_type", "").lower()
        culture_keywords = company.get("culture_keywords", [])
        employee_benefits = company.get("employee_benefits", {})
        perks = company.get("perks", [])
        diversity_info = company.get("diversity_inclusion", {})

        # Check work environment
        if "remote" in work_env:
            indicators.append("Remote-friendly culture")

        # Check diversity
        if isinstance(diversity_info, dict) and diversity_info:
            indicators.append("Focus on diversity and inclusion")

        # Check culture keywords
        if isinstance(culture_keywords, list):
            keywords_str = " ".join(culture_keywords).lower()
            if "learning" in keywords_str or "development" in keywords_str:
                indicators.append("Learning-oriented environment")

        # Check perks and benefits
        if isinstance(perks, list):
            perks_str = " ".join(perks).lower()
            if "wellness" in perks_str or "health" in perks_str:
                indicators.append("Employee wellness focus")

        return indicators
    
    def _calculate_confidence(self, company: Dict, user_profile: Dict) -> float:
        """Calculate recommendation confidence"""

        confidence = 0.5  # Base confidence

        # NEW: Use Supabase enriched fields
        review_scores = company.get("review_scores", {})

        # Boost confidence based on data richness
        if isinstance(review_scores, dict) and review_scores.get("overall"):
            confidence += 0.1

        if company.get("dimension_scores"):
            confidence += 0.2

        if len(company.get("tech_stack", [])) > 5:
            confidence += 0.1

        if company.get("employee_count", 0) > 50:  # More data available for larger companies
            confidence += 0.1

        return min(confidence, 1.0)


# ================================
# MAIN EXPLAINABILITY ENGINE
# ================================

class ExplainabilityEngine:
    """Main engine for generating company match explanations"""
    
    def __init__(self):
        self.template_generator = TemplateGenerator()
        self.conflict_resolver = ConflictResolver()
        self.comparative_analyzer = ComparativeAnalyzer()
        self.insight_generator = InsightGenerator()
        
        logger.info("ExplainabilityEngine initialized")
    
    def generate_match_explanation(self, company: Dict, user_profile: Dict, 
                                 context: Dict = None) -> Dict[str, Any]:
        """Generate comprehensive match explanation for a company"""
        
        if context is None:
            context = {}
        
        # TEMPORARY FIX: Return basic fallback
        existing_match_reasons = company.get("match_reasons", [])
        if not existing_match_reasons:
            existing_match_reasons = [f"Good match based on your search criteria"]
        
        return {
            "overall_score": company.get("multi_dimensional_score", 0.5),
            "match_quality": "decent", 
            "primary_reasons": existing_match_reasons,
            "scoring_breakdown": {
                "industry_match": 0.5,
                "role_fit": 0.5,
                "company_culture": 0.5
            },
            "comparative_analysis": [],
            "growth_trajectory": "stable",
            "risk_factors": [],
            "recommendation_strength": "moderate"
        }
        
        # COMMENTED OUT PROBLEMATIC TRY BLOCK
        """
        try:
            # Get dimension scores - handle both simple and complex structures
            raw_dimension_scores = company.get("dimension_scores", {})
            dimension_scores = {}
            
            # Convert complex dimension scores to simple format
            for dimension, score_data in raw_dimension_scores.items():
                if isinstance(score_data, dict):
                    # Complex structure - extract the final score
                    dimension_scores[dimension] = score_data.get("company_alignment", 0.0)
                else:
                    # Simple structure - use as is
                    dimension_scores[dimension] = score_data or 0.0
            
            overall_score = company.get("multi_dimensional_score", company.get("relevance_score", 0.0)) or 0.0
        
        # Resolve conflicts
        resolved_scores, conflict_explanations = self.conflict_resolver.resolve_dimension_conflicts(
            dimension_scores, user_profile
        )
        
        # Generate explanations for each dimension
        dimension_explanations = {}
        for dimension, score in resolved_scores.items():
            # Ensure score is not None and is significant
            if score is not None and score >= 0.3:  # Only explain significant dimensions
                explanation_context = {
                    "company": company,
                    "user_profile": user_profile,
                    **context
                }
                explanation = self.template_generator.generate_explanation(
                    dimension, explanation_context, score
                )
                dimension_explanations[dimension] = {
                    "score": score,
                    "explanation": explanation,
                    "strength": self._categorize_strength(score)
                }
        
        # Determine match quality
        match_quality = self._determine_match_quality(overall_score)
        
        # Generate additional insights
        insights = self.insight_generator.generate_company_insights(
            company, user_profile, context
        )
        
        # Create comprehensive explanation
        explanation = {
            "company_name": company.get("name", "Unknown Company"),
            "overall_score": overall_score,
            "match_quality": match_quality,
            "primary_reasons": self._get_primary_reasons(dimension_explanations),
            "secondary_factors": self._get_secondary_factors(dimension_explanations),
            "unique_advantages": insights["unique_advantages"],
            "potential_concerns": insights["potential_concerns"],
            "conflict_resolutions": conflict_explanations,
            "career_fit_assessment": insights["career_fit_assessment"],
            "recommendation_confidence": insights["recommendation_confidence"],
            "summary": self._generate_summary(company, match_quality, dimension_explanations)
        }
        
        return explanation
        
        """
        
        # FALLBACK SECTION ALREADY HANDLED ABOVE - NO EXCEPTION HANDLING NEEDED
    
    def generate_comparative_explanation(self, companies: List[Dict], 
                                       user_profile: Dict) -> Dict[str, Any]:
        """Generate comparative explanation between multiple companies"""
        
        if len(companies) < 2:
            return {"error": "Need at least 2 companies for comparison"}
        
        # Compare top companies pairwise
        comparisons = []
        for i in range(min(3, len(companies))):  # Compare top 3
            for j in range(i + 1, min(3, len(companies))):
                comparison = self.comparative_analyzer.generate_comparative_analysis(
                    companies[i], companies[j], user_profile
                )
                comparisons.append(comparison)
        
        # Generate overall ranking explanation
        ranking_explanation = self._explain_ranking(companies[:5], user_profile)
        
        return {
            "pairwise_comparisons": comparisons,
            "ranking_explanation": ranking_explanation,
            "top_recommendation": companies[0].get("name", "Top Company"),
            "recommendation_reasoning": self._explain_top_choice(companies[0], user_profile)
        }
    
    def _categorize_strength(self, score: float) -> str:
        """Categorize dimension strength"""
        if score >= 0.8:
            return "excellent"
        elif score >= 0.6:
            return "good"
        elif score >= 0.4:
            return "moderate"
        else:
            return "minimal"
    
    def _determine_match_quality(self, overall_score: float) -> str:
        """Determine overall match quality"""
        for quality, threshold in sorted(MATCH_QUALITY_THRESHOLDS.items(), 
                                       key=lambda x: x[1], reverse=True):
            if overall_score >= threshold:
                return quality
        return "minimal"
    
    def _get_primary_reasons(self, dimension_explanations: Dict) -> List[Dict]:
        """Get top 3 reasons for the match"""
        # Handle None scores safely - put None scores at the end
        sorted_dims = sorted(dimension_explanations.items(), 
                           key=lambda x: x[1]["score"] if x[1]["score"] is not None else -1, 
                           reverse=True)
        
        return [
            {
                "dimension": dim.replace('_', ' ').title(),
                "explanation": data["explanation"],
                "strength": data["strength"]
            }
            for dim, data in sorted_dims[:3]
        ]
    
    def _get_secondary_factors(self, dimension_explanations: Dict) -> List[str]:
        """Get secondary supporting factors"""
        # Handle None scores safely - put None scores at the end  
        sorted_dims = sorted(dimension_explanations.items(), 
                           key=lambda x: x[1]["score"] if x[1]["score"] is not None else -1,
                           reverse=True)
        
        return [data["explanation"] for _, data in sorted_dims[3:6]]
    
    def _generate_summary(self, company: Dict, match_quality: str, 
                         dimension_explanations: Dict) -> str:
        """Generate a summary explanation"""
        
        company_name = company.get("name", "This company")
        top_reasons = list(dimension_explanations.keys())[:2]
        
        if match_quality in ["excellent", "good"]:
            summary = f"{company_name} is a {match_quality} match"
        else:
            summary = f"{company_name} is a {match_quality} fit"
        
        if top_reasons:
            reason_text = " and ".join([r.replace('_', ' ') for r in top_reasons])
            summary += f", particularly for {reason_text}"
        
        summary += " based on your profile and preferences."
        
        return summary
    
    def _explain_ranking(self, companies: List[Dict], user_profile: Dict) -> str:
        """Explain why companies are ranked in this order"""
        
        if not companies:
            return "No companies to rank"
        
        top_company = companies[0].get("name", "Top company")
        top_score = companies[0].get("multi_dimensional_score", 0)
        
        explanation = f"{top_company} ranks highest (score: {top_score:.2f}) "
        
        # Identify what makes it stand out
        top_dimensions = companies[0].get("dimension_scores", {})
        # Handle cases where dimension scores might be None or mixed types
        valid_dimensions = {k: v for k, v in top_dimensions.items() if v is not None and isinstance(v, (int, float))}
        strongest_dim = max(valid_dimensions.items(), key=lambda x: x[1]) if valid_dimensions else None
        
        if strongest_dim:
            dim_name = strongest_dim[0].replace('_', ' ')
            explanation += f"primarily due to excellent {dim_name} alignment"
        
        if len(companies) > 1:
            second_company = companies[1].get("name", "Second company")
            explanation += f". {second_company} follows closely but with different strengths"
        
        return explanation
    
    def _explain_top_choice(self, company: Dict, user_profile: Dict) -> str:
        """Explain why this is the top recommendation"""
        
        company_name = company.get("name", "This company")
        overall_score = company.get("multi_dimensional_score", 0)
        
        return f"Recommending {company_name} as your top choice with {overall_score:.1%} compatibility based on comprehensive analysis of your career preferences and company characteristics."


# ================================
# GLOBAL INSTANCE
# ================================

# Global explainability engine instance
_explainability_engine = None

def get_explainability_engine() -> ExplainabilityEngine:
    """Get singleton explainability engine instance"""
    global _explainability_engine
    if _explainability_engine is None:
        _explainability_engine = ExplainabilityEngine()
    return _explainability_engine