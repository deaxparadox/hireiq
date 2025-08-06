# backend/services/portfolio_service.py

import json
import logging
from typing import Dict, Any, List, Optional
from models.portfolio_schemas import (
    PortfolioResponse,
    PortfolioSection,
    PortfolioTemplate,
    FIELD_DISPLAY_MAP
)
from core.llm import llm

logger = logging.getLogger(__name__)

class PortfolioGeneratorService:
    """Service for generating structured portfolio presentations"""
    
    def __init__(self):
        self.llm = llm
        
    async def generate_portfolio(
        self,
        profile_data: Dict[str, Any],
        include_narrative: bool = True,
        template_override: Optional[str] = None
    ) -> PortfolioResponse:
        """
        Generate a structured portfolio from profile data
        
        Args:
            profile_data: Complete user profile data
            include_narrative: Whether to generate narrative text
            template_override: Force a specific template
            
        Returns:
            PortfolioResponse with structured portfolio data
        """
        
        logger.info(f"🎨 Generating portfolio for profile with {len(profile_data)} fields")
        
        # Step 1: Detect persona if not overridden
        if template_override:
            template = template_override
            persona = self._get_persona_from_template(template_override)
            confidence = 1.0
        else:
            template, persona, confidence = await self._detect_persona(profile_data)
            
        logger.info(f"📊 Detected persona: {persona} (template: {template}, confidence: {confidence})")
        
        # Step 2: Generate sections based on template
        sections = await self._generate_sections(profile_data, template, include_narrative)
        
        # Step 3: Generate professional summary
        professional_summary = ""
        if include_narrative:
            professional_summary = await self._generate_summary(profile_data, persona)
            
        # Step 4: Determine field order
        field_order = self._determine_field_order(profile_data, template)
        
        # Step 5: Build response
        response = PortfolioResponse(
            template=template,
            persona=persona,
            professional_summary=professional_summary,
            sections=sections,
            field_order=field_order,
            metadata={
                "total_fields": len(profile_data),
                "filled_fields": sum(1 for v in profile_data.values() if v),
                "completion_percentage": self._calculate_completion(profile_data)
            },
            confidence=confidence
        )
        
        logger.info(f"✅ Portfolio generated with {len(sections)} sections")
        return response
    
    async def _detect_persona(self, profile_data: Dict[str, Any]) -> tuple[str, str, float]:
        """Detect user's persona/profession from profile data"""
        
        # Create a concise profile summary for analysis
        profile_summary = self._create_profile_summary(profile_data)
        
        prompt = f"""Analyze this professional profile and determine the best matching persona/profession.

Profile Data:
{profile_summary}

Based on the profile, determine:
1. The primary professional persona (e.g., Software Engineer, Product Manager, Designer, Lawyer, etc.)
2. The best portfolio template to use from these options:
   - engineer_profile (for developers, programmers, technical roles)
   - designer_profile (for UI/UX, graphic designers, creative roles)
   - manager_profile (for product/project managers, team leads)
   - dynamic_profile (for unique/mixed roles or when unclear)

CRITICAL: Return ONLY a valid JSON object, no text before or after.
Start with {{ and end with }}
Example format:
{{"template": "engineer_profile", "persona": "Software Engineer", "confidence": 0.85}}

JSON Response:"""

        try:
            logger.info("🤖 Main-LLM call starting...")
            response = await self.llm.ainvoke(prompt)
            logger.info(f"✅ Main-LLM completed in {response.response_metadata.get('usage', {}).get('total_tokens', 0)} tokens")
            
            # Clean the response content
            content = response.content.strip()
            # Remove markdown code blocks if present
            if content.startswith("```json"):
                content = content[7:]
            if content.startswith("```"):
                content = content[3:]
            if content.endswith("```"):
                content = content[:-3]
            content = content.strip()
            
            # Parse JSON
            result = json.loads(content)
            
            return (
                result.get("template", "dynamic_profile"),
                result.get("persona", "Professional"),
                result.get("confidence", 0.5)
            )
        except Exception as e:
            logger.warning(f"Failed to detect persona (will use defaults): {e}")
            # Don't retry, just use defaults
            return "dynamic_profile", "Professional", 0.5
    
    async def _generate_sections(
        self, 
        profile_data: Dict[str, Any], 
        template: str,
        include_narrative: bool
    ) -> List[PortfolioSection]:
        """Generate portfolio sections based on template"""
        
        # Get template-specific sections
        if template == "engineer_profile":
            return await self._generate_engineer_sections(profile_data, include_narrative)
        elif template == "designer_profile":
            return await self._generate_designer_sections(profile_data, include_narrative)
        elif template == "manager_profile":
            return await self._generate_manager_sections(profile_data, include_narrative)
        else:
            return await self._generate_dynamic_sections(profile_data, include_narrative)
    
    async def _generate_engineer_sections(
        self, 
        profile_data: Dict[str, Any],
        include_narrative: bool
    ) -> List[PortfolioSection]:
        """Generate sections for engineer profile"""
        
        sections = []
        
        # Technical Skills section
        if profile_data.get("skills") or profile_data.get("certifications"):
            sections.append(PortfolioSection(
                title="Technical Expertise",
                fields=["skills", "certifications"],
                layout="badges",
                priority=1,
                icon="code",
                text="Core technical competencies and certified expertise" if include_narrative else None
            ))
        
        # Experience section
        if profile_data.get("current_role") or profile_data.get("years_experience"):
            sections.append(PortfolioSection(
                title="Professional Experience",
                fields=["current_role", "current_company", "years_experience"],
                layout="list",
                priority=2,
                icon="briefcase"
            ))
        
        # Projects section
        if profile_data.get("project_experience") or profile_data.get("portfolio_links"):
            sections.append(PortfolioSection(
                title="Projects & Portfolio",
                fields=["project_experience", "portfolio_links", "published_works"],
                layout="narrative",
                priority=3,
                icon="folder"
            ))
        
        # Education section
        if profile_data.get("education"):
            sections.append(PortfolioSection(
                title="Education & Training",
                fields=["education", "languages"],
                layout="list",
                priority=4,
                icon="graduation"
            ))
        
        # Goals section
        if profile_data.get("career_goal") or profile_data.get("target_role"):
            sections.append(PortfolioSection(
                title="Career Objectives",
                fields=["career_goal", "target_role", "target_industry"],
                layout="narrative",
                priority=5,
                icon="target"
            ))
        
        return sorted(sections, key=lambda x: x.priority)
    
    async def _generate_designer_sections(
        self, 
        profile_data: Dict[str, Any],
        include_narrative: bool
    ) -> List[PortfolioSection]:
        """Generate sections for designer profile"""
        
        sections = []
        
        # Creative section
        if profile_data.get("portfolio_links") or profile_data.get("project_experience"):
            sections.append(PortfolioSection(
                title="Creative Portfolio",
                fields=["portfolio_links", "project_experience"],
                layout="grid",
                priority=1,
                icon="palette"
            ))
        
        # Skills section
        if profile_data.get("skills") or profile_data.get("adaptability_creativity"):
            sections.append(PortfolioSection(
                title="Design Skills & Tools",
                fields=["skills", "adaptability_creativity"],
                layout="badges",
                priority=2,
                icon="tools"
            ))
        
        # Return basic sections for now
        return sections if sections else self._create_fallback_sections(profile_data)
    
    async def _generate_manager_sections(
        self, 
        profile_data: Dict[str, Any],
        include_narrative: bool
    ) -> List[PortfolioSection]:
        """Generate sections for manager profile"""
        
        sections = []
        
        # Leadership section
        if profile_data.get("teamwork_leadership") or profile_data.get("current_role"):
            sections.append(PortfolioSection(
                title="Leadership Experience",
                fields=["current_role", "teamwork_leadership", "years_experience"],
                layout="narrative",
                priority=1,
                icon="users"
            ))
        
        # Return basic sections for now
        return sections if sections else self._create_fallback_sections(profile_data)
    
    async def _generate_dynamic_sections(
        self, 
        profile_data: Dict[str, Any],
        include_narrative: bool
    ) -> List[PortfolioSection]:
        """Generate dynamic sections for unknown/mixed roles"""
        
        # Don't make another LLM call if we don't have enough data
        filled_fields = {k: v for k, v in profile_data.items() if v}
        
        if len(filled_fields) < 3:
            logger.info("Not enough data for dynamic sections, using fallback")
            return self._create_fallback_sections(profile_data)
        
        prompt = f"""Create portfolio sections for this professional profile.

Available fields with data:
{json.dumps(filled_fields, indent=2)}

Create 3-5 logical sections that best showcase this person's profile.
Group related fields together intelligently.

CRITICAL: Return ONLY a valid JSON array, no text before or after.
Start with [ and end with ]
Each section must have: title, fields (array of field names from above), layout (badges/list/narrative/grid), priority (1-5)

Example format:
[{{"title": "Professional Background", "fields": ["current_role", "years_experience"], "layout": "list", "priority": 1}}]

JSON Response:"""

        try:
            logger.info("🤖 Main-LLM call starting...")
            response = await self.llm.ainvoke(prompt)
            logger.info(f"✅ Main-LLM completed")
            
            # Clean the response content
            content = response.content.strip()
            # Remove markdown code blocks if present
            if content.startswith("```json"):
                content = content[7:]
            if content.startswith("```"):
                content = content[3:]
            if content.endswith("```"):
                content = content[:-3]
            content = content.strip()
            
            sections_data = json.loads(content)
            
            sections = []
            for section_data in sections_data:
                # Validate and add only if fields exist in profile
                valid_fields = [f for f in section_data.get("fields", []) if f in profile_data]
                if valid_fields:
                    sections.append(PortfolioSection(
                        title=section_data.get("title", "Section"),
                        fields=valid_fields,
                        layout=section_data.get("layout", "list"),
                        priority=section_data.get("priority", 3),
                        icon=section_data.get("icon")
                    ))
            
            return sorted(sections, key=lambda x: x.priority) if sections else self._create_fallback_sections(profile_data)
            
        except Exception as e:
            logger.warning(f"Failed to generate dynamic sections (using fallback): {e}")
            # Don't retry, just use fallback
            return self._create_fallback_sections(profile_data)
    
    async def _generate_summary(self, profile_data: Dict[str, Any], persona: str) -> str:
        """Generate professional summary narrative"""
        
        profile_summary = self._create_profile_summary(profile_data)
        
        # Skip if not enough data
        if len(profile_summary) < 50:
            return f"Experienced {persona} actively seeking new opportunities."
        
        prompt = f"""Create a compelling professional summary for this {persona}.

Profile:
{profile_summary}

Write a 2-3 paragraph professional narrative that:
1. Highlights their current position and expertise
2. Showcases their key skills and achievements
3. Articulates their career goals and aspirations
4. Maintains a professional yet engaging tone

Do not use first person. Write as a professional profile description.
Be concise but impactful. Focus on facts from the profile.

Professional Summary:"""

        try:
            logger.info("🤖 Main-LLM call starting...")
            response = await self.llm.ainvoke(prompt)
            logger.info(f"✅ Main-LLM completed")
            return response.content.strip()
        except Exception as e:
            logger.warning(f"Failed to generate summary (using fallback): {e}")
            return f"Experienced {persona} with expertise in multiple domains, seeking opportunities in innovative organizations."
    
    def _determine_field_order(self, profile_data: Dict[str, Any], template: str) -> List[str]:
        """Determine optimal field display order"""
        
        # Template-specific field priorities
        template_priorities = {
            "engineer_profile": [
                "current_role", "skills", "project_experience", "certifications",
                "years_experience", "education", "career_goal"
            ],
            "designer_profile": [
                "portfolio_links", "current_role", "skills", "project_experience",
                "adaptability_creativity", "education"
            ],
            "manager_profile": [
                "current_role", "teamwork_leadership", "years_experience",
                "project_experience", "communication_style", "career_goal"
            ]
        }
        
        # Get template priority or use default
        priority_fields = template_priorities.get(template, [
            "current_role", "skills", "years_experience", "education", "career_goal"
        ])
        
        # Add remaining fields that have data
        all_fields = []
        for field in priority_fields:
            if profile_data.get(field):
                all_fields.append(field)
        
        # Add other fields with data
        for field, value in profile_data.items():
            if value and field not in all_fields and field in FIELD_DISPLAY_MAP:
                all_fields.append(field)
        
        return all_fields
    
    def _create_profile_summary(self, profile_data: Dict[str, Any]) -> str:
        """Create a text summary of profile for LLM analysis"""
        
        summary_parts = []
        
        # Key fields for persona detection
        key_fields = [
            "current_role", "target_role", "skills", "career_goal",
            "years_experience", "education", "certifications", "current_company"
        ]
        
        for field in key_fields:
            if profile_data.get(field):
                label = FIELD_DISPLAY_MAP.get(field, {}).get("label", field)
                value = profile_data[field]
                
                if isinstance(value, list):
                    value = ", ".join(str(v) for v in value if v)
                
                if value:  # Only add if there's actual content
                    summary_parts.append(f"{label}: {value}")
        
        return "\n".join(summary_parts)
    
    # In portfolio_service.py, update the _calculate_completion method:

    def _calculate_completion(self, profile_data: Dict[str, Any]) -> float:
        """Calculate profile completion percentage"""
        try:
            from utils.db_auth import calculate_profile_completion
            return calculate_profile_completion(profile_data)
        except ImportError:
            # Fallback to old calculation if function not available
            total_fields = len(FIELD_DISPLAY_MAP)
            filled_fields = sum(1 for k in FIELD_DISPLAY_MAP.keys() if profile_data.get(k))
            return round((filled_fields / total_fields) * 100, 1)
    
    def _get_persona_from_template(self, template: str) -> str:
        """Get persona name from template"""
        
        template_personas = {
            "engineer_profile": "Software Engineer",
            "designer_profile": "Designer",
            "manager_profile": "Product Manager",
            "dynamic_profile": "Professional"
        }
        
        return template_personas.get(template, "Professional")
    
    def _create_fallback_sections(self, profile_data: Dict[str, Any]) -> List[PortfolioSection]:
        """Create basic fallback sections"""
        
        sections = []
        
        # Professional section
        prof_fields = ["current_role", "current_company", "years_experience"]
        if any(profile_data.get(f) for f in prof_fields):
            sections.append(PortfolioSection(
                title="Professional Background",
                fields=prof_fields,
                layout="list",
                priority=1
            ))
        
        # Skills section
        skill_fields = ["skills", "certifications"]
        if any(profile_data.get(f) for f in skill_fields):
            sections.append(PortfolioSection(
                title="Skills & Expertise",
                fields=skill_fields,
                layout="badges",
                priority=2
            ))
        
        # Goals section
        goal_fields = ["career_goal", "target_role", "target_industry"]
        if any(profile_data.get(f) for f in goal_fields):
            sections.append(PortfolioSection(
                title="Career Objectives",
                fields=goal_fields,
                layout="narrative",
                priority=3
            ))
        
        # Education section
        if profile_data.get("education"):
            sections.append(PortfolioSection(
                title="Education",
                fields=["education"],
                layout="list",
                priority=4
            ))
        
        return sections

# Singleton instance
portfolio_service = PortfolioGeneratorService()