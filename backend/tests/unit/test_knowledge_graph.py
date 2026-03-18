# backend/tests/unit/test_knowledge_graph.py
"""
Unit tests for the Knowledge Graph Layer (Phase 1).

Tests structural invariants, weight bounds, filtering, person/job
injection, singleton behavior, and idempotence.

Uses session-scoped fixtures to load OntologyCache and build graph once.
"""

import pytest
from core.knowledge_graph import (
    NodeType,
    EdgeType,
    NodeMeta,
    Edge,
    KnowledgeGraph,
    build_knowledge_graph,
    inject_person_node,
    inject_job_node,
    get_knowledge_graph,
    reset_knowledge_graph,
    HIERARCHY_WEIGHT,
    JOB_EDGE_WEIGHT,
    DEFAULT_PERSON_CONFIDENCE,
    _clamp,
)
from core.ontology_cache import OntologyCache


# ============================================
# SESSION-SCOPED FIXTURES
# Load OntologyCache once, build graph once.
# ============================================

@pytest.fixture(scope="session")
def ontology_cache() -> OntologyCache:
    """Load the OntologyCache once for all tests in this module."""
    cache = OntologyCache()
    cache.load_all_ontologies()
    return cache


@pytest.fixture(scope="session")
def knowledge_graph(ontology_cache: OntologyCache) -> KnowledgeGraph:
    """Build the KnowledgeGraph once from the loaded cache."""
    kg = build_knowledge_graph(ontology_cache)
    if kg.node_count == 0:
        pytest.skip("Knowledge graph is empty (ontology data missing or schema changed). Skip KG tests.")
    return kg


# Per-test fixture: fresh empty graph for mutation tests
@pytest.fixture
def empty_graph() -> KnowledgeGraph:
    return KnowledgeGraph()


# ============================================
# 1. STRUCTURAL INVARIANTS
# ============================================

class TestStructuralInvariants:
    """Verify graph structure matches ontology data."""

    def test_node_count_positive(self, knowledge_graph: KnowledgeGraph):
        assert knowledge_graph.node_count > 0

    def test_edge_count_positive(self, knowledge_graph: KnowledgeGraph):
        assert knowledge_graph.edge_count > 0

    def test_all_base_node_types_present(
        self, knowledge_graph: KnowledgeGraph
    ):
        """All 7 taxonomy NodeTypes must have at least one node."""
        stats = knowledge_graph.stats()
        base_types = {
            "industry", "profession", "education", "skill",
            "location", "language", "career_level",
        }
        present_types = set(stats["nodes_by_type"].keys())
        missing = base_types - present_types
        assert not missing, f"Missing node types: {missing}"

    def test_expected_edge_types_present(
        self, knowledge_graph: KnowledgeGraph
    ):
        """Cross-mapping and hierarchy EdgeTypes must be present."""
        stats = knowledge_graph.stats()
        # At minimum, these edge types should exist in a loaded ontology
        expected = {
            "edu_profession", "profession_edu",
            "profession_industry", "industry_profession",
            "edu_industry", "industry_edu",
            "profession_skill", "skill_profession",
            "career_transition",
            "industry_hierarchy", "profession_hierarchy",
            "education_hierarchy", "location_hierarchy",
        }
        present = set(stats["edges_by_type"].keys())
        missing = expected - present
        assert not missing, f"Missing edge types: {missing}"

    def test_no_dangling_edges(self, knowledge_graph: KnowledgeGraph):
        """Every edge.src and edge.dst must exist as nodes."""
        for node_id in list(knowledge_graph._adjacency.keys()):
            for edge in knowledge_graph._adjacency[node_id]:
                assert knowledge_graph.has_node(edge.src), (
                    f"Dangling src: {edge.src}"
                )
                assert knowledge_graph.has_node(edge.dst), (
                    f"Dangling dst: {edge.dst}"
                )

    def test_industry_node_count_matches_taxonomy(
        self,
        knowledge_graph: KnowledgeGraph,
        ontology_cache: OntologyCache,
    ):
        """Industry node count should match flattened taxonomy entries."""
        expected = len(
            ontology_cache.industry_taxonomy.get("industries", {})
        )
        stats = knowledge_graph.stats()
        actual = stats["nodes_by_type"].get("industry", 0)
        assert actual == expected

    def test_profession_node_count_matches_taxonomy(
        self,
        knowledge_graph: KnowledgeGraph,
        ontology_cache: OntologyCache,
    ):
        """Profession node count should match flattened taxonomy entries."""
        expected = len(
            ontology_cache.profession_taxonomy.get("professions", {})
        )
        stats = knowledge_graph.stats()
        actual = stats["nodes_by_type"].get("profession", 0)
        assert actual == expected

    def test_education_node_count_matches_taxonomy(
        self,
        knowledge_graph: KnowledgeGraph,
        ontology_cache: OntologyCache,
    ):
        """Education node count should match flattened taxonomy entries."""
        expected = len(
            ontology_cache.education_taxonomy.get("fields", {})
        )
        stats = knowledge_graph.stats()
        actual = stats["nodes_by_type"].get("education", 0)
        assert actual == expected


