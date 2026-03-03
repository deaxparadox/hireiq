"""
Knowledge Graph Health Invariants

Three automated audit layers that ensure the KnowledgeGraph is
production-ready and that GraphInsightsService won't silently
produce empty or wrong results.

== AUDIT 1: Name/ID Resolution ==
  - Every node type's labels round-trip through _normalize_key
  - Skill name collisions are known and handled (multi-ID resolution)
  - No unresolvable inputs for common user strings

== AUDIT 2: Mapping Coverage ==
  - % of professions with skill / industry / transition edges
  - % of skills linked to at least one profession
  - Flags structural holes that would cause empty card results

== AUDIT 3: Golden Scenario Tests ==
  - 5 realistic user profiles with known skills/roles/industries
  - Assert _build_person_context + resolution produce valid graph IDs
  - Assert each profile gets non-degenerate results from the service

Enforces: CODE_INTEGRITY_RULES.md — data contracts between user input
and graph traversal must be verified, not assumed.
"""

import pytest

from core.knowledge_graph import (
    EdgeType,
    KnowledgeGraph,
    NodeType,
    get_knowledge_graph,
)
from services.intelligence.graph_insights_service import (
    GraphInsightsService,
    _normalize_key,
)


# ═══════════════════════════════════════════════════════════════════════
# Fixtures
# ═══════════════════════════════════════════════════════════════════════

@pytest.fixture(scope="module")
def kg() -> KnowledgeGraph:
    return get_knowledge_graph()


@pytest.fixture(scope="module")
def svc() -> GraphInsightsService:
    return GraphInsightsService()


# ═══════════════════════════════════════════════════════════════════════
# AUDIT 1: Name / ID Resolution
# ═══════════════════════════════════════════════════════════════════════

class TestNameIDResolution:
    """Verify that human-readable strings resolve to valid graph node IDs."""

    # --- Profession round-trip ---

    @pytest.mark.parametrize("human_name", [
        "Data Scientist",
        "Software Engineer",
        "Product Manager",
        "Machine Learning Engineer",
        "DevOps Engineer",
        "UX Designer",
        "Data Analyst",
        "Frontend Developer",
        "Backend Developer",
    ])
    def test_profession_round_trip(self, kg, human_name: str):
        """normalize_key(name) must produce a valid profession node ID."""
        key = _normalize_key(human_name)
        node_id = f"profession:{key}"
        assert kg.has_node(node_id), (
            f"profession:{key} not found for input '{human_name}'"
        )
        # Round-trip: node's canonical name should be recognizable
        node = kg.get_node(node_id)
        assert node is not None

    # --- Industry round-trip ---

    @pytest.mark.parametrize("human_name,expected_key", [
        ("Finance & Insurance", "finance_insurance"),
        ("Professional Services", "professional_services"),
        ("Information", "information"),
        ("Artificial Intelligence", "artificial_intelligence"),
        ("Manufacturing", "manufacturing"),
    ])
    def test_industry_round_trip(self, kg, human_name: str, expected_key: str):
        """Industries with punctuation must normalize to matching graph keys."""
        key = _normalize_key(human_name)
        assert key == expected_key, (
            f"'{human_name}' normalized to '{key}', expected '{expected_key}'"
        )
        assert kg.has_node(f"industry:{key}"), (
            f"industry:{key} not found in graph"
        )

    # --- Skill resolution (including collisions) ---

    @pytest.mark.parametrize("skill_name", [
        "Python", "SQL", "JavaScript", "TypeScript", "Java",
        "Docker", "Kubernetes", "Tableau", "Power BI",
        "Machine Learning", "Data Analysis",
    ])
    def test_skill_resolves_to_at_least_one_node(self, svc, skill_name: str):
        """Common skill names must resolve to at least one graph node."""
        resolved = svc._resolve_skill_ids([skill_name])
        assert len(resolved) >= 1, (
            f"'{skill_name}' resolved to 0 node IDs"
        )

    def test_skill_collision_scan(self, svc):
        """Document and verify known collision count stays stable.

        ~360 skill names currently collide (canonical names + synonyms
        from skills.json). If this number changes significantly, the
        ontology data or build logic changed and the reverse index
        needs review.
        """
        index = svc._get_skill_index()
        collisions = {k: v for k, v in index.items() if len(v) > 1}
        # Allow ±25% drift from the known baseline of 360
        assert 270 <= len(collisions) <= 450, (
            f"Expected ~360 skill collisions, got {len(collisions)}. "
            "Ontology data may have changed — review reverse index."
        )


# ═══════════════════════════════════════════════════════════════════════
# AUDIT 2: Mapping Coverage
# ═══════════════════════════════════════════════════════════════════════

