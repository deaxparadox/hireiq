# backend/services/user/portfolio_service.py

import logging
import time
from typing import Dict, Any, List, Optional, Tuple

from models.portfolio_schemas import (
    PersonaSummaryResponse,
    PersonaBlock,
    StrengthItem,
    GrowthEdge,
    InterviewProfile,
    SkillGapItem,
    SkillPlan,
    IndustryFit,
    TransferableIndustries,
    PersonaMetadata,
    FIELD_DISPLAY_MAP,
)
from core.llm import llm
from config.dimension_templates import DIMENSION_TEMPLATES

logger = logging.getLogger(__name__)


# ═══════════════════════════════════════════════════════════════════════════════
# PURE HELPERS (no I/O, no LLM, no DB)
# ═══════════════════════════════════════════════════════════════════════════════

def _build_headline(
    current_role: Optional[str],
    target_role: Optional[str],
    target_industry: Optional[str],
) -> str:
    """Build headline string from profile fields. Pure function."""
    if current_role and target_role and target_industry:
        return f"{current_role} \u2192 {target_role} in {target_industry}"
    if current_role and target_role:
        return f"{current_role} \u2192 {target_role}"
    if target_role:
        return f"Aspiring {target_role}"
    if current_role:
        return f"{current_role} exploring new opportunities"
    return "Career explorer"


def _build_interview_profile(
    scores: Dict[str, Any],
) -> Optional[InterviewProfile]:
    """Build InterviewProfile from assessment scores. Pure function.

    Returns None if fewer than 2 dimensions have valid float values,
    or if no dimension scores >= 0.7 (nothing meaningful to show).
    """
    # Collect (dimension, score) pairs present in BOTH the assessment row AND templates
    valid_dims: List[Tuple[str, float]] = []
    for dim_key, tmpl in DIMENSION_TEMPLATES.items():
        raw = scores.get(dim_key)
        if raw is None:
            continue
        try:
            score = float(raw)
        except (TypeError, ValueError):
            continue
        valid_dims.append((dim_key, score))

    # Edge case: fewer than 2 valid dimensions → treat as no assessment
    if len(valid_dims) < 2:
        logger.warning(
            "Assessment row has < 2 valid dimension scores (%d found), skipping interview_profile",
            len(valid_dims),
        )
        return None

    # Sort descending by score
    valid_dims.sort(key=lambda x: x[1], reverse=True)

    # Strengths: top 2-3 with score >= 0.7
    strengths: List[StrengthItem] = []
    for dim_key, score in valid_dims:
        if score < 0.7:
            break
        tmpl = DIMENSION_TEMPLATES[dim_key]
        strengths.append(
            StrengthItem(
                label=tmpl["strength_label"],
                description=tmpl["strength_desc"],
                dimension=dim_key,
                score=round(score, 2),
            )
        )
        if len(strengths) >= 3:
            break

    # If no dimension >= 0.7, nothing meaningful to show
    if not strengths:
        return None

    # Growth edge: single lowest dimension with score <= 0.6
    growth_edge: Optional[GrowthEdge] = None
    lowest_key, lowest_score = valid_dims[-1]
    if lowest_score <= 0.6:
        tmpl = DIMENSION_TEMPLATES[lowest_key]
        growth_edge = GrowthEdge(
            label=tmpl["weak_label"],
            diagnosis=tmpl["weak_diagnosis"],
            tip=tmpl["weak_tip"],
            dimension=lowest_key,
            score=round(lowest_score, 2),
        )

    return InterviewProfile(strengths=strengths, growth_edge=growth_edge)


def _sanitize_skills(raw: Any) -> List[str]:
    """Ensure resume_skills is a flat list of non-empty strings."""
    if not raw:
        return []
    if not isinstance(raw, list):
        if isinstance(raw, str):
            return [s.strip() for s in raw.split(",") if s.strip()]
        return []
    return [str(s).strip() for s in raw if s and str(s).strip()]


# ═══════════════════════════════════════════════════════════════════════════════
# SERVICE CLASS
# ═══════════════════════════════════════════════════════════════════════════════