# ============================================
# 2. WEIGHT BOUNDS
# ============================================

class TestWeightBounds:
    """All weights must be in [0.0, 1.0]."""

    def test_all_weights_in_range(self, knowledge_graph: KnowledgeGraph):
        for edges in knowledge_graph._adjacency.values():
            for edge in edges:
                assert 0.0 <= edge.weight <= 1.0, (
                    f"Weight out of range: {edge.edge_type.value} "
                    f"{edge.src} -> {edge.dst} = {edge.weight}"
                )

    def test_hierarchy_edges_have_fixed_weight(
        self, knowledge_graph: KnowledgeGraph
    ):
        """All hierarchy edges must have weight == HIERARCHY_WEIGHT."""
        hierarchy_types = {
            EdgeType.INDUSTRY_HIERARCHY,
            EdgeType.PROFESSION_HIERARCHY,
            EdgeType.EDUCATION_HIERARCHY,
            EdgeType.LOCATION_HIERARCHY,
        }
        for edges in knowledge_graph._adjacency.values():
            for edge in edges:
                if edge.edge_type in hierarchy_types:
                    assert edge.weight == HIERARCHY_WEIGHT, (
                        f"Hierarchy edge weight != {HIERARCHY_WEIGHT}: "
                        f"{edge.src} -> {edge.dst} = {edge.weight}"
                    )


# ============================================
# 3. WEIGHT DISTRIBUTION SANITY
# ============================================

class TestWeightDistribution:
    """Each EdgeType should have some weight variance (not all 0 or all 1)."""

    def test_cross_mapping_weights_have_variance(
        self, knowledge_graph: KnowledgeGraph
    ):
        """For each cross-mapping EdgeType with >5 edges,
        verify at least 2 distinct weight values."""
        stats = knowledge_graph.stats()
        cross_mapping_types = {
            "edu_profession", "profession_edu",
            "profession_industry", "industry_profession",
            "edu_industry", "industry_edu",
            "profession_skill", "skill_profession",
        }
        for etype_val in cross_mapping_types:
            ws = stats["weight_stats_by_type"].get(etype_val, {})
            if ws.get("count", 0) > 5:
                assert ws["min"] != ws["max"], (
                    f"No weight variance for {etype_val}: "
                    f"all weights = {ws['min']}"
                )


# ============================================
# 4. SPECIFIC KNOWN MAPPINGS
# ============================================