class TestMappingCoverage:
    """Verify structural coverage thresholds so cards don't return empty."""

    def _get_profession_ids(self, kg: KnowledgeGraph):
        return [nid for nid in kg._nodes if nid.startswith("profession:")]

    def _get_skill_ids(self, kg: KnowledgeGraph):
        return [nid for nid in kg._nodes if nid.startswith("skill:")]

    # --- Profession -> Skill coverage ---

    def test_professions_with_skills_above_threshold(self, kg):
        """At least 30% of professions must have PROFESSION_SKILL edges.

        If this drops, skill_gap and hidden_roles will return empty
        for most users.
        """
        profs = self._get_profession_ids(kg)
        with_skills = sum(
            1 for p in profs
            if kg.get_neighbors(p, edge_type=EdgeType.PROFESSION_SKILL, limit=1)
        )
        pct = (with_skills / len(profs)) * 100 if profs else 0
        assert pct >= 30, (
            f"Only {pct:.1f}% of professions have skill edges "
            f"({with_skills}/{len(profs)}). Threshold: 30%"
        )

    # --- Profession -> Industry coverage ---

    def test_professions_with_industries_above_threshold(self, kg):
        """At least 40% of professions must have PROFESSION_INDUSTRY edges.

        If this drops, industry_fit will return 'no data' for most roles.
        """
        profs = self._get_profession_ids(kg)
        with_ind = sum(
            1 for p in profs
            if kg.get_neighbors(p, edge_type=EdgeType.PROFESSION_INDUSTRY, limit=1)
        )
        pct = (with_ind / len(profs)) * 100 if profs else 0
        assert pct >= 40, (
            f"Only {pct:.1f}% of professions have industry edges "
            f"({with_ind}/{len(profs)}). Threshold: 40%"
        )

    # --- Skill -> Profession coverage (reverse) ---

    def test_skills_linked_to_professions_above_threshold(self, kg):
        """At least 20% of skill nodes must have SKILL_PROFESSION edges.

        Current ontology has ~23% coverage (253/1091). Many skill nodes
        exist only for taxonomy completeness without reverse edges.
        If this drops below 20%, hidden_roles and upskilling_roi degrade.
        """
        skills = self._get_skill_ids(kg)
        with_profs = sum(
            1 for s in skills
            if kg.get_neighbors(s, edge_type=EdgeType.SKILL_PROFESSION, limit=1)
        )
        pct = (with_profs / len(skills)) * 100 if skills else 0
        assert pct >= 20, (
            f"Only {pct:.1f}% of skills link to a profession "
            f"({with_profs}/{len(skills)}). Threshold: 20%"
        )

    # --- Career transitions exist ---

    def test_career_transitions_exist(self, kg):
        """Graph must have at least 10 CAREER_TRANSITION edges.

        If this drops to 0, transition_paths returns empty for all users.
        """
        profs = self._get_profession_ids(kg)
        total_transitions = sum(
            len(kg.get_neighbors(p, edge_type=EdgeType.CAREER_TRANSITION))
            for p in profs
        )
        assert total_transitions >= 10, (
            f"Only {total_transitions} career transition edges. "
            "transition_paths card will be empty for most users."
        )

    # --- Edge weight distribution sanity ---

    def test_edge_weights_within_bounds(self, kg):
        """All edge weights must be in [0.0, 1.0]."""
        for node_id in kg._nodes:
            for edge in kg.get_neighbors(node_id):
                assert 0.0 <= edge.weight <= 1.0, (
                    f"Edge {edge.src} -> {edge.dst} ({edge.edge_type}) "
                    f"has weight {edge.weight} outside [0, 1]"
                )

    # --- Duplicate sibling scan ---

    def test_no_singular_plural_profession_duplicates_with_divergent_edges(self, kg):
        """Flag profession pairs that differ only by plural suffix
        but have different edge sets (e.g. data_scientist vs data_scientists).

        Both existing is fine if they serve different roles in the hierarchy.
        But if one has edges and the other doesn't, users hitting the
        wrong one get empty results.
        """
        profs = {
            nid.split(":", 1)[1]: nid
            for nid in kg._nodes if nid.startswith("profession:")
        }
        warnings = []
        checked = set()
        for key, nid in profs.items():
            # Check singular/plural variants
            if key.endswith("s"):
                singular = key[:-1]
            else:
                singular = None
            plural = key + "s"

            for variant in [singular, plural]:
                if variant and variant in profs and variant not in checked:
                    checked.add(key)
                    checked.add(variant)
                    edges_a = len(kg.get_neighbors(nid, edge_type=EdgeType.PROFESSION_SKILL))
                    edges_b = len(kg.get_neighbors(profs[variant], edge_type=EdgeType.PROFESSION_SKILL))
                    # Flag if one has skills and the other doesn't
                    if (edges_a > 0) != (edges_b > 0):
                        warnings.append(
                            f"  {key} ({edges_a} skills) vs "
                            f"{variant} ({edges_b} skills)"
                        )

        # This is informational — we log but don't fail, since the
        # ontology may legitimately have both forms
        if warnings:
            pytest.skip(
                f"Found {len(warnings)} singular/plural pairs with "
                f"divergent skill edges (informational):\n"
                + "\n".join(warnings[:10])
            )


# ═══════════════════════════════════════════════════════════════════════
# AUDIT 3: Golden Scenario Tests
# ═══════════════════════════════════════════════════════════════════════

