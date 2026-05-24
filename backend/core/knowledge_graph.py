# backend/core/knowledge_graph.py
"""
Unified Knowledge Graph Layer — Phase 1

A read-only, traversable graph built from OntologyCache data.
Sits alongside ontology_cache.py as a pure derivative layer.
Never mutates source data — all data is copied into new structures.

Architecture:
- build_knowledge_graph() is a pure function: same OntologyCache → identical output
- Person/Job injection is separate from static build (request lifecycle, not startup)
- No live code wiring in Phase 1 — used by tests and debug scripts only
"""

import logging
import math
import time
from dataclasses import dataclass, field
from enum import Enum
from typing import (
    Dict,
    List,
    Optional,
    Sequence,
    Union,
)

logger = logging.getLogger(__name__)


# ============================================
# ENUMS
# ============================================

class NodeType(str, Enum):
    """Types of nodes in the knowledge graph."""
    INDUSTRY = "industry"
    PROFESSION = "profession"
    EDUCATION = "education"
    SKILL = "skill"
    LOCATION = "location"
    LANGUAGE = "language"
    CAREER_LEVEL = "career_level"
    PERSON = "person"
    JOB = "job"


class EdgeType(str, Enum):
    """Types of edges in the knowledge graph.

    Cross-mapping edges (13):
      Derived from the 5 cross-mapping JSON files.
    Hierarchy edges (4):
      Parent/child within a single taxonomy.
    Person/Job edges (8):
      Dynamic edges injected at request time.
    """
    # Cross-mapping edges
    EDU_PROFESSION = "edu_profession"
    PROFESSION_EDU = "profession_edu"
    PROFESSION_INDUSTRY = "profession_industry"
    INDUSTRY_PROFESSION = "industry_profession"
    EDU_INDUSTRY = "edu_industry"
    INDUSTRY_EDU = "industry_edu"
    PROFESSION_SKILL = "profession_skill"
    SKILL_PROFESSION = "skill_profession"
    CAREER_TRANSITION = "career_transition"
    INDUSTRY_ADJACENT = "industry_adjacent"

    # Hierarchy edges
    INDUSTRY_HIERARCHY = "industry_hierarchy"
    PROFESSION_HIERARCHY = "profession_hierarchy"
    EDUCATION_HIERARCHY = "education_hierarchy"
    LOCATION_HIERARCHY = "location_hierarchy"

    # Person/Job dynamic edges
    PERSON_INDUSTRY = "person_industry"
    PERSON_PROFESSION = "person_profession"
    PERSON_EDUCATION = "person_education"
    PERSON_LOCATION = "person_location"
    PERSON_SKILL = "person_skill"
    PERSON_LANGUAGE = "person_language"
    PERSON_CAREER_LEVEL = "person_career_level"
    JOB_INDUSTRY = "job_industry"
    JOB_PROFESSION = "job_profession"
    JOB_LOCATION = "job_location"
    JOB_SKILL = "job_skill"


# ============================================
# DATA STRUCTURES
# ============================================

@dataclass(frozen=True, slots=True)
class NodeMeta:
    """Immutable metadata for a graph node."""
    node_id: str
    node_type: NodeType
    canonical_name: str
    standard_codes: Dict[str, str] = field(default_factory=dict)
    attrs: Dict = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class Edge:
    """Immutable directed edge between two nodes."""
    src: str
    dst: str
    edge_type: EdgeType
    weight: float
    attrs: Dict = field(default_factory=dict)


# ============================================
# WEIGHT CONSTANTS
# ============================================

HIERARCHY_WEIGHT = 0.3
JOB_EDGE_WEIGHT = 0.9
DEFAULT_PERSON_CONFIDENCE = 0.7

# Enum-to-numeric mappings for weight formulas
DEMAND_LEVEL_MAP: Dict[str, float] = {
    "low": 0.25,
    "moderate": 0.5,
    "high": 0.75,
    "very_high": 1.0,
}

GROWTH_TREND_MAP: Dict[str, float] = {
    "declining": 0.1,
    "slow_growth": 0.3,
    "stable": 0.5,
    "moderate_growth": 0.7,
    "strong_growth": 0.9,
    "explosive_growth": 1.0,
    # Aliases found in data
    "high_growth": 0.9,
}

SKILL_TYPE_WEIGHT: Dict[str, float] = {
    "required": 1.0,
    "preferred": 0.7,
    "nice_to_have": 0.5,
}

IMPORTANCE_WEIGHT: Dict[str, float] = {
    "critical": 1.0,
    "high": 0.85,
    "medium": 0.7,
    "preferred": 0.7,
    "nice_to_have": 0.5,
}

DIFFICULTY_FACTOR: Dict[str, float] = {
    "easy": 1.0,
    "moderate": 0.85,
    "hard": 0.65,
}


def _clamp(value: float) -> float:
    """Clamp a weight to [0.0, 1.0]."""
    return max(0.0, min(1.0, value))


# ============================================
# KNOWLEDGE GRAPH CLASS
# ============================================

class KnowledgeGraph:
    """
    Unified traversable graph over ontology data.

    All data is copied at construction time — no references
    to OntologyCache internals are retained.
    """

    def __init__(self) -> None:
        self._nodes: Dict[str, NodeMeta] = {}
        self._adjacency: Dict[str, List[Edge]] = {}
        self._build_time_ms: float = 0.0

    # --- Mutation (used only during build) ---

    def add_node(self, node: NodeMeta, allow_duplicate: bool = False) -> None:
        """Add a node.

        Args:
            node: The node to add.
            allow_duplicate: If True, silently skip duplicates instead of
                raising. Needed because ontology data (e.g. skills.json)
                can contain the same ID across multiple subcategories.
        """
        if node.node_id in self._nodes:
            if allow_duplicate:
                return
            raise ValueError(f"Duplicate node_id: {node.node_id}")
        self._nodes[node.node_id] = node
        self._adjacency[node.node_id] = []

    def add_edge(self, edge: Edge) -> None:
        """Add a directed edge. Raises ValueError if src or dst missing."""
        if edge.src not in self._nodes:
            raise ValueError(f"Edge src not found: {edge.src}")
        if edge.dst not in self._nodes:
            raise ValueError(f"Edge dst not found: {edge.dst}")
        self._adjacency[edge.src].append(edge)

    # --- Query ---

    def get_node(self, node_id: str) -> Optional[NodeMeta]:
        return self._nodes.get(node_id)

    def has_node(self, node_id: str) -> bool:
        return node_id in self._nodes

    def get_neighbors(
        self,
        node_id: str,
        edge_type: Optional[Union[EdgeType, Sequence[EdgeType]]] = None,
        min_weight: float = 0.0,
        limit: Optional[int] = None,
    ) -> List[Edge]:
        """Return outgoing edges from node_id, sorted by weight descending.

        Args:
            node_id: Source node. Returns [] for nonexistent nodes.
            edge_type: None=all, single EdgeType, or Sequence[EdgeType].
            min_weight: Exclude edges with weight < min_weight.
            limit: Cap on number of returned edges.
        """
        edges = self._adjacency.get(node_id, [])

        # Filter by edge_type
        if edge_type is not None:
            if isinstance(edge_type, EdgeType):
                edges = [e for e in edges if e.edge_type == edge_type]
            else:
                allowed = set(edge_type)
                edges = [e for e in edges if e.edge_type in allowed]

        # Filter by min_weight
        if min_weight > 0.0:
            edges = [e for e in edges if e.weight >= min_weight]

        # Sort descending by weight
        edges = sorted(edges, key=lambda e: e.weight, reverse=True)

        # Apply limit
        if limit is not None:
            edges = edges[:limit]

        return edges

    def get_edges_between(
        self,
        src: str,
        dst: str,
        edge_type: Optional[Union[EdgeType, Sequence[EdgeType]]] = None,
    ) -> List[Edge]:
        """Return all edges from src to dst, optionally filtered by type."""
        edges = [e for e in self._adjacency.get(src, []) if e.dst == dst]

        if edge_type is not None:
            if isinstance(edge_type, EdgeType):
                edges = [e for e in edges if e.edge_type == edge_type]
            else:
                allowed = set(edge_type)
                edges = [e for e in edges if e.edge_type in allowed]

        return edges

    # --- Properties ---

    @property
    def node_count(self) -> int:
        return len(self._nodes)

    @property
    def edge_count(self) -> int:
        return sum(len(edges) for edges in self._adjacency.values())

    def stats(self) -> Dict:
        """Graph statistics including per-EdgeType weight distributions."""
        nodes_by_type: Dict[str, int] = {}
        for node in self._nodes.values():
            key = node.node_type.value
            nodes_by_type[key] = nodes_by_type.get(key, 0) + 1

        edges_by_type: Dict[str, int] = {}
        weight_accum: Dict[str, List[float]] = {}

        for edge_list in self._adjacency.values():
            for edge in edge_list:
                key = edge.edge_type.value
                edges_by_type[key] = edges_by_type.get(key, 0) + 1
                if key not in weight_accum:
                    weight_accum[key] = []
                weight_accum[key].append(edge.weight)

        weight_stats: Dict[str, Dict] = {}
        for key, weights in weight_accum.items():
            weight_stats[key] = {
                "min": min(weights),
                "max": max(weights),
                "avg": sum(weights) / len(weights),
                "count": len(weights),
            }

        return {
            "node_count": self.node_count,
            "edge_count": self.edge_count,
            "nodes_by_type": nodes_by_type,
            "edges_by_type": edges_by_type,
            "weight_stats_by_type": weight_stats,
            "build_time_ms": self._build_time_ms,
        }


