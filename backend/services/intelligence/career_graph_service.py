"""
Career Graph Service

Implements graph-walk features using the ontology system:
- P→I: Profession to Industries
- P→I→Company: Company ranking by industry match
- P→I→P: Adjacent roles via shared industries
- E→P: Education to Professions (Week 3)
- E→I: Education to Industries (Week 3)
- E→P→I: Full education career path with "Why this works" explanations (Week 3)

All responses conform to the CareerGraphResponse contract.

Performance Optimizations (Week 1):
- Ontology files cached at service level (_cache)
- get_industries() and get_adjacent_roles() results memoized
- Cache key: (profession_key, limit) tuple
- Prevents redundant graph traversals during same request

Week 3 Additions:
- Education-based graph traversals using OntologyCache E→P and E→I indexes
- "Why this works" explanations showing actual graph paths
- Example: "Your CS degree → Software Engineering → Tech Industry"
"""

import json
import logging
from pathlib import Path
from typing import List, Dict, Optional, Tuple
from dataclasses import dataclass

from models.career_graph_response import (
    CareerGraphResponse,
    IndustryMatch,
    CompanyMatch,
    AdjacentRole,
)

logger = logging.getLogger(__name__)

# Path: backend/services/intelligence/career_graph_service.py
# Ontologies are at: backend/ontologies/
ONTOLOGIES_DIR = Path(__file__).parent.parent.parent / "ontologies"


@dataclass
class CareerGraphOntologyCache:
    """Cached ontology data for fast lookups."""
    p2i: dict
    i2p: dict
    professions: dict
    industries: dict


