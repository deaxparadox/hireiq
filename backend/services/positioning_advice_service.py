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
        Generate positioning advice using LLM based on company signals.
        """

        # Build signal summary for the prompt
        signal_summary = []

        # Tech stack signals
        if signals.tech_stack:
            matching_skills = [s for s in user_skills if any(
                t.lower() in s.lower() or s.lower() in t.lower()
                for t in signals.tech_stack
            )]
            signal_summary.append(f"Tech Stack: {', '.join(signals.tech_stack[:8])}")
            if matching_skills:
                signal_summary.append(f"Your Matching Skills: {', '.join(matching_skills)}")

        # Funding/growth signals
        if signals.funding_stage:
            signal_summary.append(f"Funding Stage: {signals.funding_stage}")
        if signals.headcount_growth_rate:
            signal_summary.append(f"Headcount Growth: {signals.headcount_growth_rate}")

        # Hiring signals
        if signals.active_job_count and signals.active_job_count > 0:
            signal_summary.append(f"Active Job Openings: {signals.active_job_count}")
        if signals.hiring_urgency:
            signal_summary.append(f"Hiring Urgency: {', '.join(signals.hiring_urgency[:3])}")

        # Culture signals
        if signals.culture_keywords:
            signal_summary.append(f"Culture Keywords: {', '.join(signals.culture_keywords[:5])}")
        if signals.engineering_culture:
            signal_summary.append(f"Engineering Culture: {', '.join(signals.engineering_culture[:3])}")

        # Work environment
        if signals.remote_policy:
            signal_summary.append(f"Work Environment: {signals.remote_policy}")

        # Company stage
        if signals.company_type:
            signal_summary.append(f"Company Type: {signals.company_type}")
        if signals.size:
            signal_summary.append(f"Company Size: {signals.size}")

        # Perks
        if signals.perks:
            signal_summary.append(f"Notable Perks: {', '.join(signals.perks[:4])}")

        # Review scores
        if signals.review_scores:
            high_scores = [f"{k}: {v}" for k, v in signals.review_scores.items()
                         if isinstance(v, (int, float)) and v >= 4.0]
            if high_scores:
                signal_summary.append(f"High Review Scores: {', '.join(high_scores[:3])}")

        # If no rich signals, at least include basic company info
        if not signal_summary:
            # Fall back to basic company info
            if signals.name and signals.name != "Unknown":
                signal_summary.append(f"Company: {signals.name}")
            if signals.industry:
                signal_summary.append(f"Industry: {signals.industry}")
            if signals.size:
                signal_summary.append(f"Size: {signals.size}")

        # Still no signals? Return empty to trigger fallback
        if not signal_summary:
            self.logger.warning(f"[{signals.name}] No signals extracted for positioning advice")
            return []

        self.logger.info(f"[{signals.name}] Signal summary has {len(signal_summary)} items")

        # Build user context
        user_context = []
        if user_skills:
            user_context.append(f"Skills: {', '.join(user_skills[:10])}")
        if target_role:
            user_context.append(f"Target Role: {target_role}")
        if user_profile.get("years_experience"):
            user_context.append(f"Experience: {user_profile['years_experience']} years")
        if user_profile.get("current_role"):
            user_context.append(f"Current Role: {user_profile['current_role']}")

        prompt = f"""You are a career advisor helping a job seeker position themselves for {signals.name}.

COMPANY SIGNALS:
{chr(10).join(f"- {s}" for s in signal_summary)}

CANDIDATE PROFILE:
{chr(10).join(f"- {c}" for c in user_context) if user_context else "- General job seeker"}

TASK: Generate exactly 2-3 specific, actionable positioning tips for this candidate applying to {signals.name}.

CRITICAL REQUIREMENTS:
1. Each tip must be SPECIFIC to this company's signals (not generic advice)
2. Reference concrete company data (tech stack, funding stage, culture keywords, etc.)
3. Tell the candidate WHAT TO EMPHASIZE or MENTION in their application
4. Use this format: "emoji Advice - brief reasoning"

GOOD EXAMPLES:
- Highlight your Python + ML skills - they use PyTorch for production ML
- Mention experience with distributed systems - their tech stack includes Kafka
- Emphasize growth mindset - they're Series B and scaling fast
- Note your remote collaboration experience - 60% of team is distributed
- Reference their commitment to diversity - they value inclusive culture

BAD EXAMPLES (DO NOT USE):
- "Research the company before applying" (too generic)
- "Customize your resume" (not company-specific)
- "Show enthusiasm" (obvious/generic)
- "Network with employees" (action, not positioning)

