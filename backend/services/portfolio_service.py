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
        """Generate strategic portfolio sections for all templates"""
        
        # Generate the 4 new strategic sections for all templates
        return await self._generate_strategic_sections(profile_data, include_narrative)
    
    async def _generate_strategic_sections(
        self,
        profile_data: Dict[str, Any],
        include_narrative: bool
    ) -> List[PortfolioSection]:
        """Generate the 4 new strategic sections for all profiles"""
        
        sections = []
        
        # 1. Skill Fluidity Map
        skill_fluidity = await self._generate_skill_fluidity_map(profile_data)
        if skill_fluidity:
            section = PortfolioSection(
                title="Skill Fluidity Map",
                fields=["resume_skills", "resume_work_experience", "target_role", "target_industry"],
                layout="table",
                priority=1,
                icon="arrows-right-left",
                text="How my strengths translate across roles"
            )
            section.data = skill_fluidity  # Add generated data
            sections.append(section)

        # 2. Industry Fit Matrix
        industry_fit = await self._generate_industry_fit_matrix(profile_data)
        if industry_fit:
            section = PortfolioSection(
                title="Industry Fit Matrix",
                fields=["target_role", "target_industry", "resume_skills", "resume_work_experience"],
                layout="matrix",
                priority=2,
                icon="chart-bar",
                text="Where my profile creates unique value"
            )
            section.data = industry_fit  # Add generated data
            sections.append(section)

        # 3. Leadership DNA
        leadership_dna = await self._generate_leadership_dna(profile_data)
        if leadership_dna:
            section = PortfolioSection(
                title="Leadership DNA",
                fields=["personality_type", "teamwork_leadership", "communication_style", "adaptability_creativity"],
                layout="dna",
                priority=3,
                icon="brain",
                text=""
            )
            section.data = leadership_dna  # Add generated data
            sections.append(section)

        # 4. Hidden Assets
        hidden_assets = await self._generate_hidden_assets(profile_data)
        if hidden_assets:
            section = PortfolioSection(
                title="Hidden Assets",
                fields=["working_language_pref", "target_location", "target_company_type"],
                layout="assets",
                priority=4,
                icon="gem",
                text="Underrated strengths that make me stand out"
            )
            section.data = hidden_assets  # Add generated data
            sections.append(section)

        # 5. Aspirational Path
        aspirational_path = await self._generate_aspirational_path(profile_data)
        if aspirational_path:
            section = PortfolioSection(
                title="Aspirational Path",
                fields=["target_role", "target_industry", "resume_work_experience", "career_growth_priority"],
                layout="path",
                priority=5,
                icon="rocket",
                text="Strategic career progression pathway"
            )
            section.data = aspirational_path  # Add generated data
            sections.append(section)
        
        return sorted(sections, key=lambda x: x.priority)
    
    async def _generate_skill_fluidity_map(self, profile_data: Dict[str, Any]) -> Dict[str, Any]:
        """Generate skill fluidity map using LLM"""

        # Skip if not enough data (use new field names)
        if not any([profile_data.get("resume_skills"), profile_data.get("resume_work_experience"),
                    profile_data.get("target_role"), profile_data.get("target_industry")]):
            return None

        profile_summary = self._create_profile_summary(profile_data)

        # Check if user has provided actual proof & impact data from work experience
        work_exp = profile_data.get('resume_work_experience', [])
        user_proof_impact = ""
        if isinstance(work_exp, list) and len(work_exp) > 0:
            # Extract descriptions from work experience
            descriptions = []
            for exp in work_exp[:3]:  # Top 3 most recent
                if isinstance(exp, dict) and exp.get('description'):
                    descriptions.append(exp['description'])
            user_proof_impact = " | ".join(descriptions).strip()
        
        prompt = f"""Analyze this professional profile and create a skill fluidity map showing how 4-5 core skills translate across different contexts.

Profile Data:
{profile_summary}

For each skill, create:
1. **Core Skill Name** (2-4 words, specific and actionable)
2. **Proof & Impact** (Follow strict rules below)
3. **Transferable Trait** (The deeper capability/mindset, start with action words)
4. **Applies To** (3-4 specific roles/domains, use bullet format like "Startups • Crisis management • Product ops • Field logistics")

**CRITICAL RULES FOR PROOF & IMPACT:**
{f'- User provided this data: "{user_proof_impact}" - Extract and use ONLY relevant parts from these exact statements for each skill' if user_proof_impact else '- No user data provided - Use generic descriptions like "Applied [skill] in professional operations" WITHOUT specific numbers or achievements'}
- NEVER invent: percentages, dollar amounts, team sizes, company names, project names, timelines, or performance metrics
- NEVER add fake achievements or results that the user did not explicitly provide
- Keep proof statements simple and factual, based only on what the user actually shared

Examples of good "Applies To" formats:
- "Startups • Crisis management • Product ops • Field logistics"  
- "UX research • Healthcare ops • Supply chain • Public policy"
- "Technical leadership • Product strategy • DevOps • Engineering management"

Make each skill distinct and avoid generic phrases. Focus on transferable value.

CRITICAL: Return ONLY a valid JSON object with this structure:
{{"skill_matrix": [{{"skill": "Operations Management", "proof_impact": "Real achievement from user's experience or general skill description without fake numbers", "transferable_trait": "Capability mindset", "applies_to": "Industry • Domain • Role • Context"}}]}}

JSON Response:"""

        try:
            logger.info("🤖 Generating Skill Fluidity Map...")
            response = await self.llm.ainvoke(prompt)
            content = response.content.strip()
            
            # Clean JSON response
            if content.startswith("```json"):
                content = content[7:]
            if content.startswith("```"):
                content = content[3:]
            if content.endswith("```"):
                content = content[:-3]
            content = content.strip()
            
            result = json.loads(content)
            logger.info(f"✅ Skill Fluidity Map generated with {len(result.get('skill_matrix', []))} skills")
            return result
            
        except Exception as e:
            logger.warning(f"Failed to generate Skill Fluidity Map: {e}")
            return None
    
    async def _generate_industry_fit_matrix(self, profile_data: Dict[str, Any]) -> Dict[str, Any]:
        """Generate industry fit matrix using LLM"""

        # Skip if not enough data (use new field names)
        if not any([profile_data.get("resume_skills"), profile_data.get("target_role"),
                    profile_data.get("target_industry"), profile_data.get("resume_work_experience")]):
            return None

        profile_summary = self._create_profile_summary(profile_data)
        
        prompt = f"""Analyze this professional profile and create an industry fit matrix showing where this person's profile creates unique value across 4-5 different industries.

Profile Data:
{profile_summary}

For each industry, provide:
- Industry name
- Fit rating (1-5 stars, where 5 is perfect fit)
- Unique value proposition (why this profile is valuable in this industry)
- Key insight or connection

Include the user's target industry if specified, plus 3-4 other relevant industries based on their background.

CRITICAL: Return ONLY a valid JSON object with this structure:
{{"industry_matrix": [{{"industry": "Deep Tech Startups", "stars": 5, "value_prop": "Ops rigor + Python + CTO ambition = ideal for scaling infrastructure", "insight": "Technical depth with business acumen"}}]}}

JSON Response:"""

        try:
            logger.info("🤖 Generating Industry Fit Matrix...")
            response = await self.llm.ainvoke(prompt)
            content = response.content.strip()
            
            # Clean JSON response
            if content.startswith("```json"):
                content = content[7:]
            if content.startswith("```"):
                content = content[3:]
            if content.endswith("```"):
                content = content[:-3]
            content = content.strip()
            
            result = json.loads(content)
            logger.info(f"✅ Industry Fit Matrix generated with {len(result.get('industry_matrix', []))} industries")
            return result
            
        except Exception as e:
            logger.warning(f"Failed to generate Industry Fit Matrix: {e}")
            return None
    
    async def _generate_leadership_dna(self, profile_data: Dict[str, Any]) -> Dict[str, Any]:
        """Generate leadership DNA using LLM"""
        
        # Skip if not enough data - be more flexible
        filled_fields = {k: v for k, v in profile_data.items() if v}
        if len(filled_fields) < 3:
            return None
            
        profile_summary = self._create_profile_summary(profile_data)
        
        prompt = f"""Analyze this professional profile and create a Leadership DNA analysis showing their leadership personality and capabilities.

Profile Data:
{profile_summary}

Create a leadership profile with:
- Personality type (infer from available data or use provided type)
- 3 Leadership Superpowers (with emojis, specific to their style)
- 2 Growth Edge areas (development opportunities)

Focus on their unique leadership approach based on their background, personality, and experience.

CRITICAL: Return ONLY a valid JSON object with this structure:
{{"personality": "ENFP-p (The Turbulent Campaigner)", "superpowers": ["🔥 Inspires through vision—turns strategy into team purpose", "🌉 Bridges tech + business—speaks both languages fluently"], "growth_edge": ["Balance big ideas with tactical follow-through", "Protect focus—say no to good ideas to pursue great ones"]}}

JSON Response:"""

        try:
            logger.info("🤖 Generating Leadership DNA...")
            response = await self.llm.ainvoke(prompt)
            content = response.content.strip()
            
            # Clean JSON response
            if content.startswith("```json"):
                content = content[7:]
            if content.startswith("```"):
                content = content[3:]
            if content.endswith("```"):
                content = content[:-3]
            content = content.strip()
            
            result = json.loads(content)
            logger.info("✅ Leadership DNA generated")
            return result
            
        except Exception as e:
            logger.warning(f"Failed to generate Leadership DNA: {e}")
            return None
    
    async def _generate_hidden_assets(self, profile_data: Dict[str, Any]) -> Dict[str, Any]:
        """Generate hidden assets using LLM"""
        
        # Skip if not enough data
        filled_fields = {k: v for k, v in profile_data.items() if v}
        if len(filled_fields) < 3:
            return None
            
        profile_summary = self._create_profile_summary(profile_data)
        
        prompt = f"""Analyze this professional profile and identify 4-5 hidden assets - unique differentiators that make this person stand out but might be undervalued.

Profile Data:
{profile_summary}

Look for:
- Language combinations that open global opportunities
- Unique skill combinations (technical + business, etc.)
- Location + work preferences advantages
- Interests that translate to professional strengths
- Experience combinations that are rare/valuable

For each asset, explain the strategic value it provides.

CRITICAL: Return ONLY a valid JSON object with this structure:
{{"hidden_assets": [
  {{"asset": "Bilingual: English + Spanish", "value": "can lead LATAM/global remote teams"}}, 
  {{"asset": "MBA + Ops + Python", "value": "Rare hybrid of business strategy, execution, and technical fluency"}}
]}}

JSON Response:"""

        try:
            logger.info("🤖 Generating Hidden Assets...")
            response = await self.llm.ainvoke(prompt)
            content = response.content.strip()
            
            # Clean JSON response
            if content.startswith("```json"):
                content = content[7:]
            if content.startswith("```"):
                content = content[3:]
            if content.endswith("```"):
                content = content[:-3]
            content = content.strip()
            
            result = json.loads(content)
            logger.info(f"✅ Hidden Assets generated with {len(result.get('hidden_assets', []))} assets")
            return result
            
        except Exception as e:
            logger.warning(f"Failed to generate Hidden Assets: {e}")
            return None
    
    async def _generate_aspirational_path(self, profile_data: Dict[str, Any]) -> Dict[str, Any]:
        """Generate aspirational career path using LLM"""

        # Skip if not enough data (use new field names)
        # Check for target role/industry fields or work experience
        if not any([profile_data.get("target_role"), profile_data.get("target_industry"),
                    profile_data.get("resume_work_experience")]):
            return None

        profile_summary = self._create_profile_summary(profile_data)
        
        prompt = f"""Analyze this professional profile and create an aspirational career progression path with specific next steps.

Profile Data:
{profile_summary}

Create a career path showing:
1. **Career Progression Path**: 3-4 realistic career steps from current position to ultimate goal, with timeframes
2. **Accelerators**: 3-4 specific, actionable steps to close the gap between current and next role

Format the path like: Current Role → Next Role (timeframe) → Future Role → Ultimate Goal

For accelerators, use status indicators:
- ✅ for completed/in progress items
- 🔄 for planned/started items  
- 🎯 for future planned items

Make it specific, realistic, and actionable based on their background and goals.

CRITICAL: Return ONLY a valid JSON object with this structure:
{{"career_path": "Director of Ops → Engineering Manager (1-2 yrs) → Head of Engineering → CTO @ Tech Startup", "path_steps": [{{"current": "Director of Ops", "next": "Engineering Manager", "timeframe": "1-2 yrs", "next_after": "Head of Engineering"}}, {{"current": "Head of Engineering", "next": "CTO @ Tech Startup", "timeframe": "3-5 yrs", "next_after": null}}], "accelerators": [{{"action": "Lead a technical project with engineers", "status": "✅", "note": "in progress"}}, {{"action": "Contribute to an open-source Python tool", "status": "🔄", "note": "planned Q3"}}, {{"action": "Mentor 1 junior engineer", "status": "🎯", "note": "planned Q3"}}]}}

JSON Response:"""

        try:
            logger.info("🤖 Generating Aspirational Path...")
            response = await self.llm.ainvoke(prompt)
            content = response.content.strip()
            
            # Clean JSON response
            if content.startswith("```json"):
                content = content[7:]
            if content.startswith("```"):
                content = content[3:]
            if content.endswith("```"):
                content = content[:-3]
            content = content.strip()
            
            result = json.loads(content)
            logger.info(f"✅ Aspirational Path generated with {len(result.get('accelerators', []))} accelerators")
            return result
            
        except Exception as e:
            logger.warning(f"Failed to generate Aspirational Path: {e}")
            return None
    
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
        if profile_data.get("target_role") or profile_data.get("target_industry"):
            sections.append(PortfolioSection(
                title="Career Objectives",
                fields=["target_role", "target_industry", "target_company_type"],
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
        
        prompt = f"""Create a punchy elevator pitch for this {persona} that will grab recruiter attention in 10 seconds.

Profile:
{profile_summary}

Write a concise 2-sentence elevator pitch that:
1. Opens with their current role + years of experience + company (if impressive)
2. Immediately states their target role and 2-3 most relevant skills/achievements
3. Maximum 50 words total
4. Sounds confident and results-focused

Examples of good elevator pitches:
- "Operations Director with 15 years at EVBox, expert in scaling operations and program management. Seeking Engineering Manager roles where I can drive team efficiency and deliver measurable business impact."
- "Senior Software Engineer with 8 years building scalable systems at tech startups. Looking for Staff Engineer opportunities to architect solutions and mentor teams in high-growth environments."

Do not use first person. Write as a professional profile description.
Keep it under 50 words. Be direct and impactful.

Elevator Pitch:"""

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
        
        # Template-specific field priorities (using NEW 30 fields)
        template_priorities = {
            "engineer_profile": [
                "current_role", "resume_skills", "resume_work_experience", "resume_certifications",
                "resume_education", "target_role", "target_industry"
            ],
            "designer_profile": [
                "current_role", "resume_skills", "resume_work_experience",
                "adaptability_creativity", "resume_education"
            ],
            "manager_profile": [
                "current_role", "teamwork_leadership", "resume_work_experience",
                "communication_style", "target_role", "target_industry"
            ]
        }

        # Get template priority or use default
        priority_fields = template_priorities.get(template, [
            "current_role", "resume_skills", "resume_work_experience", "resume_education",
            "target_role", "target_industry"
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
        """Create a text summary of profile for LLM analysis using NEW 30 fields"""

        summary_parts = []

        # Extract career goal fields (target role, industry, company type - now separate)
        career_goal_parts = []
        if profile_data.get("target_role"):
            career_goal_parts.append(f"Role: {profile_data['target_role']}")
        if profile_data.get("target_industry"):
            career_goal_parts.append(f"Industry: {profile_data['target_industry']}")
        if profile_data.get("target_company_type"):
            career_goal_parts.append(f"Company Type: {profile_data['target_company_type']}")

        if career_goal_parts:
            summary_parts.append(f"Career Goal - {' | '.join(career_goal_parts)}")

        # Extract name and location from resume fields
        if profile_data.get("resume_full_name"):
            summary_parts.append(f"Name: {profile_data['resume_full_name']}")

        # Extract target location (preferred work location)
        if profile_data.get("target_location"):
            summary_parts.append(f"Preferred Location: {profile_data['target_location']}")

        # Extract current role if provided directly
        if profile_data.get("current_role"):
            summary_parts.append(f"Current Role: {profile_data['current_role']}")

        # Extract skills from resume
        if profile_data.get("resume_skills"):
            skills = profile_data["resume_skills"]
            if isinstance(skills, list):
                skills = ", ".join(str(s) for s in skills if s)
            if skills:
                summary_parts.append(f"Skills: {skills}")

        # Extract work experience (get recent roles from resume)
        if profile_data.get("resume_work_experience"):
            work_exp = profile_data["resume_work_experience"]
            if isinstance(work_exp, list) and len(work_exp) > 0:
                # Get most recent role
                recent = work_exp[0] if work_exp else {}
                if isinstance(recent, dict):
                    role_parts = []
                    if recent.get("title"):
                        role_parts.append(recent["title"])
                    if recent.get("company"):
                        role_parts.append(f"at {recent['company']}")
                    if role_parts:
                        summary_parts.append(f"Current/Recent Role: {' '.join(role_parts)}")

        # Extract education from resume
        if profile_data.get("resume_education"):
            education = profile_data["resume_education"]
            if isinstance(education, list) and len(education) > 0:
                edu_parts = []
                for edu in education[:2]:  # Get top 2 education entries
                    if isinstance(edu, dict):
                        if edu.get("degree"):
                            edu_parts.append(edu["degree"])
                        elif edu.get("field"):
                            edu_parts.append(edu["field"])
                if edu_parts:
                    summary_parts.append(f"Education: {', '.join(edu_parts)}")

        # Extract certifications from resume
        if profile_data.get("resume_certifications"):
            certs = profile_data["resume_certifications"]
            if isinstance(certs, list) and len(certs) > 0:
                cert_names = []
                for cert in certs:
                    if isinstance(cert, dict) and cert.get("name"):
                        cert_names.append(cert["name"])
                    elif isinstance(cert, str):
                        cert_names.append(cert)
                if cert_names:
                    summary_parts.append(f"Certifications: {', '.join(cert_names)}")

        # Extract working languages
        if profile_data.get("working_language_pref"):
            summary_parts.append(f"Languages: {profile_data['working_language_pref']}")

        # Extract soft skills/personality
        soft_skills = []
        if profile_data.get("personality_type"):
            soft_skills.append(f"Personality: {profile_data['personality_type']}")
        if profile_data.get("communication_style"):
            soft_skills.append(f"Communication: {profile_data['communication_style']}")
        if profile_data.get("teamwork_leadership"):
            soft_skills.append(f"Leadership: {profile_data['teamwork_leadership']}")

        if soft_skills:
            summary_parts.append(" | ".join(soft_skills))

        # Extract career priorities (top priorities with rating >= 4)
        priorities = []
        priority_fields = {
            "purpose_culture_priority": "Purpose & Culture",
            "diversity_inclusion_priority": "Diversity & Inclusion",
            "career_growth_priority": "Career Growth",
            "work_life_balance_priority": "Work-Life Balance",
            "tech_stack_priority": "Tech Stack",
            "location_flexibility_priority": "Location Flexibility"
        }

        for field, label in priority_fields.items():
            value = profile_data.get(field)
            if value and isinstance(value, (int, float)) and value >= 4:
                priorities.append(f"{label} ({value}/5)")

        if priorities:
            summary_parts.append(f"Top Priorities: {', '.join(priorities)}")

        return "\n".join(summary_parts) if summary_parts else "Professional seeking new opportunities"
    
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
        goal_fields = ["target_role", "target_industry", "target_company_type"]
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