class TestSpecificMappings:
    """Verify known pairs from ontology data have expected edges."""

    def test_edu_to_profession_edge_exists(
        self, knowledge_graph: KnowledgeGraph
    ):
        """An education node with E2P mappings should have edges."""
        # Find any education node that has EDU_PROFESSION edges
        found = False
        for node_id in knowledge_graph._nodes:
            if not node_id.startswith("education:"):
                continue
            edges = knowledge_graph.get_neighbors(
                node_id, edge_type=EdgeType.EDU_PROFESSION
            )
            if edges:
                found = True
                break
        assert found, "Expected at least one education node with edu_profession edges"

    def test_software_engineer_has_skill_edges(
        self, knowledge_graph: KnowledgeGraph
    ):
        """software_engineer profession -> skill edges should exist."""
        src = "profession:software_engineer"
        if not knowledge_graph.has_node(src):
            pytest.skip("software_engineer profession node not in ontology")
        edges = knowledge_graph.get_neighbors(
            src, edge_type=EdgeType.PROFESSION_SKILL
        )
        assert len(edges) > 0, (
            "Expected profession_skill edges from software_engineer"
        )

    def test_career_transition_exists(
        self, knowledge_graph: KnowledgeGraph
    ):
        """At least one career transition edge should exist."""
        stats = knowledge_graph.stats()
        ct_count = stats["edges_by_type"].get("career_transition", 0)
        assert ct_count > 0, "Expected career_transition edges"


# ============================================
# 5. HIERARCHY BEHAVIOR
# ============================================

class TestHierarchy:
    """Hierarchy edges are bidirectional with no self-loops."""

    def test_hierarchy_bidirectional(
        self, knowledge_graph: KnowledgeGraph
    ):
        """For any parent->child hierarchy edge, a child->parent must exist."""
        hierarchy_types = {
            EdgeType.INDUSTRY_HIERARCHY,
            EdgeType.PROFESSION_HIERARCHY,
            EdgeType.EDUCATION_HIERARCHY,
            EdgeType.LOCATION_HIERARCHY,
        }
        for edges_list in knowledge_graph._adjacency.values():
            for edge in edges_list:
                if edge.edge_type not in hierarchy_types:
                    continue
                # Check reverse exists
                reverse = knowledge_graph.get_edges_between(
                    edge.dst, edge.src, edge_type=edge.edge_type
                )
                assert len(reverse) > 0, (
                    f"Missing reverse hierarchy edge: "
                    f"{edge.dst} -> {edge.src} ({edge.edge_type.value})"
                )

    def test_no_self_loops_in_hierarchy(
        self, knowledge_graph: KnowledgeGraph
    ):
        """No hierarchy edge should have src == dst."""
        hierarchy_types = {
            EdgeType.INDUSTRY_HIERARCHY,
            EdgeType.PROFESSION_HIERARCHY,
            EdgeType.EDUCATION_HIERARCHY,
            EdgeType.LOCATION_HIERARCHY,
        }
        for edges_list in knowledge_graph._adjacency.values():
            for edge in edges_list:
                if edge.edge_type in hierarchy_types:
                    assert edge.src != edge.dst, (
                        f"Self-loop in hierarchy: {edge.src}"
                    )


# ============================================
# 6. get_neighbors FILTERING
# ============================================

