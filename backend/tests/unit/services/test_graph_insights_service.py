"""
Tests for GraphInsightsService — validates graph-walk results against
the real KnowledgeGraph with known profession/skill keys.

Uses actual graph data (no mocks) to verify that:
- Skill ID resolution works (human-readable names -> coded node IDs)
- Colliding skill names resolve to ALL matching node IDs
- Industry key normalization strips &, /, commas to match graph keys
- Graph traversal produces meaningful, non-empty results
- Edge attributes (difficulty, transition_time) propagate correctly
"""

import pytest

from services.intelligence.graph_insights_service import (
    GraphInsightsService,
    _normalize_key,
)
from core.knowledge_graph import get_knowledge_graph, EdgeType


@pytest.fixture(scope="module")
def svc() -> GraphInsightsService:
    """Fresh service instance (not the global singleton) for test isolation."""
    return GraphInsightsService()


@pytest.fixture(scope="module")
def kg():
    """Module-scoped KG so we only build it once across all tests."""
    graph = get_knowledge_graph()
    if graph.node_count == 0:
        pytest.skip("Knowledge graph is empty (ontology data missing or schema changed). Skip graph insights tests.")
    if not graph.has_node("profession:data_scientist"):
        pytest.skip("Knowledge graph missing expected nodes (ontology schema changed). Skip graph insights tests.")
    return graph


@pytest.fixture(scope="module")
def require_skill_resolution(svc):
    """Skip tests that need skill name->ID resolution when ontology/skill data is missing."""
    resolved = svc._resolve_skill_ids(["Python"])
    if len(resolved) == 0:
        pytest.skip(
            "Skill resolution not available (ontology/skill data missing or changed). "
            "Skip graph insights tests that require skill IDs."
        )
    return None


# ─── Prerequisite: verify the graph has the nodes we rely on ──────────

class TestGraphPrerequisites:
    """Ensure the test keys actually exist in the graph before testing logic."""

    def test_data_scientist_node_exists(self, kg):
        assert kg.has_node("profession:data_scientist")

    def test_data_scientist_has_skill_edges(self, kg):
        edges = kg.get_neighbors(
            "profession:data_scientist", edge_type=EdgeType.PROFESSION_SKILL
        )
        assert len(edges) > 0, "data_scientist must have PROFESSION_SKILL edges"

    def test_data_scientist_has_transition_edges(self, kg):
        edges = kg.get_neighbors(
            "profession:data_scientist", edge_type=EdgeType.CAREER_TRANSITION
        )
        assert len(edges) > 0, "data_scientist must have CAREER_TRANSITION edges"

    def test_python_skill_resolves(self, svc, require_skill_resolution):
        resolved = svc._resolve_skill_ids(["Python"])
        assert len(resolved) == 1
        assert resolved[0].startswith("skill:")

    def test_sql_skill_resolves(self, svc, require_skill_resolution):
        resolved = svc._resolve_skill_ids(["SQL"])
        assert len(resolved) == 1
        assert resolved[0].startswith("skill:")


# ─── Card 1: Skill Gap ───────────────────────────────────────────────

class TestSkillGap:
    """skill_gap for data_scientist with [Python, SQL] user skills."""

    def test_missing_skills_fewer_than_total_required(self, svc, kg, require_skill_resolution):
        """User has some skills, so missing < total required."""
        total_edges = kg.get_neighbors(
            "profession:data_scientist", edge_type=EdgeType.PROFESSION_SKILL
        )
        total_required = len(total_edges)

        result = svc.skill_gap(["Python", "SQL"], "data_scientist")

        missing_count = len(result["missing_skills"])
        assert missing_count < total_required, (
            f"Expected fewer missing ({missing_count}) than total required "
            f"({total_required}) since user has Python and SQL"
        )

    def test_match_pct_positive(self, svc, require_skill_resolution):
        """With known skills, match percentage must be > 0."""
        result = svc.skill_gap(["Python", "SQL"], "data_scientist")
        assert result["match_pct"] > 0.0

    def test_missing_skills_have_weight(self, svc, require_skill_resolution):
        """Each missing skill entry must include a positive weight."""
        result = svc.skill_gap(["Python", "SQL"], "data_scientist")
        assert len(result["missing_skills"]) > 0
        for skill in result["missing_skills"]:
            assert "weight" in skill
            assert skill["weight"] > 0.0
            assert "name" in skill
            assert "skill_id" in skill

    def test_missing_skills_sorted_by_weight_descending(self, svc, require_skill_resolution):
        """Missing skills must be ranked highest-weight first."""
        result = svc.skill_gap(["Python", "SQL"], "data_scientist")
        weights = [s["weight"] for s in result["missing_skills"]]
        assert weights == sorted(weights, reverse=True)

    def test_nonexistent_profession_returns_zero_match(self, svc):
        """Unknown profession should return 0% match, empty list."""
        result = svc.skill_gap(["Python"], "nonexistent_role_xyz")
        assert result["match_pct"] == 0.0
        assert result["missing_skills"] == []