class PortfolioGeneratorService:
    """Service for generating lean persona summaries (1 LLM call)."""

    def __init__(self) -> None:
        self.llm = llm

    async def generate_persona_summary(
        self,
        profile_data: Dict[str, Any],
        user_id: Optional[str] = None,
    ) -> PersonaSummaryResponse:
        """Generate lean persona summary — the sole persona/portfolio function.

        Orchestration:
        1. Build headline (pure, no LLM)
        2. Fetch assessments (1 Supabase query)
        3. Build interview_profile (pure, no LLM)
        4. Build skill_plan via GraphInsightsService.skill_gap() (no LLM)
        5. Build transferable_industries via career_graph_service (no LLM)
        6. 1 LLM call for professional pitch
        7. Assemble response

        Each block independently failable — failure in one never crashes the endpoint.
        """
        t0 = time.time()
        llm_call_count = 0

        current_role = profile_data.get("current_role")
        target_role = profile_data.get("target_role")
        target_industry = profile_data.get("target_industry")

        # 1. Headline (pure)
        headline = _build_headline(current_role, target_role, target_industry)

        # 2. Fetch assessments
        assessment_data: Optional[Dict[str, Any]] = None
        has_assessment = False
        credibility_score: Optional[float] = None
        if user_id:
            try:
                from utils.db_auth import get_user_assessments
                assessment_data = await get_user_assessments(user_id)
                if assessment_data:
                    has_assessment = True
                    raw_cred = assessment_data.get("overall_credibility")
                    if raw_cred is not None:
                        try:
                            credibility_score = round(float(raw_cred), 2)
                        except (TypeError, ValueError):
                            pass
            except Exception as e:
                logger.error("Failed to fetch assessments for user %s: %s", user_id, e)

        # 3. Interview profile (pure)
        interview_profile: Optional[InterviewProfile] = None
        if assessment_data:
            interview_profile = _build_interview_profile(assessment_data)

        # 4. Skill plan via GraphInsightsService
        skill_plan = await self._build_skill_plan(profile_data, target_role, target_industry)

        # 5. Transferable industries via career_graph_service
        transferable_industries = await self._build_transferable_industries(profile_data)

        # 6. LLM pitch (1 call)
        pitch = headline  # fallback
        try:
            profile_summary = self._create_profile_summary(profile_data)
            if len(profile_summary) >= 50:
                prompt = (
                    f"Write a 2-3 sentence professional pitch for this person. "
                    f"Be specific, no fluff. Do not use first person.\n\n"
                    f"Profile:\n{profile_summary}\n\nPitch:"
                )
                response = await self.llm.ainvoke(prompt)
                llm_call_count += 1
                pitch = response.content.strip()
                logger.info("LLM pitch generated (%d chars)", len(pitch))
        except Exception as e:
            logger.error("LLM pitch call failed, using headline fallback: %s", e)

        # 7. Assemble
        elapsed_ms = int((time.time() - t0) * 1000)
        completion = self._calculate_completion(profile_data)

        logger.info(
            "generate_persona_summary done: llm_calls=%d, has_assessment=%s, elapsed=%dms",
            llm_call_count, has_assessment, elapsed_ms,
        )

        return PersonaSummaryResponse(
            persona=PersonaBlock(
                headline=headline,
                pitch=pitch,
                ai_verified=has_assessment,
                credibility_score=credibility_score,
            ),
            interview_profile=interview_profile,
            skill_plan=skill_plan,
            transferable_industries=transferable_industries,
            metadata=PersonaMetadata(
                has_assessment=has_assessment,
                profile_completion=completion,
                llm_calls=llm_call_count,
                generation_time_ms=elapsed_ms,
            ),
        )

    # ─── Skill plan builder ──────────────────────────────────────────────

    async def _build_skill_plan(
        self,
        profile_data: Dict[str, Any],
        target_role: Optional[str],
        target_industry: Optional[str],
    ) -> Optional[SkillPlan]:
        """Build SkillPlan via GraphInsightsService.skill_gap(). No LLM."""
        if not target_role:
            return None

        try:
            from core.ontology_cache import get_ontology_cache
            from services.intelligence.graph_insights_service import get_graph_insights_service

            cache = get_ontology_cache()
            normalized_role, meta = cache.normalize_term(target_role, "professions")
            profession_key = meta.get("key", normalized_role)

            resume_skills = _sanitize_skills(profile_data.get("resume_skills"))

            svc = get_graph_insights_service()
            gap_result = svc.skill_gap(
                user_skills=resume_skills,
                target_role_key=profession_key,
            )

            if not gap_result:
                return None

            # Build skill gap items from top 2-5 missing skills (already sorted by weight)
            missing = gap_result.get("missing_skills", [])
            hard_skill_gaps: List[SkillGapItem] = []
            for item in missing[:5]:
                reason = f"Key requirement for {target_role} roles"
                if target_industry:
                    reason += f" in {target_industry}"
                reason += "."
                hard_skill_gaps.append(
                    SkillGapItem(
                        skill=item.get("name", item.get("skill_id", "Unknown")),
                        reason=reason,
                        suggested_providers=["Coursera", "Udemy"],
                    )
                )

            return SkillPlan(
                target_role=gap_result.get("target_role", target_role),
                match_pct=gap_result.get("match_pct", 0.0),
                hard_skill_gaps=hard_skill_gaps,
            )

        except Exception as e:
            logger.warning("Failed to build skill_plan: %s", e)
            return None

    # ─── Transferable industries builder ─────────────────────────────────

    async def _build_transferable_industries(
        self,
        profile_data: Dict[str, Any],
    ) -> Optional[TransferableIndustries]:
        """Build TransferableIndustries via career_graph_service. No LLM."""
        try:
            from core.ontology_cache import get_ontology_cache
            from services.intelligence.career_graph_service import get_career_graph_service

            cache = get_ontology_cache()
            graph_svc = get_career_graph_service()

            primary_fits: List[IndustryFit] = []
            also_fits: List[IndustryFit] = []
            seen_keys: set = set()

            # P→I: profession-based industries
            target_role = profile_data.get("target_role")
            if target_role:
                _, role_meta = cache.normalize_term(target_role, "professions")
                profession_key = role_meta.get("key", target_role)
                try:
                    p2i_results = graph_svc.get_industries(profession_key, limit=3)
                    for match in p2i_results:
                        key = match.to_key
                        if key not in seen_keys:
                            seen_keys.add(key)
                            primary_fits.append(
                                IndustryFit(
                                    industry=match.to_name,
                                    reason=f"Top industry for {target_role} professionals (rank #{match.rank})",
                                    source="profession",
                                )
                            )
                except Exception as e:
                    logger.warning("P\u2192I graph call failed: %s", e)

            # E→I and E→P→I: education-based industries
            education_key = self._extract_education_key(profile_data, cache)
            if education_key:
                # E→I direct
                try:
                    e2i_results = graph_svc.get_industries_from_education(education_key, limit=3)
                    for item in e2i_results:
                        key = item.get("industry_key", "")
                        if key and key not in seen_keys:
                            seen_keys.add(key)
                            also_fits.append(
                                IndustryFit(
                                    industry=item.get("industry_name", key),
                                    reason=item.get("why", "Relevant to your education background"),
                                    source="education",
                                )
                            )
                except Exception as e:
                    logger.warning("E\u2192I graph call failed: %s", e)

                # E→P→I full path
                try:
                    career_path = graph_svc.get_education_career_path(education_key)
                    if career_path and not career_path.get("error"):
                        for prof in career_path.get("professions", [])[:2]:
                            for ind in prof.get("industries", [])[:2]:
                                key = ind.get("to_key") or ind.get("industry_key", "")
                                if key and key not in seen_keys:
                                    seen_keys.add(key)
                                    also_fits.append(
                                        IndustryFit(
                                            industry=ind.get("to_name") or ind.get("industry_name", key),
                                            reason=f"Via {prof.get('profession_name', 'related profession')} career path",
                                            source="education_career_path",
                                        )
                                    )
                except Exception as e:
                    logger.warning("E\u2192P\u2192I graph call failed: %s", e)

            if not primary_fits and not also_fits:
                return None

            return TransferableIndustries(primary=primary_fits, also_fits=also_fits)

        except Exception as e:
            logger.error("Failed to build transferable_industries: %s", e)
            return None

    def _extract_education_key(
        self,
        profile_data: Dict[str, Any],
        cache: Any,
    ) -> Optional[str]:
        """Extract normalized education key from profile data."""
        education = profile_data.get("resume_education")
        if not education:
            return None
        if isinstance(education, list) and len(education) > 0:
            first = education[0]
            if isinstance(first, dict):
                field = first.get("field") or first.get("degree") or first.get("major")
                if field:
                    _, meta = cache.normalize_term(str(field), "education")
                    return meta.get("key", str(field))
        return None

    # ─── Shared helpers ──────────────────────────────────────────────────

    def _create_profile_summary(self, profile_data: Dict[str, Any]) -> str:
        """Create a text summary of profile for LLM analysis."""
        summary_parts = []

        career_goal_parts = []
        if profile_data.get("target_role"):
            career_goal_parts.append(f"Role: {profile_data['target_role']}")
        if profile_data.get("target_industry"):
            career_goal_parts.append(f"Industry: {profile_data['target_industry']}")
        if profile_data.get("target_company_type"):
            career_goal_parts.append(f"Company Type: {profile_data['target_company_type']}")
        if career_goal_parts:
            summary_parts.append(f"Career Goal - {' | '.join(career_goal_parts)}")

        if profile_data.get("resume_full_name"):
            summary_parts.append(f"Name: {profile_data['resume_full_name']}")
        if profile_data.get("target_location"):
            summary_parts.append(f"Preferred Location: {profile_data['target_location']}")
        if profile_data.get("current_role"):
            summary_parts.append(f"Current Role: {profile_data['current_role']}")

        if profile_data.get("resume_skills"):
            skills = profile_data["resume_skills"]
            if isinstance(skills, list):
                skills = ", ".join(str(s) for s in skills if s)
            if skills:
                summary_parts.append(f"Skills: {skills}")

        if profile_data.get("resume_work_experience"):
            work_exp = profile_data["resume_work_experience"]
            if isinstance(work_exp, list) and len(work_exp) > 0:
                recent = work_exp[0] if work_exp else {}
                if isinstance(recent, dict):
                    role_parts = []
                    if recent.get("title"):
                        role_parts.append(recent["title"])
                    if recent.get("company"):
                        role_parts.append(f"at {recent['company']}")
                    if role_parts:
                        summary_parts.append(f"Current/Recent Role: {' '.join(role_parts)}")

        if profile_data.get("resume_education"):
            education = profile_data["resume_education"]
            if isinstance(education, list) and len(education) > 0:
                edu_parts = []
                for edu in education[:2]:
                    if isinstance(edu, dict):
                        if edu.get("degree"):
                            edu_parts.append(edu["degree"])
                        elif edu.get("field"):
                            edu_parts.append(edu["field"])
                if edu_parts:
                    summary_parts.append(f"Education: {', '.join(edu_parts)}")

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

        if profile_data.get("working_language_pref"):
            summary_parts.append(f"Languages: {profile_data['working_language_pref']}")

        soft_skills = []
        if profile_data.get("personality_type"):
            soft_skills.append(f"Personality: {profile_data['personality_type']}")
        if profile_data.get("communication_style"):
            soft_skills.append(f"Communication: {profile_data['communication_style']}")
        if profile_data.get("teamwork_leadership"):
            soft_skills.append(f"Leadership: {profile_data['teamwork_leadership']}")
        if soft_skills:
            summary_parts.append(" | ".join(soft_skills))

        priorities = []
        priority_fields = {
            "purpose_culture_priority": "Purpose & Culture",
            "diversity_inclusion_priority": "Diversity & Inclusion",
            "career_growth_priority": "Career Growth",
            "work_life_balance_priority": "Work-Life Balance",
            "tech_stack_priority": "Tech Stack",
            "location_flexibility_priority": "Location Flexibility",
        }
        for field, label in priority_fields.items():
            value = profile_data.get(field)
            if value and isinstance(value, (int, float)) and value >= 4:
                priorities.append(f"{label} ({value}/5)")
        if priorities:
            summary_parts.append(f"Top Priorities: {', '.join(priorities)}")

        return "\n".join(summary_parts) if summary_parts else "Professional seeking new opportunities"

    def _calculate_completion(self, profile_data: Dict[str, Any]) -> float:
        """Calculate profile completion percentage."""
        try:
            from utils.db_auth import calculate_profile_completion
            return calculate_profile_completion(profile_data)
        except ImportError:
            total_fields = len(FIELD_DISPLAY_MAP)
            filled_fields = sum(1 for k in FIELD_DISPLAY_MAP.keys() if profile_data.get(k))
            return round((filled_fields / total_fields) * 100, 1)


# Singleton instance
portfolio_service = PortfolioGeneratorService()