class TestGetNeighbors:
    """Test all filter branches of get_neighbors()."""

    def test_none_edge_type_returns_all(
        self, knowledge_graph: KnowledgeGraph
    ):
        """edge_type=None returns all outgoing edges."""
        # Find a node with edges
        for node_id, edges in knowledge_graph._adjacency.items():
            if len(edges) > 2:
                result = knowledge_graph.get_neighbors(node_id)
                assert len(result) == len(edges)
                break

    def test_single_edge_type_filter(
        self, knowledge_graph: KnowledgeGraph
    ):
        """Single EdgeType filters correctly."""
        src = "profession:software_engineer"
        if not knowledge_graph.has_node(src):
            pytest.skip("software_engineer not in ontology")

        skill_edges = knowledge_graph.get_neighbors(
            src, edge_type=EdgeType.PROFESSION_SKILL
        )
        for e in skill_edges:
            assert e.edge_type == EdgeType.PROFESSION_SKILL

    def test_sequence_edge_type_filter(
        self, knowledge_graph: KnowledgeGraph
    ):
        """Sequence[EdgeType] filters correctly."""
        src = "profession:software_engineer"
        if not knowledge_graph.has_node(src):
            pytest.skip("software_engineer not in ontology")

        allowed = [EdgeType.PROFESSION_SKILL, EdgeType.CAREER_TRANSITION]
        edges = knowledge_graph.get_neighbors(src, edge_type=allowed)
        for e in edges:
            assert e.edge_type in allowed

    def test_min_weight_filter(self, knowledge_graph: KnowledgeGraph):
        """min_weight excludes low-weight edges."""
        # Find a node with edges
        for node_id, edges_list in knowledge_graph._adjacency.items():
            if len(edges_list) > 3:
                all_edges = knowledge_graph.get_neighbors(node_id)
                filtered = knowledge_graph.get_neighbors(
                    node_id, min_weight=0.5
                )
                for e in filtered:
                    assert e.weight >= 0.5
                # Filtered should be <= all
                assert len(filtered) <= len(all_edges)
                break

    def test_limit_cap(self, knowledge_graph: KnowledgeGraph):
        """limit caps the number of returned edges."""
        for node_id, edges_list in knowledge_graph._adjacency.items():
            if len(edges_list) > 5:
                result = knowledge_graph.get_neighbors(node_id, limit=3)
                assert len(result) <= 3
                break

    def test_descending_sort_order(self, knowledge_graph: KnowledgeGraph):
        """Results are sorted by weight descending."""
        for node_id, edges_list in knowledge_graph._adjacency.items():
            if len(edges_list) > 3:
                result = knowledge_graph.get_neighbors(node_id)
                for i in range(len(result) - 1):
                    assert result[i].weight >= result[i + 1].weight
                break

    def test_nonexistent_node_returns_empty(
        self, knowledge_graph: KnowledgeGraph
    ):
        """Nonexistent node returns [] (no error)."""
        result = knowledge_graph.get_neighbors("nonexistent:node_xyz")
        assert result == []


# ============================================
# 7. get_edges_between
# ============================================

class TestGetEdgesBetween:
    """Test edge lookup between specific node pairs."""

    def test_known_connected_pair_returns_edges(
        self, knowledge_graph: KnowledgeGraph
    ):
        """A known connected pair should return edges."""
        # Find any edge and check between
        for edges_list in knowledge_graph._adjacency.values():
            if edges_list:
                edge = edges_list[0]
                result = knowledge_graph.get_edges_between(
                    edge.src, edge.dst
                )
                assert len(result) > 0
                return
        pytest.fail("No edges found in graph")

    def test_unrelated_pair_returns_empty(
        self, knowledge_graph: KnowledgeGraph
    ):
        """Two nodes with no direct edge return []."""
        result = knowledge_graph.get_edges_between(
            "language:english", "career_level:IC1"
        )
        assert result == []

    def test_edge_type_filter_works(
        self, knowledge_graph: KnowledgeGraph
    ):
        """edge_type filter narrows results."""
        for edges_list in knowledge_graph._adjacency.values():
            for edge in edges_list:
                # Find a pair with a known edge type
                filtered = knowledge_graph.get_edges_between(
                    edge.src, edge.dst, edge_type=edge.edge_type
                )
                assert all(
                    e.edge_type == edge.edge_type for e in filtered
                )
                return


# ============================================
# 8. PERSON / JOB INJECTION
# ============================================

