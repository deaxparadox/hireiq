# backend/services/positioning_advice_service.py
"""
Positioning Advice Service - Generate contextual, actionable advice for company cards

This service generates specific positioning tips based on company signals and user profile.
The advice tells users HOW to position themselves for each specific company,
distinct from match_reasons which explain WHY a company matches.

Examples:
- "Emphasize your Python + ML skills - they're hiring for computer vision"
- "They value async communication - mention remote work experience"
- "Recent Series B - mention growth mindset in cover letter"
"""

from typing import Dict, List, Any, Optional
from dataclasses import dataclass
import logging
from core.llm import llm

logger = logging.getLogger(__name__)


@dataclass
class CompanySignals:
    """Extracted signals from company data for positioning advice generation"""
    name: str
    tech_stack: List[str]
    funding_status: str
    funding_stage: str
    hiring_urgency: List[str]
    active_job_count: int
    headcount_growth_rate: str
    culture_keywords: List[str]
    remote_policy: str
    company_type: str
    size: str
    industry: str
    review_scores: Dict[str, Any]
    perks: List[str]
    engineering_culture: List[str]


@dataclass
class PositioningAdvice:
    """Generated positioning advice for a company"""
    company_name: str
    tips: List[str]
    signal_sources: List[str]  # Which signals generated each tip


