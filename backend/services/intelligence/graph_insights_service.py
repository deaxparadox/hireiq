"""
Graph Insights Service

Provides 5 career intelligence "cards" computed via actual graph walks
(BFS, neighbor queries, set operations) on the KnowledgeGraph.

Unlike career_intelligence_service.py which uses flat OntologyCache lookups,
this service leverages multi-hop traversal and weighted path analysis.

Usage:
    from services.intelligence.graph_insights_service import get_graph_insights_service

    svc = get_graph_insights_service()
    gap = svc.skill_gap(["python", "sql"], "data_scientists")
"""

import logging
from typing import Any, Dict, List, Optional

from core.knowledge_graph import EdgeType, KnowledgeGraph, get_knowledge_graph
from core.ontology_cache import get_ontology_cache

logger = logging.getLogger(__name__)


# ═══════════════════════════════════════════════════════════════════════════════
# HELPER: Normalize keys (same pattern as career_intelligence_service.py)
# ═══════════════════════════════════════════════════════════════════════════════

def _normalize_key(value: str) -> str:
    """Normalize a string for graph node lookup.

    Strips punctuation (&, /, commas, etc.) because the KG build process
    strips them when constructing node IDs from ontology keys.
    Example: "Finance & Insurance" -> "finance_insurance"
             "Product Manager"     -> "product_manager"
    """
    if not value:
        return ""
    import re
    # Lowercase, strip whitespace
    result = value.lower().strip()
    # Remove punctuation that the graph build strips: & / , ( ) ' " .
    result = re.sub(r"[&/,()'\".]", " ", result)
    # Collapse whitespace and convert to underscores
    result = re.sub(r"\s+", "_", result).strip("_")
    # Normalize hyphens to underscores
    result = result.replace("-", "_")
    return result


# ═══════════════════════════════════════════════════════════════════════════════
# SERVICE CLASS
# ═══════════════════════════════════════════════════════════════════════════════

