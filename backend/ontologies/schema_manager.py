# backend/ontologies/schema_manager.py
"""
Basic Schema Manager for Career Advisor Bot
"""

import json
from pathlib import Path
from typing import Dict, Any, Optional, List
from dataclasses import dataclass
import logging

logger = logging.getLogger(__name__)

@dataclass
class NormalizationResult:
    """Result of industry normalization"""
    normalized: str
    original: str
    confidence: float
    method: str = 'exact'
    gics_code: Optional[str] = None
    parent_category: Optional[str] = None
    synonyms: list = None
    metadata: Dict[str, Any] = None
    
    def __post_init__(self):
        if self.synonyms is None:
            self.synonyms = []
        if self.metadata is None:
            self.metadata = {}

@dataclass
class LocationNormalizationResult:
    """Result of location normalization"""
    normalized_locations: list  # List of database location strings
    original: str
    confidence: float
    method: str = 'exact'
    region_type: Optional[str] = None  # 'city', 'region', 'country', 'remote'
    country: Optional[str] = None
    region_key: Optional[str] = None  # The ontology key for the matched region (e.g., 'london', 'silicon_valley')
    synonyms: list = None
    metadata: Dict[str, Any] = None
    
    def __post_init__(self):
        if self.synonyms is None:
            self.synonyms = []
        if self.metadata is None:
            self.metadata = {}
        if self.normalized_locations is None:
            self.normalized_locations = []