class PositioningAdviceService:
    """Generate contextual positioning advice based on company signals"""

    def __init__(self):
        self.logger = logging.getLogger(f"{__name__}.{self.__class__.__name__}")

    async def generate_positioning_advice(
        self,
        company: Dict[str, Any],
        user_profile: Dict[str, Any],
        target_role: str = None
    ) -> List[str]:
        """
        Generate 2-3 specific, actionable positioning tips for a company.

        Args:
            company: Company data dictionary with enriched fields
            user_profile: User profile with skills, experience, etc.
            target_role: The role user is targeting (optional)

        Returns:
            List of 2-3 positioning advice strings
        """
        company_name = company.get("name", "Unknown")

        try:
            # Extract signals from company data
            signals = self._extract_signals(company)

            # DEBUG: Log what signals we extracted
            self.logger.info(f"[{company_name}] Extracted signals - tech_stack: {len(signals.tech_stack)}, funding: {signals.funding_stage}, industry: {signals.industry}")

            # Get user skills for matching
            user_skills = user_profile.get("skills", [])
            if isinstance(user_skills, str):
                user_skills = [s.strip() for s in user_skills.split(",")]

            self.logger.info(f"[{company_name}] User skills: {user_skills[:5] if user_skills else 'None'}")

            # Generate advice using LLM with extracted signals
            advice = await self._generate_advice_from_signals(
                signals=signals,
                user_skills=user_skills,
                target_role=target_role or user_profile.get("target_role", ""),
                user_profile=user_profile
            )

            if advice:
                self.logger.info(f"[{company_name}] Generated {len(advice)} positioning tips via LLM")
                return advice[:3]  # Max 3 tips

            # Fallback to rule-based advice if LLM fails or returns empty
            self.logger.info(f"[{company_name}] LLM returned empty, using fallback advice")
            fallback = self._generate_fallback_advice(signals, user_skills)
            self.logger.info(f"[{company_name}] Fallback generated {len(fallback)} tips")
            return fallback

        except Exception as e:
            self.logger.error(f"[{company_name}] Positioning advice generation failed: {e}")
            return self._generate_fallback_advice(
                self._extract_signals(company),
                user_profile.get("skills", [])
            )

    def _extract_signals(self, company: Dict[str, Any]) -> CompanySignals:
        """
        Extract relevant signals from company data for advice generation.
        """
        # Handle industry field (can be string or list)
        industry = company.get("industry", "")
        if not industry:
            industries = company.get("industries", [])
            industry = industries[0] if industries else ""

        # Extract funding info
        funding_status = company.get("funding_status", {})
        if isinstance(funding_status, dict):
            funding_stage = funding_status.get("stage", "")
        else:
            funding_stage = str(funding_status) if funding_status else ""

        return CompanySignals(
            name=company.get("name", "Unknown"),
            tech_stack=company.get("tech_stack", []) or [],
            funding_status=str(funding_status) if funding_status else "",
            funding_stage=funding_stage,
            hiring_urgency=company.get("hiring_urgency_indicators", []) or [],
            active_job_count=company.get("active_job_count", 0) or 0,
            headcount_growth_rate=company.get("headcount_growth_rate", "") or "",
            culture_keywords=company.get("glassdoor_culture_keywords", []) or [],
            remote_policy=company.get("work_env_type", "") or company.get("flexibility", "") or "",
            company_type=company.get("company_type", "") or "",
            size=company.get("size", "") or "",
            industry=industry,
            review_scores=company.get("review_scores", {}) or {},
            perks=company.get("perks", []) or [],
            engineering_culture=company.get("engineering_culture", []) or []
        )

    async def _generate_advice_from_signals(
        self,
        signals: CompanySignals,
        user_skills: List[str],
        target_role: str,
        user_profile: Dict[str, Any]
    ) -> List[str]:
        """
        Generate company-specific positioning advice using LLM.

        Key insight: Even with minimal signal data, we can generate valuable advice
        because we have the company NAME - and the LLM knows about major companies.
        """
        company_name = signals.name

        if not company_name or company_name == "Unknown":
            self.logger.warning("No company name for positioning advice")
            return []

        self.logger.info(f"[{company_name}] Generating positioning advice via LLM")

        # Build context from what we have
        company_context_parts = [f"Company: {company_name}"]
        if signals.industry:
            company_context_parts.append(f"Industry: {signals.industry}")
        if signals.company_type:
            company_context_parts.append(f"Type: {signals.company_type}")
        if signals.size:
            company_context_parts.append(f"Size: {signals.size}")
        if signals.tech_stack:
            company_context_parts.append(f"Tech: {', '.join(signals.tech_stack[:5])}")
        if signals.funding_stage:
            company_context_parts.append(f"Stage: {signals.funding_stage}")

        company_context = "\n".join(company_context_parts)

        # Build user context
        user_context_parts = []
        if user_profile.get("current_role"):
            user_context_parts.append(f"Current role: {user_profile['current_role']}")
        if user_profile.get("years_experience"):
            user_context_parts.append(f"Experience: {user_profile['years_experience']} years")
        if target_role:
            user_context_parts.append(f"Target: {target_role}")
        if user_skills:
            user_context_parts.append(f"Skills: {', '.join(user_skills[:6])}")

        user_context = "\n".join(user_context_parts) if user_context_parts else "Job seeker looking for opportunities"

        prompt = f"""You're a career coach who knows what it takes to get hired at {company_name}.

Give 2 specific, insider tips that would help someone stand out when applying to {company_name}.

COMPANY INFO:
{company_context}

CANDIDATE:
{user_context}

IMPORTANT: Your advice must be SPECIFIC to {company_name}. Ask yourself: "Would this advice be different for a competitor?" If not, it's too generic.

Think about:
- What is {company_name} known for? What do they value that's unique to them?
- What interview style or culture do they have?
- What kind of projects or experience would impress them specifically?
- What's a common mistake applicants make with {company_name}?

EXAMPLES OF GOOD ADVICE (company-specific):
- For Apple: "Apple's 'secrecy culture' means showing you can work on confidential projects without leaking - mention any NDA-bound work you've handled professionally."
- For Amazon: "Amazon is obsessed with data - quantify every achievement. 'Improved efficiency' won't cut it; 'Reduced processing time by 23%, saving $400K annually' will."
- For Micron: "Micron is in a memory chip war with Samsung/SK Hynix - show you understand the competitive landscape and can help them win market share."
- For Tesla: "Tesla moves fast and breaks things - show you're comfortable with ambiguity and can make decisions with 70% information."

EXAMPLES OF BAD ADVICE (too generic - don't do this):
- "Research the company" (obvious)
- "Highlight relevant experience" (vague)
- "Show passion for the industry" (empty)
- "Find recent news to reference" (applies to ANY company)

RULES:
- 2 tips, one per line
- 15-35 words each
- NO emojis
- Each tip MUST mention something specific about {company_name}'s culture, products, interview process, or values

Return exactly 2 lines of advice:"""

        try:
            response = await llm.ainvoke(prompt)
            generated = response.content.strip()

            # Parse response
            tips = []
            for line in generated.split('\n'):
                line = line.strip()
                if not line:
                    continue
                # Clean up formatting
                line = line.lstrip('- ').lstrip('* ').lstrip('1234567890.)').strip()
                for prefix in ['Tip:', 'Advice:', 'For ' + company_name + ':']:
                    if line.lower().startswith(prefix.lower()):
                        line = line[len(prefix):].strip()
                # Strip emojis
                import re
                line = re.sub(r'[\U0001F300-\U0001F9FF]', '', line).strip()

                # Accept meaningful content
                if line and 15 <= len(line) <= 200:
                    tips.append(line)

            self.logger.info(f"[{company_name}] LLM generated {len(tips)} tips")
            return tips[:2] if tips else []

        except Exception as e:
            self.logger.error(f"[{company_name}] LLM positioning advice failed: {e}")
            return []

    def _generate_fallback_advice(
        self,
        signals: CompanySignals,
        user_skills: List[str]
    ) -> List[str]:
        """
        Generate company-specific fallback advice when LLM fails.
        Even in fallback, we try to be specific to the company using what we know.
        """
        tips = []
        company_name = signals.name if signals.name and signals.name != "Unknown" else None

        # Tech stack matching - specific to their stack
        if signals.tech_stack and user_skills:
            matching = [s for s in user_skills if any(
                t.lower() in s.lower() or s.lower() in t.lower()
                for t in signals.tech_stack
            )]
            if matching and company_name:
                tips.append(f"{company_name} uses {signals.tech_stack[0]} - prepare a deep-dive story on your {matching[0]} work showing problem-solving, not just usage")

        # Company stage - tailored to their phase
        if signals.funding_stage and company_name:
            stage = signals.funding_stage.lower()
            if "seed" in stage or "series a" in stage:
                tips.append(f"{company_name} is early-stage - show you can build from zero, not just optimize existing systems")
            elif "series b" in stage or "series c" in stage:
                tips.append(f"{company_name} is scaling - demonstrate you've helped teams grow 2-3x without chaos")

        # Industry-specific with company name
        if not tips and signals.industry and company_name:
            industry_lower = signals.industry.lower()
            if "semiconductor" in industry_lower or "electronic" in industry_lower:
                tips.append(f"{company_name} competes on manufacturing precision - show you understand yield optimization and quality control at scale")
                tips.append(f"The semiconductor industry is cyclical - demonstrate you can manage operations through both boom and bust periods")
            elif "ai" in industry_lower or "machine learning" in industry_lower:
                tips.append(f"{company_name} is in AI - lead with business impact, not just model accuracy. What revenue or efficiency did your work drive?")
            elif "fintech" in industry_lower or "finance" in industry_lower:
                tips.append(f"{company_name} handles money - show you understand regulatory constraints and can innovate within compliance guardrails")
            elif "manufacturing" in industry_lower:
                tips.append(f"{company_name} is in manufacturing - emphasize your experience with lean operations, supply chain optimization, or quality systems")

        # Company size positioning
        if not tips and company_name:
            if signals.size:
                size_lower = signals.size.lower()
                if "1000" in size_lower or "enterprise" in size_lower or "10000" in size_lower:
                    tips.append(f"{company_name} is large - show you can navigate matrix organizations and influence without direct authority")
                elif "startup" in size_lower or "1-50" in size_lower or "51-200" in size_lower:
                    tips.append(f"{company_name} is lean - demonstrate versatility and willingness to go beyond your job description")

        # Last resort - but still company-specific
        if not tips and company_name:
            tips.append(f"Before interviewing at {company_name}, find someone who works there on LinkedIn and ask what they wish they'd known before joining")
            tips.append(f"In your {company_name} cover letter, lead with a specific reason you're excited about THEIR mission, not generic industry interest")

        return tips[:2]


# Global service instance
positioning_advice_service = PositioningAdviceService()


async def generate_positioning_advice_for_company(
    company: Dict[str, Any],
    user_profile: Dict[str, Any],
    target_role: str = None
) -> List[str]:
    """
    Convenience function to generate positioning advice for a single company.
    """
    return await positioning_advice_service.generate_positioning_advice(
        company=company,
        user_profile=user_profile,
        target_role=target_role
    )


async def generate_positioning_advice_batch(
    companies: List[Dict[str, Any]],
    user_profile: Dict[str, Any],
    target_role: str = None
) -> Dict[str, List[str]]:
    """
    Generate positioning advice for multiple companies in parallel.

    Returns:
        Dict mapping company name to list of positioning tips
    """
    import asyncio

    async def process_company(company):
        name = company.get("name", "Unknown")
        tips = await positioning_advice_service.generate_positioning_advice(
            company=company,
            user_profile=user_profile,
            target_role=target_role
        )
        return name, tips

    results = await asyncio.gather(*[process_company(c) for c in companies])

    return {name: tips for name, tips in results}