# ============================================
# GRAPH BUILDER — PURE FUNCTION
# ============================================

def build_knowledge_graph(cache: "OntologyCache") -> KnowledgeGraph:
    """Build a KnowledgeGraph from an OntologyCache.

    Pure function: same cache → identical graph.
    Never mutates cache objects — all data is shallow-copied.

    Args:
        cache: A loaded OntologyCache instance.

    Returns:
        A fully constructed KnowledgeGraph.
    """
    start = time.perf_counter()
    graph = KnowledgeGraph()

    # Step 2: Create nodes for all 7 taxonomy types
    _create_industry_nodes(graph, cache)
    _create_profession_nodes(graph, cache)
    _create_education_nodes(graph, cache)
    _create_skill_nodes(graph, cache)
    _create_language_nodes(graph, cache)
    _create_career_level_nodes(graph, cache)
    _create_location_nodes(graph, cache)

    # Step 3: Cross-mapping edges
    skipped = 0
    skipped += _create_edu_profession_edges(graph, cache)
    skipped += _create_profession_industry_edges(graph, cache)
    skipped += _create_industry_profession_edges(graph, cache)
    skipped += _create_edu_industry_edges(graph, cache)
    skipped += _create_skill_profession_edges(graph, cache)
    skipped += _create_career_transition_edges(graph, cache)
    skipped += _create_industry_adjacent_edges(graph, cache)

    # Step 4: Hierarchy edges
    skipped += _create_hierarchy_edges(graph, cache)

    if skipped > 0:
        logger.debug(
            "Knowledge graph build skipped edges for missing nodes",
            extra={"skipped_count": skipped},
        )

    elapsed_ms = (time.perf_counter() - start) * 1000
    graph._build_time_ms = elapsed_ms

    logger.info(
        "Knowledge graph built",
        extra={
            "node_count": graph.node_count,
            "edge_count": graph.edge_count,
            "build_time_ms": round(elapsed_ms, 1),
        },
    )

    return graph


# ============================================
# NODE CREATION HELPERS
# ============================================

def _create_industry_nodes(
    graph: KnowledgeGraph, cache: "OntologyCache"
) -> None:
    industries = cache.industry_taxonomy.get("industries", {})
    for key, data in industries.items():
        if not isinstance(data, dict):
            continue
        codes: Dict[str, str] = {}
        for naics in data.get("naics_codes", []):
            codes[f"naics_{naics}"] = naics
        for nace in data.get("nace_codes", []):
            codes[f"nace_{nace}"] = nace

        graph.add_node(NodeMeta(
            node_id=f"industry:{key}",
            node_type=NodeType.INDUSTRY,
            canonical_name=data.get("canonical_name", key),
            standard_codes=dict(codes),
            attrs={
                "synonyms": list(data.get("synonyms", [])),
                "parent": data.get("parent_industry")
                    or data.get("parent_theme")
                    or data.get("parent_region")
                    or data.get("parent_abbreviation"),
                "depth": data.get("_depth", 0),
            },
        ))


def _create_profession_nodes(
    graph: KnowledgeGraph, cache: "OntologyCache"
) -> None:
    professions = cache.profession_taxonomy.get("professions", {})
    for key, data in professions.items():
        if not isinstance(data, dict):
            continue
        codes: Dict[str, str] = {}
        if data.get("isco_major_group"):
            codes["isco_major"] = str(data["isco_major_group"])
        if data.get("isco_minor_group"):
            codes["isco_minor"] = str(data["isco_minor_group"])

        graph.add_node(NodeMeta(
            node_id=f"profession:{key}",
            node_type=NodeType.PROFESSION,
            canonical_name=data.get("canonical_name", key),
            standard_codes=dict(codes),
            attrs={
                "synonyms": list(data.get("synonyms", [])),
                "parent": data.get("parent_profession"),
                "depth": data.get("_depth", 0),
            },
        ))


def _create_education_nodes(
    graph: KnowledgeGraph, cache: "OntologyCache"
) -> None:
    fields = cache.education_taxonomy.get("fields", {})
    for key, data in fields.items():
        if not isinstance(data, dict):
            continue
        codes: Dict[str, str] = {}
        if data.get("isced_broad_code"):
            codes["isced_broad"] = str(data["isced_broad_code"])
        if data.get("isced_narrow_code"):
            codes["isced_narrow"] = str(data["isced_narrow_code"])

        graph.add_node(NodeMeta(
            node_id=f"education:{key}",
            node_type=NodeType.EDUCATION,
            canonical_name=data.get("canonical_name", key),
            standard_codes=dict(codes),
            attrs={
                "synonyms": list(data.get("synonyms", [])),
                "parent": data.get("parent_field"),
                "depth": data.get("_depth", 0),
            },
        ))


def _create_skill_nodes(
    graph: KnowledgeGraph, cache: "OntologyCache"
) -> None:
    categories = cache.skills.get("categories", {})
    for cat_key, cat_data in categories.items():
        if not isinstance(cat_data, dict):
            continue
        subcats = cat_data.get("subcategories", {})
        for subcat_key, subcat_data in subcats.items():
            if not isinstance(subcat_data, dict):
                continue
            for skill in subcat_data.get("skills", []):
                if not isinstance(skill, dict):
                    continue
                skill_id = skill.get("id", "")
                if not skill_id:
                    continue

                # allow_duplicate=True because skills.json can have
                # the same skill ID in multiple subcategories
                graph.add_node(NodeMeta(
                    node_id=f"skill:{skill_id}",
                    node_type=NodeType.SKILL,
                    canonical_name=skill.get("name", skill_id),
                    standard_codes={},
                    attrs={
                        "type": skill.get("type", ""),
                        "synonyms": list(skill.get("synonyms", [])),
                        "demand_trend": skill.get("demand_trend", ""),
                        "category": cat_key,
                        "subcategory": subcat_key,
                    },
                ), allow_duplicate=True)


def _create_language_nodes(
    graph: KnowledgeGraph, cache: "OntologyCache"
) -> None:
    languages = cache.languages.get("languages", {})
    for key, data in languages.items():
        if not isinstance(data, dict):
            continue
        codes: Dict[str, str] = {}
        if data.get("iso_639_1"):
            codes["iso_639_1"] = str(data["iso_639_1"])
        if data.get("iso_639_2"):
            codes["iso_639_2"] = str(data["iso_639_2"])

        graph.add_node(NodeMeta(
            node_id=f"language:{key}",
            node_type=NodeType.LANGUAGE,
            canonical_name=data.get("canonical_name", key),
            standard_codes=dict(codes),
            attrs={
                "synonyms": list(data.get("synonyms", [])),
            },
        ))


