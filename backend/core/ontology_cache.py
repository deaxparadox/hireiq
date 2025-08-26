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
        self.education_to_profession: Dict[str, Any] = {}
        self.profession_to_industry: Dict[str, Any] = {}
        self.professional_domains: Dict[str, Any] = {}
        self.industry_schema: Dict[str, Any] = {}
        self.global_sme_data: Dict[str, Any] = {}
        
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
            self._load_education_to_profession(base_path)
            self._load_profession_to_industry(base_path)
            self._load_professional_domains(base_path)
            self._load_industry_schema(base_path)
            self._load_global_sme_data(base_path)
            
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
        """Load education taxonomy with ISCED-F 2013 standards"""
        file_path = base_path / "education_taxonomy_comprehensive.json"
        
        if file_path.exists():
            with open(file_path, 'r', encoding='utf-8') as f:
                self.education_taxonomy = json.load(f)
            logger.info(f"   ✅ Education taxonomy: {len(self.education_taxonomy.get('fields', {})):,} fields")
        else:
            logger.warning(f"   ⚠️ Education taxonomy not found: {file_path}")
            self.education_taxonomy = {"fields": {}}
    
    def _load_industry_taxonomy(self, base_path: Path):
        """Load industry taxonomy with NAICS 2022 & NACE Rev.2.1"""
        file_path = base_path / "industry_taxonomy_comprehensive.json"
        
        if file_path.exists():
            with open(file_path, 'r', encoding='utf-8') as f:
                self.industry_taxonomy = json.load(f)
            logger.info(f"   ✅ Industry taxonomy: {len(self.industry_taxonomy.get('industries', {})):,} industries")
        else:
            logger.warning(f"   ⚠️ Industry taxonomy not found: {file_path}")
            self.industry_taxonomy = {"industries": {}}
    
    def _load_education_to_profession(self, base_path: Path):
        """Load education to profession mappings"""
        file_path = base_path / "education_to_profession_comprehensive.json"
        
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
        file_path = base_path / "profession_to_industry_comprehensive.json"
        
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
    
    def _load_professional_domains(self, base_path: Path):
        """Load professional domains for contextual understanding"""
        file_path = base_path / "professional_domains.json"
        
        if file_path.exists():
            with open(file_path, 'r', encoding='utf-8') as f:
                self.professional_domains = json.load(f)
            logger.info(f"   ✅ Professional domains: {len(self.professional_domains.get('domains', {})):,} domains")
        else:
            logger.warning(f"   ⚠️ Professional domains not found: {file_path}")
            self.professional_domains = {"domains": {}}
    
    def _load_industry_schema(self, base_path: Path):
        """Load legacy industry schema for backward compatibility"""
        file_path = base_path / "industry_schema.json"
        
        if file_path.exists():
            with open(file_path, 'r', encoding='utf-8') as f:
                self.industry_schema = json.load(f)
            logger.info(f"   ✅ Legacy schema: {len(self.industry_schema.get('industries', {})):,} entries")
        else:
            logger.warning(f"   ⚠️ Industry schema not found: {file_path}")
            self.industry_schema = {"industries": {}}
    
    def _load_global_sme_data(self, base_path: Path):
        """Load SME database for enhanced matching"""
        file_path = base_path / "sme_database.json"
        
        if file_path.exists():
            with open(file_path, 'r', encoding='utf-8') as f:
                self.global_sme_data = json.load(f)
            logger.info(f"   ✅ SME database: {len(self.global_sme_data.get('companies', []))} companies")
        else:
            logger.warning(f"   ⚠️ SME database not found: {file_path}")
            self.global_sme_data = {"companies": []}
    
    def _calculate_stats(self, load_time: float) -> CacheStats:
        """Calculate cache statistics for monitoring"""
        import sys
        
        # Calculate approximate memory usage
        education_size = sys.getsizeof(str(self.education_taxonomy)) / (1024 * 1024)
        industry_size = sys.getsizeof(str(self.industry_taxonomy)) / (1024 * 1024)
        mappings_size = sys.getsizeof(str(self.education_to_profession)) / (1024 * 1024)
        mappings_size += sys.getsizeof(str(self.profession_to_industry)) / (1024 * 1024)
        domains_size = sys.getsizeof(str(self.professional_domains)) / (1024 * 1024)
        schema_size = sys.getsizeof(str(self.industry_schema)) / (1024 * 1024)
        sme_size = sys.getsizeof(str(self.global_sme_data)) / (1024 * 1024)
        
        total_size = education_size + industry_size + mappings_size + domains_size + schema_size + sme_size
        
        return CacheStats(
            load_time=load_time,
            total_files=7,  # Number of files loaded
            cache_size_mb=total_size,
            education_entries=len(self.education_taxonomy.get('fields', {})),
            industry_entries=len(self.industry_taxonomy.get('industries', {})),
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
    
    def get_professional_domains(self) -> Dict[str, Any]:
        """Get cached professional domains"""
        if not self._loaded:
            raise RuntimeError("Ontology cache not loaded. Call load_all_ontologies() first.")
        return self.professional_domains
    
    def get_industry_schema(self) -> Dict[str, Any]:
        """Get cached industry schema (legacy compatibility)"""
        if not self._loaded:
            raise RuntimeError("Ontology cache not loaded. Call load_all_ontologies() first.")
        return self.industry_schema
    
    def get_global_sme_data(self) -> Dict[str, Any]:
        """Get cached SME database"""
        if not self._loaded:
            raise RuntimeError("Ontology cache not loaded. Call load_all_ontologies() first.")
        return self.global_sme_data
    
    def get_cache_stats(self) -> Optional[CacheStats]:
        """Get cache statistics for monitoring"""
        return self._cache_stats
    
    def is_loaded(self) -> bool:
        """Check if cache is loaded and ready"""
        return self._loaded
    
    def clear_cache(self):
        """Clear all cached data (for testing/reload scenarios)"""
        logger.info("🗑️ Clearing ontology cache")
        self.education_taxonomy = {}
        self.industry_taxonomy = {}
        self.education_to_profession = {}
        self.profession_to_industry = {}
        self.professional_domains = {}
        self.industry_schema = {}
        self.global_sme_data = {}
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