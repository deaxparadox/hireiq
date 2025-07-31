# backend/ontologies/schema_manager.py
"""
Basic Schema Manager for Career Advisor Bot
"""

import json
import os
from pathlib import Path
from typing import Dict, Any, Optional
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

class IndustrySchemaManager:
    """Basic industry schema manager"""
    
    def __init__(self, schema_path: str = "ontologies/industry_schema.json"):
        self.schema_path = Path(schema_path)
        self.schema = {}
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
        except Exception as e:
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
        """Normalize an industry term"""
        if not term:
            return NormalizationResult(
                normalized=term,
                original=term,
                confidence=0.0,
                method='empty'
            )
        
        term_lower = term.lower().strip()
        
        # Check for Music Technology specifically
        if any(keyword in term_lower for keyword in ['music tech', 'music technology', 'audio']):
            return NormalizationResult(
                normalized="Music Technology",
                original=term,
                confidence=0.95,
                method='exact',
                gics_code="50201020"
            )
        
        # Basic technology mapping
        if any(keyword in term_lower for keyword in ['tech', 'technology', 'software']):
            return NormalizationResult(
                normalized="Technology", 
                original=term,
                confidence=0.8,
                method='fuzzy'
            )
        
        # Return as-is with lower confidence
        return NormalizationResult(
            normalized=term.title(),
            original=term,
            confidence=0.6,
            method='fallback'
        )
    
    def get_gics_code(self, canonical_name: str) -> Optional[str]:
        """Get GICS code for canonical industry name"""
        if canonical_name == "Music Technology":
            return "50201020"
        return None
    
    def get_all_industries(self) -> list:
        """Get all canonical industry names"""
        industries = []
        for industry_data in self.schema.get('industries', {}).values():
            if 'canonical_name' in industry_data:
                industries.append(industry_data['canonical_name'])
        return sorted(industries)
    
    def get_related_industries(self, industry_name: str, limit: int = 5) -> list:
        """Get related industries"""
        # Simple implementation - return empty for now
        return []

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

# Global instance
industry_schema = IndustrySchemaManager()