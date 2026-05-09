# backend/core/ontology_cache.py
"""
Centralized Ontology Cache Manager
Loads all ontology files once at startup for high-performance access

This module provides:
1. High-performance ontology lookups (loaded once at startup)
2. Bidirectional synonym lookup (term → canonical, canonical → synonyms)
3. Field mapping system (ontology type → state field)
4. Context-aware field inference (e.g., "I work as" → current_role)

Architecture Note (2024-11-29):
The field mapping system replaces hardcoded KNOWN_PHRASES/KNOWN_ACRONYMS dicts
in extraction.py with a configurable, extensible approach.
"""

import json
import logging
import re
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple
from dataclasses import dataclass, field
from enum import Enum
import time

logger = logging.getLogger(__name__)

# ============================================
# SEMANTIC FALLBACK CONFIGURATION
# When exact ontology match fails, use embeddings
# ============================================
SEMANTIC_FALLBACK_ENABLED = False  # Disabled: causes production timeout (BERT runs 10+ min per request)
SEMANTIC_SIMILARITY_THRESHOLD = 0.70  # Minimum similarity for fallback match
SEMANTIC_FALLBACK_CONFIDENCE = 0.75   # Confidence score for semantic matches


# ============================================
# FIELD MAPPING CONFIGURATION
# Maps ontology types to state fields with context-aware inference
# ============================================

class OntologyType(Enum):
    """Ontology type categories"""
    INDUSTRY = "industry"
    PROFESSION = "profession"
    EDUCATION = "education"
    LOCATION = "location"


class StateField(Enum):
    """State fields that can be populated from ontology matches"""
    TARGET_INDUSTRY = "target_industry"
    CURRENT_INDUSTRY = "current_industry"
    TARGET_ROLE = "target_role"
    CURRENT_ROLE = "current_role"
    EDUCATION = "education"
    LOCATION = "location"
    SKILLS = "skills"


@dataclass
class FieldMappingRule:
    """
    Rule for mapping an ontology type to a state field.

    Supports context-based inference via patterns:
    - If no patterns match, uses default_field
    - If a pattern matches, uses the corresponding field
    """
    ontology_type: OntologyType
    default_field: StateField
    # Dict of regex pattern → StateField for context-based inference
    context_patterns: Dict[str, StateField] = field(default_factory=dict)


# Default field mapping configuration
# This can be extended/overridden without modifying code
DEFAULT_FIELD_MAPPINGS: List[FieldMappingRule] = [
    # Industry type → target_industry by default
    # But "I work in fintech" → current_industry
    FieldMappingRule(
        ontology_type=OntologyType.INDUSTRY,
        default_field=StateField.TARGET_INDUSTRY,
        context_patterns={
            r'\b(i\s+work\s+in|i\s+am\s+in|currently\s+in|my\s+industry\s+is)\b': StateField.CURRENT_INDUSTRY,
            r'\b(i\s+worked\s+in|previously\s+in|used\s+to\s+work\s+in)\b': StateField.CURRENT_INDUSTRY,
        }
    ),
    # Profession type → current_role by default (sharing info about yourself)
    # But "I want to become" or "looking for" → target_role
    FieldMappingRule(
        ontology_type=OntologyType.PROFESSION,
        default_field=StateField.CURRENT_ROLE,
        context_patterns={
            r'\b(i\s+want\s+to\s+be|want\s+to\s+become|looking\s+for|interested\s+in\s+becoming)\b': StateField.TARGET_ROLE,
            r'\b(transition\s+to|move\s+into|switch\s+to|pivot\s+to)\b': StateField.TARGET_ROLE,
            r'\b(hiring|recruiting|looking\s+for\s+a|need\s+a)\b': StateField.TARGET_ROLE,
            r'\b(show\s+me|find|search)\b': StateField.TARGET_ROLE,
        }
    ),
    # Education type → education field (no context variation needed)
    FieldMappingRule(
        ontology_type=OntologyType.EDUCATION,
        default_field=StateField.EDUCATION,
        context_patterns={}
    ),
    # Location type → location field
    FieldMappingRule(
        ontology_type=OntologyType.LOCATION,
        default_field=StateField.LOCATION,
        context_patterns={}
    ),
]


@dataclass
class RawExtraction:
    """
    Raw term detected from user input - NOT normalized.

    This is the output of EXTRACTION phase. Contains only:
    - The exact term as user wrote it
    - Hints about what type it might be
    - Position and confidence

    DOES NOT contain canonical forms - that's NORMALIZATION's job.

    Architecture Note (2024-11-29):
    This enforces separation of concerns:
    - Extraction: Detect raw terms
    - Normalization: Convert to canonical forms
    """
    term: str                    # Exactly as user wrote it (e.g., "fintech")
    type_hint: str               # "industry", "profession", "education", "location"
    field_hint: str              # "current", "target", "general" - context-based
    position: Tuple[int, int]    # Start and end position in original text
    detection_method: str        # "ontology_match", "pattern", "llm"
    confidence: float            # How confident we are this is a valid term (0.0-1.0)
    # NOTE: No canonical field - that comes from normalization


@dataclass
class DetectedTerm:
    """
    LEGACY: Result of detecting AND mapping a term from user input.

    DEPRECATED: This class includes canonical forms which violates separation
    of concerns. Use RawExtraction for extraction, then normalize separately.

    The original callers (graph.components.extraction.extraction +
    extraction_predetect) were removed along with the rest of the legacy
    extraction module. If nothing inside this module's caller graph
    constructs a DetectedTerm anymore, this class itself is a candidate
    for removal — verify before deleting.
    """
    term: str  # Original term found in input
    canonical: str  # Normalized canonical form
    ontology_type: OntologyType  # Type from ontology
    state_field: StateField  # Target state field
    confidence: float  # Match confidence (0.0 - 1.0)
    match_method: str  # How it was matched: exact, synonym, keyword, phrase
    context_matched: bool  # Whether context patterns influenced field selection
    position: Tuple[int, int]  # Start and end position in original text

@dataclass
class CacheStats:
    """Statistics for ontology cache performance monitoring"""
    load_time: float
    total_files: int
    cache_size_mb: float
    education_entries: int
    industry_entries: int
    profession_entries: int
    profession_mappings: int
    education_to_profession_entries: int
    profession_to_industry_entries: int
    domains_count: int