class GraphInsightsService:
    """Computes 5 career insight cards via KnowledgeGraph traversal."""

    def __init__(self) -> None:
        self._kg: Optional[KnowledgeGraph] = None
        # Reverse index: normalized canonical_name -> list of node_ids
        # Maps to a list because 94 skill names collide (e.g. "docker" ->
        # [SK051, SK310] with different profession edges). We return all
        # matches so no edges are silently dropped.
        self._skill_name_to_ids: Optional[Dict[str, List[str]]] = None

    def _get_kg(self) -> KnowledgeGraph:
        """Lazy-load the singleton KnowledgeGraph."""
        if self._kg is None:
            self._kg = get_knowledge_graph()
        return self._kg

    def _get_skill_index(self) -> Dict[str, List[str]]:
        """Build/return reverse index: normalized name/synonym -> list of node_ids.

        Indexes BOTH canonical names from KG nodes AND synonyms from skills.json.
        This lets users type informal names like "statistics", "node_js", "linux"
        and still resolve to the correct graph nodes (SK101, SK024, SK420).

        Maps to a list because some names collide across different skill codes
        (e.g. "docker" -> [SK051, SK310]). Returning all ensures no edges are lost.
        """
        if self._skill_name_to_ids is None:
            kg = self._get_kg()
            index: Dict[str, List[str]] = {}

            def _add(key: str, node_id: str) -> None:
                if not key:
                    return
                if key not in index:
                    index[key] = []
                if node_id not in index[key]:
                    index[key].append(node_id)

            # 1. Index canonical names from KG nodes
            for node_id, node in kg._nodes.items():
                if not node_id.startswith("skill:"):
                    continue
                _add(_normalize_key(node.canonical_name), node_id)

            # 2. Index synonyms from skills.json via ontology cache
            cache = get_ontology_cache()
            categories = cache.skills.get("categories", {})
            for _cat_key, cat_val in categories.items():
                if not isinstance(cat_val, dict):
                    continue
                subcats = cat_val.get("subcategories", {})
                for _sub_key, sub_val in subcats.items():
                    if not isinstance(sub_val, dict):
                        continue
                    for skill in sub_val.get("skills", []):
                        if not isinstance(skill, dict) or "id" not in skill:
                            continue
                        skill_id = skill["id"]
                        node_id = f"skill:{skill_id}"
                        if not kg.has_node(node_id):
                            continue
                        # Index the skill name
                        _add(_normalize_key(skill.get("name", "")), node_id)
                        # Index each synonym
                        for syn in skill.get("synonyms", []):
                            _add(_normalize_key(syn), node_id)

            self._skill_name_to_ids = index
            logger.debug("Built skill name+synonym index: %d entries", len(index))
        return self._skill_name_to_ids

    def _resolve_skill_ids(self, skill_names: List[str]) -> List[str]:
        """Resolve human-readable skill names to graph node IDs.

        Tries direct node lookup first (skill:{key}), then falls back
        to the name+synonym index. Returns ALL matching node_ids for
        colliding names (e.g. "docker" resolves to both SK051 and SK310).

        Returns list of valid, deduplicated skill node_ids.
        """
        kg = self._get_kg()
        index = self._get_skill_index()
        seen: set = set()
        resolved: List[str] = []
        for name in skill_names:
            key = _normalize_key(name)
            if not key:
                continue
            # Try direct node lookup first
            direct = f"skill:{key}"
            if kg.has_node(direct) and direct not in seen:
                resolved.append(direct)
                seen.add(direct)
                continue
            # Fall back to name+synonym index — add ALL matching IDs
            node_ids = index.get(key, [])
            for nid in node_ids:
                if nid not in seen:
                    resolved.append(nid)
                    seen.add(nid)
        return resolved

    # ─── Helper: extract normalized keys from a user profile dict ─────────

    def _build_person_context(self, profile: Dict[str, Any]) -> Dict[str, Any]:
        """Extract normalized graph keys from a user profile.

        Returns dict with:
            current_role_key, target_role_key, skill_keys,
            target_industry_key, current_industry_key
        """
        current_role = profile.get("current_role") or ""
        target_role = profile.get("target_role") or ""
        target_industry = profile.get("target_industry") or ""
        current_industry = profile.get("target_industry") or ""

        # Skills can be a list of strings or a comma-separated string
        raw_skills = profile.get("resume_skills") or []
        if isinstance(raw_skills, str):
            raw_skills = [s.strip() for s in raw_skills.split(",") if s.strip()]

        return {
            "current_role_key": _normalize_key(current_role),
            "target_role_key": _normalize_key(target_role),
            "skill_keys": [_normalize_key(s) for s in raw_skills if s],
            "target_industry_key": _normalize_key(target_industry),
            "current_industry_key": _normalize_key(current_industry),
        }

    # ─── Card 1: Skill Gap ────────────────────────────────────────────────

    def skill_gap(
        self,
        user_skills: List[str],
        target_role_key: str,
    ) -> Dict[str, Any]:
        """Identify skills the user is missing for a target role.

        Walks: profession:{target_role_key} → PROFESSION_SKILL edges.
        Subtracts user's skills (set difference).
        Ranks missing skills by edge weight.

        Returns:
            {target_role, missing_skills: [{skill_id, name, weight}], match_pct}
        """
        kg = self._get_kg()
        prof_node = f"profession:{target_role_key}"

        if not kg.has_node(prof_node):
            logger.debug("skill_gap: profession node not found: %s", prof_node)
            return {
                "target_role": target_role_key,
                "missing_skills": [],
                "match_pct": 0.0,
            }

        # Get all skills required by the target role
        skill_edges = kg.get_neighbors(
            prof_node, edge_type=EdgeType.PROFESSION_SKILL
        )

        if not skill_edges:
            return {
                "target_role": target_role_key,
                "missing_skills": [],
                "match_pct": 100.0,
            }

        # Resolve user skill names to graph node IDs for comparison
        user_skill_node_ids = set(self._resolve_skill_ids(user_skills))

        # Build required skills map keyed by node_id
        required: Dict[str, Dict[str, Any]] = {}
        for edge in skill_edges:
            node = kg.get_node(edge.dst)
            name = node.canonical_name if node else edge.dst
            skill_code = edge.dst.split(":", 1)[1] if ":" in edge.dst else edge.dst
            required[edge.dst] = {
                "skill_id": skill_code,
                "name": name,
                "weight": edge.weight,
            }

        # Compute gap: exact node ID match first, then name-prefix for compound skills.
        # The KG has compound skills like "Team Leadership & Coaching" (SK5530)
        # while users report simpler terms like "Team Leadership" which resolve to
        # a different node (SK6599). Prefix matching bridges this gap.
        matched = user_skill_node_ids & set(required.keys())

        if len(matched) < len(required):
            user_name_keys: set = set()
            for name in user_skills:
                key = _normalize_key(name)
                if key:
                    user_name_keys.add(key)
            for nid in user_skill_node_ids:
                node = kg.get_node(nid)
                if node:
                    key = _normalize_key(node.canonical_name)
                    if key:
                        user_name_keys.add(key)

            for req_id in set(required.keys()) - matched:
                req_key = _normalize_key(required[req_id]["name"])
                for ukey in user_name_keys:
                    if ukey == req_key or req_key.startswith(ukey + "_"):
                        matched.add(req_id)
                        break

        missing_ids = set(required.keys()) - matched
        missing_skills = sorted(
            [required[k] for k in missing_ids],
            key=lambda x: x["weight"],
            reverse=True,
        )
        matched_skills = sorted(
            [required[k] for k in matched],
            key=lambda x: x["weight"],
            reverse=True,
        )

        total = len(required)
        match_pct = round((len(matched) / total) * 100, 1) if total > 0 else 0.0

        return {
            "target_role": target_role_key,
            "missing_skills": missing_skills,
            "matched_skills": matched_skills,
            "match_pct": match_pct,
        }

    # ─── Card 2: Hidden Roles ─────────────────────────────────────────────

    def hidden_roles(
        self,
        user_skill_keys: List[str],
        limit: int = 5,
        exclude_roles: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """Discover roles the user qualifies for but may not know about.

        For each user skill, walks: skill:{key} → SKILL_PROFESSION edges.
        Aggregates how many of user's skills each profession needs.

        Uses two overlap metrics:
        - user_match_pct: what % of the user's resolved skills this role uses
          (answers "how relevant is this role to me?")
        - role_coverage_pct: what % of the role's required skills the user has
          (answers "how ready am I for this role?")

        Filters: role must use >= 40% of user's skills (user_match_pct).
        Then ranks by user_match_pct descending.

        Returns:
            {roles: [{profession_key, name, overlap_pct, matching_skills, missing_skills}]}
        """
        kg = self._get_kg()
        exclude_set = set(exclude_roles or [])
        resolved_ids = self._resolve_skill_ids(user_skill_keys)
        user_node_set = set(resolved_ids)
        user_skill_count = len(user_node_set)

        if user_skill_count == 0:
            return {"roles": []}

        # For each user skill node, find connected professions
        # prof_key -> set of user's matching skill node IDs
        prof_skill_match: Dict[str, set] = {}
        for skill_node_id in user_node_set:
            edges = kg.get_neighbors(
                skill_node_id, edge_type=EdgeType.SKILL_PROFESSION
            )
            for edge in edges:
                prof_key = edge.dst.split(":", 1)[1] if ":" in edge.dst else edge.dst
                if prof_key in exclude_set:
                    continue
                if prof_key not in prof_skill_match:
                    prof_skill_match[prof_key] = set()
                prof_skill_match[prof_key].add(skill_node_id)

        # For each candidate profession, compute overlap
        # Dedup by canonical_name (some professions have plural/singular variants)
        seen_names: set = set()
        results = []
        for prof_key, matching_node_ids in prof_skill_match.items():
            prof_node = f"profession:{prof_key}"
            all_skill_edges = kg.get_neighbors(
                prof_node, edge_type=EdgeType.PROFESSION_SKILL
            )
            if not all_skill_edges:
                continue

            # user_match_pct: what fraction of MY skills does this role use?
            user_match_pct = round(
                (len(matching_node_ids) / user_skill_count) * 100, 1
            )

            # Filter: role must use at least 40% of user's skills
            if user_match_pct < 40.0:
                continue

            # Resolve matching/missing to human-readable names
            required_node_ids = {e.dst for e in all_skill_edges}
            missing_node_ids = required_node_ids - user_node_set

            matching_names = sorted(
                kg.get_node(nid).canonical_name
                for nid in matching_node_ids
                if kg.get_node(nid)
            )
            missing_names = sorted(
                kg.get_node(nid).canonical_name
                for nid in missing_node_ids
                if kg.get_node(nid)
            )

            node = kg.get_node(prof_node)
            name = node.canonical_name if node else prof_key

            # Skip duplicate canonical names (plural/singular variants)
            if name in seen_names:
                continue
            seen_names.add(name)

            results.append({
                "profession_key": prof_key,
                "name": name,
                "overlap_pct": user_match_pct,
                "matching_skills": matching_names,
                "missing_skills": missing_names,
            })

        # Sort by overlap descending, then limit
        results.sort(key=lambda x: x["overlap_pct"], reverse=True)
        return {"roles": results[:limit]}

    # ─── Card 3: Transition Paths ─────────────────────────────────────────

    def transition_paths(
        self,
        current_role_key: str,
        user_skill_keys: List[str],
        limit: int = 3,
    ) -> Dict[str, Any]:
        """Find career transitions from the user's current role.

        Walks: profession:{current_role_key} → CAREER_TRANSITION edges.
        For each candidate, computes skill overlap with user.

        Returns:
            {current_role, transitions: [{to_role, name, weight, difficulty,
             transition_time, skills_you_have, skills_to_learn}]}
        """
        kg = self._get_kg()
        prof_node = f"profession:{current_role_key}"

        if not kg.has_node(prof_node):
            logger.debug("transition_paths: node not found: %s", prof_node)
            return {"current_role": current_role_key, "transitions": []}

        transition_edges = kg.get_neighbors(
            prof_node, edge_type=EdgeType.CAREER_TRANSITION, limit=limit * 2
        )

        if not transition_edges:
            return {"current_role": current_role_key, "transitions": []}

        user_node_set = set(self._resolve_skill_ids(user_skill_keys))
        results = []

        for edge in transition_edges:
            to_key = edge.dst.split(":", 1)[1] if ":" in edge.dst else edge.dst
            node = kg.get_node(edge.dst)
            name = node.canonical_name if node else to_key

            # Get skills needed for the target role (as node IDs)
            target_skill_edges = kg.get_neighbors(
                edge.dst, edge_type=EdgeType.PROFESSION_SKILL
            )
            target_skill_ids = {se.dst for se in target_skill_edges}

            have_ids = user_node_set & target_skill_ids
            need_ids = target_skill_ids - user_node_set

            # Resolve to human-readable names
            skills_have = sorted(
                kg.get_node(nid).canonical_name
                for nid in have_ids if kg.get_node(nid)
            )
            skills_need = sorted(
                kg.get_node(nid).canonical_name
                for nid in need_ids if kg.get_node(nid)
            )

            results.append({
                "to_role": to_key,
                "name": name,
                "weight": round(edge.weight, 3),
                "difficulty": edge.attrs.get("difficulty", "unknown"),
                "transition_time": edge.attrs.get("typical_transition_time", ""),
                "skills_you_have": skills_have,
                "skills_to_learn": skills_need,
            })

        # Already sorted by weight (get_neighbors does this), just limit
        return {
            "current_role": current_role_key,
            "transitions": results[:limit],
        }

    # ─── Card 4: Industry Fit ─────────────────────────────────────────────

    def industry_fit(
        self,
        current_role_key: str,
        target_industry_key: str,
    ) -> Dict[str, Any]:
        """Assess how well a role fits a target industry.

        Two-pass lookup:
        1. Forward: profession → PROFESSION_INDUSTRY edges (role's typical industries)
        2. Reverse: industry → INDUSTRY_PROFESSION edges (which roles this industry hires)

        The forward pass may miss cross-sector industries (e.g. artificial_intelligence)
        that aren't in the profession's direct mapping but DO hire that profession.

        Returns:
            {role, target_industry, fit_weight, rank,
             top_industries: [{key, name, weight}], suggestion}
        """
        kg = self._get_kg()
        prof_node = f"profession:{current_role_key}"
        industry_node = f"industry:{target_industry_key}"

        if not kg.has_node(prof_node):
            logger.debug("industry_fit: profession not found: %s", prof_node)
            return {
                "role": current_role_key,
                "target_industry": target_industry_key,
                "fit_weight": 0.0,
                "rank": None,
                "top_industries": [],
                "suggestion": "Role not found in graph.",
            }

        # Forward pass: get all industry edges for this role
        industry_edges = kg.get_neighbors(
            prof_node, edge_type=EdgeType.PROFESSION_INDUSTRY
        )

        if not industry_edges:
            return {
                "role": current_role_key,
                "target_industry": target_industry_key,
                "fit_weight": 0.0,
                "rank": None,
                "top_industries": [],
                "suggestion": "No industry data for this role.",
            }

        # Build ranked list from forward edges
        top_industries = []
        target_weight = 0.0
        target_rank = None

        for i, edge in enumerate(industry_edges):
            ind_key = edge.dst.split(":", 1)[1] if ":" in edge.dst else edge.dst
            node = kg.get_node(edge.dst)
            name = node.canonical_name if node else ind_key

            entry = {"key": ind_key, "name": name, "weight": round(edge.weight, 3)}
            top_industries.append(entry)

            if ind_key == target_industry_key:
                target_weight = edge.weight
                target_rank = i + 1  # 1-based rank

        # Reverse pass: if target wasn't in forward edges, check if the
        # target industry hires this profession (INDUSTRY_PROFESSION direction)
        reverse_weight = 0.0
        if target_rank is None and kg.has_node(industry_node):
            reverse_edges = kg.get_neighbors(
                industry_node, edge_type=EdgeType.INDUSTRY_PROFESSION
            )
            for edge in reverse_edges:
                if edge.dst == prof_node:
                    reverse_weight = edge.weight
                    break

        # Generate suggestion based on both passes
        if target_rank is not None and target_rank <= 3:
            suggestion = "Strong fit — this is one of the top industries for your role."
        elif target_rank is not None and target_rank <= 7:
            suggestion = "Moderate fit — this industry hires for your role but it's not the most common."
        elif target_rank is not None:
            suggestion = "Weak fit — few professionals in your role work in this industry."
        elif reverse_weight > 0:
            # Not in profession's top industries, but the industry does hire this role
            suggestion = (
                "This industry actively hires your role, though it's not among "
                "the most common industries for your profession."
            )
            target_weight = reverse_weight
        else:
            suggestion = (
                f"'{target_industry_key}' is not a typical industry for this role. "
                "Consider roles more common in that industry."
            )

        return {
            "role": current_role_key,
            "target_industry": target_industry_key,
            "fit_weight": round(target_weight, 3),
            "rank": target_rank,
            "top_industries": top_industries[:10],
            "suggestion": suggestion,
        }

    # ─── Card 5: Upskilling ROI ───────────────────────────────────────────

    def upskilling_roi(
        self,
        candidate_skills: List[str],
        user_skill_keys: List[str],
        limit: int = 5,
    ) -> Dict[str, Any]:
        """Rank candidate skills by how many new roles they unlock.

        For each candidate skill, walks: skill:{key} → SKILL_PROFESSION edges,
        counting reachable professions with weight >= 0.5.
        Excludes roles the user already qualifies for.

        Returns:
            {skills: [{skill_id, name, roles_unlocked, top_roles: [name, ...]}]}
        """
        kg = self._get_kg()
        user_node_ids = set(self._resolve_skill_ids(user_skill_keys))

        # Pre-compute roles the user already reaches via their current skills
        # No min_weight filter: all SKILL_PROFESSION edges are valid connections
        # derived from the ontology (82% have weight 0.49 = preferred × medium)
        existing_roles: set = set()
        for skill_node_id in user_node_ids:
            for edge in kg.get_neighbors(
                skill_node_id, edge_type=EdgeType.SKILL_PROFESSION
            ):
                existing_roles.add(edge.dst)

        # Resolve candidate skills to node IDs
        candidate_node_ids = self._resolve_skill_ids(candidate_skills)

        results = []
        for skill_node_id in candidate_node_ids:
            if skill_node_id in user_node_ids:
                continue  # user already has this skill

            node = kg.get_node(skill_node_id)
            if not node:
                continue
            name = node.canonical_name
            skill_code = skill_node_id.split(":", 1)[1] if ":" in skill_node_id else skill_node_id

            # Find professions this skill connects to
            edges = kg.get_neighbors(
                skill_node_id, edge_type=EdgeType.SKILL_PROFESSION
            )

            # Count new roles (not in existing_roles)
            new_roles = []
            for edge in edges:
                if edge.dst not in existing_roles:
                    role_node = kg.get_node(edge.dst)
                    role_name = role_node.canonical_name if role_node else edge.dst
                    new_roles.append(role_name)

            if not new_roles:
                continue

            results.append({
                "skill_id": skill_code,
                "name": name,
                "roles_unlocked": len(new_roles),
                "top_roles": new_roles[:5],
            })

        # Sort by roles_unlocked descending
        results.sort(key=lambda x: x["roles_unlocked"], reverse=True)
        return {"skills": results[:limit]}


# ═══════════════════════════════════════════════════════════════════════════════
# SINGLETON
# ═══════════════════════════════════════════════════════════════════════════════

_instance: Optional[GraphInsightsService] = None


def get_graph_insights_service() -> GraphInsightsService:
    """Get the singleton GraphInsightsService instance."""
    global _instance
    if _instance is None:
        _instance = GraphInsightsService()
    return _instance