class IndustrySchemaManager:
    """Basic industry schema manager with optional cached data support"""
    
    def __init__(self, schema_path: str = "ontologies/industries.json", cached_data: Dict[str, Any] = None):
        self.schema_path = Path(schema_path)
        self.schema = {}
        
        # Use cached data if provided for better performance
        if cached_data:
            self._load_from_cache(cached_data)
        else:
            self._load_schema()
    
    def _load_from_cache(self, cached_data: Dict[str, Any]):
        """Load schema data from pre-loaded cache for high performance"""
        try:
            self.schema = cached_data.get('industries', {})
            logger.info(f"✅ Schema manager loaded from cache - industries: {len(self.schema.get('industries', {}))}")
        except (KeyError, TypeError, ValueError) as e:
            # TD1-2: Avoid blind exception handling; cache shape may be invalid.
            logger.error(f"❌ Failed to load from cache: {e}")
            # Fall back to file loading
            self._load_schema()
    
    def _load_schema(self):
        """Load schema from file"""
        try:
            if self.schema_path.exists():
                with open(self.schema_path, 'r', encoding='utf-8') as f:
                    self.schema = json.load(f)
                logger.info(f"Loaded schema from {self.schema_path}")
            else:
                logger.warning(f"Schema file not found: {self.schema_path}")
                self.schema = self._create_default_schema()
        except (FileNotFoundError, json.JSONDecodeError, OSError) as e:
            # TD1-2: Avoid blind exception handling; schema file read/parse can fail.
            logger.error(f"Failed to load schema: {e}")
            self.schema = self._create_default_schema()
    
    def load_schema(self, force: bool = False) -> bool:
        """Reload schema from file"""
        self._load_schema()
        return True
    
    
    def _create_default_schema(self):
        """Create default schema"""
        return {
            "industries": {
                "technology": {
                    "canonical_name": "Technology",
                    "synonyms": ["tech", "technology"]
                }
            }
        }
    
    def normalize(self, term: str) -> NormalizationResult:
        """Normalize an industry term using unified industries schema"""
        if not term:
            return NormalizationResult(
                normalized=term,
                original=term,
                confidence=0.0,
                method='empty'
            )
        
        term_lower = term.lower().strip()
        
        try:
            # LEVEL 1: Try unified industries schema (primary method)
            result = self._normalize_industries_schema(term_lower, term)
            if result.confidence >= 0.8:
                return result
                
            # LEVEL 2: Try hardcoded legacy mappings (backward compatibility)
            result = self._normalize_legacy_hardcoded(term_lower, term)
            if result.confidence >= 0.6:
                return result
            
            # LEVEL 3: Final fallback
            return self._normalize_fallback(term)
            
        except (RuntimeError, ValueError, TypeError, KeyError) as e:
            # TD1-2: Avoid blind exception handling; normalization pipeline can fail for expected shape issues.
            logger.error(f"❌ Error during normalization of '{term}': {e}")
            return self._normalize_fallback(term)
    
    def _normalize_industries_schema(self, term_lower: str, original_term: str) -> NormalizationResult:
        """Normalize using unified industries schema (combines NAICS hierarchy with modern terminology)"""
        if not self.schema:
            return NormalizationResult(normalized="", original=original_term, confidence=0.0, method='industries_schema_unavailable')
        
        industries = self.schema.get('industries', {})
        cross_sector_themes = self.schema.get('cross_sector_themes', {})
        
        # LEVEL 1: Check cross-sector themes first (highest priority for modern terms)
        # Direct exact match on cross-sector themes
        for theme_key, theme_data in cross_sector_themes.items():
            canonical_name = theme_data.get('canonical_name', '')
            if canonical_name.lower() == term_lower:
                return NormalizationResult(
                    normalized=canonical_name,
                    original=original_term,
                    confidence=0.95,
                    method='cross_sector_exact',
                    synonyms=theme_data.get('synonyms', [])
                )
        
        # Synonym matching on cross-sector themes
        for theme_key, theme_data in cross_sector_themes.items():
            synonyms = theme_data.get('synonyms', [])
            if any(syn.lower() == term_lower for syn in synonyms):
                return NormalizationResult(
                    normalized=theme_data.get('canonical_name', ''),
                    original=original_term,
                    confidence=0.90,
                    method='cross_sector_synonym',
                    synonyms=synonyms
                )
        
        # Cross-sector subcategory exact matching (highest priority for specific sustainability terms)
        for theme_key, theme_data in cross_sector_themes.items():
            subcategories = theme_data.get('subcategories', {})
            for subcat_key, subcat_data in subcategories.items():
                subcat_name = subcat_data.get('canonical_name', '')
                if subcat_name.lower() == term_lower:
                    return NormalizationResult(
                        normalized=subcat_name,
                        original=original_term,
                        confidence=0.95,
                        method='cross_sector_subcategory_exact',
                        parent_category=theme_data.get('canonical_name', ''),
                        synonyms=subcat_data.get('synonyms', [])
                    )
                
                # Check cross-sector subcategory synonyms
                subcat_synonyms = subcat_data.get('synonyms', [])
                if any(syn.lower() == term_lower for syn in subcat_synonyms):
                    return NormalizationResult(
                        normalized=subcat_name,
                        original=original_term,
                        confidence=0.92,
                        method='cross_sector_subcategory_synonym',
                        parent_category=theme_data.get('canonical_name', ''),
                        synonyms=subcat_synonyms
                    )
        
        # Cross-sector keyword fuzzy matching
        for theme_key, theme_data in cross_sector_themes.items():
            # Check main theme keywords
            theme_keywords = theme_data.get('keywords', [])
            if any(keyword.lower() in term_lower for keyword in theme_keywords if len(keyword) > 2):
                return NormalizationResult(
                    normalized=theme_data.get('canonical_name', ''),
                    original=original_term,
                    confidence=0.80,
                    method='cross_sector_keyword_match',
                    synonyms=theme_data.get('synonyms', [])
                )
            
            # Check subcategory keywords
            subcategories = theme_data.get('subcategories', {})
            for subcat_key, subcat_data in subcategories.items():
                keywords = subcat_data.get('keywords', [])
                if any(keyword.lower() in term_lower for keyword in keywords if len(keyword) > 2):
                    return NormalizationResult(
                        normalized=subcat_data.get('canonical_name', ''),
                        original=original_term,
                        confidence=0.85,
                        method='cross_sector_subcategory_keyword_match',
                        parent_category=theme_data.get('canonical_name', ''),
                        synonyms=subcat_data.get('synonyms', [])
                    )
        
        # LEVEL 2: Traditional industries (after cross-sector themes)
        # Direct exact match on main industry
        for industry_key, industry_data in industries.items():
            canonical_name = industry_data.get('canonical_name', '')
            if canonical_name.lower() == term_lower:
                return NormalizationResult(
                    normalized=canonical_name,
                    original=original_term,
                    confidence=0.95,
                    method='industries_schema_exact',
                    gics_code=industry_data.get('naics_codes', [None])[0] if industry_data.get('naics_codes') else None,
                    synonyms=industry_data.get('synonyms', [])
                )
        
        # Synonym matching on main industry
        for industry_key, industry_data in industries.items():
            synonyms = industry_data.get('synonyms', [])
            if any(syn.lower() == term_lower for syn in synonyms):
                return NormalizationResult(
                    normalized=industry_data.get('canonical_name', ''),
                    original=original_term,
                    confidence=0.88,  # Slightly lower than cross-sector themes
                    method='industries_schema_synonym',
                    gics_code=industry_data.get('naics_codes', [None])[0] if industry_data.get('naics_codes') else None,
                    synonyms=synonyms
                )
        
        # Subcategory exact matching (highest priority for specific terms)
        for industry_key, industry_data in industries.items():
            subcategories = industry_data.get('subcategories', {})
            for subcat_key, subcat_data in subcategories.items():
                subcat_name = subcat_data.get('canonical_name', '')
                if subcat_name.lower() == term_lower:
                    return NormalizationResult(
                        normalized=subcat_name,
                        original=original_term,
                        confidence=0.95,
                        method='industries_schema_subcategory_exact',
                        parent_category=industry_data.get('canonical_name', ''),
                        gics_code=subcat_data.get('naics_codes', [None])[0] if subcat_data.get('naics_codes') else None,
                        synonyms=subcat_data.get('synonyms', [])
                    )
                
                # Check subcategory synonyms (high confidence for modern terms)
                subcat_synonyms = subcat_data.get('synonyms', [])
                if any(syn.lower() == term_lower for syn in subcat_synonyms):
                    return NormalizationResult(
                        normalized=subcat_name,
                        original=original_term,
                        confidence=0.92,
                        method='industries_schema_subcategory_synonym',
                        parent_category=industry_data.get('canonical_name', ''),
                        gics_code=subcat_data.get('naics_codes', [None])[0] if subcat_data.get('naics_codes') else None,
                        synonyms=subcat_synonyms
                    )
        
        # Keyword fuzzy matching (for partial matches)
        for industry_key, industry_data in industries.items():
            subcategories = industry_data.get('subcategories', {})
            for subcat_key, subcat_data in subcategories.items():
                keywords = subcat_data.get('keywords', [])
                if any(keyword.lower() in term_lower for keyword in keywords if len(keyword) > 2):
                    return NormalizationResult(
                        normalized=subcat_data.get('canonical_name', ''),
                        original=original_term,
                        confidence=0.75,
                        method='industries_schema_keyword_match',
                        parent_category=industry_data.get('canonical_name', ''),
                        synonyms=subcat_data.get('synonyms', [])
                    )
        
        return NormalizationResult(normalized="", original=original_term, confidence=0.0, method='industries_schema_no_match')
    
    
    def _normalize_legacy_hardcoded(self, term_lower: str, original_term: str) -> NormalizationResult:
        """Legacy hardcoded rules for backward compatibility"""
        
        # Check for Music Technology specifically (legacy support)
        if any(keyword in term_lower for keyword in ['music tech', 'music technology', 'audio']):
            return NormalizationResult(
                normalized="Music Technology",
                original=original_term,
                confidence=0.95,
                method='legacy_music_tech',
                gics_code="50201020"
            )
        
        # Check for civil engineering + government (fix the tech bias issue)
        if any(keyword in term_lower for keyword in ['civil engineering', 'civil', 'infrastructure']):
            if any(keyword in term_lower for keyword in ['government', 'public', 'municipal', 'federal']):
                return NormalizationResult(
                    normalized="Government & Public Administration",
                    original=original_term,
                    confidence=0.90,
                    method='legacy_civil_gov',
                    parent_category="Construction & Infrastructure"
                )
            else:
                return NormalizationResult(
                    normalized="Construction & Infrastructure",
                    original=original_term,
                    confidence=0.85,
                    method='legacy_civil_engineering'
                )
        
        # Basic technology mapping (last resort)
        if any(keyword in term_lower for keyword in ['tech', 'technology', 'software']):
            return NormalizationResult(
                normalized="Technology & Software", 
                original=original_term,
                confidence=0.70,
                method='legacy_tech_fallback'
            )
        
        return NormalizationResult(normalized="", original=original_term, confidence=0.0, method='legacy_no_match')
    
    def _normalize_fallback(self, original_term: str) -> NormalizationResult:
        """Final fallback - return as-is with low confidence"""
        return NormalizationResult(
            normalized=original_term.title(),
            original=original_term,
            confidence=0.5,
            method='final_fallback'
        )
    

    
    def get_gics_code(self, canonical_name: str) -> Optional[str]:
        """Get NAICS code for canonical industry name from unified industries schema"""
        try:
            if self.schema:
                industries = self.schema.get('industries', {})
                for industry_data in industries.values():
                    if industry_data.get('canonical_name', '') == canonical_name:
                        naics_codes = industry_data.get('naics_codes', [])
                        return naics_codes[0] if naics_codes else None
                    
                    # Check subcategories
                    subcategories = industry_data.get('subcategories', {})
                    for subcat_data in subcategories.values():
                        if subcat_data.get('canonical_name', '') == canonical_name:
                            naics_codes = subcat_data.get('naics_codes', [])
                            return naics_codes[0] if naics_codes else None
            
            # Fallback to legacy mapping
            if canonical_name == "Music Technology":
                return "50201020"
            return None
            
        except (KeyError, TypeError, ValueError) as e:
            # TD1-2: Avoid blind exception handling; schema shape may be invalid.
            logger.error(f"❌ Error getting NAICS code for '{canonical_name}': {e}")
            return None
    
    def get_all_industries(self) -> list:
        """Get all canonical industry names from unified industries schema"""
        industries = set()
        
        try:
            if self.schema:
                schema_industries = self.schema.get('industries', {})
                for industry_data in schema_industries.values():
                    if 'canonical_name' in industry_data:
                        industries.add(industry_data['canonical_name'])
                    
                    # Add subcategories
                    subcategories = industry_data.get('subcategories', {})
                    for subcat_data in subcategories.values():
                        if 'canonical_name' in subcat_data:
                            industries.add(subcat_data['canonical_name'])
            
            return sorted(list(industries))
            
        except (KeyError, TypeError, ValueError) as e:
            # TD1-2: Avoid blind exception handling; schema shape may be invalid.
            logger.error(f"❌ Error getting all industries: {e}")
            return ["Technology & Software", "Healthcare & Life Sciences", "Financial Services & Banking"]  # Basic fallback
    
    def get_related_industries(self, industry_name: str, limit: int = 5) -> list:
        """Get related industries using unified industries schema"""
        try:
            related = []
            
            if self.schema:
                industries = self.schema.get('industries', {})
                related.extend(self._get_related_from_industries(industries, industry_name, limit))
            
            return related[:limit]
            
        except (KeyError, TypeError, ValueError) as e:
            # TD1-2: Avoid blind exception handling; schema shape may be invalid.
            logger.error(f"❌ Error getting related industries for '{industry_name}': {e}")
            return []
    
    def _get_related_from_industries(self, industries: Dict, industry_name: str, limit: int) -> list:
        """Helper to get related industries from an industries dict"""
        related = []
        
        # Find the industry and get related ones from same sector
        target_industry = None
        target_parent = None
        
        for industry_key, industry_data in industries.items():
            if industry_data.get('canonical_name', '') == industry_name:
                target_industry = industry_key
                break
                
            # Check subcategories
            subcategories = industry_data.get('subcategories', {})
            for subcat_key, subcat_data in subcategories.items():
                if subcat_data.get('canonical_name', '') == industry_name:
                    target_parent = industry_key
                    break
        
        # Get related industries from same parent category
        if target_industry:
            # Get other industries in same category
            industry_data = industries.get(target_industry, {})
            subcategories = industry_data.get('subcategories', {})
            for subcat_data in subcategories.values():
                subcat_name = subcat_data.get('canonical_name', '')
                if subcat_name != industry_name and subcat_name:
                    related.append(subcat_name)
                    if len(related) >= limit:
                        break
                        
        elif target_parent:
            # Get other subcategories from same parent
            parent_data = industries.get(target_parent, {})
            subcategories = parent_data.get('subcategories', {})
            for subcat_data in subcategories.values():
                subcat_name = subcat_data.get('canonical_name', '')
                if subcat_name != industry_name and subcat_name:
                    related.append(subcat_name)
                    if len(related) >= limit:
                        break
        
        return related

    def get_analytics_summary(self) -> Dict[str, Any]:
        """Get analytics summary for monitoring"""
        return {
            'total_normalizations': 0,
            'unique_terms': 0,
            'cache_size': 0,
            'semantic_cache_size': 0,
            'pending_categories': 0,
            'failed_terms': 0,
            'semantic_enabled': False,
            'top_normalizations': []
        }