def _create_career_level_nodes(
    graph: KnowledgeGraph, cache: "OntologyCache"
) -> None:
    tracks = cache.career_levels.get("career_tracks", {})
    for track_key, track_data in tracks.items():
        if not isinstance(track_data, dict):
            continue
        track_name = track_data.get("canonical_name", track_key)
        levels = track_data.get("levels", {})
        for level_key, level_data in levels.items():
            if not isinstance(level_data, dict):
                continue

            chars = level_data.get("characteristics", {})
            graph.add_node(NodeMeta(
                node_id=f"career_level:{level_key}",
                node_type=NodeType.CAREER_LEVEL,
                canonical_name=level_data.get("canonical_name", level_key),
                standard_codes={},
                attrs={
                    "track": track_key,
                    "scope": level_data.get("scope", ""),
                    "experience_range": chars.get("experience_range", "")
                        if isinstance(chars, dict) else "",
                },
            ))


def _create_location_nodes(
    graph: KnowledgeGraph, cache: "OntologyCache"
) -> None:
    locations = cache.locations.get("locations", {})
    for country_key, country_data in locations.items():
        if not isinstance(country_data, dict):
            continue

        # Country-level node
        graph.add_node(NodeMeta(
            node_id=f"location:{country_key}",
            node_type=NodeType.LOCATION,
            canonical_name=country_data.get("canonical_name", country_key),
            standard_codes={},
            attrs={
                "level": "country",
                "synonyms": list(country_data.get("synonyms", [])),
            },
        ))

        # Region-level nodes
        regions = country_data.get("regions", {})
        for region_key, region_data in regions.items():
            if not isinstance(region_data, dict):
                continue
            # allow_duplicate=True because region keys (e.g. "lagos")
            # can appear under multiple countries in locations.json
            graph.add_node(NodeMeta(
                node_id=f"location:{region_key}",
                node_type=NodeType.LOCATION,
                canonical_name=region_data.get(
                    "canonical_name", region_key
                ),
                standard_codes={},
                attrs={
                    "level": "region",
                    "synonyms": list(region_data.get("synonyms", [])),
                    "db_labels": list(
                        region_data.get("db_labels", [])
                    ),
                    "parent_country": country_key,
                },
            ), allow_duplicate=True)


# ============================================
# CROSS-MAPPING EDGE HELPERS
# ============================================


def _resolve_profession_node(graph: "KnowledgeGraph", prof_key: str) -> Optional[str]:
    """Resolve profession node ID, handling plural->singular key mismatch.

    Several mapping files (skill_profession_mappings, profession_to_industries,
    education_to_professions, industry_to_professions) use plural keys like
    "product_managers" while professions.json defines singular keys like
    "product_manager". This helper tries the given key first, then falls back
    to the singular form (strip trailing 's').
    """
    node_id = f"profession:{prof_key}"
    if graph.has_node(node_id):
        return node_id
    if prof_key.endswith("s"):
        alt = f"profession:{prof_key[:-1]}"
        if graph.has_node(alt):
            return alt
    return None


def _create_edu_profession_edges(
    graph: KnowledgeGraph, cache: "OntologyCache"
) -> int:
    """Create EDU_PROFESSION + reverse PROFESSION_EDU edges.

    Weight = confidence directly (from education_to_professions.json).
    Returns count of skipped edges (missing nodes).
    """
    skipped = 0
    mappings = cache.education_to_profession.get("mappings", {})

    for edu_key, edu_data in mappings.items():
        if not isinstance(edu_data, dict):
            continue
        src = f"education:{edu_key}"
        if not graph.has_node(src):
            skipped += 1
            continue

        pathways = edu_data.get("pathways", {})
        for _pw_key, pw_data in pathways.items():
            if not isinstance(pw_data, dict):
                continue
            for prof in pw_data.get("professions", []):
                if not isinstance(prof, dict):
                    continue
                prof_key = prof.get("to_key", "")
                dst = _resolve_profession_node(graph, prof_key)
                if dst is None:
                    skipped += 1
                    continue

                weight = _clamp(float(prof.get("confidence", 0.5)))

                # Forward: education -> profession
                graph.add_edge(Edge(
                    src=src, dst=dst,
                    edge_type=EdgeType.EDU_PROFESSION,
                    weight=weight,
                    attrs={
                        "pathway_type": prof.get("pathway_type", ""),
                        "entry_level": prof.get("entry_level", ""),
                    },
                ))

                # Reverse: profession -> education
                graph.add_edge(Edge(
                    src=dst, dst=src,
                    edge_type=EdgeType.PROFESSION_EDU,
                    weight=weight,
                    attrs={
                        "pathway_type": prof.get("pathway_type", ""),
                    },
                ))

    return skipped


def _create_profession_industry_edges(
    graph: KnowledgeGraph, cache: "OntologyCache"
) -> int:
    """Create PROFESSION_INDUSTRY edges.

    Weight = 0.5 * (share / max_share) + 0.5 * confidence
    NOT symmetric with INDUSTRY_PROFESSION — different JSON, different semantics.
    Returns count of skipped edges.
    """
    skipped = 0
    mappings = cache.profession_to_industry.get("mappings", {})

    # Pre-scan for max employment_share across all entries
    max_share = 0.0
    for prof_data in mappings.values():
        if not isinstance(prof_data, dict):
            continue
        dist = prof_data.get("industry_distribution", {})
        for tier in ("primary_industries", "secondary_industries"):
            for ind in dist.get(tier, []):
                if isinstance(ind, dict):
                    share = float(ind.get("employment_share", 0))
                    if share > max_share:
                        max_share = share
    # Guard against division by zero
    if max_share == 0.0:
        max_share = 1.0

    for prof_key, prof_data in mappings.items():
        if not isinstance(prof_data, dict):
            continue
        src = _resolve_profession_node(graph, prof_key)
        if src is None:
            skipped += 1
            continue

        dist = prof_data.get("industry_distribution", {})
        for tier in ("primary_industries", "secondary_industries"):
            for ind in dist.get(tier, []):
                if not isinstance(ind, dict):
                    continue
                ind_key = ind.get("to_key", "")
                dst = f"industry:{ind_key}"
                if not graph.has_node(dst):
                    skipped += 1
                    continue

                share = float(ind.get("employment_share", 0))
                confidence = float(ind.get("confidence", 0.5))
                weight = _clamp(
                    0.5 * (share / max_share) + 0.5 * confidence
                )

                graph.add_edge(Edge(
                    src=src, dst=dst,
                    edge_type=EdgeType.PROFESSION_INDUSTRY,
                    weight=weight,
                    attrs={
                        "role_type": ind.get("role_type", ""),
                    },
                ))

    return skipped


def _create_industry_profession_edges(
    graph: KnowledgeGraph, cache: "OntologyCache"
) -> int:
    """Create INDUSTRY_PROFESSION edges.

    Weight = 0.4*demand_num + 0.3*growth_num + 0.3*(share/max_share)
    Returns count of skipped edges.
    """
    skipped = 0
    mappings = cache.industry_to_profession.get("mappings", {})

    # Pre-scan for max employment_share
    # Structure: mappings[key].professions[] (flat list with profession_key, employment_share, role_type)
    max_share = 0.0
    for ind_data in mappings.values():
        if not isinstance(ind_data, dict):
            continue
        for prof in ind_data.get("professions", []):
            if isinstance(prof, dict):
                share = float(prof.get("employment_share", 0))
                if share > max_share:
                    max_share = share
    if max_share == 0.0:
        max_share = 1.0

    role_type_weight = {"core": 0.9, "specialist": 0.75, "support": 0.5, "general": 0.5}

    for ind_key, ind_data in mappings.items():
        if not isinstance(ind_data, dict):
            continue
        src = f"industry:{ind_key}"
        if not graph.has_node(src):
            skipped += 1
            continue

        for prof in ind_data.get("professions", []):
            if not isinstance(prof, dict):
                continue
            prof_key = prof.get("profession_key", "")
            dst = _resolve_profession_node(graph, prof_key)
            if dst is None:
                skipped += 1
                continue

            rt = prof.get("role_type", "general")
            rt_num = role_type_weight.get(rt, 0.5)
            share = float(prof.get("employment_share", 0))

            weight = _clamp(
                0.5 * rt_num
                + 0.5 * (share / max_share)
            )

            graph.add_edge(Edge(
                src=src, dst=dst,
                edge_type=EdgeType.INDUSTRY_PROFESSION,
                weight=weight,
                attrs={
                    "role_type": rt,
                },
            ))

    return skipped


