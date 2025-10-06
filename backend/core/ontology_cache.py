# backend/core/ontology_cache.py
"""
Centralized Ontology Cache Manager
Loads all ontology files once at startup for high-performance access
"""

import json
import logging
from pathlib import Path
from typing import Dict, Any, List, Optional
from dataclasses import dataclass
import time

logger = logging.getLogger(__name__)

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
        self.professional_domains: Dict[str, Any] = {}
        self.industry_schema: Dict[str, Any] = {}
        self.locations: Dict[str, Any] = {}
        
        self._cache_stats: Optional[CacheStats] = None
        self._loaded = False
        
    def load_all_ontologies(self, base_path: str = "ontologies") -> CacheStats:
        """
        Load all ontology files into memory cache
        Called once during application startup
        """
        start_time = time.time()
        base_path = Path(base_path)
        
        logger.info(f"🚀 Loading ontology cache from {base_path}")
        
        try:
            # Load each ontology file
            self._load_education_taxonomy(base_path)
            self._load_industry_taxonomy(base_path)
            self._load_profession_taxonomy(base_path)
            self._load_education_to_profession(base_path)
            self._load_profession_to_industry(base_path)
            self._load_industry_to_profession(base_path)
            self._load_education_to_industry(base_path)
            self._load_professional_domains(base_path)
            self._load_industry_schema(base_path)
            self._load_locations(base_path)
            
            # Calculate cache statistics
            load_time = time.time() - start_time
            self._cache_stats = self._calculate_stats(load_time)
            self._loaded = True
            
            logger.info(f"✅ Ontology cache loaded successfully in {load_time:.2f}s")
            logger.info(f"   📊 Cache size: {self._cache_stats.cache_size_mb:.1f}MB")
            logger.info(f"   📊 Total entries: {self._cache_stats.education_entries + self._cache_stats.industry_entries:,}")
            
            return self._cache_stats
            
        except Exception as e:
            logger.error(f"❌ Failed to load ontology cache: {e}")
            self._loaded = False
            raise
    
    def _load_education_taxonomy(self, base_path: Path):
        """Load education taxonomy with ISCED-F 2013 standards and flatten subcategories"""
        file_path = base_path / "education.json"
        
        if file_path.exists():
            with open(file_path, 'r', encoding='utf-8') as f:
                raw_data = json.load(f)
            
            # Extract the fields data
            raw_fields = raw_data.get('fields', {})
            flattened_fields = {}
            
            # Flatten the education field hierarchy
            for field_key, field_data in raw_fields.items():
                # Add the top-level field
                flattened_fields[field_key] = {
                    "canonical_name": field_data.get("canonical_name", ""),
                    "description": field_data.get("description", ""),
                    "isced_broad_code": field_data.get("isced_broad_code", ""),
                    "synonyms": field_data.get("synonyms", []),
                    "keywords": field_data.get("keywords", []),
                    "confidence": field_data.get("confidence", 0.9)
                }
                
                # Add subcategories as separate entries
                subcategories = field_data.get("subcategories", {})
                for subcat_key, subcat_data in subcategories.items():
                    flattened_fields[subcat_key] = {
                        "canonical_name": subcat_data.get("canonical_name", ""),
                        "description": subcat_data.get("description", ""),
                        "isced_narrow_code": subcat_data.get("isced_narrow_code", ""),
                        "synonyms": subcat_data.get("synonyms", []),
                        "keywords": subcat_data.get("keywords", []),
                        "confidence": subcat_data.get("confidence", 0.9),
                        "parent_field": field_key
                    }
            
            self.education_taxonomy = {"fields": flattened_fields}
            logger.info(f"   ✅ Education taxonomy: {len(raw_fields):,} top-level + {len(flattened_fields) - len(raw_fields):,} subcategories = {len(flattened_fields):,} total")
        else:
            logger.warning(f"   ⚠️ Education taxonomy not found: {file_path}")
            self.education_taxonomy = {"fields": {}}
    
    def _load_industry_taxonomy(self, base_path: Path):
        """Load industry taxonomy with NAICS 2022 & NACE Rev.2.1 and flatten subcategories"""
        file_path = base_path / "industries.json"
        
        if file_path.exists():
            with open(file_path, 'r', encoding='utf-8') as f:
                raw_data = json.load(f)
            
            # Extract the industries data
            raw_industries = raw_data.get('industries', {})
            flattened_industries = {}
            
            # Flatten the industry hierarchy
            for industry_key, industry_data in raw_industries.items():
                # Add the top-level industry
                flattened_industries[industry_key] = {
                    "canonical_name": industry_data.get("canonical_name", ""),
                    "description": industry_data.get("description", ""),
                    "naics_codes": industry_data.get("naics_codes", []),
                    "nace_codes": industry_data.get("nace_codes", []),
                    "synonyms": industry_data.get("synonyms", []),
                    "keywords": industry_data.get("keywords", []),
                    "confidence": industry_data.get("confidence", 0.9)
                }
                
                # Add subcategories as separate entries
                subcategories = industry_data.get("subcategories", {})
                for subcat_key, subcat_data in subcategories.items():
                    flattened_industries[subcat_key] = {
                        "canonical_name": subcat_data.get("canonical_name", ""),
                        "description": subcat_data.get("description", ""),
                        "naics_codes": subcat_data.get("naics_codes", []),
                        "nace_codes": subcat_data.get("nace_codes", []),
                        "synonyms": subcat_data.get("synonyms", []),
                        "keywords": subcat_data.get("keywords", []),
                        "confidence": subcat_data.get("confidence", 0.9),
                        "parent_industry": industry_key
                    }
            
            self.industry_taxonomy = {"industries": flattened_industries}
            logger.info(f"   ✅ Industry taxonomy: {len(raw_industries):,} top-level + {len(flattened_industries) - len(raw_industries):,} subcategories = {len(flattened_industries):,} total")
        else:
            logger.warning(f"   ⚠️ Industry taxonomy not found: {file_path}")
            self.industry_taxonomy = {"industries": {}}
    
    def _load_profession_taxonomy(self, base_path: Path):
        """Load profession taxonomy with ISCO-08 standards and flatten subcategories"""
        file_path = base_path / "professions.json"
        
        if file_path.exists():
            with open(file_path, 'r', encoding='utf-8') as f:
                raw_data = json.load(f)
            
            # Extract the professions data
            raw_professions = raw_data.get('professions', {})
            flattened_professions = {}
            
            # Flatten the profession hierarchy
            for profession_key, profession_data in raw_professions.items():
                # Add the top-level profession
                flattened_professions[profession_key] = {
                    "canonical_name": profession_data.get("canonical_name", ""),
                    "description": profession_data.get("description", ""),
                    "isco_major_group": profession_data.get("isco_major_group", ""),
                    "synonyms": profession_data.get("synonyms", []),
                    "keywords": profession_data.get("keywords", []),
                    "confidence": profession_data.get("confidence", 0.9)
                }
                
                # Add subcategories as separate entries
                subcategories = profession_data.get("subcategories", {})
                for subcat_key, subcat_data in subcategories.items():
                    flattened_professions[subcat_key] = {
                        "canonical_name": subcat_data.get("canonical_name", ""),
                        "description": subcat_data.get("description", ""),
                        "isco_minor_group": subcat_data.get("isco_minor_group", ""),
                        "synonyms": subcat_data.get("synonyms", []),
                        "keywords": subcat_data.get("keywords", []),
                        "confidence": subcat_data.get("confidence", 0.9),
                        "parent_profession": profession_key
                    }
            
            self.profession_taxonomy = {"professions": flattened_professions}
            logger.info(f"   ✅ Profession taxonomy: {len(raw_professions):,} top-level + {len(flattened_professions) - len(raw_professions):,} subcategories = {len(flattened_professions):,} total")
        else:
            logger.warning(f"   ⚠️ Profession taxonomy not found: {file_path}")
            self.profession_taxonomy = {"professions": {}}
    
    def _load_industry_schema(self, base_path: Path):
        """Load extended industry schema with modern terminology"""
        file_path = base_path / "industry_schema.json"
        
        if file_path.exists():
            with open(file_path, 'r', encoding='utf-8') as f:
                self.industry_schema = json.load(f)
            logger.info(f"   ✅ Extended industry schema: {len(self.industry_schema.get('industries', {})):,} industries")
        else:
            logger.warning(f"   ⚠️ Extended industry schema not found: {file_path}")
            self.industry_schema = {"industries": {}}
    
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
    
    def _load_professional_domains(self, base_path: Path):
        """Load professional domains for contextual understanding"""
        file_path = base_path / "domain_taxonomy.json"
        
        if file_path.exists():
            with open(file_path, 'r', encoding='utf-8') as f:
                self.professional_domains = json.load(f)
            logger.info(f"   ✅ Professional domains: {len(self.professional_domains.get('domains', {})):,} domains")
        else:
            logger.warning(f"   ⚠️ Professional domains not found: {file_path}")
            self.professional_domains = {"domains": {}}
    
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
        """Calculate cache statistics for monitoring"""
        import sys
        
        # Calculate approximate memory usage
        education_size = sys.getsizeof(str(self.education_taxonomy)) / (1024 * 1024)
        industry_size = sys.getsizeof(str(self.industry_taxonomy)) / (1024 * 1024)
        profession_size = sys.getsizeof(str(self.profession_taxonomy)) / (1024 * 1024)
        mappings_size = sys.getsizeof(str(self.education_to_profession)) / (1024 * 1024)
        mappings_size += sys.getsizeof(str(self.profession_to_industry)) / (1024 * 1024)
        domains_size = sys.getsizeof(str(self.professional_domains)) / (1024 * 1024)
        schema_size = sys.getsizeof(str(self.industry_schema)) / (1024 * 1024)
        
        total_size = education_size + industry_size + profession_size + mappings_size + domains_size + schema_size
        
        return CacheStats(
            load_time=load_time,
            total_files=10,  # Number of files loaded (now includes all mapping files)
            cache_size_mb=total_size,
            education_entries=len(self.education_taxonomy.get('fields', {})),
            industry_entries=len(self.industry_taxonomy.get('industries', {})),
            profession_entries=len(self.profession_taxonomy.get('professions', {})),
            profession_mappings=len(self.education_to_profession.get('mappings', {})),
            education_to_profession_entries=len(self.education_to_profession.get('mappings', {})),
            profession_to_industry_entries=len(self.profession_to_industry.get('mappings', {})),
            domains_count=len(self.professional_domains.get('domains', {}))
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
    
    def get_industry_schema(self) -> Dict[str, Any]:
        """Get cached industry schema (extended with modern terminology)"""
        if not self._loaded:
            raise RuntimeError("Ontology cache not loaded. Call load_all_ontologies() first.")
        return self.industry_schema
    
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
    
    def get_professional_domains(self) -> Dict[str, Any]:
        """Get cached professional domains"""
        if not self._loaded:
            raise RuntimeError("Ontology cache not loaded. Call load_all_ontologies() first.")
        return self.professional_domains
    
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
        """Clear all cached data (for testing/reload scenarios)"""
        logger.info("🗑️ Clearing ontology cache")
        self.industries = {}
        self.education = {}
        self.professions = {}
        self.education_to_professions = {}
        self.profession_to_industries = {}
        self.education_to_industries = {}
        self.industry_to_professions = {}
        self._cache_stats = None
        self._loaded = False

# Global instance - will be initialized at startup
ontology_cache: Optional[OntologyCache] = None

def get_ontology_cache() -> OntologyCache:
    """Get the global ontology cache instance"""
    global ontology_cache
    if ontology_cache is None:
        raise RuntimeError("Ontology cache not initialized. This should be done at startup.")
    return ontology_cache

def init_ontology_cache() -> CacheStats:
    """Initialize the global ontology cache (called at startup)"""
    global ontology_cache
    ontology_cache = OntologyCache()
    return ontology_cache.load_all_ontologies()