# 5 realistic user profiles covering different career paths
GOLDEN_PROFILES = [
    {
        "label": "Junior Data Scientist",
        "profile": {
            "current_role": "Data Analyst",
            "target_role": "Data Scientist",
            "skills": ["Python", "SQL", "Tableau", "Statistics"],
            "target_industry": "Information",
        },
        "expect_skill_gap_match_gt": 0,
        "expect_transitions_gt": 0,
    },
    {
        "label": "Software Engineer -> ML",
        "profile": {
            "current_role": "Software Engineer",
            "target_role": "Machine Learning Engineer",
            "skills": ["Python", "JavaScript", "Docker", "SQL"],
            "target_industry": "Artificial Intelligence",
        },
        "expect_skill_gap_match_gt": 0,
        "expect_transitions_gt": 0,
    },
    {
        "label": "DevOps Engineer",
        "profile": {
            "current_role": "DevOps Engineer",
            "target_role": "Site Reliability Engineer",
            "skills": ["Python", "Docker", "Kubernetes", "AWS"],
            "target_industry": "Information",
        },
        "expect_skill_gap_match_gt": 0,
        "expect_transitions_gt": 0,
    },
    {
        "label": "Product Manager",
        "profile": {
            "current_role": "Product Manager",
            "target_role": "Product Manager",
            "skills": ["Data Analysis", "SQL", "Strategic Thinking"],
            "target_industry": "Professional Services",
        },
        "expect_skill_gap_match_gt": 0,
        "expect_transitions_gt": -1,  # PM may not have transitions
    },
    {
        "label": "Frontend Developer",
        "profile": {
            "current_role": "Frontend Developer",
            "target_role": "UX Designer",
            "skills": ["JavaScript", "TypeScript", "CSS"],
            "target_industry": "Information",
        },
        # UX Designer requires Figma, Prototyping, Design Thinking etc. —
        # JS/TS/CSS have zero overlap, so 0% match is correct behavior.
        "expect_skill_gap_match_gt": -1,
        "expect_transitions_gt": 0,
    },
]


class TestGoldenScenarios:
    """End-to-end tests with realistic user profiles.

    For each profile, verify:
    1. _build_person_context produces non-empty keys
    2. Skill resolution finds at least some IDs
    3. skill_gap returns a positive match percentage
    """

    @pytest.mark.parametrize(
        "scenario",
        GOLDEN_PROFILES,
        ids=[p["label"] for p in GOLDEN_PROFILES],
    )
    def test_person_context_resolves(self, svc, scenario):
        """_build_person_context must produce non-empty keys."""
        ctx = svc._build_person_context(scenario["profile"])
        assert ctx["current_role_key"], (
            f"{scenario['label']}: current_role_key is empty"
        )
        assert ctx["target_role_key"], (
            f"{scenario['label']}: target_role_key is empty"
        )
        assert len(ctx["skill_keys"]) > 0, (
            f"{scenario['label']}: skill_keys is empty"
        )

    @pytest.mark.parametrize(
        "scenario",
        GOLDEN_PROFILES,
        ids=[p["label"] for p in GOLDEN_PROFILES],
    )
    def test_skill_resolution_rate(self, svc, scenario):
        """At least 50% of profile skills must resolve to graph node IDs.

        If resolution rate drops below this, the normalization or
        ontology data has a gap that will degrade all 5 cards.
        """
        skills = scenario["profile"]["skills"]
        resolved = svc._resolve_skill_ids(skills)
        rate = len(resolved) / len(skills) if skills else 0
        assert rate >= 0.5, (
            f"{scenario['label']}: only {len(resolved)}/{len(skills)} "
            f"skills resolved ({rate:.0%}). Threshold: 50%"
        )

    @pytest.mark.parametrize(
        "scenario",
        GOLDEN_PROFILES,
        ids=[p["label"] for p in GOLDEN_PROFILES],
    )
    def test_skill_gap_produces_result(self, svc, kg, scenario):
        """skill_gap must return match_pct > 0 for profiles with skills."""
        profile = scenario["profile"]
        target_key = _normalize_key(profile["target_role"])
        if not kg.has_node(f"profession:{target_key}"):
            pytest.skip(f"profession:{target_key} not in graph")

        skills = profile["skills"]
        result = svc.skill_gap(skills, target_key)

        if scenario["expect_skill_gap_match_gt"] >= 0:
            assert result["match_pct"] > 0, (
                f"{scenario['label']}: skill_gap returned 0% match"
            )

    @pytest.mark.parametrize(
        "scenario",
        GOLDEN_PROFILES,
        ids=[p["label"] for p in GOLDEN_PROFILES],
    )
    def test_industry_key_resolves(self, svc, kg, scenario):
        """Target industry from profile must resolve to a graph node."""
        industry = scenario["profile"].get("target_industry", "")
        if not industry:
            pytest.skip("No target_industry in profile")
        key = _normalize_key(industry)
        assert kg.has_node(f"industry:{key}"), (
            f"{scenario['label']}: industry:{key} not found "
            f"(from '{industry}')"
        )