def _create_edu_industry_edges(
    graph: KnowledgeGraph, cache: "OntologyCache"
) -> int:
    """Create EDU_INDUSTRY + reverse INDUSTRY_EDU edges.

    Weight = relevance directly.
    Returns count of skipped edges.
    """
    skipped = 0
    mappings = cache.education_to_industry.get("mappings", {})

    for edu_key, edu_data in mappings.items():
        if not isinstance(edu_data, dict):
            continue
        src = f"education:{edu_key}"
        if not graph.has_node(src):
            skipped += 1
            continue

        pathways = edu_data.get("industry_pathways", {})
        for _pw_key, pw_data in pathways.items():
            if not isinstance(pw_data, dict):
                continue
            for ind in pw_data.get("industries", []):
                if not isinstance(ind, dict):
                    continue
                ind_key = ind.get("to_key", "")
                dst = f"industry:{ind_key}"
                if not graph.has_node(dst):
                    skipped += 1
                    continue

                weight = _clamp(float(ind.get("relevance", 0.5)))

                # Forward: education -> industry
                graph.add_edge(Edge(
                    src=src, dst=dst,
                    edge_type=EdgeType.EDU_INDUSTRY,
                    weight=weight,
                    attrs={},
                ))

                # Reverse: industry -> education
                graph.add_edge(Edge(
                    src=dst, dst=src,
                    edge_type=EdgeType.INDUSTRY_EDU,
                    weight=weight,
                    attrs={},
                ))

    return skipped


def _create_skill_profession_edges(
    graph: KnowledgeGraph, cache: "OntologyCache"
) -> int:
    """Create PROFESSION_SKILL + reverse SKILL_PROFESSION edges.

    Weight = skill_type_w * importance_w (max across career levels per pair).
    Returns count of skipped edges.
    """
    skipped = 0
    mappings = cache.skill_profession_mappings.get("mappings", {})

    for prof_key, prof_data in mappings.items():
        if not isinstance(prof_data, dict):
            continue
        prof_node = _resolve_profession_node(graph, prof_key)
        if prof_node is None:
            skipped += 1
            continue

        # Collect max weight per (profession, skill) pair across levels
        # Stores (weight, to_name) so we can create missing nodes from to_name
        pair_info: Dict[str, tuple] = {}
        career_levels = prof_data.get("career_levels", {})

        for _level_key, level_data in career_levels.items():
            if not isinstance(level_data, dict):
                continue

            for skill_type_key, skill_type_w in SKILL_TYPE_WEIGHT.items():
                list_key = f"{skill_type_key}_skills"
                for skill_entry in level_data.get(list_key, []):
                    if not isinstance(skill_entry, dict):
                        continue
                    skill_id = skill_entry.get("to_key", "")
                    if not skill_id:
                        continue

                    importance = skill_entry.get("importance", "medium")
                    importance_w = IMPORTANCE_WEIGHT.get(importance, 0.7)
                    w = _clamp(skill_type_w * importance_w)

                    # Keep max weight per pair, carry to_name for fallback
                    current_w = pair_info.get(skill_id, (0.0, ""))[0]
                    if w > current_w:
                        pair_info[skill_id] = (w, skill_entry.get("to_name", ""))

        # Create edges for each unique (profession, skill) pair
        for skill_id, (weight, to_name) in pair_info.items():
            skill_node = f"skill:{skill_id}"
            if not graph.has_node(skill_node):
                if to_name:
                    graph.add_node(NodeMeta(
                        node_id=skill_node,
                        node_type=NodeType.SKILL,
                        canonical_name=to_name,
                        standard_codes={},
                        attrs={"source": "skill_profession_mappings"},
                    ), allow_duplicate=True)
                else:
                    skipped += 1
                    continue

            graph.add_edge(Edge(
                src=prof_node, dst=skill_node,
                edge_type=EdgeType.PROFESSION_SKILL,
                weight=weight,
                attrs={},
            ))
            graph.add_edge(Edge(
                src=skill_node, dst=prof_node,
                edge_type=EdgeType.SKILL_PROFESSION,
                weight=weight,
                attrs={},
            ))

    return skipped


def _create_career_transition_edges(
    graph: KnowledgeGraph, cache: "OntologyCache"
) -> int:
    """Create CAREER_TRANSITION edges.

    Weight = (overlap/100) * difficulty_factor
    Returns count of skipped edges.
    """
    skipped = 0
    ctp = cache.skill_profession_mappings.get("career_transition_paths", {})
    transitions = ctp.get("transitions", [])

    for t in transitions:
        if not isinstance(t, dict):
            continue
        from_key = t.get("from_profession", "")
        to_key = t.get("to_profession", "")
        src = _resolve_profession_node(graph, from_key)
        dst = _resolve_profession_node(graph, to_key)

        if src is None:
            skipped += 1
            continue
        if dst is None:
            skipped += 1
            continue

        overlap = float(t.get("skill_overlap_percentage", 0))
        difficulty = t.get("difficulty", "moderate")
        diff_factor = DIFFICULTY_FACTOR.get(difficulty, 0.85)

        weight = _clamp((overlap / 100.0) * diff_factor)

        graph.add_edge(Edge(
            src=src, dst=dst,
            edge_type=EdgeType.CAREER_TRANSITION,
            weight=weight,
            attrs={
                "difficulty": difficulty,
                "typical_transition_time": t.get(
                    "typical_transition_time", ""
                ),
                "direction": "forward",
            },
        ))

    return skipped