class LocationSchemaManager:
    """Location schema manager for mapping user location terms to database locations"""
    
    def __init__(self, schema_path: str = "ontologies/locations.json", cached_data: Dict[str, Any] = None):
        self.schema_path = Path(schema_path)
        self.schema = {}
        
        # Use cached data if provided for better performance
        if cached_data:
            self._load_from_cache(cached_data)
        else:
            self._load_schema()
    
    def _load_from_cache(self, cached_data: Dict[str, Any]):
        """Load schema data from pre-loaded cache for high performance"""
        try:
            self.schema = cached_data.get('locations', {})
            logger.info(f"✅ Location schema manager loaded from cache - locations: {len(self.schema.get('locations', {}))}") 
        except (KeyError, TypeError, ValueError) as e:
            # TD1-2: Avoid blind exception handling; cache shape may be invalid.
            logger.error(f"❌ Failed to load location schema from cache: {e}")
            # Fall back to file loading
            self._load_schema()
    
    def _load_schema(self):
        """Load schema from file"""
        try:
            if self.schema_path.exists():
                with open(self.schema_path, 'r', encoding='utf-8') as f:
                    self.schema = json.load(f)
                logger.info(f"Loaded location schema from {self.schema_path}")
            else:
                logger.warning(f"Location schema file not found: {self.schema_path}")
                self.schema = self._create_default_schema()
        except (FileNotFoundError, json.JSONDecodeError, OSError) as e:
            # TD1-2: Avoid blind exception handling; schema file read/parse can fail.
            logger.error(f"Failed to load location schema: {e}")
            self.schema = self._create_default_schema()
    
    def _create_default_schema(self):
        """Create default location schema"""
        return {
            "locations": {
                "united_states": {
                    "canonical_name": "United States",
                    "synonyms": ["usa", "us", "america"],
                    "regions": {
                        "silicon_valley": {
                            "canonical_name": "Silicon Valley",
                            "database_locations": ["San Francisco, CA, USA"],
                            "synonyms": ["silicon valley", "bay area"],
                            "confidence": 0.95
                        }
                    }
                }
            }
        }
    
    def normalize(self, term: str) -> LocationNormalizationResult:
        """Normalize a location term using the locations schema"""
        if not term:
            return LocationNormalizationResult(
                normalized_locations=[],
                original=term,
                confidence=0.0,
                method='empty'
            )
        
        term_lower = term.lower().strip()
        
        try:
            # LEVEL 1: Try exact location schema matching (primary method)
            result = self._normalize_locations_schema(term_lower, term)
            if result.confidence >= 0.8:
                return result
                
            # LEVEL 2: Try cross-location themes (remote work, tech hubs, etc.)
            result = self._normalize_cross_location_themes(term_lower, term)
            if result.confidence >= 0.6:
                return result
            
            # LEVEL 3: Final fallback - treat as direct location
            return self._normalize_fallback(term)
            
        except (RuntimeError, ValueError, TypeError, KeyError) as e:
            # TD1-2: Avoid blind exception handling; normalization pipeline can fail for expected shape issues.
            logger.error(f"❌ Error during location normalization of '{term}': {e}")
            return self._normalize_fallback(term)
    
    def _normalize_locations_schema(self, term_lower: str, original_term: str) -> LocationNormalizationResult:
        """Normalize using locations schema (countries, regions, cities)"""
        if not self.schema:
            return LocationNormalizationResult(
                normalized_locations=[], 
                original=original_term, 
                confidence=0.0, 
                method='locations_schema_unavailable'
            )
        
        locations = self.schema.get('locations', {})
        
        # LEVEL 1: Check country-level mapping first
        for country_key, country_data in locations.items():
            canonical_name = country_data.get('canonical_name', '')
            synonyms = country_data.get('synonyms', [])
            
            # Exact match on country name or synonyms
            if (canonical_name.lower() == term_lower or
                any(syn.lower() == term_lower for syn in synonyms)):

                # Return all cities in that country
                country_mapping = country_data.get('country_mapping', {})
                if country_mapping.get('includes_all_regions'):
                    return LocationNormalizationResult(
                        normalized_locations=country_mapping.get('database_locations', []),
                        original=original_term,
                        confidence=0.95,
                        method='country_exact_match',
                        region_type='country',
                        country=canonical_name,
                        region_key=country_key,  # The ontology key (e.g., 'united_kingdom')
                        synonyms=synonyms
                    )
        
        # LEVEL 2: Check regional mappings
        for country_key, country_data in locations.items():
            regions = country_data.get('regions', {})
            country_name = country_data.get('canonical_name', '')
            
            for region_key, region_data in regions.items():
                region_canonical = region_data.get('canonical_name', '')
                region_synonyms = region_data.get('synonyms', [])
                region_keywords = region_data.get('keywords', [])
                
                # Exact match on region name
                if region_canonical.lower() == term_lower:
                    return LocationNormalizationResult(
                        normalized_locations=region_data.get('database_locations', []),
                        original=original_term,
                        confidence=0.95,
                        method='region_exact_match',
                        region_type='region',
                        country=country_name,
                        region_key=region_key,  # The ontology key (e.g., 'london')
                        synonyms=region_synonyms
                    )

                # Synonym matching on region
                if any(syn.lower() == term_lower for syn in region_synonyms):
                    return LocationNormalizationResult(
                        normalized_locations=region_data.get('database_locations', []),
                        original=original_term,
                        confidence=0.90,
                        method='region_synonym_match',
                        region_type='region',
                        country=country_name,
                        region_key=region_key,  # The ontology key (e.g., 'london')
                        synonyms=region_synonyms
                    )

                # Keyword fuzzy matching
                if any(keyword.lower() in term_lower for keyword in region_keywords if len(keyword) > 2):
                    return LocationNormalizationResult(
                        normalized_locations=region_data.get('database_locations', []),
                        original=original_term,
                        confidence=0.80,
                        method='region_keyword_match',
                        region_type='region',
                        country=country_name,
                        region_key=region_key,  # The ontology key (e.g., 'london')
                        synonyms=region_synonyms
                    )
        
        return LocationNormalizationResult(
            normalized_locations=[], 
            original=original_term, 
            confidence=0.0, 
            method='locations_schema_no_match'
        )
    
    def _normalize_cross_location_themes(self, term_lower: str, original_term: str) -> LocationNormalizationResult:
        """Normalize using cross-location themes (remote work, tech hubs)"""
        cross_themes = self.schema.get('cross_location_themes', {})
        
        for theme_key, theme_data in cross_themes.items():
            canonical_name = theme_data.get('canonical_name', '')
            synonyms = theme_data.get('synonyms', [])
            keywords = theme_data.get('keywords', [])
            
            # Exact match on theme name
            if canonical_name.lower() == term_lower:
                return self._create_theme_result(theme_data, original_term, 0.95, 'cross_theme_exact')
            
            # Synonym matching
            if any(syn.lower() == term_lower for syn in synonyms):
                return self._create_theme_result(theme_data, original_term, 0.90, 'cross_theme_synonym')
            
            # Keyword matching
            if any(keyword.lower() in term_lower for keyword in keywords if len(keyword) > 2):
                return self._create_theme_result(theme_data, original_term, 0.75, 'cross_theme_keyword')
        
        return LocationNormalizationResult(
            normalized_locations=[], 
            original=original_term, 
            confidence=0.0, 
            method='cross_themes_no_match'
        )
    
    def _create_theme_result(self, theme_data: Dict, original_term: str, confidence: float, method: str) -> LocationNormalizationResult:
        """Create result for cross-location theme"""
        database_behavior = theme_data.get('database_behavior', 'normal')
        
        if database_behavior == 'no_location_filter':
            # For remote work - return empty list to indicate no location filtering
            return LocationNormalizationResult(
                normalized_locations=[],
                original=original_term,
                confidence=confidence,
                method=method,
                region_type='remote',
                synonyms=theme_data.get('synonyms', []),
                metadata={'no_location_filter': True}
            )
        else:
            # For tech hubs etc - return specific locations
            return LocationNormalizationResult(
                normalized_locations=theme_data.get('database_locations', []),
                original=original_term,
                confidence=confidence,
                method=method,
                region_type='theme',
                synonyms=theme_data.get('synonyms', [])
            )
    
    def _normalize_fallback(self, original_term: str) -> LocationNormalizationResult:
        """Final fallback - treat as direct database location"""
        return LocationNormalizationResult(
            normalized_locations=[original_term.title()],
            original=original_term,
            confidence=0.5,
            method='final_fallback',
            region_type='unknown'
        )

