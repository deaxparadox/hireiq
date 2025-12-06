# backend/services/company_display_service.py
"""
Intelligent company display service with context-aware formatting
"""

from typing import List, Dict, Any, Optional
from dataclasses import dataclass
from models.profile import CompanyInfo
import logging

logger = logging.getLogger(__name__)

@dataclass
class DisplayConfig:
    """Configuration for company display formatting"""
    show_match_scores: bool = False
    show_descriptions: bool = True
    show_insights: bool = True
    show_match_reasons: bool = True
    max_companies: int = 10
    max_description_length: int = 150
    include_call_to_action: bool = True
    highlight_keywords: List[str] = None
    format_style: str = "conversational"  # conversational, structured, minimal

class CompanyDisplayService:
    """Service for intelligent company display formatting"""
    
    def __init__(self):
        self.logger = logging.getLogger(f"{__name__}.{self.__class__.__name__}")
    
    def format_companies(self, companies: List[Dict[str, Any]], config: DisplayConfig = None) -> str:
        """Format companies for display with intelligent presentation"""
        
        if not companies:
            return self._format_no_companies()
        
        config = config or DisplayConfig()
        
        # Limit companies
        display_companies = companies[:config.max_companies]
        
        if config.format_style == "conversational":
            return self._format_conversational(display_companies, config)
        elif config.format_style == "structured":
            return self._format_structured(display_companies, config)
        elif config.format_style == "minimal":
            return self._format_minimal(display_companies, config)
        else:
            return self._format_conversational(display_companies, config)
    
    def _format_conversational(self, companies: List[Dict[str, Any]], config: DisplayConfig) -> str:
        """Format companies in a conversational, natural style"""
        
        formatted_companies = []
        
        for i, company in enumerate(companies, 1):
            company_text = self._format_single_company_conversational(company, i, config)
            formatted_companies.append(company_text)
        
        result = "\n\n".join(formatted_companies)
        
        if config.include_call_to_action and len(companies) > 1:
            result += self._add_call_to_action(len(companies))
        
        return result
    
    def _format_single_company_conversational(self, company: Dict[str, Any], index: int, config: DisplayConfig) -> str:
        """Format a single company in conversational style with enriched fields"""

        name = company.get("name", "Unknown Company")
        # Safely extract industry from either 'industry' field or first element of 'industries' array
        industries_array = company.get("industries") or []
        industry = company.get("industry", "") or (industries_array[0] if industries_array else "")
        location = company.get("location", "")
        company_type = company.get("company_type", "")
        description = company.get("description", "")

        # Start with company name
        company_text = f"**{index}. {name}**"

        # Add key details in natural language
        details = []
        if industry:
            details.append(industry)
        if location:
            details.append(location)
        if company_type:
            details.append(f"{company_type} company")

        # NEW: Add work environment type (enriched field)
        work_env = company.get("work_env_type", "")
        if work_env:
            details.append(work_env)

        if details:
            company_text += f" - {' | '.join(details)}"

        # NEW: Add hiring urgency indicators (enriched field)
        hiring_urgency = company.get("hiring_urgency_indicators", [])
        active_jobs = company.get("active_job_count", 0)
        if active_jobs and active_jobs > 0:
            company_text += f"\n   🔥 **Actively Hiring** ({active_jobs} open positions)"
        elif hiring_urgency and len(hiring_urgency) > 0:
            company_text += f"\n   🔥 {hiring_urgency[0]}"

        # Add description if available and requested
        if config.show_descriptions and description:
            truncated_desc = self._truncate_text(description, config.max_description_length)
            company_text += f"\n   {truncated_desc}"

        # NEW: Add key enriched highlights
        enriched_highlights = []

        # Salary competitiveness
        comp_score = company.get("compensation_competitiveness_score")
        if comp_score and comp_score > 75:
            enriched_highlights.append("💰 Competitive compensation")

        # Work-life balance indicators
        flexibility = company.get("flexibility", "")
        if "high" in flexibility.lower() or "flexible" in flexibility.lower():
            enriched_highlights.append("⚖️ Flexible work")

        # Company growth
        headcount_growth = company.get("headcount_growth_rate", "")
        if headcount_growth and "%" in headcount_growth:
            try:
                growth_pct = float(headcount_growth.replace("%", "").strip())
                if growth_pct > 10:
                    enriched_highlights.append(f"📈 Growing fast ({headcount_growth})")
            except:
                pass

        # Review scores
        review_scores = company.get("review_scores", {})
        if review_scores and isinstance(review_scores, dict):
            overall_rating = review_scores.get("overall", review_scores.get("overall_rating"))
            if overall_rating:
                try:
                    rating = float(overall_rating)
                    if rating >= 4.0:
                        enriched_highlights.append(f"⭐ Highly rated ({rating:.1f}/5)")
                except:
                    pass

        # Diversity & Inclusion
        di_metrics = company.get("diversity_inclusion", {})
        if di_metrics and isinstance(di_metrics, dict) and di_metrics:
            enriched_highlights.append("🌈 D&I focused")

        if enriched_highlights:
            company_text += f"\n   {' • '.join(enriched_highlights[:3])}"

        # Add match reasons if available (show top 2-3 reasons)
        if config.show_match_reasons:
            match_reasons = company.get("match_reasons", [])
            if match_reasons:
                # Show up to 2 match reasons in compact format
                for i, reason in enumerate(match_reasons[:2]):
                    if i == 0:
                        company_text += f"\n   {reason}"
                    else:
                        company_text += f"\n   {reason}"

        # Add positioning advice if available (NEW: tells user HOW to position themselves)
        positioning_advice = company.get("positioning_advice", [])
        if positioning_advice:
            company_text += f"\n   **How to position yourself:**"
            for tip in positioning_advice[:2]:  # Show up to 2 tips
                company_text += f"\n   {tip}"

        # Add insights if available
        if config.show_insights:
            insights = company.get("insights", [])
            if insights:
                company_text += f"\n   ✨ {insights[0]}"

        # Add match score if requested
        if config.show_match_scores:
            relevance_score = company.get("relevance_score", 0)
            if relevance_score > 0:
                company_text += f"\n   📊 Match: {relevance_score:.0%}"

        return company_text
    
    def _format_structured(self, companies: List[Dict[str, Any]], config: DisplayConfig) -> str:
        """Format companies in a structured, detailed style"""
        
        formatted_companies = []
        
        for i, company in enumerate(companies, 1):
            company_text = self._format_single_company_structured(company, i, config)
            formatted_companies.append(company_text)
        
        return "\n\n" + "─" * 50 + "\n\n".join([""] + formatted_companies) + "\n" + "─" * 50
    
    def _format_single_company_structured(self, company: Dict[str, Any], index: int, config: DisplayConfig) -> str:
        """Format a single company in structured style"""
        
        name = company.get("name", "Unknown Company")
        
        company_text = f"## {index}. {name}\n"
        
        # Add structured information
        info_items = []
        
        if company.get("industry"):
            info_items.append(f"**Industry:** {company['industry']}")
        
        if company.get("location"):
            info_items.append(f"**Location:** {company['location']}")
        
        if company.get("company_type"):
            info_items.append(f"**Type:** {company['company_type'].title()}")
        
        if company.get("size"):
            info_items.append(f"**Size:** {company['size']}")
        
        if company.get("founded"):
            info_items.append(f"**Founded:** {company['founded']}")
        
        if info_items:
            company_text += "\n".join(info_items) + "\n"
        
        # Add description
        if config.show_descriptions and company.get("description"):
            description = self._truncate_text(company["description"], config.max_description_length)
            company_text += f"\n**About:** {description}\n"
        
        # Add match information with better formatting
        if config.show_match_reasons:
            match_reasons = company.get("match_reasons", [])
            if match_reasons:
                company_text += f"\n**Why it matches:**\n"
                # Show up to 3 reasons, one per line
                for reason in match_reasons[:3]:
                    company_text += f"• {reason}\n"
        
        # Add insights
        if config.show_insights:
            insights = company.get("insights", [])
            if insights:
                company_text += f"\n**Insights:** {', '.join(insights[:2])}\n"
        
        return company_text
    
    def _format_minimal(self, companies: List[Dict[str, Any]], config: DisplayConfig) -> str:
        """Format companies in minimal style"""
        
        formatted_companies = []
        
        for i, company in enumerate(companies, 1):
            name = company.get("name", "Unknown Company")
            industry = company.get("industry", "")
            location = company.get("location", "")
            
            company_text = f"{i}. **{name}**"
            
            if industry or location:
                details = [d for d in [industry, location] if d]
                company_text += f" ({' | '.join(details)})"
            
            formatted_companies.append(company_text)
        
        return "\n".join(formatted_companies)
    
    def _format_no_companies(self) -> str:
        """Format message when no companies are found"""
        
        return (
            "I didn't find any companies matching those specific criteria. "
            "Let's try a different approach - you could:\n\n"
            "• **Broaden your search** → Try more general terms\n"
            "• **Change location** → Try 'remote' or a different city\n"
            "• **Different industry** → Explore related fields\n"
            "• **Tell me more** → Share what you're really looking for"
        )
    
    def _truncate_text(self, text: str, max_length: int) -> str:
        """Intelligently truncate text"""
        
        if not text or len(text) <= max_length:
            return text
        
        # Try to truncate at sentence boundary
        truncated = text[:max_length]
        last_sentence = truncated.rfind('. ')
        
        if last_sentence > max_length * 0.7:  # If we can keep most of the text
            return text[:last_sentence + 1]
        else:
            # Truncate at word boundary
            last_space = truncated.rfind(' ')
            if last_space > max_length * 0.8:
                return text[:last_space] + "..."
            else:
                return text[:max_length - 3] + "..."
    
    def _add_call_to_action(self, company_count: int) -> str:
        """Add contextual call to action"""
        
        if company_count <= 3:
            return (
                "\n\n💡 **What would you like to do?**\n"
                "• Ask about any of these companies\n"
                "• See more companies → Say 'show me more'\n"
                "• Refine your search → Add location or preferences"
            )
        else:
            return (
                "\n\n💡 **Interested in any of these?**\n"
                "• Ask me about specific companies\n"
                "• Get more results → Say 'show me more'\n"
                "• Narrow down → Add more criteria"
            )
    
    def format_company_details(self, company: Dict[str, Any]) -> str:
        """Format detailed view of a single company with enriched fields"""

        name = company.get("name", "Unknown Company")

        details = f"# {name}\n\n"

        # Core information
        if company.get("industry"):
            details += f"**Industry:** {company['industry']}\n"

        if company.get("location"):
            details += f"**Location:** {company['location']}\n"

        if company.get("company_type"):
            details += f"**Company Type:** {company['company_type'].title()}\n"

        # NEW: Work environment (enriched)
        if company.get("work_env_type"):
            details += f"**Work Environment:** {company['work_env_type']}\n"

        if company.get("size"):
            details += f"**Company Size:** {company['size']}\n"
        elif company.get("employee_count"):
            details += f"**Employees:** {company['employee_count']:,}\n"

        if company.get("founded"):
            details += f"**Founded:** {company['founded']}\n"

        if company.get("website"):
            details += f"**Website:** {company['website']}\n"

        # Description
        if company.get("description"):
            details += f"\n**About {name}:**\n{company['description']}\n"

        # NEW: Market position (enriched)
        if company.get("market_position"):
            details += f"\n**Market Position:** {company['market_position']}\n"

        # NEW: Hiring status (enriched)
        active_jobs = company.get("active_job_count", 0)
        if active_jobs and active_jobs > 0:
            details += f"\n## 🔥 Hiring Now\n"
            details += f"**Open Positions:** {active_jobs}\n"

            posting_freq = company.get("posting_frequency_30d", 0)
            if posting_freq:
                details += f"**Posts (Last 30 days):** {posting_freq}\n"

            hiring_intent = company.get("hiring_intent_score")
            if hiring_intent:
                details += f"**Hiring Intent Score:** {hiring_intent:.0%}\n"

        # NEW: Compensation (enriched)
        comp_score = company.get("compensation_competitiveness_score")
        salary_ranges = company.get("salary_ranges", {})
        if comp_score or (salary_ranges and isinstance(salary_ranges, dict) and salary_ranges):
            details += f"\n## 💰 Compensation\n"
            if comp_score:
                details += f"**Competitiveness Score:** {comp_score:.0f}/100\n"
            if salary_ranges and isinstance(salary_ranges, dict):
                for role, range_data in list(salary_ranges.items())[:3]:
                    details += f"**{role}:** {range_data}\n"

        # NEW: Work-Life Balance (enriched)
        flexibility = company.get("flexibility", "")
        perks = company.get("perks", [])
        benefits = company.get("employee_benefits", {})
        if flexibility or perks or benefits:
            details += f"\n## ⚖️ Work-Life Balance\n"
            if flexibility:
                details += f"**Flexibility:** {flexibility}\n"
            if perks and len(perks) > 0:
                details += f"**Perks:** {', '.join(perks[:5])}\n"
            if benefits and isinstance(benefits, dict) and benefits:
                details += f"**Benefits:** {len(benefits)} categories available\n"

        # NEW: Company Health (enriched)
        funding = company.get("funding_status", {})
        layoff_risk = company.get("layoff_risk_score")
        revenue_growth = company.get("revenue_growth_rate", "")
        headcount_growth = company.get("headcount_growth_rate", "")
        if funding or layoff_risk is not None or revenue_growth or headcount_growth:
            details += f"\n## 📊 Company Health\n"
            if funding and isinstance(funding, dict):
                stage = funding.get("stage", "")
                if stage:
                    details += f"**Funding Stage:** {stage}\n"
            if layoff_risk is not None:
                risk_level = "Low" if layoff_risk < 0.3 else "Medium" if layoff_risk < 0.7 else "High"
                details += f"**Layoff Risk:** {risk_level} ({layoff_risk:.0%})\n"
            if revenue_growth:
                details += f"**Revenue Growth:** {revenue_growth}\n"
            if headcount_growth:
                details += f"**Headcount Growth:** {headcount_growth}\n"

        # NEW: Tech Stack (enriched)
        # Ensure null values become empty arrays to prevent errors
        tech_stack = company.get("tech_stack") or []
        eng_culture = company.get("engineering_culture") or []
        if tech_stack or eng_culture:
            details += f"\n## 💻 Technology\n"
            if tech_stack and len(tech_stack) > 0:
                # Convert to strings to handle any non-string values safely
                details += f"**Tech Stack:** {', '.join(str(t) for t in tech_stack[:8])}\n"
            if eng_culture and len(eng_culture) > 0:
                details += f"**Engineering Culture:** {', '.join(str(e) for e in eng_culture[:5])}\n"

        # Technology/Product area - REMOVED: product_or_technology_area doesn't exist in Supabase
        # Using tech_stack instead (already handled above)

        # Skills
        required_skills = company.get("required_skills") or []
        if required_skills and isinstance(required_skills, list) and len(required_skills) > 0:
            # Convert to strings to handle any non-string values safely
            details += f"\n**Key Skills:** {', '.join(str(s) for s in required_skills[:8])}\n"

        # NEW: Reviews (enriched)
        review_scores = company.get("review_scores", {})
        overall_sentiment = company.get("overall_sentiment", "")
        if review_scores or overall_sentiment:
            details += f"\n## ⭐ Reviews\n"
            if review_scores and isinstance(review_scores, dict):
                for category, score in list(review_scores.items())[:5]:
                    details += f"**{category.replace('_', ' ').title()}:** {score}\n"
            if overall_sentiment:
                details += f"**Overall Sentiment:** {overall_sentiment}\n"

        # NEW: Diversity & Inclusion (enriched)
        di_metrics = company.get("diversity_inclusion", {})
        if di_metrics and isinstance(di_metrics, dict) and di_metrics:
            details += f"\n## 🌈 Diversity & Inclusion\n"
            for metric, value in list(di_metrics.items())[:4]:
                details += f"**{metric.replace('_', ' ').title()}:** {value}\n"

        # Match information
        match_reasons = company.get("match_reasons", [])
        if match_reasons:
            details += f"\n## ✨ Why This Matches\n"
            for reason in match_reasons[:3]:
                details += f"• {reason}\n"

        # Positioning advice (NEW: tells user HOW to position themselves)
        positioning_advice = company.get("positioning_advice", [])
        if positioning_advice:
            details += f"\n## 🎯 How to Position Yourself\n"
            for tip in positioning_advice[:3]:
                details += f"• {tip}\n"

        # Insights
        insights = company.get("insights", [])
        if insights:
            details += f"\n## 💡 Key Insights\n"
            for insight in insights[:3]:
                details += f"• {insight}\n"

        # NEW: Unique value props (enriched)
        unique_props = company.get("unique_value_props", [])
        if unique_props and len(unique_props) > 0:
            details += f"\n## 🎯 What Makes Them Unique\n"
            for prop in unique_props[:3]:
                details += f"• {prop}\n"

        return details
    
    def format_search_summary(self, search_params: Dict[str, Any], result_count: int) -> str:
        """Format search summary"""
        
        filters = search_params.get("filters", {})
        criteria = []
        
        if filters.get("industry"):
            criteria.append(f"**{filters['industry']}** industry")
        
        if filters.get("location"):
            criteria.append(f"in **{filters['location']}**")
        
        if filters.get("company_type"):
            criteria.append(f"**{filters['company_type']}** companies")
        
        if criteria:
            criteria_text = " ".join(criteria)
            return f"Found **{result_count}** companies matching: {criteria_text}"
        else:
            return f"Found **{result_count}** companies"