class OntologyCache:
    """
    High-performance ontology cache loaded once at startup.
    Eliminates file I/O overhead during request processing.
    """

    def __init__(self):
        self.education_taxonomy: Dict[str, Any] = {}
        self.industry_taxonomy: Dict[str, Any] = {}
        self.profession_taxonomy: Dict[str, Any] = {}
        self.education_to_profession: Dict[str, Any] = {}
        self.profession_to_industry: Dict[str, Any] = {}
        self.industry_to_profession: Dict[str, Any] = {}
        self.education_to_industry: Dict[str, Any] = {}
        self.locations: Dict[str, Any] = {}

        # NEW: Additional ontology files (added 2024-11-29 architecture audit)
        self.skills: Dict[str, Any] = {}  # skills.json - 207KB, 15 skill categories
        self.languages: Dict[str, Any] = {}  # languages.json - 39 languages + proficiency levels
        self.career_levels: Dict[str, Any] = {}  # career_levels.json - IC/Management tracks
        self.skill_profession_mappings: Dict[str, Any] = {}  # skill_profession_mappings.json

        # Week 2 Feature: S→P Reverse Index
        # Maps skill_key → list of professions that use this skill
        # Built from skill_profession_mappings.json at load time
        self._skill_to_profession_index: Dict[str, List[Dict[str, Any]]] = {}

        # Week 3 Feature: E→P and P→E Indexes
        # Maps education_key → list of professions reachable from that education
        # Maps profession_key → list of education fields that lead to it (reverse)
        # Built from education_to_professions.json at load time
        self._education_to_profession_index: Dict[str, List[Dict[str, Any]]] = {}
        self._profession_to_education_index: Dict[str, List[Dict[str, Any]]] = {}

        # Week 3 Feature: E→I and I→E Indexes
        # Maps education_key → list of industries relevant to that education
        # Maps industry_key → list of education fields for that industry (reverse)
        # Built from education_to_industries.json at load time
        self._education_to_industry_index: Dict[str, List[Dict[str, Any]]] = {}
        self._industry_to_education_index: Dict[str, List[Dict[str, Any]]] = {}

        # Bidirectional synonym lookup map
        self._synonym_to_canonical: Dict[str, Any] = {}

        self._cache_stats: Optional[CacheStats] = None
        self._loaded = False

    # ============================================
    # RECURSIVE FLATTENING HELPER
    # Handles any depth of nested subcategories
    # Added as part of architecture audit (2024-11-29)
    # ============================================

    def _flatten_hierarchy_recursive(
        self,
        entries: Dict[str, Any],
        parent_key: Optional[str] = None,
        parent_field_name: str = "parent",
        depth: int = 0,
        max_depth: int = 10
    ) -> Dict[str, Any]:
        """
        Recursively flatten a nested hierarchy of entries.

        This handles any depth of nesting (subcategories within subcategories).
        Each entry is extracted and added to a flat dictionary with parent references.

        Args:
            entries: Dictionary of entries, each may contain 'subcategories'
            parent_key: Key of the parent entry (None for top-level)
            parent_field_name: Name for the parent reference field (e.g., 'parent_industry')
            depth: Current recursion depth (for safety)
            max_depth: Maximum recursion depth to prevent infinite loops

        Returns:
            Flattened dictionary with all entries at the same level
        """
        if depth > max_depth:
            logger.warning(f"Max recursion depth {max_depth} reached during flattening")
            return {}

        flattened = {}

        for entry_key, entry_data in entries.items():
            # Skip non-dict entries (like metadata)
            if not isinstance(entry_data, dict):
                continue

            # Extract subcategories before processing (we'll recurse into these)
            subcategories = entry_data.get("subcategories", {})

            # Create flattened entry (exclude subcategories from the stored entry)
            flattened_entry = {
                k: v for k, v in entry_data.items()
                if k != "subcategories"
            }

            # Add parent reference if this is not a top-level entry
            if parent_key is not None:
                flattened_entry[parent_field_name] = parent_key

            # Add depth info for hierarchy traversal
            flattened_entry["_depth"] = depth

            # Store this entry
            flattened[entry_key] = flattened_entry

            # Recursively process subcategories
            if subcategories and isinstance(subcategories, dict):
                nested = self._flatten_hierarchy_recursive(
                    entries=subcategories,
                    parent_key=entry_key,
                    parent_field_name=parent_field_name,
                    depth=depth + 1,
                    max_depth=max_depth
                )
                flattened.update(nested)

        return flattened

    def load_all_ontologies(self, base_path: str = "ontologies") -> CacheStats:
        """
        Load all ontology files into memory cache
        Called once during application startup

        Architecture audit (2024-11-29): Now loads ALL ontology files including:
        - Core taxonomies: industries, professions, education, locations
        - Skills & languages: skills.json (207KB), languages.json (39 languages)
        - Career levels: career_levels.json (IC/Management tracks)
        - Cross-mappings: education_to_professions, profession_to_industries, etc.
        """
        start_time = time.time()
        base_path = Path(base_path)

        logger.info(f"🚀 Loading ontology cache from {base_path}")

        try:
            # Load core taxonomy files
            self._load_education_taxonomy(base_path)
            self._load_industry_taxonomy(base_path)
            self._load_profession_taxonomy(base_path)
            self._load_locations(base_path)

            # Load cross-mapping files
            self._load_education_to_profession(base_path)
            self._load_profession_to_industry(base_path)
            self._load_industry_to_profession(base_path)
            self._load_education_to_industry(base_path)

            # NEW: Load additional ontology files (architecture audit 2024-11-29)
            self._load_skills(base_path)
            self._load_languages(base_path)
            self._load_career_levels(base_path)
            self._load_skill_profession_mappings(base_path)

            # Week 2 Feature: Build S→P reverse index for profession suggestions
            self._build_skill_to_profession_index()

            # Week 3 Feature: Build E→P, P→E, E→I, I→E indexes for education-based suggestions
            self._build_education_to_profession_index()
            self._build_education_to_industry_index()

            # Build bidirectional synonym lookup map
            self._build_synonym_lookup()

            # Calculate cache statistics
            load_time = time.time() - start_time
            self._cache_stats = self._calculate_stats(load_time)
            self._loaded = True

            logger.info(f"✅ Ontology cache loaded successfully in {load_time:.2f}s")
            logger.info(f"   📊 Cache size: {self._cache_stats.cache_size_mb:.1f}MB")
            logger.info(f"   📊 Total entries: {self._cache_stats.education_entries + self._cache_stats.industry_entries:,}")

            return self._cache_stats

        except (FileNotFoundError, json.JSONDecodeError, OSError, RuntimeError, ValueError, TypeError, KeyError) as e:
            # TD1-2: Avoid blind exception handling; ontology load can fail for expected IO/parse/shape issues.
            logger.error(f"❌ Failed to load ontology cache: {e}")
            self._loaded = False
            raise
    
    def _load_education_taxonomy(self, base_path: Path):
        """Load education taxonomy with ISCED-F 2013 standards and recursively flatten all levels"""
        file_path = base_path / "education.json"

        if file_path.exists():
            with open(file_path, 'r', encoding='utf-8') as f:
                raw_data = json.load(f)

            # Extract the fields data
            raw_fields = raw_data.get('fields', {})

            # Recursively flatten all levels of the hierarchy
            flattened_fields = self._flatten_hierarchy_recursive(
                entries=raw_fields,
                parent_key=None,
                parent_field_name="parent_field"
            )

            self.education_taxonomy = {
                "fields": flattened_fields,
                "modern_certifications": raw_data.get('modern_certifications', {}),
                "alternative_education_pathways": raw_data.get('alternative_education_pathways', {}),
                "emerging_educational_fields": raw_data.get('emerging_educational_fields', {}),
                "regional_specializations": raw_data.get('regional_specializations', {}),
            }
            top_level = len(raw_fields)
            nested = len(flattened_fields) - top_level
            logger.info(f"   ✅ Education taxonomy: {top_level:,} top-level + {nested:,} nested = {len(flattened_fields):,} total")
        else:
            logger.warning(f"   ⚠️ Education taxonomy not found: {file_path}")
            self.education_taxonomy = {"fields": {}}
    
    def _load_industry_taxonomy(self, base_path: Path):
        """Load industry taxonomy with NAICS 2022 & NACE Rev.2.1 and recursively flatten all levels.

        The industries.json file contains multiple sections that should all be indexed:
        - industries: Traditional NAICS/NACE industry classifications
        - cross_sector_themes: Modern tech themes (VR, AI, blockchain, sustainability, etc.)
        - regional_specializations: Regional industry focuses

        All sections are merged into a unified industry taxonomy for comprehensive lookup.
        """
        file_path = base_path / "industries.json"

        if file_path.exists():
            with open(file_path, 'r', encoding='utf-8') as f:
                raw_data = json.load(f)

            # Extract all industry-related sections
            raw_industries = raw_data.get('industries', {})
            cross_sector_themes = raw_data.get('cross_sector_themes', {})
            regional_specializations = raw_data.get('regional_specializations', {})
            common_abbreviations = raw_data.get('common_abbreviations', {})

            # Recursively flatten each section
            flattened_industries = self._flatten_hierarchy_recursive(
                entries=raw_industries,
                parent_key=None,
                parent_field_name="parent_industry"
            )

            flattened_themes = self._flatten_hierarchy_recursive(
                entries=cross_sector_themes,
                parent_key=None,
                parent_field_name="parent_theme"
            )

            flattened_regions = self._flatten_hierarchy_recursive(
                entries=regional_specializations,
                parent_key=None,
                parent_field_name="parent_region"
            )

            # Common abbreviations are already flat (no subcategories)
            flattened_abbreviations = self._flatten_hierarchy_recursive(
                entries=common_abbreviations,
                parent_key=None,
                parent_field_name="parent_abbreviation"
            )

            # Tag entries with source priority for synonym building.
            # Higher priority sources override lower in synonym collisions.
            # Matches schema_manager.normalize() priority: themes > industries > regions.
            for entry in flattened_regions.values():
                entry['_source_priority'] = 0
            for entry in flattened_industries.values():
                entry['_source_priority'] = 1
            for entry in flattened_themes.values():
                entry['_source_priority'] = 2
            for entry in flattened_abbreviations.values():
                entry['_source_priority'] = 3

            # Merge all sections (abbreviations take highest priority for lookup)
            # Order matters: later updates override earlier ones
            all_industries = {}
            all_industries.update(flattened_regions)  # Regional specializations
            all_industries.update(flattened_industries)  # Traditional industries
            all_industries.update(flattened_themes)  # Modern themes
            all_industries.update(flattened_abbreviations)  # Common abbreviations (highest priority)

            self.industry_taxonomy = {"industries": all_industries}

            logger.info(f"   ✅ Industry taxonomy loaded from {file_path.name}:")
            logger.info(f"      - Industries: {len(raw_industries):,} top-level → {len(flattened_industries):,} flattened")
            logger.info(f"      - Cross-sector themes: {len(cross_sector_themes):,} top-level → {len(flattened_themes):,} flattened")
            logger.info(f"      - Regional: {len(regional_specializations):,} top-level → {len(flattened_regions):,} flattened")
            logger.info(f"      - Abbreviations: {len(common_abbreviations):,}")
            logger.info(f"      - Total: {len(all_industries):,} entries")
        else:
            logger.warning(f"   ⚠️ Industry taxonomy not found: {file_path}")
            self.industry_taxonomy = {"industries": {}}
    
    def _load_profession_taxonomy(self, base_path: Path):
        """Load profession taxonomy with ISCO-08 standards and recursively flatten all levels"""
        file_path = base_path / "professions.json"

        if file_path.exists():
            with open(file_path, 'r', encoding='utf-8') as f:
                raw_data = json.load(f)

            # Extract the professions data
            raw_professions = raw_data.get('professions', {})

            # Recursively flatten all levels of the hierarchy
            flattened_professions = self._flatten_hierarchy_recursive(
                entries=raw_professions,
                parent_key=None,
                parent_field_name="parent_profession"
            )

            self.profession_taxonomy = {
                "professions": flattened_professions,
                "emerging_roles": raw_data.get('emerging_roles', {}),
                "cross_sector_roles": raw_data.get('cross_sector_roles', {}),
            }
            top_level = len(raw_professions)
            nested = len(flattened_professions) - top_level
            emerging = len(self.profession_taxonomy['emerging_roles'])
            cross_sector = len(self.profession_taxonomy['cross_sector_roles'])
            logger.info(f"   ✅ Profession taxonomy: {top_level:,} top-level + {nested:,} nested = {len(flattened_professions):,} total"
                        f" + {emerging} emerging + {cross_sector} cross-sector roles")
        else:
            logger.warning(f"   ⚠️ Profession taxonomy not found: {file_path}")
            self.profession_taxonomy = {"professions": {}, "emerging_roles": {}, "cross_sector_roles": {}}
    
    def _load_skills(self, base_path: Path):
        """Load skills taxonomy with ESCO/O*NET standards

        Architecture audit (2024-11-29): skills.json contains:
        - 12 skill categories with subcategories
        - 292 total skills with synonyms, proficiency levels, related skills
        - Type classification: technical, soft, domain, tool, certification
        """
        file_path = base_path / "skills.json"

        if file_path.exists():
            with open(file_path, 'r', encoding='utf-8') as f:
                self.skills = json.load(f)

            # Count total skills across all categories
            total_skills = 0
            categories = self.skills.get('categories', {})
            for cat_key, cat_data in categories.items():
                subcats = cat_data.get('subcategories', {})
                for subcat_key, subcat_data in subcats.items():
                    skills_list = subcat_data.get('skills', [])
                    total_skills += len(skills_list)

            logger.info(f"   ✅ Skills taxonomy: {len(categories):,} categories, {total_skills:,} total skills")
        else:
            logger.warning(f"   ⚠️ Skills taxonomy not found: {file_path}")
            self.skills = {"categories": {}}

    def _load_languages(self, base_path: Path):
        """Load languages ontology with ISO 639 and CEFR proficiency levels

        Architecture audit (2024-11-29): languages.json contains:
        - 40 languages with canonical names and synonyms
        - CEFR proficiency levels (native, fluent, professional, conversational, basic)
        - Native regions and business language mappings
        - English-friendly market indicators
        """
        file_path = base_path / "languages.json"

        if file_path.exists():
            with open(file_path, 'r', encoding='utf-8') as f:
                self.languages = json.load(f)
            languages_count = len(self.languages.get('languages', {}))
            logger.info(f"   ✅ Languages ontology: {languages_count:,} languages")
        else:
            logger.warning(f"   ⚠️ Languages ontology not found: {file_path}")
            self.languages = {"languages": {}}

    def _load_career_levels(self, base_path: Path):
        """Load career levels with dual-ladder progression (IC & Management tracks)

        Architecture audit (2024-11-29): career_levels.json contains:
        - Individual Contributor track: IC1-IC6 levels
        - Management track: M1-M6 levels
        - Hybrid roles (Tech Lead, hands-on EM, Architect)
        - Level mapping to functions (engineering, product, design, data science, etc.)
        """
        file_path = base_path / "career_levels.json"

        if file_path.exists():
            with open(file_path, 'r', encoding='utf-8') as f:
                self.career_levels = json.load(f)

            tracks = self.career_levels.get('career_tracks', {})
            ic_levels = len(tracks.get('individual_contributor', {}).get('levels', {}))
            mgmt_levels = len(tracks.get('management', {}).get('levels', {}))
            logger.info(f"   ✅ Career levels: IC({ic_levels}) + Management({mgmt_levels}) = {ic_levels + mgmt_levels} levels")
        else:
            logger.warning(f"   ⚠️ Career levels not found: {file_path}")
            self.career_levels = {"career_tracks": {}}

    def _load_skill_profession_mappings(self, base_path: Path):
        """Load skill to profession mappings

        Architecture audit (2024-11-29): skill_profession_mappings.json contains:
        - 15 profession→skill mappings
        - Required skills, optional skills, emerging skills per profession
        """
        file_path = base_path / "skill_profession_mappings.json"

        if file_path.exists():
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    self.skill_profession_mappings = json.load(f)
                mappings_count = len(self.skill_profession_mappings.get('mappings', {}))
                logger.info(f"   ✅ Skill→Profession mappings: {mappings_count:,} profession mappings")
            except json.JSONDecodeError as e:
                logger.warning(f"   ⚠️ JSON error in skill profession mappings: {e}")
                self.skill_profession_mappings = {"mappings": {}}
        else:
            logger.warning(f"   ⚠️ Skill profession mappings not found: {file_path}")
            self.skill_profession_mappings = {"mappings": {}}

    def _build_skill_to_profession_index(self):
        """
        Build reverse index: skill_key → list of professions that use this skill.

        Week 2 Feature: S→P Reverse Index for profession suggestions.
        Enables discovery of matching professions based on user skills.
        Example: "I know Python, SQL" → suggests Data Engineer, Backend Dev roles.

        Structure:
        {
            "SK001": [  # Python
                {
                    "profession_key": "software_engineer",
                    "profession_name": "Software Engineer",
                    "importance": "high",
                    "skill_types": ["required"],
                    "career_levels": ["IC1", "IC2", "IC3"]
                },
                {
                    "profession_key": "data_engineer",
                    "profession_name": "Data Engineer",
                    ...
                }
            ]
        }
        """
        mappings = self.skill_profession_mappings.get("mappings", {})
        if not mappings:
            logger.warning("   ⚠️ Cannot build S→P index: no mappings loaded")
            return

        index: Dict[str, List[Dict[str, Any]]] = {}
        professions_indexed = 0
        skills_indexed = 0

        for profession_key, profession_data in mappings.items():
            if not isinstance(profession_data, dict):
                continue

            profession_name = profession_data.get("canonical_name", profession_key.replace("_", " ").title())
            career_levels_data = profession_data.get("career_levels", {})

            # Track skills per profession (to avoid duplicate entries)
            profession_skills: Dict[str, Dict[str, Any]] = {}

            for level_key, level_data in career_levels_data.items():
                if not isinstance(level_data, dict):
                    continue

                # Process required_skills
                for skill_entry in level_data.get("required_skills", []):
                    if not isinstance(skill_entry, dict):
                        continue
                    skill_key = skill_entry.get("to_key", "").upper()
                    skill_name = skill_entry.get("to_name", "")
                    if not skill_key:
                        continue

                    if skill_key not in profession_skills:
                        profession_skills[skill_key] = {
                            "skill_name": skill_name,
                            "importance": skill_entry.get("importance", "medium"),
                            "skill_types": set(),
                            "career_levels": set()
                        }
                    profession_skills[skill_key]["skill_types"].add("required")
                    profession_skills[skill_key]["career_levels"].add(level_key)

                # Process preferred_skills
                for skill_entry in level_data.get("preferred_skills", []):
                    if not isinstance(skill_entry, dict):
                        continue
                    skill_key = skill_entry.get("to_key", "").upper()
                    skill_name = skill_entry.get("to_name", "")
                    if not skill_key:
                        continue

                    if skill_key not in profession_skills:
                        profession_skills[skill_key] = {
                            "skill_name": skill_name,
                            "importance": "preferred",
                            "skill_types": set(),
                            "career_levels": set()
                        }
                    profession_skills[skill_key]["skill_types"].add("preferred")
                    profession_skills[skill_key]["career_levels"].add(level_key)

                # Process nice_to_have_skills
                for skill_entry in level_data.get("nice_to_have_skills", []):
                    if not isinstance(skill_entry, dict):
                        continue
                    skill_key = skill_entry.get("to_key", "").upper()
                    skill_name = skill_entry.get("to_name", "")
                    if not skill_key:
                        continue

                    if skill_key not in profession_skills:
                        profession_skills[skill_key] = {
                            "skill_name": skill_name,
                            "importance": "nice_to_have",
                            "skill_types": set(),
                            "career_levels": set()
                        }
                    profession_skills[skill_key]["skill_types"].add("nice_to_have")
                    profession_skills[skill_key]["career_levels"].add(level_key)

            # Add profession entries to the index
            for skill_key, skill_info in profession_skills.items():
                if skill_key not in index:
                    index[skill_key] = []
                    skills_indexed += 1

                index[skill_key].append({
                    "profession_key": profession_key,
                    "profession_name": profession_name,
                    "skill_name": skill_info["skill_name"],
                    "importance": skill_info["importance"],
                    "skill_types": list(skill_info["skill_types"]),
                    "career_levels": list(skill_info["career_levels"])
                })

            professions_indexed += 1

        self._skill_to_profession_index = index
        logger.info(f"   ✅ S→P reverse index: {skills_indexed:,} skills → {professions_indexed:,} professions")

    def _build_education_to_profession_index(self):
        """
        Build E→P and P→E indexes from education_to_professions.json.

        Week 3 Feature: Education-based profession suggestions.
        Enables discovery of matching professions based on user's education field.
        Example: "Computer Science degree" → suggests Software Engineer, Data Scientist roles.

        Structure:
        _education_to_profession_index = {
            "computer_science": [
                {
                    "profession_key": "software_developers",
                    "profession_name": "Software Developers",
                    "confidence": 0.95,
                    "pathway_type": "direct",
                    "entry_level": "bachelor",
                    "pathway_name": "Core Technology Roles"
                },
                ...
            ]
        }

        _profession_to_education_index (reverse) = {
            "software_developers": [
                {
                    "education_key": "computer_science",
                    "education_name": "Computer Science",
                    "confidence": 0.95,
                    "pathway_type": "direct"
                },
                ...
            ]
        }
        """
        mappings = self.education_to_profession.get("mappings", {})
        if not mappings:
            logger.warning("   ⚠️ Cannot build E→P index: no mappings loaded")
            return

        e2p_index: Dict[str, List[Dict[str, Any]]] = {}
        p2e_index: Dict[str, List[Dict[str, Any]]] = {}
        education_fields_indexed = 0
        professions_indexed = 0

        for edu_key, edu_data in mappings.items():
            if not isinstance(edu_data, dict):
                continue

            edu_name = edu_data.get("canonical_name", edu_key.replace("_", " ").title())
            pathways = edu_data.get("pathways", {})

            if edu_key not in e2p_index:
                e2p_index[edu_key] = []

            for pathway_key, pathway_data in pathways.items():
                if not isinstance(pathway_data, dict):
                    continue

                pathway_name = pathway_data.get("canonical_name", pathway_key.replace("_", " ").title())
                professions = pathway_data.get("professions", [])

                for prof in professions:
                    if not isinstance(prof, dict):
                        continue

                    prof_key = prof.get("to_key")
                    if not prof_key:
                        continue

                    prof_name = prof.get("to_name", prof_key.replace("_", " ").title())
                    confidence = prof.get("confidence", 0.5)
                    pathway_type = prof.get("pathway_type", "direct")
                    entry_level = prof.get("entry_level", "bachelor")

                    # Add to E→P index
                    e2p_entry = {
                        "profession_key": prof_key,
                        "profession_name": prof_name,
                        "confidence": confidence,
                        "pathway_type": pathway_type,
                        "entry_level": entry_level,
                        "pathway_name": pathway_name
                    }

                    # Avoid duplicates in E→P
                    existing_prof_keys = {p["profession_key"] for p in e2p_index[edu_key]}
                    if prof_key not in existing_prof_keys:
                        e2p_index[edu_key].append(e2p_entry)
                        professions_indexed += 1

                    # Build reverse P→E index
                    if prof_key not in p2e_index:
                        p2e_index[prof_key] = []

                    # Add to P→E index
                    p2e_entry = {
                        "education_key": edu_key,
                        "education_name": edu_name,
                        "confidence": confidence,
                        "pathway_type": pathway_type
                    }

                    # Avoid duplicates in P→E
                    existing_edu_keys = {e["education_key"] for e in p2e_index[prof_key]}
                    if edu_key not in existing_edu_keys:
                        p2e_index[prof_key].append(p2e_entry)

            education_fields_indexed += 1

        self._education_to_profession_index = e2p_index
        self._profession_to_education_index = p2e_index
        logger.info(f"   ✅ E→P index: {education_fields_indexed:,} education fields → {professions_indexed:,} professions")
        logger.info(f"   ✅ P→E reverse index: {len(p2e_index):,} professions → education paths")

    def _build_education_to_industry_index(self):
        """
        Build E→I and I→E indexes from education_to_industries.json.

        Week 3 Feature: Education-based industry suggestions.
        Enables discovery of relevant industries based on user's education field.
        Example: "Computer Science degree" → suggests Technology, Financial Services industries.

        Structure:
        _education_to_industry_index = {
            "computer_science": [
                {
                    "industry_key": "information",
                    "industry_name": "Information",
                    "relevance": 0.95,
                    "entry_level": "bachelor",
                    "typical_roles": ["Software developer", "Data analyst"],
                    "category_name": "Core Tech Industries"
                },
                ...
            ]
        }

        _industry_to_education_index (reverse) = {
            "information": [
                {
                    "education_key": "computer_science",
                    "education_name": "Computer Science",
                    "relevance": 0.95
                },
                ...
            ]
        }
        """
        mappings = self.education_to_industry.get("mappings", {})
        if not mappings:
            logger.warning("   ⚠️ Cannot build E→I index: no mappings loaded")
            return

        e2i_index: Dict[str, List[Dict[str, Any]]] = {}
        i2e_index: Dict[str, List[Dict[str, Any]]] = {}
        education_fields_indexed = 0
        industries_indexed = 0

        for edu_key, edu_data in mappings.items():
            if not isinstance(edu_data, dict):
                continue

            edu_name = edu_data.get("canonical_name", edu_key.replace("_", " ").title())
            industry_pathways = edu_data.get("industry_pathways", {})

            if edu_key not in e2i_index:
                e2i_index[edu_key] = []

            for pathway_key, pathway_data in industry_pathways.items():
                if not isinstance(pathway_data, dict):
                    continue

                category_name = pathway_data.get("category_name", pathway_key.replace("_", " ").title())
                industries = pathway_data.get("industries", [])

                for ind in industries:
                    if not isinstance(ind, dict):
                        continue

                    ind_key = ind.get("to_key")
                    if not ind_key:
                        continue

                    ind_name = ind.get("to_name", ind_key.replace("_", " ").title())
                    relevance = ind.get("relevance", 0.5)
                    entry_level = ind.get("entry_level", "bachelor")
                    typical_roles = ind.get("typical_roles", [])

                    # Add to E→I index
                    e2i_entry = {
                        "industry_key": ind_key,
                        "industry_name": ind_name,
                        "relevance": relevance,
                        "entry_level": entry_level,
                        "typical_roles": typical_roles[:5],  # Limit roles for display
                        "category_name": category_name
                    }

                    # Avoid duplicates in E→I
                    existing_ind_keys = {i["industry_key"] for i in e2i_index[edu_key]}
                    if ind_key not in existing_ind_keys:
                        e2i_index[edu_key].append(e2i_entry)
                        industries_indexed += 1

                    # Build reverse I→E index
                    if ind_key not in i2e_index:
                        i2e_index[ind_key] = []

                    # Add to I→E index
                    i2e_entry = {
                        "education_key": edu_key,
                        "education_name": edu_name,
                        "relevance": relevance
                    }

                    # Avoid duplicates in I→E
                    existing_edu_keys = {e["education_key"] for e in i2e_index[ind_key]}
                    if edu_key not in existing_edu_keys:
                        i2e_index[ind_key].append(i2e_entry)

            education_fields_indexed += 1

        self._education_to_industry_index = e2i_index
        self._industry_to_education_index = i2e_index
        logger.info(f"   ✅ E→I index: {education_fields_indexed:,} education fields → {industries_indexed:,} industries")
        logger.info(f"   ✅ I→E reverse index: {len(i2e_index):,} industries → education paths")

    def _load_education_to_profession(self, base_path: Path):
        """Load education to profession mappings"""
        file_path = base_path / "education_to_professions.json"
        
        if file_path.exists():
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    self.education_to_profession = json.load(f)
                logger.info(f"   ✅ Education→Profession: {len(self.education_to_profession.get('mappings', {})):,} pathways")
            except json.JSONDecodeError as e:
                logger.warning(f"   ⚠️ JSON error in education to profession file: {e}")
                self.education_to_profession = {"mappings": {}}
        else:
            logger.warning(f"   ⚠️ Education to profession mappings not found: {file_path}")
            self.education_to_profession = {"mappings": {}}
    
    def _load_profession_to_industry(self, base_path: Path):
        """Load profession to industry mappings"""
        file_path = base_path / "profession_to_industries.json"

        if file_path.exists():
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    self.profession_to_industry = json.load(f)
                logger.info(f"   ✅ Profession→Industry: {len(self.profession_to_industry.get('mappings', {})):,} mappings")
            except json.JSONDecodeError as e:
                logger.warning(f"   ⚠️ JSON error in profession to industry file: {e}")
                self.profession_to_industry = {"mappings": {}}
        else:
            logger.warning(f"   ⚠️ Profession to industry mappings not found: {file_path}")
            self.profession_to_industry = {"mappings": {}}

    def _load_industry_to_profession(self, base_path: Path):
        """Load industry to profession mappings"""
        file_path = base_path / "industry_to_professions.json"

        if file_path.exists():
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    self.industry_to_profession = json.load(f)
                logger.info(f"   ✅ Industry→Profession: {len(self.industry_to_profession.get('mappings', {})):,} mappings")
            except json.JSONDecodeError as e:
                logger.warning(f"   ⚠️ JSON error in industry to profession file: {e}")
                self.industry_to_profession = {"mappings": {}}
        else:
            logger.warning(f"   ⚠️ Industry to profession mappings not found: {file_path}")
            self.industry_to_profession = {"mappings": {}}

    def _load_education_to_industry(self, base_path: Path):
        """Load education to industry mappings"""
        file_path = base_path / "education_to_industries.json"

        if file_path.exists():
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    self.education_to_industry = json.load(f)
                logger.info(f"   ✅ Education→Industry: {len(self.education_to_industry.get('mappings', {})):,} mappings")
            except json.JSONDecodeError as e:
                logger.warning(f"   ⚠️ JSON error in education to industry file: {e}")
                self.education_to_industry = {"mappings": {}}
        else:
            logger.warning(f"   ⚠️ Education to industry mappings not found: {file_path}")
            self.education_to_industry = {"mappings": {}}
    
    
    def _load_locations(self, base_path: Path):
        """Load locations ontology for geographic normalization"""
        file_path = base_path / "locations.json"
        
        if file_path.exists():
            with open(file_path, 'r', encoding='utf-8') as f:
                self.locations = json.load(f)
            logger.info(f"   ✅ Locations: {len(self.locations.get('locations', {})):,} location regions")
        else:
            logger.warning(f"   ⚠️ Locations file not found: {file_path}")
            self.locations = {"locations": {}}
    
    def _calculate_stats(self, load_time: float) -> CacheStats:
        """Calculate cache statistics for monitoring

        Architecture audit (2024-11-29): Updated to include new ontology files:
        - skills, languages, career_levels, skill_profession_mappings
        - Removed references to missing files: professional_domains, industry_schema
        """
        import sys

        # Calculate approximate memory usage
        education_size = sys.getsizeof(str(self.education_taxonomy)) / (1024 * 1024)
        industry_size = sys.getsizeof(str(self.industry_taxonomy)) / (1024 * 1024)
        profession_size = sys.getsizeof(str(self.profession_taxonomy)) / (1024 * 1024)
        locations_size = sys.getsizeof(str(self.locations)) / (1024 * 1024)

        # Cross-mapping files
        mappings_size = sys.getsizeof(str(self.education_to_profession)) / (1024 * 1024)
        mappings_size += sys.getsizeof(str(self.profession_to_industry)) / (1024 * 1024)
        mappings_size += sys.getsizeof(str(self.industry_to_profession)) / (1024 * 1024)
        mappings_size += sys.getsizeof(str(self.education_to_industry)) / (1024 * 1024)

        # NEW: Additional ontology files (architecture audit 2024-11-29)
        skills_size = sys.getsizeof(str(self.skills)) / (1024 * 1024)
        languages_size = sys.getsizeof(str(self.languages)) / (1024 * 1024)
        career_levels_size = sys.getsizeof(str(self.career_levels)) / (1024 * 1024)
        skill_prof_size = sys.getsizeof(str(self.skill_profession_mappings)) / (1024 * 1024)

        total_size = (education_size + industry_size + profession_size + locations_size +
                      mappings_size + skills_size + languages_size + career_levels_size + skill_prof_size)

        # Count skills across all categories
        total_skills = 0
        for cat_data in self.skills.get('categories', {}).values():
            for subcat_data in cat_data.get('subcategories', {}).values():
                total_skills += len(subcat_data.get('skills', []))

        return CacheStats(
            load_time=load_time,
            total_files=12,  # Number of ontology files loaded
            cache_size_mb=total_size,
            education_entries=len(self.education_taxonomy.get('fields', {})),
            industry_entries=len(self.industry_taxonomy.get('industries', {})),
            profession_entries=len(self.profession_taxonomy.get('professions', {})),
            profession_mappings=len(self.profession_to_industry.get('mappings', {})),
            education_to_profession_entries=len(self.education_to_profession.get('mappings', {})),
            profession_to_industry_entries=len(self.profession_to_industry.get('mappings', {})),
            domains_count=total_skills  # Repurposed: now tracks total skills count
        )
    
    # High-performance accessor methods
    def get_education_taxonomy(self) -> Dict[str, Any]:
        """Get cached education taxonomy"""
        if not self._loaded:
            raise RuntimeError("Ontology cache not loaded. Call load_all_ontologies() first.")
        return self.education_taxonomy
    
    def get_industry_taxonomy(self) -> Dict[str, Any]:
        """Get cached industry taxonomy"""
        if not self._loaded:
            raise RuntimeError("Ontology cache not loaded. Call load_all_ontologies() first.")
        return self.industry_taxonomy
    
    def get_profession_taxonomy(self) -> Dict[str, Any]:
        """Get cached profession taxonomy"""
        if not self._loaded:
            raise RuntimeError("Ontology cache not loaded. Call load_all_ontologies() first.")
        return self.profession_taxonomy
    
    def get_skills(self) -> Dict[str, Any]:
        """Get cached skills taxonomy (292 skills across 15 categories)"""
        if not self._loaded:
            raise RuntimeError("Ontology cache not loaded. Call load_all_ontologies() first.")
        return self.skills

    def get_languages(self) -> Dict[str, Any]:
        """Get cached languages ontology (40 languages with ISO 639 and CEFR levels)"""
        if not self._loaded:
            raise RuntimeError("Ontology cache not loaded. Call load_all_ontologies() first.")
        return self.languages

    def get_career_levels(self) -> Dict[str, Any]:
        """Get cached career levels (IC and Management dual-ladder tracks)"""
        if not self._loaded:
            raise RuntimeError("Ontology cache not loaded. Call load_all_ontologies() first.")
        return self.career_levels
    
    def get_education_to_profession_mappings(self) -> Dict[str, Any]:
        """Get cached education to profession mappings"""
        if not self._loaded:
            raise RuntimeError("Ontology cache not loaded. Call load_all_ontologies() first.")
        return self.education_to_profession
    
    def get_profession_to_industry_mappings(self) -> Dict[str, Any]:
        """Get cached profession to industry mappings"""
        if not self._loaded:
            raise RuntimeError("Ontology cache not loaded. Call load_all_ontologies() first.")
        return self.profession_to_industry

    def get_industry_to_profession_mappings(self) -> Dict[str, Any]:
        """Get cached industry to profession mappings"""
        if not self._loaded:
            raise RuntimeError("Ontology cache not loaded. Call load_all_ontologies() first.")
        return self.industry_to_profession

    def get_education_to_industry_mappings(self) -> Dict[str, Any]:
        """Get cached education to industry mappings"""
        if not self._loaded:
            raise RuntimeError("Ontology cache not loaded. Call load_all_ontologies() first.")
        return self.education_to_industry
    
    def get_skill_profession_mappings(self) -> Dict[str, Any]:
        """Get cached skill to profession mappings"""
        if not self._loaded:
            raise RuntimeError("Ontology cache not loaded. Call load_all_ontologies() first.")
        return self.skill_profession_mappings

    # ============================================
    # Week 2 Feature: S→P Reverse Index API
    # ============================================

    def get_professions_for_skill(self, skill_key: str) -> List[Dict[str, Any]]:
        """
        Get professions that use a given skill.

        Week 2 Feature: S→P reverse index for profession suggestions.

        Args:
            skill_key: Normalized skill key (e.g., "SK001" for Python, "SK100" for SQL)

        Returns:
            List of profession entries, each containing:
            - profession_key: Normalized profession key
            - profession_name: Display name
            - importance: "high", "medium", "preferred", "nice_to_have"
            - skill_types: ["required", "preferred", "nice_to_have"]
            - career_levels: ["IC1", "IC2", ...]

        Example:
            >>> cache.get_professions_for_skill("SK001")  # Python
            [
                {"profession_key": "software_engineer", "profession_name": "Software Engineer", ...},
                {"profession_key": "data_engineer", "profession_name": "Data Engineer", ...},
            ]
        """
        if not self._loaded:
            raise RuntimeError("Ontology cache not loaded. Call load_all_ontologies() first.")
        return self._skill_to_profession_index.get(skill_key.upper(), [])

    def get_professions_for_skills(
        self,
        skill_keys: List[str],
        min_core_skills: int = 0
    ) -> List[Dict[str, Any]]:
        """
        Get profession suggestions for multiple skills.

        Aggregates professions across all provided skills and ranks by match strength.
        Useful for "What roles match my skills?" queries.

        Args:
            skill_keys: List of skill keys (e.g., ["SK001", "SK100"])
            min_core_skills: Minimum required/high-importance skills to include (default: 0)

        Returns:
            List of professions sorted by match strength, each containing:
            - profession_key: Normalized profession key
            - profession_name: Display name
            - matching_skills: List of skill keys that matched
            - core_skill_count: Number of required/high-importance skills matched
            - total_skill_count: Total skills matched
            - match_strength: "strong", "moderate", "emerging"

        Example:
            >>> cache.get_professions_for_skills(["SK001", "SK100", "SK050"])
            [
                {
                    "profession_key": "software_engineer",
                    "profession_name": "Software Engineer",
                    "matching_skills": ["SK001", "SK100", "SK050"],
                    "core_skill_count": 2,
                    "total_skill_count": 3,
                    "match_strength": "strong"
                },
                ...
            ]
        """
        if not self._loaded:
            raise RuntimeError("Ontology cache not loaded. Call load_all_ontologies() first.")

        # Aggregate professions across all skills
        profession_scores: Dict[str, Dict[str, Any]] = {}

        for skill_key in skill_keys:
            # Normalize to uppercase (skill keys are typically uppercase)
            normalized_key = skill_key.upper() if skill_key else ""
            professions = self._skill_to_profession_index.get(normalized_key, [])

            for profession in professions:
                pkey = profession["profession_key"]

                if pkey not in profession_scores:
                    profession_scores[pkey] = {
                        "profession_key": pkey,
                        "profession_name": profession["profession_name"],
                        "matching_skills": [],
                        "core_skill_count": 0,
                        "total_skill_count": 0
                    }

                # Add this skill to matching skills (avoid duplicates)
                if normalized_key not in profession_scores[pkey]["matching_skills"]:
                    profession_scores[pkey]["matching_skills"].append(normalized_key)
                    profession_scores[pkey]["total_skill_count"] += 1

                    # Count core skills (required or high importance)
                    if "required" in profession.get("skill_types", []) or \
                       profession.get("importance") in ("high", "critical"):
                        profession_scores[pkey]["core_skill_count"] += 1

        # Filter by minimum core skills
        if min_core_skills > 0:
            profession_scores = {
                k: v for k, v in profession_scores.items()
                if v["core_skill_count"] >= min_core_skills
            }

        # Determine match strength and sort
        for pkey, prof in profession_scores.items():
            core_count = prof["core_skill_count"]
            total_count = prof["total_skill_count"]

            if core_count >= 3:
                prof["match_strength"] = "strong"
            elif core_count >= 1 or total_count >= 3:
                prof["match_strength"] = "moderate"
            else:
                prof["match_strength"] = "emerging"

        # Sort by core skills first, then total skills
        sorted_professions = sorted(
            profession_scores.values(),
            key=lambda p: (p["core_skill_count"], p["total_skill_count"]),
            reverse=True
        )

        return sorted_professions

    # ============================================
    # Week 3 Feature: E→P Reverse Index API
    # ============================================

    def get_professions_for_education(self, education_key: str) -> List[Dict[str, Any]]:
        """
        Get professions reachable from an education field.

        Week 3 Feature: E→P index for education-based profession suggestions.

        Args:
            education_key: Normalized education field key (e.g., "computer_science")

        Returns:
            List of profession entries, each containing:
            - profession_key: Normalized profession key
            - profession_name: Display name
            - confidence: Match confidence (0.0-1.0)
            - pathway_type: "direct", "specialized", "crossover", etc.
            - entry_level: Typical entry level ("bachelor", "master", etc.)
            - pathway_name: Name of the career pathway

        Example:
            >>> cache.get_professions_for_education("computer_science")
            [
                {"profession_key": "software_developers", "profession_name": "Software Developers", ...},
                {"profession_key": "data_scientists", "profession_name": "Data Scientists", ...},
            ]
        """
        if not self._loaded:
            raise RuntimeError("Ontology cache not loaded. Call load_all_ontologies() first.")
        return self._education_to_profession_index.get(education_key.lower(), [])

    def get_educations_for_profession(self, profession_key: str) -> List[Dict[str, Any]]:
        """
        Get education fields that lead to a profession (reverse lookup).

        Week 3 Feature: P→E reverse index for career path analysis.

        Args:
            profession_key: Normalized profession key (e.g., "software_developers")

        Returns:
            List of education entries, each containing:
            - education_key: Normalized education field key
            - education_name: Display name
            - confidence: Match confidence (0.0-1.0)
            - pathway_type: Type of career pathway

        Example:
            >>> cache.get_educations_for_profession("software_developers")
            [
                {"education_key": "computer_science", "education_name": "Computer Science", ...},
                {"education_key": "information_technology", "education_name": "Information Technology", ...},
            ]
        """
        if not self._loaded:
            raise RuntimeError("Ontology cache not loaded. Call load_all_ontologies() first.")
        return self._profession_to_education_index.get(profession_key.lower(), [])

    # ============================================
    # Week 3 Feature: E→I Reverse Index API
    # ============================================

    def get_industries_for_education(self, education_key: str) -> List[Dict[str, Any]]:
        """
        Get industries relevant to an education field.

        Week 3 Feature: E→I index for education-based industry suggestions.

        Args:
            education_key: Normalized education field key (e.g., "computer_science")

        Returns:
            List of industry entries, each containing:
            - industry_key: Normalized industry key
            - industry_name: Display name
            - relevance: Match relevance (0.0-1.0)
            - entry_level: Typical entry level
            - typical_roles: List of typical job titles
            - category_name: Industry category name

        Example:
            >>> cache.get_industries_for_education("computer_science")
            [
                {"industry_key": "information", "industry_name": "Information", ...},
                {"industry_key": "finance_insurance", "industry_name": "Finance & Insurance", ...},
            ]
        """
        if not self._loaded:
            raise RuntimeError("Ontology cache not loaded. Call load_all_ontologies() first.")
        return self._education_to_industry_index.get(education_key.lower(), [])

    def get_educations_for_industry(self, industry_key: str) -> List[Dict[str, Any]]:
        """
        Get education fields relevant to an industry (reverse lookup).

        Week 3 Feature: I→E reverse index for industry analysis.

        Args:
            industry_key: Normalized industry key (e.g., "information")

        Returns:
            List of education entries, each containing:
            - education_key: Normalized education field key
            - education_name: Display name
            - relevance: Match relevance (0.0-1.0)

        Example:
            >>> cache.get_educations_for_industry("information")
            [
                {"education_key": "computer_science", "education_name": "Computer Science", ...},
                {"education_key": "data_science", "education_name": "Data Science", ...},
            ]
        """
        if not self._loaded:
            raise RuntimeError("Ontology cache not loaded. Call load_all_ontologies() first.")
        return self._industry_to_education_index.get(industry_key.lower(), [])

    def get_professions_for_education_fields(
        self,
        education_keys: List[str],
        min_confidence: float = 0.0
    ) -> List[Dict[str, Any]]:
        """
        Get profession suggestions for multiple education fields.

        Aggregates professions across all provided education fields and ranks by confidence.
        Useful for "What roles match my education?" queries.

        Args:
            education_keys: List of education field keys (e.g., ["computer_science", "mathematics"])
            min_confidence: Minimum confidence to include (default: 0.0)

        Returns:
            List of professions sorted by match strength, each containing:
            - profession_key: Normalized profession key
            - profession_name: Display name
            - matching_education: List of education keys that matched
            - avg_confidence: Average confidence across matching education fields
            - max_confidence: Highest confidence among matches
            - match_strength: "strong", "moderate", "emerging"

        Example:
            >>> cache.get_professions_for_education_fields(["computer_science", "mathematics"])
            [
                {
                    "profession_key": "data_scientists",
                    "profession_name": "Data Scientists",
                    "matching_education": ["computer_science", "mathematics"],
                    "avg_confidence": 0.92,
                    "max_confidence": 0.95,
                    "match_strength": "strong"
                },
                ...
            ]
        """
        if not self._loaded:
            raise RuntimeError("Ontology cache not loaded. Call load_all_ontologies() first.")

        # Aggregate professions across all education fields
        profession_scores: Dict[str, Dict[str, Any]] = {}

        for edu_key in education_keys:
            normalized_key = edu_key.lower() if edu_key else ""
            professions = self._education_to_profession_index.get(normalized_key, [])

            for profession in professions:
                pkey = profession["profession_key"]
                confidence = profession.get("confidence", 0.5)

                if pkey not in profession_scores:
                    profession_scores[pkey] = {
                        "profession_key": pkey,
                        "profession_name": profession["profession_name"],
                        "matching_education": [],
                        "confidences": [],
                        "pathway_types": set()
                    }

                # Add this education to matching fields (avoid duplicates)
                if normalized_key not in profession_scores[pkey]["matching_education"]:
                    profession_scores[pkey]["matching_education"].append(normalized_key)
                    profession_scores[pkey]["confidences"].append(confidence)
                    profession_scores[pkey]["pathway_types"].add(profession.get("pathway_type", "direct"))

        # Filter by minimum confidence and calculate aggregates
        results = []
        for pkey, prof in profession_scores.items():
            confidences = prof["confidences"]
            if not confidences:
                continue

            avg_confidence = sum(confidences) / len(confidences)
            max_confidence = max(confidences)

            if max_confidence < min_confidence:
                continue

            # Determine match strength
            edu_count = len(prof["matching_education"])
            if max_confidence >= 0.85 and edu_count >= 2:
                match_strength = "strong"
            elif max_confidence >= 0.7 or edu_count >= 2:
                match_strength = "moderate"
            else:
                match_strength = "emerging"

            results.append({
                "profession_key": pkey,
                "profession_name": prof["profession_name"],
                "matching_education": prof["matching_education"],
                "avg_confidence": round(avg_confidence, 3),
                "max_confidence": round(max_confidence, 3),
                "match_strength": match_strength,
                "pathway_types": list(prof["pathway_types"])
            })

        # Sort by max confidence, then by number of matching education fields
        results.sort(key=lambda p: (p["max_confidence"], len(p["matching_education"])), reverse=True)

        return results

    def get_industries_for_education_fields(
        self,
        education_keys: List[str],
        min_relevance: float = 0.0
    ) -> List[Dict[str, Any]]:
        """
        Get industry suggestions for multiple education fields.

        Aggregates industries across all provided education fields and ranks by relevance.
        Useful for "What industries match my education?" queries.

        Args:
            education_keys: List of education field keys (e.g., ["computer_science", "mathematics"])
            min_relevance: Minimum relevance to include (default: 0.0)

        Returns:
            List of industries sorted by match strength, each containing:
            - industry_key: Normalized industry key
            - industry_name: Display name
            - matching_education: List of education keys that matched
            - avg_relevance: Average relevance across matching education fields
            - max_relevance: Highest relevance among matches
            - match_strength: "strong", "moderate", "emerging"
            - typical_roles: Combined typical roles from all matching education fields

        Example:
            >>> cache.get_industries_for_education_fields(["computer_science", "mathematics"])
            [
                {
                    "industry_key": "information",
                    "industry_name": "Information",
                    "matching_education": ["computer_science", "mathematics"],
                    "avg_relevance": 0.88,
                    "max_relevance": 0.95,
                    "match_strength": "strong",
                    "typical_roles": ["Software developer", "Data analyst"]
                },
                ...
            ]
        """
        if not self._loaded:
            raise RuntimeError("Ontology cache not loaded. Call load_all_ontologies() first.")

        # Aggregate industries across all education fields
        industry_scores: Dict[str, Dict[str, Any]] = {}

        for edu_key in education_keys:
            normalized_key = edu_key.lower() if edu_key else ""
            industries = self._education_to_industry_index.get(normalized_key, [])

            for industry in industries:
                ikey = industry["industry_key"]
                relevance = industry.get("relevance", 0.5)

                if ikey not in industry_scores:
                    industry_scores[ikey] = {
                        "industry_key": ikey,
                        "industry_name": industry["industry_name"],
                        "matching_education": [],
                        "relevances": [],
                        "typical_roles": set()
                    }

                # Add this education to matching fields (avoid duplicates)
                if normalized_key not in industry_scores[ikey]["matching_education"]:
                    industry_scores[ikey]["matching_education"].append(normalized_key)
                    industry_scores[ikey]["relevances"].append(relevance)
                    # Add typical roles
                    for role in industry.get("typical_roles", []):
                        industry_scores[ikey]["typical_roles"].add(role)

        # Filter by minimum relevance and calculate aggregates
        results = []
        for ikey, ind in industry_scores.items():
            relevances = ind["relevances"]
            if not relevances:
                continue

            avg_relevance = sum(relevances) / len(relevances)
            max_relevance = max(relevances)

            if max_relevance < min_relevance:
                continue

            # Determine match strength
            edu_count = len(ind["matching_education"])
            if max_relevance >= 0.85 and edu_count >= 2:
                match_strength = "strong"
            elif max_relevance >= 0.7 or edu_count >= 2:
                match_strength = "moderate"
            else:
                match_strength = "emerging"

            results.append({
                "industry_key": ikey,
                "industry_name": ind["industry_name"],
                "matching_education": ind["matching_education"],
                "avg_relevance": round(avg_relevance, 3),
                "max_relevance": round(max_relevance, 3),
                "match_strength": match_strength,
                "typical_roles": list(ind["typical_roles"])[:5]  # Limit for display
            })

        # Sort by max relevance, then by number of matching education fields
        results.sort(key=lambda p: (p["max_relevance"], len(p["matching_education"])), reverse=True)

        return results

    def get_locations(self) -> Dict[str, Any]:
        """Get cached locations ontology"""
        if not self._loaded:
            raise RuntimeError("Ontology cache not loaded. Call load_all_ontologies() first.")
        return self.locations
    
    def get_cache_stats(self) -> Optional[CacheStats]:
        """Get cache statistics for monitoring"""
        return self._cache_stats
    
    def is_loaded(self) -> bool:
        """Check if cache is loaded and ready"""
        return self._loaded
    
    def clear_cache(self):
        """Clear all cached data (for testing/reload scenarios).

        Previously this assigned to attribute names like `self.industries`,
        `self.professions`, etc. — none of which exist on this class. The
        real cache lives in `industry_taxonomy`, `profession_taxonomy`, the
        `_*_to_*_index` dicts, the synonym map, and the JSON sources
        (skills, languages, career_levels, skill_profession_mappings,
        locations). The orphan assignments created shadow attributes that
        nothing read; the actual cached data was never cleared, so a
        reload would silently use stale state.

        Delegating to __init__() rebuilds the empty initial state from one
        source of truth — adding a new cached attribute to __init__ no
        longer requires remembering to update clear_cache.
        """
        logger.info("🗑️ Clearing ontology cache")
        self.__init__()

    # ============================================
    # BIDIRECTIONAL SYNONYM LOOKUP
    # Added as part of architecture audit (2024-11-29)
    # Provides single source of truth for term normalization
    # ============================================

    def _build_location_synonyms_recursive(
        self,
        entries: Dict[str, Any],
        parent_country: Optional[str] = None,
        parent_region: Optional[str] = None
    ):
        """
        Recursively build location synonym map from nested location data.

        Handles the hierarchical structure:
        - Countries (e.g., united_states)
          - Regions (e.g., california)
            - Cities (if present)

        Each level gets indexed with its synonyms for O(1) lookup.
        """
        for key, data in entries.items():
            if not isinstance(data, dict):
                continue

            canonical = data.get('canonical_name', key.replace('_', ' ').title())
            synonyms = data.get('synonyms', [])

            # Determine the location level and parent info
            location_level = 'country'
            parent_info = {}
            if parent_region:
                location_level = 'city'
                parent_info = {'country': parent_country, 'region': parent_region}
            elif parent_country:
                location_level = 'region'
                parent_info = {'country': parent_country}

            entry = {
                'canonical': canonical,
                'key': key,
                'type': 'location',
                'location_level': location_level,
                'synonyms': synonyms,
                **parent_info
            }

            # Map canonical name and key
            self._location_synonyms[canonical.lower()] = {**entry, 'method': 'exact'}
            self._location_synonyms[key.lower()] = {**entry, 'method': 'key'}

            # Map all synonyms
            for syn in synonyms:
                if syn.lower() not in self._location_synonyms:
                    self._location_synonyms[syn.lower()] = {**entry, 'method': 'synonym'}

            # Recursively process nested regions
            regions = data.get('regions', {})
            if regions:
                self._build_location_synonyms_recursive(
                    entries=regions,
                    parent_country=canonical if location_level == 'country' else parent_country,
                    parent_region=canonical if location_level == 'region' else None
                )

            # Recursively process nested cities
            cities = data.get('cities', {})
            if cities:
                # Handle both dict format (city_key: {canonical_name, synonyms})
                # and list format (["CityName", "CityName2"])
                if isinstance(cities, dict):
                    self._build_location_synonyms_recursive(
                        entries=cities,
                        parent_country=parent_country,
                        parent_region=canonical
                    )
                elif isinstance(cities, list):
                    # Convert list to dict format for processing
                    for city_name in cities:
                        if isinstance(city_name, str):
                            city_key = city_name.lower().replace(' ', '_')
                            entry = {
                                'canonical': city_name,
                                'key': city_key,
                                'type': 'location',
                                'location_level': 'city',
                                'synonyms': [],
                                'country': parent_country,
                                'region': canonical
                            }
                            self._location_synonyms[city_name.lower()] = {**entry, 'method': 'exact'}
                            self._location_synonyms[city_key] = {**entry, 'method': 'key'}

    def _build_synonym_lookup(self):
        """Build bidirectional synonym lookup maps, one per ontology type

        Indexes canonical names, keys, synonyms, AND keywords for complete coverage.
        This ensures acronyms like 'bess', 'vr', 'web3' are findable.

        Architecture audit (2024-11-29): Now indexes ALL ontology types:
        - Industries, professions, education, locations (existing)
        - Skills (NEW): 292 skills with synonyms from skills.json
        - Languages (NEW): 40 languages with synonyms from languages.json
        """
        # Separate maps for each ontology type to avoid collisions
        self._industry_synonyms: Dict[str, Any] = {}
        self._education_synonyms: Dict[str, Any] = {}
        self._profession_synonyms: Dict[str, Any] = {}
        self._location_synonyms: Dict[str, Any] = {}
        self._skill_synonyms: Dict[str, Any] = {}  # NEW: Skills indexing
        self._language_synonyms: Dict[str, Any] = {}  # NEW: Languages indexing

        # Build industry synonym map (includes both synonyms AND keywords)
        # FIX (2025-11-30): Also index nested subcategories (e.g., semiconductor under manufacturing)
        industries = self.industry_taxonomy.get('industries', {})

        def _should_overwrite(existing_key: str, new_priority: int) -> bool:
            """Check if new entry should overwrite existing synonym mapping.
            Higher _source_priority wins (themes > industries > regions).
            Matches schema_manager.normalize() priority order."""
            existing = self._industry_synonyms.get(existing_key)
            if not existing:
                return True
            return new_priority > existing.get('_source_priority', 0)

        def index_industry_entry(key: str, data: dict, parent_key: str = None):
            """Index an industry entry and its synonyms into _industry_synonyms"""
            canonical = data.get('canonical_name', key)
            synonyms = data.get('synonyms', [])
            keywords = data.get('keywords', [])
            priority = data.get('_source_priority', 1)
            entry = {
                'canonical': canonical,
                'key': key,
                'parent_key': parent_key,
                'type': 'industry',
                '_source_priority': priority,
                'synonyms': synonyms + keywords
            }

            self._industry_synonyms[canonical.lower()] = {**entry, 'method': 'exact'}
            self._industry_synonyms[key.lower()] = {**entry, 'method': 'key'}
            for syn in synonyms:
                syn_lower = syn.lower()
                if _should_overwrite(syn_lower, priority):
                    self._industry_synonyms[syn_lower] = {**entry, 'method': 'synonym'}
            for kw in keywords:
                kw_lower = kw.lower()
                if _should_overwrite(kw_lower, priority):
                    self._industry_synonyms[kw_lower] = {**entry, 'method': 'keyword'}

        # Index all top-level industries (which recurses into subcategories)
        for key, data in industries.items():
            index_industry_entry(key, data)

        # Build education synonym map (includes both synonyms AND keywords)
        def index_education_entries(entries: dict):
            """Index a dict of education entries, recursing into subcategories."""
            for key, data in entries.items():
                if not isinstance(data, dict):
                    continue
                canonical = data.get('canonical_name', key)
                synonyms = data.get('synonyms', [])
                keywords = data.get('keywords', [])
                entry = {
                    'canonical': canonical,
                    'key': key,
                    'type': 'education',
                    'synonyms': synonyms + keywords
                }

                self._education_synonyms[canonical.lower()] = {**entry, 'method': 'exact'}
                self._education_synonyms[key.lower()] = {**entry, 'method': 'key'}
                for syn in synonyms:
                    if syn.lower() not in self._education_synonyms:
                        self._education_synonyms[syn.lower()] = {**entry, 'method': 'synonym'}
                for kw in keywords:
                    if kw.lower() not in self._education_synonyms:
                        self._education_synonyms[kw.lower()] = {**entry, 'method': 'keyword'}

                # Recurse into subcategories
                subcats = data.get('subcategories', {})
                if subcats:
                    index_education_entries(subcats)

        index_education_entries(self.education_taxonomy.get('fields', {}))

        # Also index modern_certifications, alternative_education_pathways, emerging fields
        for extra_section in ('modern_certifications', 'alternative_education_pathways',
                              'emerging_educational_fields'):
            index_education_entries(self.education_taxonomy.get(extra_section, {}))

        # Index regional specializations (e.g., Netherlands-specific programs)
        for region_data in self.education_taxonomy.get('regional_specializations', {}).values():
            if isinstance(region_data, dict):
                index_education_entries(region_data.get('specializations', {}))
                index_education_entries(region_data.get('subcategories', {}))

        # Build profession synonym map (includes both synonyms AND keywords)
        professions = self.profession_taxonomy.get('professions', {})
        for key, data in professions.items():
            canonical = data.get('canonical_name', key)
            synonyms = data.get('synonyms', [])
            keywords = data.get('keywords', [])
            entry = {
                'canonical': canonical,
                'key': key,
                'type': 'profession',
                'synonyms': synonyms + keywords
            }

            self._profession_synonyms[canonical.lower()] = {**entry, 'method': 'exact'}
            self._profession_synonyms[key.lower()] = {**entry, 'method': 'key'}
            for syn in synonyms:
                if syn.lower() not in self._profession_synonyms:
                    self._profession_synonyms[syn.lower()] = {**entry, 'method': 'synonym'}
            for kw in keywords:
                if kw.lower() not in self._profession_synonyms:
                    self._profession_synonyms[kw.lower()] = {**entry, 'method': 'keyword'}

        # Build location synonym map (includes countries, regions, and cities)
        # Recursively index nested regions/cities for complete lookup
        self._build_location_synonyms_recursive(
            entries=self.locations.get('locations', {}),
            parent_country=None
        )

        # Index cross_location_themes (remote_work, hybrid, DACH, Nordics, LATAM, APAC, etc.)
        for theme_key, theme_data in self.locations.get('cross_location_themes', {}).items():
            if not isinstance(theme_data, dict):
                continue
            canonical = theme_data.get('canonical_name', theme_key)
            entry = {'canonical': canonical, 'type': 'location_theme', 'key': theme_key, 'confidence': 0.90}
            self._location_synonyms[canonical.lower()] = {**entry, 'method': 'exact'}
            self._location_synonyms[theme_key.lower()] = {**entry, 'method': 'key'}
            for syn in theme_data.get('synonyms', []):
                if syn.lower() not in self._location_synonyms:
                    self._location_synonyms[syn.lower()] = {**entry, 'method': 'synonym'}
            for kw in theme_data.get('keywords', []):
                if kw.lower() not in self._location_synonyms:
                    self._location_synonyms[kw.lower()] = {**entry, 'method': 'keyword'}

        # Index global_regions (EMEA, North America, Asia, Europe)
        for region_key, region_data in self.locations.get('global_regions', {}).items():
            if not isinstance(region_data, dict):
                continue
            canonical = region_data.get('canonical_name', region_key)
            entry = {'canonical': canonical, 'type': 'global_region', 'key': region_key, 'confidence': 0.90}
            self._location_synonyms[canonical.lower()] = {**entry, 'method': 'exact'}
            self._location_synonyms[region_key.lower()] = {**entry, 'method': 'key'}
            for syn in region_data.get('synonyms', []):
                if syn.lower() not in self._location_synonyms:
                    self._location_synonyms[syn.lower()] = {**entry, 'method': 'synonym'}

        # NEW: Build skills synonym map (architecture audit 2024-11-29)
        # Skills are nested: categories → subcategories → skills[]
        categories = self.skills.get('categories', {})
        for cat_key, cat_data in categories.items():
            subcats = cat_data.get('subcategories', {})
            for subcat_key, subcat_data in subcats.items():
                skills_list = subcat_data.get('skills', [])
                for skill in skills_list:
                    if not isinstance(skill, dict):
                        continue
                    skill_name = skill.get('name', '')
                    skill_id = skill.get('id', skill_name.lower().replace(' ', '_'))
                    synonyms = skill.get('synonyms', [])
                    related = skill.get('related_skills', [])

                    entry = {
                        'canonical': skill_name,
                        'key': skill_id,
                        'type': 'skill',
                        'skill_type': skill.get('type', 'technical'),
                        'category': cat_key,
                        'subcategory': subcat_key,
                        'synonyms': synonyms,
                        'related_skills': related,
                        'demand_trend': skill.get('demand_trend', 'unknown')
                    }

                    # Index the skill name and ID
                    self._skill_synonyms[skill_name.lower()] = {**entry, 'method': 'exact'}
                    self._skill_synonyms[skill_id.lower()] = {**entry, 'method': 'key'}

                    # Index all synonyms
                    for syn in synonyms:
                        if syn.lower() not in self._skill_synonyms:
                            self._skill_synonyms[syn.lower()] = {**entry, 'method': 'synonym'}

        # NEW: Build languages synonym map (architecture audit 2024-11-29)
        languages_data = self.languages.get('languages', {})
        for lang_key, lang_data in languages_data.items():
            if not isinstance(lang_data, dict):
                continue
            canonical = lang_data.get('canonical_name', lang_key.replace('_', ' ').title())
            synonyms = lang_data.get('synonyms', [])
            iso_639_1 = lang_data.get('iso_639_1', '')
            iso_639_2 = lang_data.get('iso_639_2', '')

            entry = {
                'canonical': canonical,
                'key': lang_key,
                'type': 'language',
                'iso_639_1': iso_639_1,
                'iso_639_2': iso_639_2,
                'synonyms': synonyms,
                'native_regions': lang_data.get('native_regions', []),
                'business_language_in': lang_data.get('business_language_in', []),
                'english_friendly_market': lang_data.get('english_friendly_market', False)
            }

            # Index canonical name and key
            self._language_synonyms[canonical.lower()] = {**entry, 'method': 'exact'}
            self._language_synonyms[lang_key.lower()] = {**entry, 'method': 'key'}

            # Index ISO codes
            if iso_639_1:
                self._language_synonyms[iso_639_1.lower()] = {**entry, 'method': 'iso_code'}
            if iso_639_2:
                self._language_synonyms[iso_639_2.lower()] = {**entry, 'method': 'iso_code'}

            # Index all synonyms
            for syn in synonyms:
                if syn.lower() not in self._language_synonyms:
                    self._language_synonyms[syn.lower()] = {**entry, 'method': 'synonym'}

        # NEW: Index emerging_roles from professions.json (62 entries)
        # These are modern job titles like "MLOps Engineer", "Platform Engineer", etc.
        emerging_roles = self.profession_taxonomy.get('emerging_roles', {})
        for role_key, role_data in emerging_roles.items():
            if not isinstance(role_data, dict):
                continue
            canonical = role_data.get('canonical_name', role_key.replace('_', ' ').title())
            synonyms = role_data.get('synonyms', [])
            keywords = role_data.get('keywords', [])

            entry = {
                'canonical': canonical,
                'key': role_key,
                'type': 'profession',
                'subtype': 'emerging_role',  # Mark as emerging role
                'synonyms': synonyms + keywords,
                'parent_profession': role_data.get('parent_profession'),
                'growth_rate': role_data.get('growth_rate'),
                'required_skills': role_data.get('required_skills', [])
            }

            # Index canonical name and key (add to profession synonyms)
            if canonical.lower() not in self._profession_synonyms:
                self._profession_synonyms[canonical.lower()] = {**entry, 'method': 'exact'}
            if role_key.lower() not in self._profession_synonyms:
                self._profession_synonyms[role_key.lower()] = {**entry, 'method': 'key'}

            # Index all synonyms and keywords
            for syn in synonyms + keywords:
                if syn.lower() not in self._profession_synonyms:
                    self._profession_synonyms[syn.lower()] = {**entry, 'method': 'synonym'}

        # Index cross_sector_roles from professions.json (4 entries)
        cross_sector_roles = self.profession_taxonomy.get('cross_sector_roles', {})
        for role_key, role_data in cross_sector_roles.items():
            if not isinstance(role_data, dict):
                continue
            canonical = role_data.get('canonical_name', role_key.replace('_', ' ').title())
            synonyms = role_data.get('synonyms', [])
            keywords = role_data.get('keywords', [])

            entry = {
                'canonical': canonical,
                'key': role_key,
                'type': 'profession',
                'subtype': 'cross_sector_role',
                'synonyms': synonyms + keywords,
            }

            if canonical.lower() not in self._profession_synonyms:
                self._profession_synonyms[canonical.lower()] = {**entry, 'method': 'exact'}
            if role_key.lower() not in self._profession_synonyms:
                self._profession_synonyms[role_key.lower()] = {**entry, 'method': 'key'}

            for syn in synonyms + keywords:
                if syn.lower() not in self._profession_synonyms:
                    self._profession_synonyms[syn.lower()] = {**entry, 'method': 'synonym'}

        # Index cross_sector_themes (sustainability, digital_transformation, etc.)
        # Note: these live in industries.json and are already indexed via industry_taxonomy.
        # This block indexes any themes from i2p as well (currently empty).
        self._theme_synonyms: Dict[str, Any] = {}
        cross_sector_themes = self.industry_to_profession.get('cross_sector_themes', {})
        for theme_key, theme_data in cross_sector_themes.items():
            if not isinstance(theme_data, dict):
                continue
            canonical = theme_data.get('canonical_name', theme_key.replace('_', ' ').title())

            entry = {
                'canonical': canonical,
                'key': theme_key,
                'type': 'cross_sector_theme',
                'description': theme_data.get('description', ''),
                'subcategory_opportunities': list(theme_data.get('subcategory_opportunities', {}).keys())
            }

            # Index theme name and key
            self._theme_synonyms[canonical.lower()] = {**entry, 'method': 'exact'}
            self._theme_synonyms[theme_key.lower()] = {**entry, 'method': 'key'}

        # Legacy combined map (industry takes priority for backwards compatibility)
        self._synonym_to_canonical = {}
        self._synonym_to_canonical.update(self._theme_synonyms)  # Themes (lowest priority)
        self._synonym_to_canonical.update(self._language_synonyms)  # Languages
        self._synonym_to_canonical.update(self._skill_synonyms)  # Skills
        self._synonym_to_canonical.update(self._location_synonyms)  # Locations
        self._synonym_to_canonical.update(self._profession_synonyms)  # Professions (includes emerging_roles)
        self._synonym_to_canonical.update(self._education_synonyms)  # Education
        self._synonym_to_canonical.update(self._industry_synonyms)  # Industry last (highest priority)

        total = (len(self._industry_synonyms) + len(self._education_synonyms) +
                 len(self._profession_synonyms) + len(self._location_synonyms) +
                 len(self._skill_synonyms) + len(self._language_synonyms) +
                 len(self._theme_synonyms))
        logger.info(f"   ✅ Synonym lookup: {len(self._industry_synonyms):,} industry, "
                    f"{len(self._profession_synonyms):,} profession (incl. {len(emerging_roles)} emerging), "
                    f"{len(self._skill_synonyms):,} skill, {len(self._location_synonyms):,} location, "
                    f"{len(self._theme_synonyms):,} theme = {total:,} total")

    def lookup_term(self, term: str, ontology_type: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """
        Look up a term and return its canonical form with metadata.

        This is the SINGLE SOURCE OF TRUTH for term normalization.
        Use this instead of hardcoded KNOWN_PHRASES/KNOWN_ACRONYMS.

        Args:
            term: The term to look up (case-insensitive)
            ontology_type: Optional filter for 'industry', 'education', 'profession', or 'location'

        Returns:
            Dict with: canonical, key, type, synonyms, method, confidence
            None if not found
        """
        if not self._loaded:
            raise RuntimeError("Ontology cache not loaded. Call load_all_ontologies() first.")

        if not term:
            return None

        lookup_key = term.lower().strip()

        # Use type-specific map if ontology_type is specified
        result = None
        if ontology_type == 'industry':
            result = self._industry_synonyms.get(lookup_key)
        elif ontology_type == 'education':
            result = self._education_synonyms.get(lookup_key)
        elif ontology_type == 'profession':
            result = self._profession_synonyms.get(lookup_key)
        elif ontology_type == 'location':
            result = self._location_synonyms.get(lookup_key)
        elif ontology_type == 'skill':
            result = self._skill_synonyms.get(lookup_key)
        elif ontology_type == 'language':
            result = self._language_synonyms.get(lookup_key)
        else:
            # No type specified - use combined map (industry takes priority)
            result = self._synonym_to_canonical.get(lookup_key)

        if result:
            # Add confidence based on match method
            confidence = {
                'exact': 1.0,
                'key': 0.95,
                'synonym': 0.90,
                'keyword': 0.88  # Keywords (often acronyms) slightly lower than synonyms
            }.get(result.get('method', 'synonym'), 0.85)
            result = dict(result)  # Copy to avoid modifying cached data
            result['confidence'] = confidence
            return result

        # ============================================
        # SEMANTIC FALLBACK (Modern 2025 approach)
        # When exact match fails, use embedding similarity
        # ============================================
        if SEMANTIC_FALLBACK_ENABLED and ontology_type:
            semantic_result = self._semantic_lookup(term, ontology_type)
            if semantic_result:
                logger.info(f"[SEMANTIC_FALLBACK] '{term}' → '{semantic_result['canonical']}' "
                           f"(similarity: {semantic_result.get('similarity', 0):.2f})")
                return semantic_result

        return None

    def _semantic_lookup(self, term: str, ontology_type: str) -> Optional[Dict[str, Any]]:
        """
        Semantic fallback lookup using embedding similarity.

        When exact ontology match fails, find the most similar canonical term
        using sentence embeddings. This handles:
        - Typos: "Qualty Engineer" → "Quality Engineer"
        - Variations: "QA Engineer" → "Quality Assurance Manager"
        - Novel terms: "MLOps Engineer" → "ML Engineer"

        Returns match if similarity > SEMANTIC_SIMILARITY_THRESHOLD
        """
        try:
            # Lazy import to avoid circular dependencies
            from core.embeddings import find_similar_texts

            # Get all canonical terms for this ontology type
            canonical_terms = self._get_canonical_terms(ontology_type)
            if not canonical_terms:
                return None

            # Find most similar term using embeddings
            matches = find_similar_texts(
                query=term,
                candidates=canonical_terms,
                threshold=SEMANTIC_SIMILARITY_THRESHOLD
            )

            if matches:
                # matches is list of (index, text, similarity)
                best_idx, best_term, similarity = matches[0]

                # Look up the canonical entry to get full metadata
                canonical_lookup = self.lookup_term(best_term, ontology_type)
                if canonical_lookup:
                    # Return with semantic match metadata
                    result = dict(canonical_lookup)
                    result['method'] = 'semantic'
                    result['confidence'] = min(similarity, SEMANTIC_FALLBACK_CONFIDENCE)
                    result['similarity'] = similarity
                    result['original_term'] = term
                    return result

        except ImportError:
            logger.debug("Embeddings not available for semantic fallback")
        except (RuntimeError, ValueError, TypeError, KeyError) as e:
            # TD1-2: Avoid blind exception handling; semantic lookup is best-effort.
            logger.warning(f"Semantic lookup failed for '{term}': {e}")

        return None

    def _get_canonical_terms(self, ontology_type: str) -> List[str]:
        """Get all unique canonical term names for an ontology type.

        Derives from the synonym maps (built by _build_synonym_lookup) which are
        the single source of truth for what's indexed. This ensures semantic
        fallback candidates exactly match what's in the synonym maps.
        """
        type_to_map = {
            'industry': '_industry_synonyms',
            'profession': '_profession_synonyms',
            'skill': '_skill_synonyms',
            'education': '_education_synonyms',
            'location': '_location_synonyms',
            'language': '_language_synonyms',
        }
        attr_name = type_to_map.get(ontology_type)
        if not attr_name:
            return []
        synonym_map = getattr(self, attr_name, {})
        seen = set()
        terms = []
        for data in synonym_map.values():
            canonical = data.get('canonical')
            if canonical and canonical not in seen:
                seen.add(canonical)
                terms.append(canonical)
        return terms

    def get_synonyms_for_term(self, term: str, ontology_type: Optional[str] = None) -> List[str]:
        """
        Get all synonyms for a term (for query expansion).

        Returns list including the canonical name and all synonyms.
        Use this in search to expand queries with related terms.
        """
        result = self.lookup_term(term, ontology_type)
        if not result:
            return [term]  # Return original term if not found

        all_terms = [result['canonical']]
        all_terms.extend(result.get('synonyms', []))
        return list(set(all_terms))

    def normalize_term(self, term: str, ontology_type: Optional[str] = None) -> Tuple[str, Dict[str, Any]]:
        """
        Normalize a term to its canonical form.

        Returns:
            Tuple of (normalized_term, metadata)
            If not found, returns (original_term, {'method': 'passthrough', 'confidence': 0.5})
        """
        result = self.lookup_term(term, ontology_type)

        if result:
            return result['canonical'], {
                'method': result['method'],
                'confidence': result['confidence'],
                'key': result['key'],
                'type': result['type'],
                'synonyms': result.get('synonyms', [])
            }
        else:
            return term, {
                'method': 'passthrough',
                'confidence': 0.5,
                'key': None,
                'type': ontology_type,
                'synonyms': []
            }

    def add_dynamic_synonym(self, raw_term: str, resolved_key: str, ontology_type: str) -> bool:
        """
        Add a runtime synonym discovered by LLM fallback.
        Inserts into the type-specific synonym map and the unified lookup.
        Runtime-only — does not write to JSON files.

        Returns True on success, False if resolved_key doesn't exist.
        """
        if ontology_type not in ("profession", "industry"):
            return False

        type_map = {
            "profession": self._profession_synonyms,
            "industry": self._industry_synonyms,
        }
        synonym_map = type_map[ontology_type]

        # Find an existing entry for resolved_key to copy its structure
        template_entry = None
        for entry in synonym_map.values():
            if entry.get("key") == resolved_key:
                template_entry = entry
                break

        if template_entry is None:
            return False

        new_entry = dict(template_entry)
        new_entry["method"] = "llm_fallback"

        normalized = raw_term.lower().strip()
        synonym_map[normalized] = new_entry
        self._synonym_to_canonical[normalized] = new_entry

        logger.info(
            f"DYNAMIC_SYNONYM: '{normalized}' -> key='{resolved_key}' "
            f"canonical='{new_entry.get('canonical')}' type={ontology_type}"
        )
        return True

    # ============================================
    # DB LABEL LOOKUP METHODS
    # For key-based search in downstream nodes
    # Added as part of key-based lookup implementation (2024-12-20)
    # ============================================

    def _find_industry_entry_with_parent(self, key: str) -> Tuple[Optional[Dict[str, Any]], Optional[Dict[str, Any]]]:
        """
        Find industry entry by key, return (entry, parent_entry).

        Since industry_taxonomy is flattened, subcategories have a 'parent_industry'
        field pointing to their parent's key.

        Returns:
            (entry, None) if top-level industry (no parent_industry field)
            (entry, parent) if subcategory (has parent_industry field)
            (None, None) if not found
        """
        industries = self.industry_taxonomy.get('industries', {})

        # Check if key exists
        entry = industries.get(key)
        if not entry:
            return None, None

        # Check if this entry has a parent (meaning it's a subcategory)
        parent_key = entry.get('parent_industry')
        if parent_key:
            parent_entry = industries.get(parent_key)
            return entry, parent_entry

        # No parent - this is a top-level entry
        return entry, None

    def _find_location_entry_with_db_labels(self, key: str) -> Tuple[Optional[Dict[str, Any]], List[str]]:
        """
        Find location entry by key, return (entry, database_locations).

        Searches through hierarchical locations structure:
        - Country level: has 'regions' and optionally 'country_mapping.database_locations'
        - Region level: has 'database_locations' directly

        Args:
            key: Location key (e.g., "netherlands", "amsterdam_region")

        Returns:
            (entry, db_labels) if found
            (None, []) if not found

        Note: For countries, returns the 'country_mapping.database_locations' which
        includes all cities in that country. For regions, returns direct 'database_locations'.
        """
        locations = self.locations.get('locations', {})

        # Check top-level (countries)
        if key in locations:
            entry = locations[key]
            # Countries have country_mapping.database_locations
            country_mapping = entry.get('country_mapping', {})
            db_labels = country_mapping.get('database_locations', [])
            return entry, db_labels

        # Check regions within each country
        for country_key, country_entry in locations.items():
            regions = country_entry.get('regions', {})
            if key in regions:
                region_entry = regions[key]
                db_labels = region_entry.get('database_locations', [])
                return region_entry, db_labels

        return None, []

    def get_db_label_terms(self, key: str, taxonomy_type: str = "industry", limit: int = 50) -> List[str]:
        """
        Get DB-matchable terms for an ontology key.

        For industries:
          - linkedin_labels field from ontology entry (PRIMARY — exact DB matches)
          - Canonical name (secondary)
          - Parent's linkedin_labels (for subcategories/themes)
          - Children's canonicals (for broad parent keys)

        For locations (Phase 2):
          - database_locations from the entry
          - For countries: all cities in country_mapping.database_locations
          - For regions: direct database_locations array

        Args:
            key: Ontology key (e.g., "finance_insurance", "netherlands", "amsterdam_region")
            taxonomy_type: "industry", "profession", or "location"
            limit: Max terms to return (default 50)

        Returns:
            List of DB-matchable labels, linkedin_labels first, canonicals last.
        """
        terms = []

        if taxonomy_type == "industry":
            entry, parent_entry = self._find_industry_entry_with_parent(key)
            if entry:
                # 1. linkedin_labels from ontology entry (PRIMARY — exact DB matches)
                linkedin_labels = entry.get("linkedin_labels", [])
                terms.extend(linkedin_labels)

                # 2. Canonical name
                canonical = entry.get("canonical_name")
                if canonical:
                    terms.append(canonical)

                # 3. Parent's linkedin_labels (for subcategories/themes)
                parent_key = entry.get('parent_industry')
                if parent_key:
                    parent_entry_found = self._find_industry_entry_with_parent(parent_key)[0]
                    if parent_entry_found:
                        parent_linkedin = parent_entry_found.get("linkedin_labels", [])
                        terms.extend(parent_linkedin)
                        parent_canonical = parent_entry_found.get("canonical_name")
                        if parent_canonical:
                            terms.append(parent_canonical)

                # 4. Children's canonicals + linkedin_labels (for broad parent keys)
                if not entry.get('parent_industry'):
                    industries = self.industry_taxonomy.get('industries', {})
                    for child_key, child_entry in industries.items():
                        if child_entry.get('parent_industry') == key:
                            child_canonical = child_entry.get('canonical_name')
                            if child_canonical:
                                terms.append(child_canonical)
                            child_linkedin = child_entry.get('linkedin_labels', [])
                            terms.extend(child_linkedin)

                if parent_entry:
                    parent_canonical = parent_entry.get("canonical_name")
                    if parent_canonical:
                        terms.append(parent_canonical)

        elif taxonomy_type == "profession":
            professions = self.profession_taxonomy.get('professions', {})
            entry = professions.get(key)
            if entry:
                canonical = entry.get("canonical_name")
                if canonical:
                    terms.append(canonical)

                # Check for parent profession
                parent_key = entry.get('parent_profession')
                if parent_key:
                    parent_entry = professions.get(parent_key)
                    if parent_entry:
                        parent_canonical = parent_entry.get("canonical_name")
                        if parent_canonical:
                            terms.append(parent_canonical)

                # Find children (if this is a parent)
                if not entry.get('parent_profession'):
                    for child_key, child_entry in professions.items():
                        if child_entry.get('parent_profession') == key:
                            child_canonical = child_entry.get('canonical_name')
                            if child_canonical:
                                terms.append(child_canonical)

                # NO SYNONYMS

        elif taxonomy_type == "location":
            # PHASE 2: Location key → database_locations for context filter
            # Uses the actual DB labels from locations.json (not synonyms)
            entry, db_labels = self._find_location_entry_with_db_labels(key)
            if db_labels:
                terms.extend(db_labels)
                logger.debug(f"Location key '{key}' → {len(db_labels)} DB labels")

        # Dedupe while preserving order
        seen = set()
        unique = []
        for t in terms:
            t_lower = t.lower()
            if t_lower not in seen:
                seen.add(t_lower)
                unique.append(t)

        return unique[:limit]

    def get_skills_for_profession(self, profession_key: str, limit: int = 8) -> List[str]:
        """
        Get core skills for a profession key from skill_profession_mappings.

        Phase 3B: Used by enrichment to add skill context to match explanations.
        Returns skill names (to_name) from required_skills across all career levels.

        Args:
            profession_key: Profession ontology key (e.g., "software_developers")
            limit: Max skills to return (default 8, guardrail for verbosity)

        Returns:
            List of skill names (e.g., ["Python", "JavaScript", "Git"])
            Empty list if profession not found or no skills mapped

        Note: Returns skills in deterministic order (as defined in mappings).
        Never fails - returns empty list on any error.
        """
        if not self._loaded:
            return []

        try:
            mappings = self.skill_profession_mappings.get("mappings", {})

            # Build candidate keys: exact, strip-s, add-s
            alt_key = profession_key.rstrip("s") if profession_key.endswith("s") else profession_key + "s"
            candidates = [k for k in [profession_key, alt_key] if k in mappings]

            if not candidates:
                logger.debug(f"No skill mappings found for profession key: {profession_key}")
                return []

            # Pick the variant with the most career levels (richest data)
            def _richness(k: str) -> int:
                d = mappings[k]
                levels = d.get("career_levels", {})
                total = 0
                for ld in levels.values():
                    total += len(ld.get("required_skills", []))
                    total += len(ld.get("preferred_skills", []))
                return total

            best_key = max(candidates, key=_richness)
            profession_data = mappings[best_key]

            # Collect required skills from all career levels
            skills = []
            seen_keys = set()
            career_levels = profession_data.get("career_levels", {})

            for level_name, level_data in career_levels.items():
                for skill in level_data.get("required_skills", []):
                    skill_key = skill.get("to_key")
                    skill_name = skill.get("to_name")
                    if skill_key and skill_key not in seen_keys and skill_name:
                        seen_keys.add(skill_key)
                        skills.append(skill_name)

            # Fallback: if fewer than 3 required_skills, supplement with preferred_skills
            if len(skills) < 3:
                for level_name, level_data in career_levels.items():
                    for skill in level_data.get("preferred_skills", []):
                        skill_key = skill.get("to_key")
                        skill_name = skill.get("to_name")
                        if skill_key and skill_key not in seen_keys and skill_name:
                            seen_keys.add(skill_key)
                            skills.append(skill_name)

            # Cap at limit (guardrail)
            result = skills[:limit]
            if result:
                logger.debug(f"Profession '{profession_key}' → {len(result)} core skills (from '{best_key}')")
            return result

        except (RuntimeError, ValueError, TypeError, KeyError) as e:
            # TD1-2: Avoid blind exception handling; profession skill extraction can fail on expected shape issues.
            logger.warning(f"Error getting skills for profession '{profession_key}': {e}")
            return []

    # ============================================
    # FIELD MAPPING METHODS
    # Replaces KNOWN_PHRASES/KNOWN_ACRONYMS with configurable system
    # Added as part of architecture audit (2024-11-29)
    # ============================================

    def _get_field_mapping_rule(self, ontology_type: OntologyType) -> Optional[FieldMappingRule]:
        """Get the field mapping rule for an ontology type"""
        for rule in DEFAULT_FIELD_MAPPINGS:
            if rule.ontology_type == ontology_type:
                return rule
        return None

    def _infer_field_from_context(
        self,
        ontology_type: OntologyType,
        message: str
    ) -> Tuple[StateField, bool]:
        """
        Infer the appropriate state field based on message context.

        Args:
            ontology_type: The type of ontology match (industry, profession, etc.)
            message: The full user message for context analysis

        Returns:
            Tuple of (StateField, context_matched: bool)
            - If context patterns match, returns the context-specific field
            - Otherwise returns the default field for this ontology type
        """
        rule = self._get_field_mapping_rule(ontology_type)
        if not rule:
            # Fallback for unknown types
            return StateField.TARGET_INDUSTRY, False

        message_lower = message.lower()

        # Check context patterns in order (first match wins)
        for pattern, target_field in rule.context_patterns.items():
            if re.search(pattern, message_lower):
                logger.debug(f"Context pattern '{pattern}' matched → {target_field.value}")
                return target_field, True

        # No context matched, use default
        return rule.default_field, False

    def _string_to_ontology_type(self, type_str: str) -> Optional[OntologyType]:
        """Convert string type to OntologyType enum"""
        type_map = {
            'industry': OntologyType.INDUSTRY,
            'profession': OntologyType.PROFESSION,
            'education': OntologyType.EDUCATION,
            'location': OntologyType.LOCATION,
        }
        return type_map.get(type_str.lower())

    def detect_terms_in_message(
        self,
        message: str,
        detect_types: Optional[List[str]] = None
    ) -> List[DetectedTerm]:
        """
        Detect and map all ontology terms in a message.

        This is the main entry point for extraction.py to use instead of
        iterating over KNOWN_PHRASES and KNOWN_ACRONYMS.

        Args:
            message: User message to analyze
            detect_types: Optional list of types to detect. Default: all types.
                          Example: ['industry', 'profession']

        Returns:
            List of DetectedTerm objects with full mapping information.
            Sorted by position (first matches first), then by confidence.

        Usage in extraction.py:
            ```
            from core.ontology_cache import get_ontology_cache

            cache = get_ontology_cache()
            detected = cache.detect_terms_in_message(message, ['industry', 'profession'])

            for term in detected:
                extracted_fields[term.state_field.value] = term.canonical
            ```
        """
        if not self._loaded:
            raise RuntimeError("Ontology cache not loaded. Call load_all_ontologies() first.")

        detected: List[DetectedTerm] = []
        message_lower = message.lower()

        # Determine which ontology types to check
        if detect_types is None:
            detect_types = ['industry', 'profession', 'education']

        # Build a combined lookup of all terms to check
        # Format: {term_lower: (canonical, ontology_type, synonyms, method)}
        terms_to_check: Dict[str, Tuple[str, str, List[str], str]] = {}

        if 'industry' in detect_types:
            for term, data in self._industry_synonyms.items():
                terms_to_check[term] = (
                    data['canonical'],
                    'industry',
                    data.get('synonyms', []),
                    data.get('method', 'synonym')
                )

        if 'profession' in detect_types:
            for term, data in self._profession_synonyms.items():
                # Don't overwrite industry matches (industry takes priority)
                if term not in terms_to_check:
                    terms_to_check[term] = (
                        data['canonical'],
                        'profession',
                        data.get('synonyms', []),
                        data.get('method', 'synonym')
                    )

        if 'education' in detect_types:
            for term, data in self._education_synonyms.items():
                if term not in terms_to_check:
                    terms_to_check[term] = (
                        data['canonical'],
                        'education',
                        data.get('synonyms', []),
                        data.get('method', 'synonym')
                    )

        # Sort by term length (longest first) for greedy matching
        sorted_terms = sorted(terms_to_check.keys(), key=len, reverse=True)

        # Track positions already matched to avoid overlapping matches
        matched_positions: List[Tuple[int, int]] = []

        def overlaps_with_existing(start: int, end: int) -> bool:
            """Check if position range overlaps with any existing match"""
            for m_start, m_end in matched_positions:
                if not (end <= m_start or start >= m_end):
                    return True
            return False

        # Find all term matches in the message
        for term in sorted_terms:
            # Use word boundary matching for single words, substring for multi-word
            if ' ' in term:
                # Multi-word phrase: match as substring
                pattern = re.escape(term)
            else:
                # Single word: match with word boundaries
                pattern = r'\b' + re.escape(term) + r'\b'

            for match in re.finditer(pattern, message_lower):
                start, end = match.start(), match.end()

                # Skip if overlaps with existing match
                if overlaps_with_existing(start, end):
                    continue

                canonical, type_str, synonyms, method = terms_to_check[term]
                ontology_type = self._string_to_ontology_type(type_str)

                if not ontology_type:
                    continue

                # Infer the state field based on context
                state_field, context_matched = self._infer_field_from_context(
                    ontology_type, message
                )

                # Calculate confidence based on match method
                confidence = {
                    'exact': 1.0,
                    'key': 0.95,
                    'synonym': 0.90,
                    'keyword': 0.88,
                }.get(method, 0.85)

                detected.append(DetectedTerm(
                    term=match.group(),
                    canonical=canonical,
                    ontology_type=ontology_type,
                    state_field=state_field,
                    confidence=confidence,
                    match_method=method,
                    context_matched=context_matched,
                    position=(start, end)
                ))

                matched_positions.append((start, end))

        # Sort by position, then by confidence
        detected.sort(key=lambda d: (d.position[0], -d.confidence))

        logger.debug(f"Detected {len(detected)} terms in message: {[d.term for d in detected]}")
        return detected

    def detect_raw_terms_in_message(
        self,
        message: str,
        detect_types: Optional[List[str]] = None
    ) -> List[RawExtraction]:
        """
        Detect raw ontology terms in a message WITHOUT normalizing them.

        CLEAN SEPARATION ARCHITECTURE:
        - EXTRACTION phase calls this method
        - Returns RAW terms exactly as user wrote them
        - Does NOT return canonical forms - that's NORMALIZATION's job

        This enforces the principle: extraction.py should NEVER do normalization.

        Args:
            message: User message to analyze
            detect_types: Optional list of types to detect. Default: all types.
                          Example: ['industry', 'profession']

        Returns:
            List of RawExtraction objects with:
            - term: Exactly as user wrote it (e.g., "fintech", not "Financial Technology")
            - type_hint: What type we think it is (industry/profession/education/location)
            - field_hint: Context-inferred target (current/target/general)
            - position: Where in the message
            - detection_method: How we found it (ontology_match, pattern)
            - confidence: How sure we are

        Usage in extraction.py:
            ```
            from core.ontology_cache import get_ontology_cache

            cache = get_ontology_cache()
            raw_terms = cache.detect_raw_terms_in_message(message)

            # Pass to normalization node - DO NOT normalize here!
            state["raw_extractions"] = raw_terms
            ```

        Normalization node will later convert:
            raw_terms[0].term = "fintech"  →  normalized_fields["target_industry"] = "Financial Technology"
        """
        if not self._loaded:
            raise RuntimeError("Ontology cache not loaded. Call load_all_ontologies() first.")

        raw_extractions: List[RawExtraction] = []
        message_lower = message.lower()

        # Determine which ontology types to check
        if detect_types is None:
            detect_types = ['industry', 'profession', 'education']

        # Build a combined lookup of all terms to check
        # Format: {term_lower: (ontology_type, method)}
        # NOTE: We do NOT include canonical forms here - that's the key difference!
        terms_to_check: Dict[str, Tuple[str, str]] = {}

        if 'industry' in detect_types:
            for term, data in self._industry_synonyms.items():
                terms_to_check[term] = ('industry', data.get('method', 'synonym'))

        if 'profession' in detect_types:
            for term, data in self._profession_synonyms.items():
                # Don't overwrite industry matches (industry takes priority)
                if term not in terms_to_check:
                    terms_to_check[term] = ('profession', data.get('method', 'synonym'))

        if 'education' in detect_types:
            for term, data in self._education_synonyms.items():
                if term not in terms_to_check:
                    terms_to_check[term] = ('education', data.get('method', 'synonym'))

        # Sort by term length (longest first) for greedy matching
        sorted_terms = sorted(terms_to_check.keys(), key=len, reverse=True)

        # Track positions already matched to avoid overlapping matches
        matched_positions: List[Tuple[int, int]] = []

        def overlaps_with_existing(start: int, end: int) -> bool:
            """Check if position range overlaps with any existing match"""
            for m_start, m_end in matched_positions:
                if not (end <= m_start or start >= m_end):
                    return True
            return False

        # Find all term matches in the message
        for term in sorted_terms:
            # Use word boundary matching for single words, substring for multi-word
            if ' ' in term:
                # Multi-word phrase: match as substring
                pattern = re.escape(term)
            else:
                # Single word: match with word boundaries
                pattern = r'\b' + re.escape(term) + r'\b'

            for match in re.finditer(pattern, message_lower):
                start, end = match.start(), match.end()

                # Skip if overlaps with existing match
                if overlaps_with_existing(start, end):
                    continue

                type_str, method = terms_to_check[term]
                ontology_type = self._string_to_ontology_type(type_str)

                if not ontology_type:
                    continue

                # Infer the FIELD HINT (current/target/general) based on context
                # This is allowed in extraction - we're inferring WHERE the value goes,
                # not WHAT the canonical value is
                state_field, _ = self._infer_field_from_context(ontology_type, message)

                # Determine field_hint from state_field
                field_hint = 'target'  # default
                if state_field:
                    if 'current' in state_field.value.lower():
                        field_hint = 'current'
                    elif 'target' in state_field.value.lower():
                        field_hint = 'target'
                    else:
                        field_hint = 'general'

                # Calculate confidence based on match method
                confidence = {
                    'exact': 1.0,
                    'key': 0.95,
                    'synonym': 0.90,
                    'keyword': 0.88,
                }.get(method, 0.85)

                # Create RawExtraction - note: NO canonical field!
                raw_extractions.append(RawExtraction(
                    term=match.group(),  # Exactly as user wrote it
                    type_hint=type_str,  # "industry", "profession", "education"
                    field_hint=field_hint,  # "current", "target", "general"
                    position=(start, end),
                    detection_method='ontology_match',
                    confidence=confidence
                ))

                matched_positions.append((start, end))

        # Sort by position, then by confidence
        raw_extractions.sort(key=lambda r: (r.position[0], -r.confidence))

        logger.debug(
            f"Detected {len(raw_extractions)} RAW terms (no normalization): "
            f"{[(r.term, r.type_hint) for r in raw_extractions]}"
        )
        return raw_extractions

    def detect_and_map_single_term(
        self,
        term: str,
        message_context: Optional[str] = None
    ) -> Optional[DetectedTerm]:
        """
        Look up a single term and map it to a state field.

        Args:
            term: The term to look up
            message_context: Optional full message for context-aware field inference

        Returns:
            DetectedTerm if found, None otherwise
        """
        # Try each ontology type in priority order
        for type_str in ['industry', 'profession', 'education']:
            result = self.lookup_term(term, type_str)
            if result:
                ontology_type = self._string_to_ontology_type(type_str)
                if not ontology_type:
                    continue

                # Use message context if provided, otherwise use default field
                if message_context:
                    state_field, context_matched = self._infer_field_from_context(
                        ontology_type, message_context
                    )
                else:
                    rule = self._get_field_mapping_rule(ontology_type)
                    state_field = rule.default_field if rule else StateField.TARGET_INDUSTRY
                    context_matched = False

                return DetectedTerm(
                    term=term,
                    canonical=result['canonical'],
                    ontology_type=ontology_type,
                    state_field=state_field,
                    confidence=result.get('confidence', 0.85),
                    match_method=result.get('method', 'lookup'),
                    context_matched=context_matched,
                    position=(0, len(term))
                )

        return None

    def detect_raw_single_term(
        self,
        term: str,
        message_context: Optional[str] = None
    ) -> Optional[RawExtraction]:
        """
        Check if a single term exists in ontology WITHOUT normalizing it.

        CLEAN SEPARATION: Returns raw term info only, no canonical form.
        Use this in extraction.py when you need to check individual terms.

        Args:
            term: The term to check
            message_context: Optional full message for context-aware field inference

        Returns:
            RawExtraction if term found, None otherwise.
            NOTE: Does NOT include canonical - normalization does that later.
        """
        # Try each ontology type in priority order
        for type_str in ['industry', 'profession', 'education']:
            result = self.lookup_term(term, type_str)
            if result:
                ontology_type = self._string_to_ontology_type(type_str)
                if not ontology_type:
                    continue

                # Infer field hint from context
                field_hint = 'target'  # default
                if message_context:
                    state_field, _ = self._infer_field_from_context(
                        ontology_type, message_context
                    )
                    if state_field:
                        if 'current' in state_field.value.lower():
                            field_hint = 'current'
                        elif 'target' in state_field.value.lower():
                            field_hint = 'target'
                        else:
                            field_hint = 'general'

                return RawExtraction(
                    term=term,  # Exactly as provided - NOT canonical
                    type_hint=type_str,
                    field_hint=field_hint,
                    position=(0, len(term)),
                    detection_method='ontology_lookup',
                    confidence=result.get('confidence', 0.85)
                )

        return None

    def term_exists(self, term: str, ontology_type: Optional[str] = None) -> bool:
        """
        Check if a term exists in the ontology WITHOUT returning any mapping.

        This is the purest form of "detection only" - just returns True/False.
        Use this when you only need to know if a term is recognized.

        Args:
            term: The term to check
            ontology_type: Optional type to check ('industry', 'profession', 'education').
                          If None, checks all types.

        Returns:
            True if term exists in ontology, False otherwise.
        """
        types_to_check = [ontology_type] if ontology_type else ['industry', 'profession', 'education']

        for type_str in types_to_check:
            result = self.lookup_term(term, type_str)
            if result:
                return True

        return False

    def get_field_for_type(
        self,
        ontology_type: str,
        message_context: Optional[str] = None
    ) -> str:
        """
        Get the state field name for an ontology type.

        Convenience method for simple cases where you have the type
        and want the default or context-inferred field.

        Args:
            ontology_type: 'industry', 'profession', 'education', or 'location'
            message_context: Optional message for context-aware inference

        Returns:
            State field name as string (e.g., 'target_industry', 'current_role')
        """
        otype = self._string_to_ontology_type(ontology_type)
        if not otype:
            return 'target_industry'  # Safe default

        if message_context:
            field, _ = self._infer_field_from_context(otype, message_context)
            return field.value
        else:
            rule = self._get_field_mapping_rule(otype)
            return rule.default_field.value if rule else 'target_industry'

    # ============================================
    # KNOWLEDGE GRAPH READINESS METHODS
    # Get full entry data including standard codes for Neo4j/RDF export
    # Added as part of architecture audit (2024-11-29)
    # ============================================

    def get_full_entry(
        self,
        term: str,
        ontology_type: Optional[str] = None
    ) -> Optional[Dict[str, Any]]:
        """
        Get the full ontology entry for a term, including standard codes.

        This provides all data needed for knowledge graph export:
        - NAICS/NACE codes for industries
        - ISCO codes for professions
        - Parent/child relationships
        - Full synonym list

        Args:
            term: The term to look up (can be raw or canonical)
            ontology_type: 'industry' or 'profession' (optional, will try both)

        Returns:
            Full entry dict including naics_codes, nace_codes, isco_codes, etc.
            Returns None if not found.
        """
        # First lookup to get the canonical form and key
        lookup_result = self.lookup_term(term, ontology_type)
        if not lookup_result:
            return None

        key = lookup_result.get('key')
        entry_type = lookup_result.get('type', ontology_type)

        if not key:
            return None

        # Get the full entry from the appropriate taxonomy
        # Note: Taxonomies may have entries nested under a category key (e.g., 'industries')
        full_entry = None
        if entry_type == 'industry':
            # Try direct lookup first
            full_entry = self.industry_taxonomy.get(key)
            # If not found, try nested under 'industries'
            if not full_entry and 'industries' in self.industry_taxonomy:
                full_entry = self.industry_taxonomy['industries'].get(key)
        elif entry_type == 'profession':
            full_entry = self.profession_taxonomy.get(key)
            if not full_entry and 'professions' in self.profession_taxonomy:
                full_entry = self.profession_taxonomy['professions'].get(key)
        elif entry_type == 'education':
            full_entry = self.education_taxonomy.get(key)
            if not full_entry and 'education' in self.education_taxonomy:
                full_entry = self.education_taxonomy['education'].get(key)

        if full_entry and isinstance(full_entry, dict):
            # Return a copy with the key added
            result = dict(full_entry)
            result['ontology_key'] = key
            result['ontology_type'] = entry_type
            return result

        return None

    def get_standard_codes(
        self,
        term: str,
        ontology_type: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Get standard classification codes for a term.

        Returns codes for industry standards (NAICS, NACE) or
        profession standards (ISCO) depending on type.

        Used for:
        - Knowledge graph interoperability
        - External system integration
        - Data export to standard formats

        Args:
            term: The term to look up
            ontology_type: 'industry' or 'profession' (optional)

        Returns:
            Dict with standard codes, e.g.:
            {
                'NAICS': ['5239'],
                'NACE': ['64.19'],
                'ISCO': None,  # Only for professions
            }
        """
        entry = self.get_full_entry(term, ontology_type)
        if not entry:
            return {}

        codes = {}

        # Industry standard codes
        if 'naics_codes' in entry:
            codes['NAICS'] = entry['naics_codes']
        if 'nace_codes' in entry:
            codes['NACE'] = entry['nace_codes']

        # Profession standard codes
        if 'isco_codes' in entry:
            codes['ISCO'] = entry['isco_codes']
        if 'isco_code' in entry:  # Some entries use singular
            codes['ISCO'] = [entry['isco_code']]

        return codes

    def get_relationships(
        self,
        term: str,
        ontology_type: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        Get relationships for a term (for knowledge graph edges).

        Returns relationships like:
        - Industry → related professions
        - Profession → related industries
        - Education → related professions
        - Education → related industries

        Data paths (verified 2026-05-08):
        - industry_to_professions.json: mappings[key].professions[] (flat list, profession_key/canonical_name)
        - profession_to_industries.json: mappings[key].industry_distribution.{tier}[] (to_key/to_name)
        - education_to_professions.json: mappings[key].pathways.{cat}.professions[] (to_key/to_name)
        - education_to_industries.json: mappings[key].industry_pathways.{cat}.industries[] (to_key/to_name)

        Args:
            term: The term to look up
            ontology_type: 'industry', 'profession', or 'education'

        Returns:
            List of relationship dicts:
            [
                {
                    'type': 'COMMON_ROLE',
                    'target': 'Software Engineer',
                    'target_key': 'software_engineer',
                    'weight': 0.90,
                    'source': 'industry_to_professions.json'
                }
            ]
        """
        lookup_result = self.lookup_term(term, ontology_type)
        if not lookup_result:
            return []

        key = lookup_result.get('key')
        entry_type = lookup_result.get('type', ontology_type)
        relationships = []

        # Industry → Profession relationships
        # Path: industry_to_profession['mappings'][key]['professions'] (flat list)
        if entry_type == 'industry':
            mappings = self.industry_to_profession.get('mappings', {})
            mapping = mappings.get(key)
            if mapping:
                professions = mapping.get('professions', [])
                for prof in professions:
                    if isinstance(prof, dict):
                        relationships.append({
                            'type': 'COMMON_ROLE',
                            'target': prof.get('canonical_name', ''),
                            'target_key': prof.get('profession_key', ''),
                            'weight': prof.get('employment_share', 0.5),
                            'role_type': prof.get('role_type', 'general'),
                            'source': 'industry_to_professions.json'
                        })

        # Profession → Industry relationships
        # Path: profession_to_industry['mappings'][key]['industry_distribution']['primary_industries']
        if entry_type == 'profession':
            mappings = self.profession_to_industry.get('mappings', {})
            mapping = mappings.get(key)
            if mapping:
                industry_distribution = mapping.get('industry_distribution', {})
                for industry_tier in ['primary_industries', 'secondary_industries', 'emerging_industries']:
                    industries = industry_distribution.get(industry_tier, [])
                    for ind in industries:
                        if isinstance(ind, dict):
                            relationships.append({
                                'type': 'WORKS_IN_INDUSTRY',
                                'target': ind.get('to_name', ind.get('industry', '')),
                                'target_key': ind.get('to_key', ''),
                                'weight': ind.get('employment_share', 0.5),
                                'confidence': ind.get('confidence', 0.8),
                                'tier': industry_tier.replace('_industries', ''),
                                'source': 'profession_to_industries.json'
                            })

        # Education → Profession relationships
        # Path: education_to_profession['mappings'][key]['pathways'][category]['professions']
        if entry_type == 'education':
            mappings = self.education_to_profession.get('mappings', {})
            mapping = mappings.get(key)
            if mapping:
                pathways = mapping.get('pathways', {})
                for pathway_key, pathway_data in pathways.items():
                    if not isinstance(pathway_data, dict):
                        continue
                    professions = pathway_data.get('professions', [])
                    for prof in professions:
                        if isinstance(prof, dict):
                            relationships.append({
                                'type': 'LEADS_TO_PROFESSION',
                                'target': prof.get('to_name', prof.get('profession', '')),
                                'target_key': prof.get('to_key', ''),
                                'weight': prof.get('confidence', 0.8),
                                'pathway_type': prof.get('pathway_type', 'direct'),
                                'entry_level': prof.get('entry_level', 'unknown'),
                                'category': pathway_data.get('canonical_name', pathway_key),
                                'source': 'education_to_professions.json'
                            })

        # Education → Industry relationships
        # Path: education_to_industry['mappings'][key]['industry_pathways'][category]['industries']
        if entry_type == 'education':
            mappings = self.education_to_industry.get('mappings', {})
            mapping = mappings.get(key)
            if mapping:
                industry_pathways = mapping.get('industry_pathways', {})
                for pathway_key, pathway_data in industry_pathways.items():
                    if not isinstance(pathway_data, dict):
                        continue
                    industries = pathway_data.get('industries', [])
                    for ind in industries:
                        if isinstance(ind, dict):
                            relationships.append({
                                'type': 'LEADS_TO_INDUSTRY',
                                'target': ind.get('to_name', ind.get('industry', '')),
                                'target_key': ind.get('to_key', ''),
                                'weight': ind.get('relevance', 0.7),
                                'entry_level': ind.get('entry_level', 'unknown'),
                                'typical_roles': ind.get('typical_roles', []),
                                'category': pathway_data.get('category_name', pathway_key),
                                'source': 'education_to_industries.json'
                            })

        return relationships

    def get_provenance(self, ontology_type: str) -> Dict[str, Any]:
        """
        Get provenance metadata for an ontology type.

        Returns version info, last update, and source file info.
        Used for audit trails and knowledge graph versioning.

        Args:
            ontology_type: 'industry', 'profession', or 'education'

        Returns:
            Provenance dict with version, last_updated, source, etc.
        """
        # Get schema metadata from the appropriate taxonomy
        metadata = {}

        if ontology_type == 'industry' and self.industry_taxonomy:
            # Look for schema_metadata at the root level
            if 'schema_metadata' in self.industry_taxonomy:
                meta = self.industry_taxonomy['schema_metadata']
                metadata = {
                    'ontology_version': meta.get('version', 'unknown'),
                    'last_updated': meta.get('last_updated', 'unknown'),
                    'mapping_source': 'industries.json',
                    'standards_basis': meta.get('standards_basis', [])
                }
            else:
                metadata = {
                    'ontology_version': '4.0.0',
                    'mapping_source': 'industries.json',
                    'last_validated': '2024-11-29'
                }
        elif ontology_type == 'profession' and self.profession_taxonomy:
            if 'schema_metadata' in self.profession_taxonomy:
                meta = self.profession_taxonomy['schema_metadata']
                metadata = {
                    'ontology_version': meta.get('version', 'unknown'),
                    'last_updated': meta.get('last_updated', 'unknown'),
                    'mapping_source': 'professions.json',
                    'standards_basis': meta.get('standards_basis', [])
                }
            else:
                metadata = {
                    'ontology_version': '3.0.0',
                    'mapping_source': 'professions.json',
                    'last_validated': '2024-11-29'
                }
        elif ontology_type == 'education' and self.education_taxonomy:
            metadata = {
                'ontology_version': '1.0.0',
                'mapping_source': 'education.json',
                'last_validated': '2024-11-29'
            }
        else:
            metadata = {
                'ontology_version': 'unknown',
                'mapping_source': f'{ontology_type}.json',
                'last_validated': 'unknown'
            }

        return metadata


# Global instance - will be initialized at startup or lazily
ontology_cache: Optional[OntologyCache] = None
_cache_init_attempted: bool = False

def get_ontology_cache() -> OntologyCache:
    """
    Get the global ontology cache instance.

    Supports lazy initialization for tests while preferring explicit startup init.
    If cache is not initialized, attempts lazy init once.
    """
    global ontology_cache, _cache_init_attempted
    if ontology_cache is None:
        if not _cache_init_attempted:
            _cache_init_attempted = True
            logger.info("Ontology cache not initialized - performing lazy initialization")
            try:
                init_ontology_cache()
            except (FileNotFoundError, json.JSONDecodeError, OSError, RuntimeError, ValueError, TypeError, KeyError) as e:
                # TD1-2: Avoid blind exception handling; lazy cache init can fail for expected IO/parse/shape issues.
                logger.error(f"Lazy ontology cache init failed: {e}")
                raise RuntimeError(f"Ontology cache initialization failed: {e}")
        else:
            raise RuntimeError("Ontology cache initialization already attempted and failed.")
    return ontology_cache


# Alias for backwards compatibility and simpler imports
get_cache = get_ontology_cache


def init_ontology_cache() -> CacheStats:
    """Initialize the global ontology cache (called at startup)"""
    global ontology_cache, _cache_init_attempted
    _cache_init_attempted = True
    ontology_cache = OntologyCache()
    return ontology_cache.load_all_ontologies()


def reset_ontology_cache():
    """Reset the ontology cache state (for testing only)"""
    global ontology_cache, _cache_init_attempted
    if ontology_cache:
        ontology_cache.clear_cache()
    ontology_cache = None
    _cache_init_attempted = False