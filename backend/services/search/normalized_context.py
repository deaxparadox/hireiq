"""
NormalizedContext — Layer 1 output contract for the search pipeline.

Single dataclass that replaces the scattered context dicts produced by
gather_search_context() and build_search_parameters(). Every field is
source-tagged (EXPLICIT / PROFILE / INFERRED / NONE) so downstream
layers know whether a constraint is a hard MUST or a soft PREFER.
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Set


class FieldSource(Enum):
    EXPLICIT = "explicit"   # User said it (chat) or clicked it (browse)
    PROFILE = "profile"     # From saved user profile
    INFERRED = "inferred"   # Ontology / LLM derived
    NONE = "none"           # Not set


@dataclass(frozen=True)
class TaggedField:
    """Immutable value + source pair."""
    value: Any = None
    source: FieldSource = FieldSource.NONE

    @property
    def is_set(self) -> bool:
        return self.value is not None and self.source != FieldSource.NONE

    def __bool__(self) -> bool:
        return self.is_set


def _tagged(value: Any, source: FieldSource) -> TaggedField:
    if value is None:
        return TaggedField()
    return TaggedField(value=value, source=source)


@dataclass
class NormalizedContext:
    # ── Core search fields ────────────────────────────────────────
    industry: TaggedField = field(default_factory=TaggedField)
    location: TaggedField = field(default_factory=TaggedField)
    role: TaggedField = field(default_factory=TaggedField)
    company_type: TaggedField = field(default_factory=TaggedField)
    career_priority: TaggedField = field(default_factory=TaggedField)
    company_name: TaggedField = field(default_factory=TaggedField)
    skills: TaggedField = field(default_factory=TaggedField)

    # ── Preference fields ─────────────────────────────────────────
    visa_sponsorship: TaggedField = field(default_factory=TaggedField)
    min_salary: TaggedField = field(default_factory=TaggedField)
    target_salary: TaggedField = field(default_factory=TaggedField)  # what user WANTS to earn
    working_language: TaggedField = field(default_factory=TaggedField)
    work_env_type: TaggedField = field(default_factory=TaggedField)
    career_level: TaggedField = field(default_factory=TaggedField)
    deal_breakers: TaggedField = field(default_factory=TaggedField)

    # ── Raw user terms (NEVER translated) ─────────────────────────
    raw_industry: Optional[str] = None    # ILIKE matching vs companies.industry
    raw_role: Optional[str] = None
    raw_location: Optional[str] = None
    raw_user_term: Optional[str] = None   # intent filtering (post-process)

    # ── Soft preferences (profile fields not in hard filters) ─────
    soft_preferences: Dict[str, Any] = field(default_factory=dict)

    # ── Ontology keys (canonical keys for graph joins) ────────────
    normalized_keys: Dict[str, str] = field(default_factory=dict)

    # ── Mode ──────────────────────────────────────────────────────
    mode: str = "chat"

    # ── Explicit fields (MUST constraints for tiering) ────────────
    explicit_fields: Set[str] = field(default_factory=set)

    # ── Cross-industry enrichments ────────────────────────────────
    cross_industry_enrichments: Dict[str, Any] = field(default_factory=dict)

    # ── Industry hierarchy expansion terms ────────────────────────
    expanded_industry_terms: List[str] = field(default_factory=list)

    # ── KG transferable industries ────────────────────────────────
    transferable_industries: List[str] = field(default_factory=list)

    # ── Normalization metadata (passthrough for scoring) ──────────
    normalization_metadata: Dict[str, Any] = field(default_factory=dict)

    # ── Profile fallback tracking (transparency) ──────────────────
    profile_fallback_fields: List[str] = field(default_factory=list)

    # ── Thread ID ─────────────────────────────────────────────────
    thread_id: str = "unknown"

    # ── User ID (for assessments fetch in L3) ─────────────────────
    user_id: str = ""

    # ── LMR / persona data (for scoring boosts in L3) ──────────────
    cached_lmr_industries: List[str] = field(default_factory=list)
    labor_market_research: Dict[str, Any] = field(default_factory=dict)