def _create_industry_adjacent_edges(
    graph: KnowledgeGraph, cache: "OntologyCache"
) -> int:
    """Create INDUSTRY_ADJACENT edges from 3 signals.

    Phase A: Structural — siblings (same parent, w=0.8), child→parent (w=0.7),
             parent→child (w=0.5).
    Phase B: Cross-parent semantic — TF-IDF weighted Jaccard similarity of
             shared professions (min_shared=2, threshold=0.15).
    Phase C: Fallback for orphans — relaxed Phase B (min_shared=1, threshold=0.1).

    Returns count of skipped edges (missing nodes).
    """
    skipped = 0
    industries = cache.industry_taxonomy.get("industries", {})
    mappings = cache.industry_to_profession.get("mappings", {})

    # 1. Build parent_map and children_map
    parent_map: Dict[str, str] = {}
    children_map: Dict[str, List[str]] = {}
    for key, data in industries.items():
        if not isinstance(data, dict):
            continue
        parent = (
            data.get("parent_industry")
            or data.get("parent_theme")
            or data.get("parent_region")
            or data.get("parent_abbreviation")
        )
        if parent and parent in industries:
            parent_map[key] = parent
            children_map.setdefault(parent, []).append(key)

    # 2. Build industry→professions map from industry_to_profession mappings
    industry_profs: Dict[str, set] = {}
    for ind_key, ind_data in mappings.items():
        if not isinstance(ind_data, dict):
            continue
        profs = set()
        for prof in ind_data.get("professions", []):
            if isinstance(prof, dict):
                pk = prof.get("profession_key", "")
                if pk:
                    profs.add(pk)
        if profs:
            industry_profs[ind_key] = profs

    # 3. Compute IDF: log(N / df) where df = number of industries containing profession
    all_ind_keys = list(industry_profs.keys())
    n_industries = len(all_ind_keys) if all_ind_keys else 1
    prof_df: Dict[str, int] = {}
    for profs in industry_profs.values():
        for p in profs:
            prof_df[p] = prof_df.get(p, 0) + 1
    idf: Dict[str, float] = {
        p: math.log(n_industries / df) for p, df in prof_df.items() if df > 0
    }

    # Track which industry pairs already have an edge (avoid duplicates)
    connected: set = set()

    def _add_adjacent(src_key: str, dst_key: str, weight: float) -> None:
        nonlocal skipped
        pair = (src_key, dst_key)
        if pair in connected or src_key == dst_key:
            return
        src_id = f"industry:{src_key}"
        dst_id = f"industry:{dst_key}"
        if not graph.has_node(src_id) or not graph.has_node(dst_id):
            skipped += 1
            return
        connected.add(pair)
        graph.add_edge(Edge(
            src=src_id, dst=dst_id,
            edge_type=EdgeType.INDUSTRY_ADJACENT,
            weight=_clamp(weight),
            attrs={},
        ))

    # Phase A: Structural edges
    _MAX_FOCUSED_CHILDREN = 10  # parents with ≤10 kids are focused sectors

    for child, parent in parent_map.items():
        # Parent → child (w=0.5)
        _add_adjacent(parent, child, 0.5)

        # Child → parent only for focused parents (≤10 children).
        # Broad parents (manufacturing=27, professional_services=20,
        # information=14) would expand to ALL sub-industries via ILIKE.
        num_children = len(children_map.get(parent, []))
        if num_children <= _MAX_FOCUSED_CHILDREN:
            _add_adjacent(child, parent, 0.4)

        # Siblings — weight dampened by parent size so broad parents
        # don't create noise
        siblings = children_map.get(parent, [])
        num_siblings = len(siblings)
        sibling_weight = 0.8 / math.log2(max(num_siblings, 2))
        for sib in siblings:
            if sib != child:
                _add_adjacent(child, sib, sibling_weight)

    # Phase B: Cross-parent semantic edges (TF-IDF Jaccard)
    #
    # Guard against inflated similarity from identical/near-identical
    # profession sets.  Many subcategories inherit the same generic
    # profession list (e.g. 39 industries share 10 identical professions),
    # producing Jaccard = 1.0 between unrelated sectors like EV and
    # Chemical Manufacturing.
    #
    # Mitigations applied here:
    #   1. Require >=3 shared professions (was 2).
    #   2. Penalise when intersection ≈ union (identical-set degeneracy).
    #   3. Cap semantic weight at 0.45 so it never exceeds structural.
    _SEMANTIC_WEIGHT_CAP = 0.45
    _MIN_SHARED_PHASE_B = 3

    all_industry_keys = [k for k in industries if isinstance(industries[k], dict)]

    def _compute_similarity(key_i: str, key_j: str) -> float:
        profs_i = industry_profs.get(key_i, set())
        profs_j = industry_profs.get(key_j, set())
        if not profs_i or not profs_j:
            return 0.0
        intersection = profs_i & profs_j
        if len(intersection) < _MIN_SHARED_PHASE_B:
            return 0.0
        union = profs_i | profs_j
        w_inter = sum(idf.get(p, 0.0) for p in intersection)
        w_union = sum(idf.get(p, 0.0) for p in union)
        if w_union == 0:
            return 0.0
        raw_sim = w_inter / w_union
        # Penalise identical-set degeneracy: when intersection == union
        # (Jaccard=1.0), the industries share *all* their professions —
        # likely a data artefact, not genuine domain adjacency.
        # Scale down proportionally: ratio = |intersection|/|union|.
        overlap_ratio = len(intersection) / len(union)
        if overlap_ratio > 0.8:
            raw_sim *= (1.0 - overlap_ratio)  # e.g. 1.0 * (1-1.0) = 0
        return min(raw_sim, _SEMANTIC_WEIGHT_CAP)

    def _same_lineage(a: str, b: str) -> bool:
        """True if a and b share a parent or one is parent of the other."""
        pa = parent_map.get(a)
        pb = parent_map.get(b)
        if pa and pb and pa == pb:
            return True
        if pa == b or pb == a:
            return True
        return False

    # Top-level parents are umbrella categories — cross-parent edges between
    # them (e.g. finance_insurance↔information) bridge entire sectors via
    # generic shared professions. Only leaf-to-leaf edges are meaningful.
    top_level_parents = frozenset(k for k in children_map if k not in parent_map)

    for i, key_i in enumerate(all_industry_keys):
        for j in range(i + 1, len(all_industry_keys)):
            key_j = all_industry_keys[j]
            if _same_lineage(key_i, key_j):
                continue
            if key_i in top_level_parents or key_j in top_level_parents:
                continue
            pair_fwd = (key_i, key_j)
            pair_rev = (key_j, key_i)
            if pair_fwd in connected and pair_rev in connected:
                continue
            sim = _compute_similarity(key_i, key_j)
            if sim >= 0.15:
                _add_adjacent(key_i, key_j, sim)
                _add_adjacent(key_j, key_i, sim)

    # Phase C: Fallback for orphans (no edges yet)
    orphans = [
        k for k in all_industry_keys
        if not any((k, other) in connected for other in all_industry_keys if other != k)
    ]
    for orphan in orphans:
        best_sim = 0.0
        best_key = ""
        profs_o = industry_profs.get(orphan, set())
        for other in all_industry_keys:
            if other == orphan:
                continue
            profs_other = industry_profs.get(other, set())
            if not profs_o or not profs_other:
                continue
            intersection = profs_o & profs_other
            if len(intersection) < 1:
                continue
            union = profs_o | profs_other
            w_inter = sum(idf.get(p, 0.0) for p in intersection)
            w_union = sum(idf.get(p, 0.0) for p in union)
            if w_union == 0:
                continue
            sim = w_inter / w_union
            # Apply same identical-set penalty as Phase B
            overlap_ratio = len(intersection) / len(union)
            if overlap_ratio > 0.8:
                sim *= (1.0 - overlap_ratio)
            sim = min(sim, _SEMANTIC_WEIGHT_CAP)
            if sim > best_sim:
                best_sim = sim
                best_key = other
        if best_key and best_sim >= 0.1:
            _add_adjacent(orphan, best_key, best_sim)
            _add_adjacent(best_key, orphan, best_sim)

    total_edges = len(connected)
    logger.info(
        "INDUSTRY_ADJACENT edges: %d total, %d orphans resolved",
        total_edges, len(orphans),
    )

    return skipped


# ============================================
# HIERARCHY EDGE HELPER
# ============================================

def _create_hierarchy_edges(
    graph: KnowledgeGraph, cache: "OntologyCache"
) -> int:
    """Create bidirectional hierarchy edges for industries, professions,
    education, and locations.

    Fixed weight: HIERARCHY_WEIGHT (0.3).
    Returns count of skipped edges.
    """
    skipped = 0

    # Industry hierarchy
    for key, data in cache.industry_taxonomy.get("industries", {}).items():
        if not isinstance(data, dict):
            continue
        parent = (
            data.get("parent_industry")
            or data.get("parent_theme")
            or data.get("parent_region")
            or data.get("parent_abbreviation")
        )
        if parent:
            skipped += _add_hierarchy_pair(
                graph,
                parent_id=f"industry:{parent}",
                child_id=f"industry:{key}",
                edge_type=EdgeType.INDUSTRY_HIERARCHY,
            )

    # Profession hierarchy
    for key, data in cache.profession_taxonomy.get("professions", {}).items():
        if not isinstance(data, dict):
            continue
        parent = data.get("parent_profession")
        if parent:
            skipped += _add_hierarchy_pair(
                graph,
                parent_id=f"profession:{parent}",
                child_id=f"profession:{key}",
                edge_type=EdgeType.PROFESSION_HIERARCHY,
            )

    # Education hierarchy
    for key, data in cache.education_taxonomy.get("fields", {}).items():
        if not isinstance(data, dict):
            continue
        parent = data.get("parent_field")
        if parent:
            skipped += _add_hierarchy_pair(
                graph,
                parent_id=f"education:{parent}",
                child_id=f"education:{key}",
                edge_type=EdgeType.EDUCATION_HIERARCHY,
            )

    # Location hierarchy (regions -> countries)
    for country_key, country_data in cache.locations.get(
        "locations", {}
    ).items():
        if not isinstance(country_data, dict):
            continue
        regions = country_data.get("regions", {})
        for region_key in regions:
            skipped += _add_hierarchy_pair(
                graph,
                parent_id=f"location:{country_key}",
                child_id=f"location:{region_key}",
                edge_type=EdgeType.LOCATION_HIERARCHY,
            )

    return skipped