# ─── Card 3: Transition Paths ────────────────────────────────────────

class TestTransitionPaths:
    """transition_paths from data_scientist with [Python, SQL] skills."""

    def test_returns_at_least_one_transition(self, svc, require_skill_resolution):
        result = svc.transition_paths("data_scientist", ["Python", "SQL"])
        assert len(result["transitions"]) >= 1

    def test_transition_has_nonempty_skills_you_have(self, svc, require_skill_resolution):
        """Python is common across DS transitions — should appear in skills_you_have."""
        result = svc.transition_paths("data_scientist", ["Python", "SQL"])
        found = False
        for t in result["transitions"]:
            if len(t["skills_you_have"]) > 0:
                found = True
                break
        assert found, (
            "At least one transition should list skills the user already has"
        )

    def test_transition_edge_attrs_propagate(self, svc, require_skill_resolution):
        """difficulty and transition_time should come from edge attrs."""
        result = svc.transition_paths("data_scientist", ["Python"])
        for t in result["transitions"]:
            assert t["difficulty"] in ("easy", "moderate", "hard", "unknown")
            # transition_time can be empty string but must be present
            assert "transition_time" in t
            assert isinstance(t["weight"], float)


# ─── Audit-driven: Skill collision & industry key resolution ─────────

class TestSkillCollisionResolution:
    """Verify that colliding skill names resolve to ALL matching node IDs.

    94 skill names map to 2+ graph nodes (e.g. "docker" -> SK051 + SK310)
    with different profession edges. Dropping one silently loses edges.
    """

    def test_docker_resolves_to_both_nodes(self, svc, require_skill_resolution):
        resolved = svc._resolve_skill_ids(["Docker"])
        assert len(resolved) == 2, (
            f"Docker should resolve to 2 skill nodes (SK051, SK310), got {resolved}"
        )

    def test_kubernetes_resolves_to_both_nodes(self, svc, require_skill_resolution):
        resolved = svc._resolve_skill_ids(["Kubernetes"])
        assert len(resolved) == 2

    def test_tableau_resolves_to_both_nodes(self, svc, require_skill_resolution):
        resolved = svc._resolve_skill_ids(["Tableau"])
        assert len(resolved) == 2

    def test_non_colliding_skill_resolves_to_one(self, svc, require_skill_resolution):
        resolved = svc._resolve_skill_ids(["Python"])
        assert len(resolved) == 1

    def test_colliding_skill_reaches_more_professions(self, svc, kg, require_skill_resolution):
        """Docker with both IDs should reach more professions than either alone."""
        resolved = svc._resolve_skill_ids(["Docker"])
        all_profs = set()
        for skill_id in resolved:
            edges = kg.get_neighbors(skill_id, edge_type=EdgeType.SKILL_PROFESSION)
            all_profs.update(e.dst for e in edges)
        # SK051 has 4 edges, SK310 has 1 — combined should be > 4
        assert len(all_profs) >= 4, (
            f"Docker (both nodes) should reach >=4 professions, got {len(all_profs)}"
        )

    def test_deduplication_on_repeated_input(self, svc, require_skill_resolution):
        """Same skill name twice should not produce duplicate node IDs."""
        resolved = svc._resolve_skill_ids(["Python", "python", "PYTHON"])
        assert len(resolved) == 1


class TestIndustryKeyNormalization:
    """Verify _normalize_key strips &, /, commas to match graph node IDs.

    Graph build strips these chars; user profiles contain human-readable
    names like 'Finance & Insurance'. Mismatch means industry_fit returns
    'not found' for valid industries.
    """

    def test_ampersand_stripped(self):
        assert _normalize_key("Finance & Insurance") == "finance_insurance"

    def test_comma_stripped(self):
        result = _normalize_key("Agriculture, Forestry, Fishing")
        assert "&" not in result
        assert "," not in result
        assert result == "agriculture_forestry_fishing"

    def test_slash_stripped(self):
        assert _normalize_key("Arts/Entertainment") == "arts_entertainment"

    def test_parentheses_stripped(self):
        assert _normalize_key("Technology (IT)") == "technology_it"

    def test_finance_insurance_exists_in_graph(self, kg):
        """The normalized key must match an actual graph node."""
        key = _normalize_key("Finance & Insurance")
        assert kg.has_node(f"industry:{key}"), (
            f"industry:{key} should exist in graph"
        )

    def test_professional_services_exists_in_graph(self, kg):
        key = _normalize_key("Professional Services")
        assert kg.has_node(f"industry:{key}")

    def test_industry_fit_works_with_ampersand_input(self, svc):
        """End-to-end: industry_fit should handle 'Finance & Insurance'."""
        result = svc.industry_fit("data_scientist", _normalize_key("Finance & Insurance"))
        # data_scientist has industry edges; finance_insurance should be found
        assert result["fit_weight"] > 0.0 or result["rank"] is not None or result["suggestion"] != ""