# Global instances - initialized with file loading, can be replaced with cached version
industry_schema = IndustrySchemaManager()
location_schema = LocationSchemaManager()

def get_cached_schema_manager():
    """Get schema manager with cached data if available"""
    try:
        from core.ontology_cache import get_ontology_cache
        cache = get_ontology_cache()
        
        if cache and cache.is_loaded():
            cached_data = {
                'industries': cache.get_industries()
            }
            return IndustrySchemaManager(cached_data=cached_data)
    except (ImportError, AttributeError, RuntimeError, ValueError, TypeError, KeyError, OSError) as e:
        # TD1-2: Avoid blind exception handling; cached schema manager creation is best-effort.
        logger.debug(f"Could not create cached schema manager: {e}")
    
    # Fallback to global instance
    return industry_schema

def get_cached_location_schema_manager():
    """Get location schema manager with cached data if available"""
    try:
        from core.ontology_cache import get_ontology_cache
        cache = get_ontology_cache()

        if cache and cache.is_loaded():
            cached_data = {
                'locations': cache.get_locations() if hasattr(cache, 'get_locations') else {}
            }
            return LocationSchemaManager(cached_data=cached_data)
    except (ImportError, AttributeError, RuntimeError, ValueError, TypeError, KeyError, OSError) as e:
        # TD1-2: Avoid blind exception handling; cached location schema manager creation is best-effort.
        logger.debug(f"Could not create cached location schema manager: {e}")

    # Fallback to global instance
    return location_schema