def _add_hierarchy_pair(
    graph: KnowledgeGraph,
    parent_id: str,
    child_id: str,
    edge_type: EdgeType,
) -> int:
    """Add bidirectional hierarchy edges (parent<->child).

    Returns count of skipped edges (0 or 1 if nodes missing).
    No self-loops allowed.
    """
    if parent_id == child_id:
        return 0

    if not graph.has_node(parent_id) or not graph.has_node(child_id):
        return 1

    # Parent -> child (down)
    graph.add_edge(Edge(
        src=parent_id, dst=child_id,
        edge_type=edge_type,
        weight=HIERARCHY_WEIGHT,
        attrs={"direction": "down"},
    ))

    # Child -> parent (up)
    graph.add_edge(Edge(
        src=child_id, dst=parent_id,
        edge_type=edge_type,
        weight=HIERARCHY_WEIGHT,
        attrs={"direction": "up"},
    ))

    return 0


# ============================================
# PERSON / JOB INJECTION (request lifecycle)
# ============================================

# Field name -> (node_type_prefix, edge_type)
_PERSON_FIELD_MAP: Dict[str, tuple] = {
    "target_industry": ("industry", EdgeType.PERSON_INDUSTRY),
    "current_industry": ("industry", EdgeType.PERSON_INDUSTRY),
    "target_role": ("profession", EdgeType.PERSON_PROFESSION),
    "current_role": ("profession", EdgeType.PERSON_PROFESSION),
    "education": ("education", EdgeType.PERSON_EDUCATION),
    "location": ("location", EdgeType.PERSON_LOCATION),
    "skills": ("skill", EdgeType.PERSON_SKILL),
    "languages": ("language", EdgeType.PERSON_LANGUAGE),
    "career_level": ("career_level", EdgeType.PERSON_CAREER_LEVEL),
}


def inject_person_node(
    graph: KnowledgeGraph,
    user_id: str,
    normalized_fields: Dict,
    normalization_metadata: Dict,
) -> str:
    """Inject a PERSON node + edges into the graph from user profile data.

    NOT called during build_knowledge_graph(). Called during request processing.
    Edge weight = normalization confidence (default 0.7 if missing).

    Args:
        graph: The KnowledgeGraph to mutate.
        user_id: Unique user identifier.
        normalized_fields: Dict of field_name -> normalized value(s).
        normalization_metadata: Dict with "field_results" containing
            per-field normalized_key and confidence.

    Returns:
        The node_id of the created person node.
    """
    node_id = f"person:{user_id}"

    # Create person node (skip if already exists)
    if not graph.has_node(node_id):
        graph.add_node(NodeMeta(
            node_id=node_id,
            node_type=NodeType.PERSON,
            canonical_name=f"User {user_id}",
            standard_codes={},
            attrs={},
        ))

    field_results = normalization_metadata.get("field_results", {})

    for field_name, (prefix, edge_type) in _PERSON_FIELD_MAP.items():
        field_result = field_results.get(field_name, {})
        if not isinstance(field_result, dict):
            continue

        normalized_key = field_result.get("normalized_key", "")
        if not normalized_key:
            continue

        # Handle both single values and lists
        keys = (
            normalized_key
            if isinstance(normalized_key, list)
            else [normalized_key]
        )
        confidence = float(
            field_result.get("confidence", DEFAULT_PERSON_CONFIDENCE)
        )
        weight = _clamp(confidence)

        for key in keys:
            dst = f"{prefix}:{key}"
            if not graph.has_node(dst):
                continue
            graph.add_edge(Edge(
                src=node_id, dst=dst,
                edge_type=edge_type,
                weight=weight,
                attrs={"field": field_name},
            ))

    return node_id


_JOB_FIELD_MAP: Dict[str, tuple] = {
    "industry": ("industry", EdgeType.JOB_INDUSTRY),
    "profession": ("profession", EdgeType.JOB_PROFESSION),
    "location": ("location", EdgeType.JOB_LOCATION),
    "skills": ("skill", EdgeType.JOB_SKILL),
}


def inject_job_node(
    graph: KnowledgeGraph,
    job_id: str,
    company_data: Dict,
    normalized_keys: Dict,
) -> str:
    """Inject a JOB node + edges into the graph from company/job data.

    NOT called during build_knowledge_graph(). Called during request processing.
    Edge weight = JOB_EDGE_WEIGHT (0.9, high confidence for structured data).

    Args:
        graph: The KnowledgeGraph to mutate.
        job_id: Unique job identifier.
        company_data: Raw company/job data dict.
        normalized_keys: Dict of field_name -> normalized key(s).

    Returns:
        The node_id of the created job node.
    """
    node_id = f"job:{job_id}"

    if not graph.has_node(node_id):
        graph.add_node(NodeMeta(
            node_id=node_id,
            node_type=NodeType.JOB,
            canonical_name=company_data.get("name", job_id),
            standard_codes={},
            attrs={},
        ))

    for field_name, (prefix, edge_type) in _JOB_FIELD_MAP.items():
        raw = normalized_keys.get(field_name, "")
        if not raw:
            continue

        keys = raw if isinstance(raw, list) else [raw]
        for key in keys:
            dst = f"{prefix}:{key}"
            if not graph.has_node(dst):
                continue
            graph.add_edge(Edge(
                src=node_id, dst=dst,
                edge_type=edge_type,
                weight=JOB_EDGE_WEIGHT,
                attrs={},
            ))

    return node_id


# ============================================
# AUDIT & INSPECTION (read-only)
# ============================================


def compute_coverage_stats(kg: KnowledgeGraph) -> Dict:
    """Compute coverage metrics across taxonomies and mappings.

    Single-pass over nodes + edges for efficiency. Read-only audit —
    does NOT change behavior or data.

    Returns a dict with sections: counts, profession_coverage,
    industry_coverage, education_coverage, skill_coverage.
    """
    # -- Collect node IDs by type --
    professions: set = set()
    industries: set = set()
    education_fields: set = set()
    skills: set = set()

    for node_id, node in kg._nodes.items():
        nt = node.node_type
        if nt == NodeType.PROFESSION:
            professions.add(node_id)
        elif nt == NodeType.INDUSTRY:
            industries.add(node_id)
        elif nt == NodeType.EDUCATION:
            education_fields.add(node_id)
        elif nt == NodeType.SKILL:
            skills.add(node_id)

    # -- Coverage tracking sets --
    prof_with_industries: set = set()
    prof_with_skills: set = set()
    prof_with_education: set = set()
    prof_with_transitions: set = set()
    ind_with_professions: set = set()
    ind_with_education: set = set()
    edu_with_professions: set = set()
    edu_with_industries: set = set()
    skill_with_professions: set = set()

    # -- Single pass over all edges --
    for edge_list in kg._adjacency.values():
        for edge in edge_list:
            et = edge.edge_type
            if et == EdgeType.PROFESSION_INDUSTRY:
                prof_with_industries.add(edge.src)
            elif et == EdgeType.PROFESSION_SKILL:
                prof_with_skills.add(edge.src)
            elif et == EdgeType.EDU_PROFESSION:
                # src=education, dst=profession
                prof_with_education.add(edge.dst)
                edu_with_professions.add(edge.src)
            elif et == EdgeType.CAREER_TRANSITION:
                # Both endpoints are professions
                prof_with_transitions.add(edge.src)
                prof_with_transitions.add(edge.dst)
            elif et == EdgeType.INDUSTRY_PROFESSION:
                ind_with_professions.add(edge.src)
            elif et == EdgeType.EDU_INDUSTRY:
                # src=education, dst=industry
                edu_with_industries.add(edge.src)
                ind_with_education.add(edge.dst)
            elif et == EdgeType.SKILL_PROFESSION:
                skill_with_professions.add(edge.src)

    # Intersect with actual node sets for precision
    prof_with_industries &= professions
    prof_with_skills &= professions
    prof_with_education &= professions
    prof_with_transitions &= professions
    ind_with_professions &= industries
    ind_with_education &= industries
    edu_with_professions &= education_fields
    edu_with_industries &= education_fields
    skill_with_professions &= skills

    def _pct(count: int, total: int) -> float:
        return round(100.0 * count / total, 1) if total > 0 else 0.0

    total_prof = len(professions)
    total_ind = len(industries)
    total_edu = len(education_fields)
    total_skill = len(skills)

    return {
        "counts": {
            "total_professions": total_prof,
            "total_industries": total_ind,
            "total_education_fields": total_edu,
            "total_skills": total_skill,
        },
        "profession_coverage": {
            "with_industries_count": len(prof_with_industries),
            "with_industries_pct": _pct(len(prof_with_industries), total_prof),
            "with_skills_count": len(prof_with_skills),
            "with_skills_pct": _pct(len(prof_with_skills), total_prof),
            "with_education_count": len(prof_with_education),
            "with_education_pct": _pct(len(prof_with_education), total_prof),
            "with_transitions_count": len(prof_with_transitions),
            "with_transitions_pct": _pct(len(prof_with_transitions), total_prof),
        },
        "industry_coverage": {
            "with_professions_count": len(ind_with_professions),
            "with_professions_pct": _pct(len(ind_with_professions), total_ind),
            "with_education_count": len(ind_with_education),
            "with_education_pct": _pct(len(ind_with_education), total_ind),
        },
        "education_coverage": {
            "with_professions_count": len(edu_with_professions),
            "with_professions_pct": _pct(len(edu_with_professions), total_edu),
            "with_industries_count": len(edu_with_industries),
            "with_industries_pct": _pct(len(edu_with_industries), total_edu),
        },
        "skill_coverage": {
            "with_professions_count": len(skill_with_professions),
            "with_professions_pct": _pct(len(skill_with_professions), total_skill),
        },
    }