# Global service instance
company_display_service = CompanyDisplayService()

# ===================================================================
# backend/utils/profile_sanitizer.py
"""
Profile sanitization utilities for frontend safety
"""

from typing import Dict, Any, List, Set
from datetime import datetime
import json

def prepare_profile_for_frontend(profile: Dict[str, Any]) -> Dict[str, Any]:
    """Sanitize profile data for frontend consumption"""
    
    if not profile:
        return {}
    
    sanitized = {}
    
    # Safe fields to include
    safe_fields = {
        'name', 'current_role', 'career_goal', 'years_experience',
        'skills', 'education', 'location', 'work_preferences',
        'target_industry', 'target_company_type', 'company',
        'profile_completeness', 'last_updated'
    }
    
    for field, value in profile.items():
        if field in safe_fields and value is not None:
            # Handle different data types
            if isinstance(value, set):
                sanitized[field] = list(value)
            elif isinstance(value, datetime):
                sanitized[field] = value.isoformat()
            elif isinstance(value, (str, int, float, bool, list)):
                sanitized[field] = value
            elif isinstance(value, dict):
                sanitized[field] = _sanitize_nested_dict(value)
    
    return sanitized

def prepare_extracted_for_profile(extracted: Dict[str, Any]) -> Dict[str, Any]:
    """Sanitize extracted fields for frontend"""
    
    if not extracted:
        return {}
    
    sanitized = {}
    
    # Safe extracted fields
    safe_fields = {
        'target_industry', 'location', 'target_company_type', 'company',
        'current_role', 'career_goal', 'skills', 'years_experience',
        'work_preferences', 'education'
    }
    
    for field, value in extracted.items():
        if field in safe_fields and value is not None:
            if isinstance(value, (str, int, float, bool)):
                sanitized[field] = value
            elif isinstance(value, list):
                # Clean list items
                sanitized[field] = [item for item in value if isinstance(item, (str, int, float))]
            elif isinstance(value, set):
                sanitized[field] = list(value)

    # FIX: Add company_type alias for frontend compatibility
    # Frontend expects "company_type" but backend uses "target_company_type"
    if 'target_company_type' in sanitized:
        sanitized['company_type'] = sanitized['target_company_type']

    return sanitized

def _sanitize_nested_dict(data: Dict[str, Any]) -> Dict[str, Any]:
    """Sanitize nested dictionary"""
    
    sanitized = {}
    
    for key, value in data.items():
        if isinstance(value, (str, int, float, bool)):
            sanitized[key] = value
        elif isinstance(value, list):
            sanitized[key] = [item for item in value if isinstance(item, (str, int, float))]
        elif isinstance(value, set):
            sanitized[key] = list(value)
        elif isinstance(value, datetime):
            sanitized[key] = value.isoformat()
    
    return sanitized