EMOJIS TO USE:
- Use these emojis to categorize advice type (pick the most relevant):
  - Skills/Tech: Use emoji that fits the context
  - Culture/Values: Use emoji that fits the context
  - Timing/Urgency: Use emoji that fits the context
  - Growth/Career: Use emoji that fits the context

Return ONLY the 2-3 tips, one per line, starting with an emoji."""

        try:
            response = await llm.ainvoke(prompt)
            generated = response.content.strip()

            # Parse response into tips
            tips = []
            for line in generated.split('\n'):
                line = line.strip()
                # Accept lines that start with emoji or common patterns
                if line and len(line) > 10:
                    # Remove bullet points or numbers at start
                    line = line.lstrip('- ').lstrip('* ').lstrip('1234567890.').strip()
                    if line:
                        tips.append(line)

            return tips[:3] if tips else []

        except Exception as e:
            self.logger.error(f"LLM positioning advice generation failed: {e}")
            return []

    def _generate_fallback_advice(
        self,
        signals: CompanySignals,
        user_skills: List[str]
    ) -> List[str]:
        """
        Generate rule-based fallback advice when LLM fails.
        """
        tips = []

        # Tech stack matching
        if signals.tech_stack and user_skills:
            matching = [s for s in user_skills if any(
                t.lower() in s.lower() or s.lower() in t.lower()
                for t in signals.tech_stack
            )]
            if matching:
                tips.append(f"Highlight your {', '.join(matching[:2])} experience - key tech they use")

        # Funding stage advice
        if signals.funding_stage:
            stage = signals.funding_stage.lower()
            if "seed" in stage or "series a" in stage:
                tips.append("Emphasize adaptability and willingness to wear multiple hats - early-stage startup")
            elif "series b" in stage or "series c" in stage:
                tips.append("Mention experience with scaling teams or processes - they're in growth mode")
            elif "public" in stage or "ipo" in stage:
                tips.append("Highlight experience with enterprise processes - established company")

        # Hiring urgency
        if signals.active_job_count and signals.active_job_count > 10:
            tips.append("They're actively hiring - emphasize your immediate availability")

        # Remote work
        if signals.remote_policy:
            remote_lower = signals.remote_policy.lower()
            if "remote" in remote_lower or "distributed" in remote_lower:
                tips.append("Mention remote work experience and async communication skills")

        # Growth rate
        if signals.headcount_growth_rate:
            try:
                growth = signals.headcount_growth_rate.replace('%', '').strip()
                if float(growth) > 20:
                    tips.append("Fast-growing team - highlight experience in high-growth environments")
            except (ValueError, TypeError):
                pass

        # Culture keywords
        if signals.culture_keywords:
            keywords = [k.lower() for k in signals.culture_keywords[:3]]
            if "ownership" in keywords or "autonomy" in keywords:
                tips.append("They value ownership - share examples of end-to-end project leadership")
            if "collaboration" in keywords or "teamwork" in keywords:
                tips.append("Emphasize cross-functional collaboration experience")
            if "innovation" in keywords or "creative" in keywords:
                tips.append("Highlight innovative projects or creative problem-solving")

        # Ensure we have at least one tip based on available info
        if not tips:
            # Try industry-based advice
            if signals.industry:
                industry_lower = signals.industry.lower()
                if "tech" in industry_lower or "software" in industry_lower or "ai" in industry_lower:
                    tips.append("Tech company - emphasize your technical skills and passion for innovation")
                elif "finance" in industry_lower or "fintech" in industry_lower:
                    tips.append("Finance industry - highlight analytical skills and attention to detail")
                elif "health" in industry_lower or "medical" in industry_lower:
                    tips.append("Healthcare sector - emphasize your commitment to improving patient outcomes")
                elif "retail" in industry_lower or "ecommerce" in industry_lower:
                    tips.append("Retail/E-commerce - highlight customer-centric mindset and adaptability")
                else:
                    tips.append(f"In {signals.industry} - research industry trends to reference in your application")

            # Try company type advice
            if not tips:
                if signals.company_type == "startup":
                    tips.append("Startup environment - emphasize versatility and learning agility")
                elif signals.size and "enterprise" in signals.size.lower():
                    tips.append("Large company - highlight experience with complex systems")
                elif signals.name and signals.name != "Unknown":
                    tips.append(f"Research {signals.name}'s recent news to reference in your cover letter")
                else:
                    tips.append("Tailor your resume to highlight relevant experience for this role")

        return tips[:3]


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
