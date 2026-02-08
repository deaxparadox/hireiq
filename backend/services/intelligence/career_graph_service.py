"""
Career Graph Service

Implements graph-walk features using the ontology system:
- P→I: Profession to Industries
- P→I→Company: Company ranking by industry match
- P→I→P: Adjacent roles via shared industries

All responses conform to the CareerGraphResponse contract.

Performance Optimizations (Week 1):
- Ontology files cached at service level (_cache)
- get_industries() and get_adjacent_roles() results memoized
- Cache key: (profession_key, limit) tuple
- Prevents redundant graph traversals during same request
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
class OntologyCache:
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
        self._cache: Optional[OntologyCache] = None
        # Memoization caches for graph traversal results
        # Key: (profession_key, limit) → Value: List[IndustryMatch] or List[AdjacentRole]
        self._industries_cache: Dict[Tuple[str, int], List[IndustryMatch]] = {}
        self._adjacent_roles_cache: Dict[Tuple[str, int], List[AdjacentRole]] = {}

    def _load_ontologies(self) -> OntologyCache:
        """Load and cache ontology files."""
        if self._cache is not None:
            return self._cache

        def load(name: str) -> dict:
            with open(ONTOLOGIES_DIR / name, encoding="utf-8") as f:
                return json.load(f)

        self._cache = OntologyCache(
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