class CareerGraphService:
    """
    Service for career graph traversals.

    Usage:
        service = CareerGraphService()
        response = service.get_career_graph("software_developers", companies)

    Performance:
        - Ontology files loaded once per service instance
        - get_industries() and get_adjacent_roles() results memoized
        - Use get_career_graph_service() singleton for optimal caching
    """

    def __init__(self):
        self._cache: Optional[CareerGraphOntologyCache] = None
        # Memoization caches for graph traversal results
        # Key: (profession_key, limit) → Value: List[IndustryMatch] or List[AdjacentRole]
        self._industries_cache: Dict[Tuple[str, int], List[IndustryMatch]] = {}
        self._adjacent_roles_cache: Dict[Tuple[str, int], List[AdjacentRole]] = {}

    def _load_ontologies(self) -> CareerGraphOntologyCache:
        """Load and cache ontology files."""
        if self._cache is not None:
            return self._cache

        def load(name: str) -> dict:
            with open(ONTOLOGIES_DIR / name, encoding="utf-8") as f:
                return json.load(f)

        self._cache = CareerGraphOntologyCache(
            p2i=load("profession_to_industries.json"),
            i2p=load("industry_to_professions.json"),
            professions=load("professions.json"),
            industries=load("industries.json"),
        )
        return self._cache

    def _resolve_profession_key(self, key: str) -> Tuple[str, Optional[str]]:
        """
        Look up canonical profession key and get display name.

        Expects a canonical key that has already been normalized by the
        normalization layer. Does not handle aliases - that's the
        normalization layer's responsibility.

        Returns (key, display_name) or (key, None) if not found.
        """
        cache = self._load_ontologies()
        mappings = cache.p2i.get("mappings", {})

        if key in mappings:
            return key, self._get_profession_name(key)

        return key, None

    def _get_profession_name(self, key: str) -> Optional[str]:
        """Get display name for a profession key."""
        cache = self._load_ontologies()
        # Check in P2I mappings first (has metadata)
        p2i_entry = cache.p2i.get("mappings", {}).get(key, {})
        if "profession_name" in p2i_entry:
            return p2i_entry["profession_name"]
        # Fallback: construct from key
        return key.replace("_", " ").title()

    def _get_industry_name(self, key: str) -> str:
        """Get display name for an industry key."""
        cache = self._load_ontologies()
        ind_entry = cache.industries.get("industries", {}).get(key, {})
        return ind_entry.get("canonical_name", key.replace("_", " ").title())

    def get_industries(self, profession_key: str, limit: int = 5) -> List[IndustryMatch]:
        """
        P→I Walk: Get top industries for a profession.

        Args:
            profession_key: Canonical profession key
            limit: Maximum industries to return

        Returns:
            List of IndustryMatch sorted by weight

        Performance:
            Results are memoized by (profession_key, limit) for the service instance lifetime.
        """
        # Check memoization cache first
        cache_key = (profession_key, limit)
        if cache_key in self._industries_cache:
            logger.debug(f"GRAPH_SERVICE: Cache hit for get_industries({profession_key}, {limit})")
            return self._industries_cache[cache_key]

        ontology_cache = self._load_ontologies()
        canonical, _ = self._resolve_profession_key(profession_key)

        prof_data = ontology_cache.p2i.get("mappings", {}).get(canonical, {})
        industry_dist = prof_data.get("industry_distribution", {})

        edges = []
        for tier in ["primary_industries", "secondary_industries"]:
            for edge in industry_dist.get(tier, []):
                to_key = edge.get("to_key")
                if to_key:
                    edges.append({
                        "to_key": to_key,
                        "to_name": edge.get("to_name", self._get_industry_name(to_key)),
                        "weight": edge.get("employment_share", 0),
                    })

        # Sort by weight and take top N
        edges.sort(key=lambda x: x["weight"], reverse=True)
        edges = edges[:limit]

        # Add rank
        result = [
            IndustryMatch(
                to_key=e["to_key"],
                to_name=e["to_name"],
                weight=round(e["weight"], 4),
                rank=i + 1
            )
            for i, e in enumerate(edges)
        ]

        # Store in cache
        self._industries_cache[cache_key] = result
        logger.debug(f"GRAPH_SERVICE: Cached get_industries({profession_key}, {limit}) → {len(result)} results")

        return result

    def rank_companies(
        self,
        profession_key: str,
        companies: List[Dict],
        limit: int = 10
    ) -> List[CompanyMatch]:
        """
        P→I→Company: Rank companies by industry match.

        Args:
            profession_key: Canonical profession key
            companies: List of company dicts with company_id, company_name, industry_key
            limit: Maximum companies to return

        Returns:
            List of CompanyMatch sorted by score
        """
        # Get P→I weights
        industries = self.get_industries(profession_key, limit=50)
        industry_weights = {ind.to_key: ind for ind in industries}

        canonical, prof_name = self._resolve_profession_key(profession_key)
        prof_display = prof_name or canonical.replace("_", " ").title()

        ranked = []
        for company in companies:
            ind_key = company.get("industry_key")
            if ind_key and ind_key in industry_weights:
                ind_match = industry_weights[ind_key]

                # Build explanation based on weight availability
                if ind_match.weight is not None and ind_match.weight > 0:
                    weight_pct = int(ind_match.weight * 100)
                    why = f"{weight_pct}% of {prof_display} work in {ind_match.to_name}"
                    score = round(ind_match.weight, 4)
                else:
                    why = f"{prof_display} are commonly associated with {ind_match.to_name}"
                    score = 0.0

                ranked.append(CompanyMatch(
                    company_id=company["company_id"],
                    company_name=company["company_name"],
                    industry_key=ind_key,
                    score=score,
                    why=why
                ))

        # Sort by score
        ranked.sort(key=lambda x: x.score, reverse=True)
        return ranked[:limit]

    def get_adjacent_roles(
        self,
        profession_key: str,
        limit: int = 5
    ) -> List[AdjacentRole]:
        """
        P→I→P Walk: Get adjacent professions via shared industries.

        Args:
            profession_key: Canonical profession key
            limit: Maximum roles to return

        Returns:
            List of AdjacentRole sorted by score

        Performance:
            Results are memoized by (profession_key, limit) for the service instance lifetime.
        """
        # Check memoization cache first
        cache_key = (profession_key, limit)
        if cache_key in self._adjacent_roles_cache:
            logger.debug(f"GRAPH_SERVICE: Cache hit for get_adjacent_roles({profession_key}, {limit})")
            return self._adjacent_roles_cache[cache_key]

        ontology_cache = self._load_ontologies()
        canonical, prof_name = self._resolve_profession_key(profession_key)

        # Get P→I (uses its own memoization)
        industries = self.get_industries(canonical, limit=10)

        # For each industry, get professions (I→P)
        adjacent: Dict[str, dict] = {}

        for ind in industries:
            ind_data = ontology_cache.i2p.get("mappings", {}).get(ind.to_key, {})

            for cat_data in ind_data.get("profession_opportunities", {}).values():
                for prof in cat_data.get("professions", []):
                    prof_key = prof.get("to_key")

                    # Skip self
                    if not prof_key or prof_key == canonical:
                        continue

                    prof_weight = prof.get("employment_share", 0.05)
                    score = ind.weight * prof_weight

                    if prof_key not in adjacent:
                        adjacent[prof_key] = {
                            "to_key": prof_key,
                            "to_name": prof.get("to_name", prof_key.replace("_", " ").title()),
                            "score": score,
                            "via_industry": ind.to_key,
                            "via_industry_name": ind.to_name,
                            "ind_weight": ind.weight,
                        }
                    else:
                        # Accumulate score from multiple paths
                        adjacent[prof_key]["score"] += score

        # Sort and build response
        sorted_roles = sorted(adjacent.values(), key=lambda x: x["score"], reverse=True)

        result = [
            AdjacentRole(
                to_key=r["to_key"],
                to_name=r["to_name"],
                score=round(r["score"], 4),
                via_industry=r["via_industry"],
                via_industry_name=r["via_industry_name"],
                why=self._build_adjacency_explanation(
                    r["to_name"],
                    r["via_industry_name"],
                    r["ind_weight"],
                    prof_name or canonical.replace("_", " ").title()
                )
            )
            for r in sorted_roles[:limit]
        ]

        # Store in cache
        self._adjacent_roles_cache[cache_key] = result
        logger.debug(f"GRAPH_SERVICE: Cached get_adjacent_roles({profession_key}, {limit}) → {len(result)} results")

        return result

    def _build_adjacency_explanation(
        self,
        role_name: str,
        industry_name: str,
        industry_weight: Optional[float],
        source_profession: str
    ) -> str:
        """Build human-readable explanation for role adjacency."""
        if industry_weight is not None and industry_weight > 0:
            weight_pct = int(industry_weight * 100)
            return f"{role_name} also work in {industry_name} (where {weight_pct}% of {source_profession} work)"
        else:
            return f"{role_name} also work in {industry_name} (commonly associated with {source_profession})"

    # ============================================
    # Week 3 Feature: Education-Based Graph Traversals
    # ============================================

    def get_professions_from_education(
        self,
        education_key: str,
        limit: int = 5
    ) -> List[Dict]:
        """
        E→P Walk: Get top professions reachable from an education field.

        Uses the OntologyCache E→P index built from education_to_professions.json.

        Args:
            education_key: Canonical education field key (e.g., "computer_science")
            limit: Maximum professions to return

        Returns:
            List of profession dicts with confidence, pathway_type, and explanations
        """
        from core.ontology_cache import get_ontology_cache

        try:
            cache = get_ontology_cache()
            if not cache or not cache.is_loaded():
                logger.warning("OntologyCache not loaded for E→P traversal")
                return []

            professions = cache.get_professions_for_education(education_key)
            if not professions:
                return []

            # Get education display name
            edu_name = self._get_education_name(education_key, cache)

            # Build results with explanations
            results = []
            for prof in professions[:limit]:
                confidence = prof.get("confidence", 0.5)
                pathway_type = prof.get("pathway_type", "direct")
                prof_name = prof["profession_name"]

                # Build "why" explanation
                confidence_pct = int(confidence * 100)
                if pathway_type == "direct":
                    why = f"Your {edu_name} degree is a direct path to {prof_name} ({confidence_pct}% match)"
                elif pathway_type == "specialized":
                    why = f"Your {edu_name} specialization strongly aligns with {prof_name}"
                elif pathway_type == "crossover":
                    why = f"Your {edu_name} provides valuable crossover skills for {prof_name}"
                else:
                    why = f"Your {edu_name} background supports transition to {prof_name}"

                results.append({
                    "profession_key": prof["profession_key"],
                    "profession_name": prof_name,
                    "confidence": confidence,
                    "pathway_type": pathway_type,
                    "entry_level": prof.get("entry_level", "bachelor"),
                    "why": why,
                    "graph_path": f"{edu_name} →[{pathway_type}]→ {prof_name}"
                })

            return results

        except (ImportError, AttributeError, RuntimeError, ValueError, TypeError, KeyError, OSError) as e:
            # TD1-2: Avoid blind exception handling; E→P traversal should degrade on expected dependency/shape errors.
            logger.error(f"Error in E→P traversal: {e}")
            return []

    def get_industries_from_education(
        self,
        education_key: str,
        limit: int = 5
    ) -> List[Dict]:
        """
        E→I Walk: Get top industries relevant to an education field.

        Uses the OntologyCache E→I index built from education_to_industries.json.

        Args:
            education_key: Canonical education field key (e.g., "computer_science")
            limit: Maximum industries to return

        Returns:
            List of industry dicts with relevance, typical_roles, and explanations
        """
        from core.ontology_cache import get_ontology_cache

        try:
            cache = get_ontology_cache()
            if not cache or not cache.is_loaded():
                logger.warning("OntologyCache not loaded for E→I traversal")
                return []

            industries = cache.get_industries_for_education(education_key)
            if not industries:
                return []

            # Get education display name
            edu_name = self._get_education_name(education_key, cache)

            # Build results with explanations
            results = []
            for ind in industries[:limit]:
                relevance = ind.get("relevance", 0.5)
                ind_name = ind["industry_name"]
                typical_roles = ind.get("typical_roles", [])

                # Build "why" explanation
                relevance_pct = int(relevance * 100)
                if typical_roles:
                    roles_text = ", ".join(typical_roles[:2])
                    why = f"Your {edu_name} degree is relevant to {ind_name} ({relevance_pct}% match). Common roles: {roles_text}"
                else:
                    why = f"Your {edu_name} degree is relevant to the {ind_name} industry ({relevance_pct}% match)"

                results.append({
                    "industry_key": ind["industry_key"],
                    "industry_name": ind_name,
                    "relevance": relevance,
                    "typical_roles": typical_roles,
                    "why": why,
                    "graph_path": f"{edu_name} → {ind_name}"
                })

            return results

        except (ImportError, AttributeError, RuntimeError, ValueError, TypeError, KeyError, OSError) as e:
            # TD1-2: Avoid blind exception handling; E→I traversal should degrade on expected dependency/shape errors.
            logger.error(f"Error in E→I traversal: {e}")
            return []

    def get_education_career_path(
        self,
        education_key: str,
        profession_limit: int = 3,
        industry_limit: int = 3
    ) -> Dict:
        """
        E→P→I Walk: Get complete career path from education to industries via professions.

        This is the main entry point for "Why this works" explanations in enrichment.
        Shows the full graph path: Education → Professions → Industries

        Args:
            education_key: Canonical education field key
            profession_limit: Max professions to include
            industry_limit: Max industries per profession

        Returns:
            Dictionary with:
            - education_key: Input education key
            - education_name: Display name
            - professions: List of E→P results with nested P→I for each
            - direct_industries: List of E→I results (direct path)
            - why_this_works: Summary explanation
        """
        from core.ontology_cache import get_ontology_cache

        try:
            cache = get_ontology_cache()
            if not cache or not cache.is_loaded():
                return {"error": "OntologyCache not loaded"}

            edu_name = self._get_education_name(education_key, cache)

            # Get E→P (education to professions)
            e2p_results = self.get_professions_from_education(education_key, limit=profession_limit)

            # For each profession, get P→I (profession to industries)
            professions_with_industries = []
            for prof in e2p_results:
                prof_industries = self.get_industries(prof["profession_key"], limit=industry_limit)

                professions_with_industries.append({
                    **prof,
                    "industries": [
                        {
                            "industry_key": ind.to_key,
                            "industry_name": ind.to_name,
                            "weight": ind.weight,
                            "why": f"{int(ind.weight * 100) if ind.weight else 0}% of {prof['profession_name']} work in {ind.to_name}"
                        }
                        for ind in prof_industries
                    ]
                })

            # Get E→I (direct education to industries)
            e2i_results = self.get_industries_from_education(education_key, limit=industry_limit)

            # Build summary explanation
            if e2p_results:
                top_prof = e2p_results[0]["profession_name"]
                if professions_with_industries and professions_with_industries[0].get("industries"):
                    top_ind = professions_with_industries[0]["industries"][0]["industry_name"]
                    why_summary = f"Your {edu_name} degree leads to {top_prof} roles, which are common in {top_ind}"
                else:
                    why_summary = f"Your {edu_name} degree provides pathways to {top_prof} and related roles"
            elif e2i_results:
                top_ind = e2i_results[0]["industry_name"]
                why_summary = f"Your {edu_name} degree is relevant to the {top_ind} industry"
            else:
                why_summary = f"Your {edu_name} degree opens various career pathways"

            return {
                "education_key": education_key,
                "education_name": edu_name,
                "professions": professions_with_industries,
                "direct_industries": e2i_results,
                "why_this_works": why_summary,
                "graph_summary": f"{edu_name} → {len(e2p_results)} professions → {sum(len(p.get('industries', [])) for p in professions_with_industries)} industries"
            }

        except (ImportError, AttributeError, RuntimeError, ValueError, TypeError, KeyError, OSError) as e:
            # TD1-2: Avoid blind exception handling; education career path building should degrade on expected dependency/shape errors.
            logger.error(f"Error building education career path: {e}")
            return {"error": str(e)}

    def build_why_this_works_for_company(
        self,
        company: Dict,
        education_key: Optional[str] = None,
        profession_key: Optional[str] = None
    ) -> Optional[str]:
        """
        Build a "Why this works" explanation for a specific company.

        This is used in enrichment to explain why a company matches the user's profile.
        Shows the graph path from user's education/profession to the company's industry.

        Args:
            company: Company dict with industry_key, company_name
            education_key: User's education field key (optional)
            profession_key: User's profession key (optional)

        Returns:
            Human-readable "Why this works" explanation or None if no path found
        """
        from core.ontology_cache import get_ontology_cache
        from config.settings import settings

        if not settings.graph_edge_explanations_enabled:
            return None

        from services.search.ontology_translator import resolve_industry_key

        resolved_key = company.get("industry_key") or resolve_industry_key(company.get("industry"))
        if not resolved_key:
            return None

        try:
            cache = get_ontology_cache()
            if not cache or not cache.is_loaded():
                return None

            company_industry = resolved_key
            company_name = company.get("name", "this company")
            parts = []

            # Check P→I path (profession to industry)
            if profession_key:
                industries = self.get_industries(profession_key, limit=20)
                matching_ind = next(
                    (i for i in industries if i.to_key.lower() == company_industry.lower()),
                    None
                )
                if matching_ind:
                    prof_name = self._get_profession_name(profession_key) or profession_key.replace("_", " ").title()
                    weight_pct = int(matching_ind.weight * 100) if matching_ind.weight else 0
                    if weight_pct > 0:
                        parts.append(f"{weight_pct}% of {prof_name} work in {matching_ind.to_name}")
                    else:
                        parts.append(f"{prof_name} commonly work in {matching_ind.to_name}")

            # Check E→I path (education to industry)
            if education_key:
                e_industries = cache.get_industries_for_education(education_key)
                matching_e_ind = next(
                    (i for i in e_industries if i["industry_key"].lower() == company_industry.lower()),
                    None
                )
                if matching_e_ind:
                    edu_name = self._get_education_name(education_key, cache)
                    relevance_pct = int(matching_e_ind.get("relevance", 0) * 100)
                    if parts:
                        parts.append(f"and your {edu_name} degree aligns with this industry ({relevance_pct}% relevance)")
                    else:
                        parts.append(f"Your {edu_name} degree aligns with {matching_e_ind['industry_name']} ({relevance_pct}% relevance)")

            if parts:
                return ", ".join(parts) + f" — making {company_name} a strong match."

            return None

        except (ImportError, AttributeError, RuntimeError, ValueError, TypeError, KeyError) as e:
            # TD1-2: Avoid blind exception handling; explanation building should degrade on expected dependency/shape errors.
            logger.error(f"Error building why_this_works for company: {e}")
            return None

    def _get_education_name(self, education_key: str, cache=None) -> str:
        """Get display name for an education field key."""
        if cache is None:
            from core.ontology_cache import get_ontology_cache
            cache = get_ontology_cache()

        if cache and cache.is_loaded():
            edu_taxonomy = cache.education_taxonomy.get("fields", {})
            entry = edu_taxonomy.get(education_key.lower())
            if entry and isinstance(entry, dict):
                return entry.get("canonical_name", education_key.replace("_", " ").title())

        return education_key.replace("_", " ").title()

    def get_career_graph(
        self,
        profession_key: str,
        companies: Optional[List[Dict]] = None,
        industry_limit: int = 5,
        company_limit: int = 10,
        role_limit: int = 5
    ) -> CareerGraphResponse:
        """
        Full career graph response for a profession.

        Args:
            profession_key: User's profession key
            companies: Optional list of companies to rank
            industry_limit: Max industries to return
            company_limit: Max companies to return
            role_limit: Max adjacent roles to return

        Returns:
            CareerGraphResponse conforming to the stable contract
        """
        canonical, prof_name = self._resolve_profession_key(profession_key)

        industries = self.get_industries(canonical, limit=industry_limit)

        ranked_companies = []
        if companies:
            ranked_companies = self.rank_companies(canonical, companies, limit=company_limit)

        adjacent_roles = self.get_adjacent_roles(canonical, limit=role_limit)

        return CareerGraphResponse(
            profession_key=canonical,
            profession_name=prof_name,
            industries=industries,
            companies=ranked_companies,
            adjacent_roles=adjacent_roles,
            version="1.0"
        )


# Singleton instance for easy import
_service: Optional[CareerGraphService] = None


def get_career_graph_service() -> CareerGraphService:
    """Get or create the singleton service instance."""
    global _service
    if _service is None:
        _service = CareerGraphService()
    return _service