def print_coverage_report() -> None:
    """Print a human-readable coverage report to stdout.

    Convenience wrapper: loads the singleton KG, computes stats, prints.
    """
    kg = get_knowledge_graph()
    stats = compute_coverage_stats(kg)

    c = stats["counts"]
    print(f"Total professions:       {c['total_professions']}")
    print(f"Total industries:        {c['total_industries']}")
    print(f"Total education fields:  {c['total_education_fields']}")
    print(f"Total skills:            {c['total_skills']}")
    print()

    p = stats["profession_coverage"]
    print(f"Professions with industries:  {p['with_industries_count']} ({p['with_industries_pct']}%)")
    print(f"Professions with skills:      {p['with_skills_count']} ({p['with_skills_pct']}%)")
    print(f"Professions with education:   {p['with_education_count']} ({p['with_education_pct']}%)")
    print(f"Professions with transitions: {p['with_transitions_count']} ({p['with_transitions_pct']}%)")
    print()

    i = stats["industry_coverage"]
    print(f"Industries with professions:  {i['with_professions_count']} ({i['with_professions_pct']}%)")
    print(f"Industries with education:    {i['with_education_count']} ({i['with_education_pct']}%)")
    print()

    e = stats["education_coverage"]
    print(f"Education with professions:   {e['with_professions_count']} ({e['with_professions_pct']}%)")
    print(f"Education with industries:    {e['with_industries_count']} ({e['with_industries_pct']}%)")
    print()

    s = stats["skill_coverage"]
    print(f"Skills with professions:      {s['with_professions_count']} ({s['with_professions_pct']}%)")


# Valid (src_type, edge_type, dst_type) triples that should exist in the graph.
# Any edge whose type-triple is NOT in this set is flagged as "relation_misuse".
_VALID_EDGE_SCHEMA: set = {
    # Cross-mapping edges
    (NodeType.EDUCATION, EdgeType.EDU_PROFESSION, NodeType.PROFESSION),
    (NodeType.PROFESSION, EdgeType.PROFESSION_EDU, NodeType.EDUCATION),
    (NodeType.PROFESSION, EdgeType.PROFESSION_INDUSTRY, NodeType.INDUSTRY),
    (NodeType.INDUSTRY, EdgeType.INDUSTRY_PROFESSION, NodeType.PROFESSION),
    (NodeType.EDUCATION, EdgeType.EDU_INDUSTRY, NodeType.INDUSTRY),
    (NodeType.INDUSTRY, EdgeType.INDUSTRY_EDU, NodeType.EDUCATION),
    (NodeType.PROFESSION, EdgeType.PROFESSION_SKILL, NodeType.SKILL),
    (NodeType.SKILL, EdgeType.SKILL_PROFESSION, NodeType.PROFESSION),
    (NodeType.PROFESSION, EdgeType.CAREER_TRANSITION, NodeType.PROFESSION),
    (NodeType.INDUSTRY, EdgeType.INDUSTRY_ADJACENT, NodeType.INDUSTRY),
    # Hierarchy (same-type)
    (NodeType.INDUSTRY, EdgeType.INDUSTRY_HIERARCHY, NodeType.INDUSTRY),
    (NodeType.PROFESSION, EdgeType.PROFESSION_HIERARCHY, NodeType.PROFESSION),
    (NodeType.EDUCATION, EdgeType.EDUCATION_HIERARCHY, NodeType.EDUCATION),
    (NodeType.LOCATION, EdgeType.LOCATION_HIERARCHY, NodeType.LOCATION),
    # Person dynamic edges
    (NodeType.PERSON, EdgeType.PERSON_INDUSTRY, NodeType.INDUSTRY),
    (NodeType.PERSON, EdgeType.PERSON_PROFESSION, NodeType.PROFESSION),
    (NodeType.PERSON, EdgeType.PERSON_EDUCATION, NodeType.EDUCATION),
    (NodeType.PERSON, EdgeType.PERSON_LOCATION, NodeType.LOCATION),
    (NodeType.PERSON, EdgeType.PERSON_SKILL, NodeType.SKILL),
    (NodeType.PERSON, EdgeType.PERSON_LANGUAGE, NodeType.LANGUAGE),
    (NodeType.PERSON, EdgeType.PERSON_CAREER_LEVEL, NodeType.CAREER_LEVEL),
    # Job dynamic edges
    (NodeType.JOB, EdgeType.JOB_INDUSTRY, NodeType.INDUSTRY),
    (NodeType.JOB, EdgeType.JOB_PROFESSION, NodeType.PROFESSION),
    (NodeType.JOB, EdgeType.JOB_LOCATION, NodeType.LOCATION),
    (NodeType.JOB, EdgeType.JOB_SKILL, NodeType.SKILL),
}

# Hierarchy edge types for cycle detection
_HIERARCHY_EDGE_TYPES = {
    EdgeType.INDUSTRY_HIERARCHY,
    EdgeType.PROFESSION_HIERARCHY,
    EdgeType.EDUCATION_HIERARCHY,
    EdgeType.LOCATION_HIERARCHY,
}


