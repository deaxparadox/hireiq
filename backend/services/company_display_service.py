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
        """Format a single company in conversational style"""
        
        name = company.get("name", "Unknown Company")
        industry = company.get("industry", "")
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
        
        if details:
            company_text += f" - {' | '.join(details)}"
        
        # Add description if available and requested
        if config.show_descriptions and description:
            truncated_desc = self._truncate_text(description, config.max_description_length)
            company_text += f"\n   {truncated_desc}"
        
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
        """Format detailed view of a single company"""
        
        name = company.get("name", "Unknown Company")
        
        details = f"# {name}\n\n"
        
        # Core information
        if company.get("industry"):
            details += f"**Industry:** {company['industry']}\n"
        
        if company.get("location"):
            details += f"**Location:** {company['location']}\n"
        
        if company.get("company_type"):
            details += f"**Company Type:** {company['company_type'].title()}\n"
        
        if company.get("size"):
            details += f"**Company Size:** {company['size']}\n"
        
        if company.get("founded"):
            details += f"**Founded:** {company['founded']}\n"
        
        if company.get("employees"):
            details += f"**Employees:** {company['employees']}\n"
        
        if company.get("website"):
            details += f"**Website:** {company['website']}\n"
        
        # Description
        if company.get("description"):
            details += f"\n**About {name}:**\n{company['description']}\n"
        
        # Technology/Product area
        if company.get("product_or_technology_area"):
            details += f"\n**Technology Focus:** {company['product_or_technology_area']}\n"
        
        # Skills
        if company.get("required_skills"):
            skills = company["required_skills"]
            if isinstance(skills, list):
                details += f"\n**Key Skills:** {', '.join(skills[:5])}\n"
        
        # Match information
        match_reasons = company.get("match_reasons", [])
        if match_reasons:
            details += f"\n**Why this matches your search:**\n"
            for reason in match_reasons[:3]:
                details += f"• {reason}\n"
        
        # Insights
        insights = company.get("insights", [])
        if insights:
            details += f"\n**Key Insights:**\n"
            for insight in insights[:3]:
                details += f"• {insight}\n"
        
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