class CrossIndustrySchemaManager:
    """Cross-industry schema manager for profession-to-industry mappings"""

    def __init__(self, cached_data: Dict[str, Any] = None):
        self.profession_to_industries = {}
        self.industry_to_professions = {}
        self.industries_schema = {}

        if cached_data:
            self._load_from_cache(cached_data)
        else:
            self._load_schemas()

    def _load_from_cache(self, cached_data: Dict[str, Any]):
        """Load schemas from pre-loaded cache for high performance"""
        try:
            self.profession_to_industries = cached_data.get('profession_to_industries', {})
            self.industry_to_professions = cached_data.get('industry_to_professions', {})
            self.industries_schema = cached_data.get('industries', {})
            logger.info(f"✅ Cross-industry schema loaded from cache - professions: {len(self.profession_to_industries)}")
        except (KeyError, TypeError, ValueError) as e:
            # TD1-2: Avoid blind exception handling; cache shape may be invalid.
            logger.error(f"❌ Failed to load cross-industry data from cache: {e}")
            self._load_schemas()

    def _load_schemas(self):
        """Load schemas from files"""
        try:
            # Load profession_to_industries.json
            prof_to_ind_path = Path("ontologies/profession_to_industries.json")
            if prof_to_ind_path.exists():
                with open(prof_to_ind_path, 'r', encoding='utf-8') as f:
                    self.profession_to_industries = json.load(f)
                logger.info(f"Loaded profession_to_industries.json")

            # Load industry_to_professions.json
            ind_to_prof_path = Path("ontologies/industry_to_professions.json")
            if ind_to_prof_path.exists():
                with open(ind_to_prof_path, 'r', encoding='utf-8') as f:
                    self.industry_to_professions = json.load(f)
                logger.info(f"Loaded industry_to_professions.json")

            # Load industries.json for subcategory mapping
            industries_path = Path("ontologies/industries.json")
            if industries_path.exists():
                with open(industries_path, 'r', encoding='utf-8') as f:
                    industries_data = json.load(f)
                    self.industries_schema = industries_data.get('industries', {})
                logger.info(f"Loaded industries.json")

        except (FileNotFoundError, json.JSONDecodeError, OSError, KeyError, TypeError, ValueError) as e:
            # TD1-2: Avoid blind exception handling; schema file read/parse can fail.
            logger.error(f"Failed to load cross-industry schemas: {e}")

    def get_profession_industry_data(self, profession_canonical: str) -> Dict[str, Any]:
        """
        Returns complete industry distribution data for a profession.

        Example return:
        {
          "primary_industries": [
            {"industry": "Manufacturing", "employment_share": 0.35, "confidence": 0.95, "role_type": "core"},
            {"industry": "Specialized Design Services", "employment_share": 0.25, "confidence": 0.90, "role_type": "core"}
          ],
          "secondary_industries": [
            {"industry": "Professional Services", "employment_share": 0.20, "confidence": 0.85, "role_type": "support"},
            {"industry": "Transportation", "employment_share": 0.10, "confidence": 0.80, "role_type": "specialized"}
          ]
        }
        """
        if not profession_canonical:
            return {}

        # Convert to lowercase key format used in JSON files
        profession_key = profession_canonical.lower().replace(' ', '_')

        # Try to find the profession data with fallback for singular/plural forms
        profession_data = None
        mappings = self.profession_to_industries.get('mappings', {})

        # First try exact match
        if profession_key in mappings:
            profession_data = mappings[profession_key]
        # Try plural form (add 's')
        elif f"{profession_key}s" in mappings:
            profession_data = mappings[f"{profession_key}s"]
        # Try singular form (remove 's' if ends with 's')
        elif profession_key.endswith('s') and profession_key[:-1] in mappings:
            profession_data = mappings[profession_key[:-1]]

        if not profession_data:
            logger.debug(f"No industry data found for profession: {profession_canonical} (tried keys: {profession_key}, {profession_key}s)")
            return {}

        # Extract industry distribution
        industry_distribution = profession_data.get('industry_distribution', {})

        return {
            'primary_industries': industry_distribution.get('primary_industries', []),
            'secondary_industries': industry_distribution.get('secondary_industries', [])
        }

    def get_industry_related_industries(self, industry_canonical: str) -> List[str]:
        """
        Returns industries where this work/activity happens.

        Looks at:
        - Subcategories in industries.json
        - Cross-sector themes
        - Related industry mappings
        """
        if not industry_canonical:
            return []

        related_industries = [industry_canonical]  # Always include the original

        try:
            # Convert to lowercase key format
            industry_key = industry_canonical.lower().replace(' ', '_')

            # Check if this industry has subcategories that map to other industries
            industry_data = self.industries_schema.get(industry_key, {})
            subcategories = industry_data.get('subcategories', {})

            # Look for subcategories that might indicate cross-industry presence
            for subcat_key, subcat_data in subcategories.items():
                subcat_name = subcat_data.get('canonical_name', '')
                if subcat_name and subcat_name not in related_industries:
                    related_industries.append(subcat_name)

            # Check cross-sector themes
            cross_sector_themes = self.industries_schema.get('cross_sector_themes', {})
            for theme_key, theme_data in cross_sector_themes.items():
                theme_name = theme_data.get('canonical_name', '')
                applies_to = theme_data.get('applies_to_industries', [])

                if industry_canonical in applies_to and theme_name not in related_industries:
                    related_industries.append(theme_name)

        except (KeyError, TypeError, ValueError) as e:
            # TD1-2: Avoid blind exception handling; schema shape may be invalid.
            logger.error(f"Error finding related industries for {industry_canonical}: {e}")

        return related_industries

    def flatten_industry_data_for_search(self, profession_industry_data: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        Flattens primary_industries[] and secondary_industries[] into a single list
        sorted by employment_share for search consumption.

        Returns: [{"name": "Manufacturing", "weight": 0.35, "type": "primary"}, ...]
        """
        if not profession_industry_data:
            return []

        primary = profession_industry_data.get('primary_industries', [])
        secondary = profession_industry_data.get('secondary_industries', [])

        # Combine and flatten
        all_industries = []

        for item in primary:
            all_industries.append({
                "name": item.get("industry", ""),
                "weight": item.get("employment_share", 0.0),
                "type": "primary",
                "confidence": item.get("confidence", 0.0),
                "role_type": item.get("role_type", "")
            })

        for item in secondary:
            all_industries.append({
                "name": item.get("industry", ""),
                "weight": item.get("employment_share", 0.0),
                "type": "secondary",
                "confidence": item.get("confidence", 0.0),
                "role_type": item.get("role_type", "")
            })

        # Sort by employment_share descending
        all_industries.sort(key=lambda x: x["weight"], reverse=True)

        return all_industries


# Global cross-industry schema manager instance
cross_industry_schema = CrossIndustrySchemaManager()

def get_cross_industry_schema_manager():
    """Get cross-industry schema manager instance"""
    return cross_industry_schema

def get_cached_cross_industry_schema_manager():
    """Get cross-industry schema manager with cached data if available"""
    try:
        from core.ontology_cache import get_ontology_cache
        cache = get_ontology_cache()

        if cache and cache.is_loaded():
            cached_data = {
                'profession_to_industries': cache.data.get('profession_to_industries', {}),
                'industry_to_professions': cache.data.get('industry_to_professions', {}),
                'industries': cache.data.get('industries', {})
            }
            return CrossIndustrySchemaManager(cached_data=cached_data)
    except (ImportError, AttributeError, RuntimeError, ValueError, TypeError, KeyError, OSError) as e:
        # TD1-2: Avoid blind exception handling; cached cross-industry manager creation is best-effort.
        logger.debug(f"Could not create cached cross-industry schema manager: {e}")

    # Fallback to global instance
    return cross_industry_schema