def audit_graph(graph: Optional[KnowledgeGraph] = None) -> Dict[str, List[str]]:
    """Run a structural audit over the knowledge graph.

    Read-only — does NOT change behavior, only inspects.

    Checks:
      - dangling_edge: edge.src or edge.dst not in nodes
      - unknown_type: node_type or edge_type not in enums
      - relation_misuse: edge connects node types that shouldn't be connected
      - hierarchy_cycle: cycle found walking hierarchy edges
      - weight_out_of_range: edge weight outside [0.0, 1.0]
      - self_loop: edge where src == dst

    Args:
        graph: KnowledgeGraph to audit. If None, uses the singleton.

    Returns:
        Dict mapping issue_type -> list of human-readable message strings.
        Empty lists mean no issues of that type.
    """
    if graph is None:
        graph = get_knowledge_graph()

    issues: Dict[str, List[str]] = {
        "dangling_edge": [],
        "unknown_type": [],
        "relation_misuse": [],
        "hierarchy_cycle": [],
        "weight_out_of_range": [],
        "self_loop": [],
    }

    valid_node_types = set(NodeType)
    valid_edge_types = set(EdgeType)

    # Check node types
    for node_id, node in graph._nodes.items():
        if node.node_type not in valid_node_types:
            issues["unknown_type"].append(
                f"Node {node_id} has unknown type: {node.node_type}"
            )

    # Check all edges
    for src_id, edge_list in graph._adjacency.items():
        for edge in edge_list:
            # Dangling edges (should be impossible due to add_edge validation,
            # but check anyway for graph integrity)
            if edge.src not in graph._nodes:
                issues["dangling_edge"].append(
                    f"Edge src not in nodes: {edge.src} -> {edge.dst} ({edge.edge_type.value})"
                )
            if edge.dst not in graph._nodes:
                issues["dangling_edge"].append(
                    f"Edge dst not in nodes: {edge.src} -> {edge.dst} ({edge.edge_type.value})"
                )

            # Unknown edge type
            if edge.edge_type not in valid_edge_types:
                issues["unknown_type"].append(
                    f"Edge {edge.src} -> {edge.dst} has unknown type: {edge.edge_type}"
                )

            # Relation misuse: check (src_type, edge_type, dst_type) triple
            src_node = graph._nodes.get(edge.src)
            dst_node = graph._nodes.get(edge.dst)
            if src_node and dst_node:
                triple = (src_node.node_type, edge.edge_type, dst_node.node_type)
                if triple not in _VALID_EDGE_SCHEMA:
                    issues["relation_misuse"].append(
                        f"{src_node.node_type.value} --[{edge.edge_type.value}]--> "
                        f"{dst_node.node_type.value} "
                        f"({edge.src} -> {edge.dst})"
                    )

            # Weight out of range
            if edge.weight < 0.0 or edge.weight > 1.0:
                issues["weight_out_of_range"].append(
                    f"{edge.src} -> {edge.dst} ({edge.edge_type.value}): "
                    f"weight={edge.weight}"
                )

            # Self-loop
            if edge.src == edge.dst:
                issues["self_loop"].append(
                    f"{edge.src} ({edge.edge_type.value})"
                )

    # Hierarchy cycle detection (DFS-based)
    for edge_type in _HIERARCHY_EDGE_TYPES:
        # Build adjacency for "down" direction only
        down_adj: Dict[str, List[str]] = {}
        for src_id, edge_list in graph._adjacency.items():
            for edge in edge_list:
                if edge.edge_type == edge_type and edge.attrs.get("direction") == "down":
                    down_adj.setdefault(edge.src, []).append(edge.dst)

        # DFS cycle detection
        WHITE, GRAY, BLACK = 0, 1, 2
        color: Dict[str, int] = {n: WHITE for n in down_adj}

        def _dfs(node: str) -> Optional[str]:
            color[node] = GRAY
            for child in down_adj.get(node, []):
                c = color.get(child, WHITE)
                if c == GRAY:
                    return f"{edge_type.value}: cycle at {child} (reached from {node})"
                if c == WHITE:
                    result = _dfs(child)
                    if result:
                        return result
            color[node] = BLACK
            return None

        for node in list(down_adj.keys()):
            if color.get(node, WHITE) == WHITE:
                cycle_msg = _dfs(node)
                if cycle_msg:
                    issues["hierarchy_cycle"].append(cycle_msg)

    return issues


def export_type_connectivity(
    graph: Optional[KnowledgeGraph] = None,
) -> Dict:
    """Aggregate how node types connect (a 'graph of types').

    For each edge, looks at src.node_type and dst.node_type.

    Args:
        graph: KnowledgeGraph to inspect. If None, uses the singleton.

    Returns:
        {
            "node_types": ["INDUSTRY", "PROFESSION", ...],
            "edges": [
                {
                    "src_type": "EDUCATION",
                    "dst_type": "PROFESSION",
                    "edge_types": ["edu_profession"],
                    "count": 141
                },
                ...
            ]
        }
    """
    if graph is None:
        graph = get_knowledge_graph()

    # Collect all node types present
    node_types_present: set = set()
    for node in graph._nodes.values():
        node_types_present.add(node.node_type.value)

    # Aggregate edges by (src_type, dst_type)
    type_edges: Dict[tuple, Dict] = {}

    for edge_list in graph._adjacency.values():
        for edge in edge_list:
            src_node = graph._nodes.get(edge.src)
            dst_node = graph._nodes.get(edge.dst)
            if not src_node or not dst_node:
                continue

            key = (src_node.node_type.value, dst_node.node_type.value)
            if key not in type_edges:
                type_edges[key] = {"edge_types": set(), "count": 0}

            type_edges[key]["edge_types"].add(edge.edge_type.value)
            type_edges[key]["count"] += 1

    edges_list = [
        {
            "src_type": k[0],
            "dst_type": k[1],
            "edge_types": sorted(v["edge_types"]),
            "count": v["count"],
        }
        for k, v in sorted(type_edges.items())
    ]

    return {
        "node_types": sorted(node_types_present),
        "edges": edges_list,
    }


def export_subgraph(
    center_id: str,
    depth: int = 2,
    limit: int = 20,
    min_weight: float = 0.3,
    graph: Optional[KnowledgeGraph] = None,
) -> Dict:
    """Export a local neighborhood around center_id for visualization.

    Bounded BFS up to `depth` hops. At each hop, calls
    get_neighbors(node_id, min_weight=min_weight, limit=limit).

    Args:
        center_id: Starting node ID (e.g. "profession:data_scientist").
        depth: Max BFS depth (default 2).
        limit: Max neighbors per hop (default 20).
        min_weight: Minimum edge weight to include (default 0.3).
        graph: KnowledgeGraph to inspect. If None, uses the singleton.

    Returns:
        {
            "nodes": [{"id": ..., "type": ..., "name": ...}, ...],
            "edges": [{"src": ..., "dst": ..., "type": ..., "weight": ...}, ...]
        }
        Returns empty nodes/edges if center_id is unknown.
    """
    if graph is None:
        graph = get_knowledge_graph()

    if not graph.has_node(center_id):
        return {"nodes": [], "edges": []}

    visited_nodes: Dict[str, NodeMeta] = {}
    collected_edges: List[Dict] = []

    # BFS
    frontier = {center_id}
    for _ in range(depth):
        next_frontier: set = set()
        for node_id in frontier:
            if node_id in visited_nodes:
                continue
            node = graph.get_node(node_id)
            if node:
                visited_nodes[node_id] = node

            edges = graph.get_neighbors(
                node_id, min_weight=min_weight, limit=limit
            )
            for edge in edges:
                collected_edges.append({
                    "src": edge.src,
                    "dst": edge.dst,
                    "type": edge.edge_type.value,
                    "weight": round(edge.weight, 3),
                })
                if edge.dst not in visited_nodes:
                    next_frontier.add(edge.dst)

        frontier = next_frontier

    # Add any frontier nodes not yet visited (leaf nodes at max depth)
    for node_id in frontier:
        if node_id not in visited_nodes:
            node = graph.get_node(node_id)
            if node:
                visited_nodes[node_id] = node

    nodes_list = [
        {
            "id": n.node_id,
            "type": n.node_type.value,
            "name": n.canonical_name,
        }
        for n in visited_nodes.values()
    ]

    return {"nodes": nodes_list, "edges": collected_edges}


# ============================================
# MODULE-LEVEL SINGLETON
# ============================================

_knowledge_graph: Optional[KnowledgeGraph] = None
_kg_build_attempted: bool = False


def get_knowledge_graph() -> KnowledgeGraph:
    """Get the singleton KnowledgeGraph instance.

    Lazy init: first call imports get_ontology_cache(), builds graph, caches it.
    Same pattern as get_ontology_cache().
    """
    global _knowledge_graph, _kg_build_attempted

    if _knowledge_graph is None:
        if not _kg_build_attempted:
            _kg_build_attempted = True
            logger.info("Knowledge graph not initialized — building now")
            try:
                from core.ontology_cache import get_ontology_cache
                cache = get_ontology_cache()
                _knowledge_graph = build_knowledge_graph(cache)
            except (ImportError, AttributeError, RuntimeError, ValueError, TypeError, KeyError, OSError) as e:
                # TD1-2: Avoid blind exception handling; KG build can fail for expected dependency/IO/shape errors.
                logger.error(f"Knowledge graph build failed: {e}")
                raise RuntimeError(
                    f"Knowledge graph initialization failed: {e}"
                )
        else:
            raise RuntimeError(
                "Knowledge graph initialization already attempted and failed."
            )

    return _knowledge_graph


def reset_knowledge_graph() -> None:
    """Reset the singleton. For testing only."""
    global _knowledge_graph, _kg_build_attempted
    _knowledge_graph = None
    _kg_build_attempted = False