class TestPersonInjection:
    """Test inject_person_node creates correct nodes and edges."""

    def test_creates_person_node(
        self, knowledge_graph: KnowledgeGraph
    ):
        """Person node is created with correct type."""
        node_id = inject_person_node(
            knowledge_graph,
            user_id="test_user_001",
            normalized_fields={},
            normalization_metadata={"field_results": {}},
        )
        assert node_id == "person:test_user_001"
        node = knowledge_graph.get_node(node_id)
        assert node is not None
        assert node.node_type == NodeType.PERSON

    def test_creates_edges_from_field_results(
        self, knowledge_graph: KnowledgeGraph
    ):
        """Edges are created for valid field results."""
        # Pick an industry key that exists
        industry_node = None
        for nid in knowledge_graph._nodes:
            if nid.startswith("industry:"):
                industry_node = nid
                break
        if not industry_node:
            pytest.skip("No industry nodes")

        industry_key = industry_node.split(":", 1)[1]
        node_id = inject_person_node(
            knowledge_graph,
            user_id="test_user_002",
            normalized_fields={"target_industry": industry_key},
            normalization_metadata={
                "field_results": {
                    "target_industry": {
                        "normalized_key": industry_key,
                        "confidence": 0.9,
                    }
                }
            },
        )

        edges = knowledge_graph.get_neighbors(
            node_id, edge_type=EdgeType.PERSON_INDUSTRY
        )
        assert len(edges) > 0
        assert edges[0].dst == industry_node
        assert edges[0].weight == pytest.approx(0.9)

    def test_handles_missing_fields_gracefully(
        self, knowledge_graph: KnowledgeGraph
    ):
        """Missing or empty field results don't cause errors."""
        node_id = inject_person_node(
            knowledge_graph,
            user_id="test_user_003",
            normalized_fields={},
            normalization_metadata={
                "field_results": {
                    "target_industry": {},
                    "nonexistent_field": {"normalized_key": "xyz"},
                }
            },
        )
        # Should exist with no edges (fields empty or unknown)
        assert knowledge_graph.has_node(node_id)

    def test_handles_unknown_ontology_keys(
        self, knowledge_graph: KnowledgeGraph
    ):
        """Unknown ontology keys don't create edges (no errors)."""
        node_id = inject_person_node(
            knowledge_graph,
            user_id="test_user_004",
            normalized_fields={},
            normalization_metadata={
                "field_results": {
                    "target_industry": {
                        "normalized_key": "totally_fake_industry_xyz",
                        "confidence": 0.8,
                    }
                }
            },
        )
        edges = knowledge_graph.get_neighbors(
            node_id, edge_type=EdgeType.PERSON_INDUSTRY
        )
        assert len(edges) == 0


class TestJobInjection:
    """Test inject_job_node creates correct nodes and edges."""

    def test_creates_job_node(
        self, knowledge_graph: KnowledgeGraph
    ):
        """Job node is created with correct type."""
        node_id = inject_job_node(
            knowledge_graph,
            job_id="job_001",
            company_data={"name": "TestCorp"},
            normalized_keys={},
        )
        assert node_id == "job:job_001"
        node = knowledge_graph.get_node(node_id)
        assert node is not None
        assert node.node_type == NodeType.JOB

    def test_creates_edges_with_job_weight(
        self, knowledge_graph: KnowledgeGraph
    ):
        """Job edges use JOB_EDGE_WEIGHT."""
        industry_node = None
        for nid in knowledge_graph._nodes:
            if nid.startswith("industry:"):
                industry_node = nid
                break
        if not industry_node:
            pytest.skip("No industry nodes")

        industry_key = industry_node.split(":", 1)[1]
        node_id = inject_job_node(
            knowledge_graph,
            job_id="job_002",
            company_data={"name": "IndustryCorp"},
            normalized_keys={"industry": industry_key},
        )
        edges = knowledge_graph.get_neighbors(
            node_id, edge_type=EdgeType.JOB_INDUSTRY
        )
        assert len(edges) > 0
        assert edges[0].weight == JOB_EDGE_WEIGHT


# ============================================
# 9. SINGLETON
# ============================================

class TestSingleton:
    """Test get_knowledge_graph singleton behavior."""

    def test_returns_same_instance(self):
        """get_knowledge_graph() returns the same instance on repeat calls."""
        reset_knowledge_graph()
        try:
            kg1 = get_knowledge_graph()
            kg2 = get_knowledge_graph()
            assert kg1 is kg2
        finally:
            reset_knowledge_graph()

    def test_reset_clears_instance(self):
        """reset_knowledge_graph() clears the cached instance."""
        reset_knowledge_graph()
        try:
            kg1 = get_knowledge_graph()
            reset_knowledge_graph()
            kg2 = get_knowledge_graph()
            assert kg1 is not kg2
        finally:
            reset_knowledge_graph()


# ============================================
# 10. IDEMPOTENCE
# ============================================

class TestIdempotence:
    """Building graph twice from same cache produces identical stats."""

    def test_identical_stats_on_rebuild(
        self, ontology_cache: OntologyCache
    ):
        kg1 = build_knowledge_graph(ontology_cache)
        kg2 = build_knowledge_graph(ontology_cache)

        s1 = kg1.stats()
        s2 = kg2.stats()

        assert s1["node_count"] == s2["node_count"]
        assert s1["edge_count"] == s2["edge_count"]
        assert s1["nodes_by_type"] == s2["nodes_by_type"]
        assert s1["edges_by_type"] == s2["edges_by_type"]

        # Weight stats should match (same data → same weights)
        for etype in s1["weight_stats_by_type"]:
            w1 = s1["weight_stats_by_type"][etype]
            w2 = s2["weight_stats_by_type"][etype]
            assert w1["count"] == w2["count"]
            assert w1["min"] == pytest.approx(w2["min"])
            assert w1["max"] == pytest.approx(w2["max"])
            assert w1["avg"] == pytest.approx(w2["avg"])


# ============================================
# BASIC DATA STRUCTURE TESTS
# ============================================

class TestDataStructures:
    """Test NodeMeta, Edge, and KnowledgeGraph primitives."""

    def test_add_node_duplicate_raises(self, empty_graph: KnowledgeGraph):
        node = NodeMeta(
            node_id="test:1",
            node_type=NodeType.SKILL,
            canonical_name="Test",
        )
        empty_graph.add_node(node)
        with pytest.raises(ValueError, match="Duplicate"):
            empty_graph.add_node(node)

    def test_add_edge_missing_src_raises(self, empty_graph: KnowledgeGraph):
        dst_node = NodeMeta(
            node_id="test:dst",
            node_type=NodeType.SKILL,
            canonical_name="Dst",
        )
        empty_graph.add_node(dst_node)
        edge = Edge(
            src="test:missing", dst="test:dst",
            edge_type=EdgeType.PROFESSION_SKILL,
            weight=0.5,
        )
        with pytest.raises(ValueError, match="src not found"):
            empty_graph.add_edge(edge)

    def test_add_edge_missing_dst_raises(self, empty_graph: KnowledgeGraph):
        src_node = NodeMeta(
            node_id="test:src",
            node_type=NodeType.SKILL,
            canonical_name="Src",
        )
        empty_graph.add_node(src_node)
        edge = Edge(
            src="test:src", dst="test:missing",
            edge_type=EdgeType.PROFESSION_SKILL,
            weight=0.5,
        )
        with pytest.raises(ValueError, match="dst not found"):
            empty_graph.add_edge(edge)

    def test_clamp_function(self):
        assert _clamp(-0.5) == 0.0
        assert _clamp(0.5) == 0.5
        assert _clamp(1.5) == 1.0
        assert _clamp(0.0) == 0.0
        assert _clamp(1.0) == 1.0

    def test_node_meta_is_frozen(self):
        node = NodeMeta(
            node_id="test:frozen",
            node_type=NodeType.SKILL,
            canonical_name="Frozen",
        )
        with pytest.raises(AttributeError):
            node.canonical_name = "Changed"

    def test_edge_is_frozen(self):
        edge = Edge(
            src="a", dst="b",
            edge_type=EdgeType.PROFESSION_SKILL,
            weight=0.5,
        )
        with pytest.raises(AttributeError):
            edge.weight = 0.9
