
# backend/ontologies/global_sme_ontology.py
"""
Basic Global SME Ontology for Career Advisor Bot
"""

import json
from pathlib import Path
from typing import Dict, List, Optional
import logging

logger = logging.getLogger(__name__)

class GlobalSMEOntology:
    """Basic SME ontology with music technology companies"""
    
    def __init__(self, data_path: str = "ontologies"):
        self.data_path = Path(data_path)
        self.companies = {}
        self._load_companies()
    
    def _load_companies(self):
        """Load companies from database"""
        try:
            db_file = self.data_path / "sme_database.json"
            if db_file.exists():
                with open(db_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                
                for company_id, company_info in data.items():
                    if company_id != "database_metadata":
                        self.companies[company_id] = company_info
                
                logger.info(f"Loaded {len(self.companies)} companies")
            else:
                logger.warning(f"Company database not found: {db_file}")
        except Exception as e:
            logger.error(f"Failed to load companies: {e}")
    
    def find_matching_companies(self, 
                              industry: str = None,
                              location: str = None, 
                              company_type: str = None,
                              exclude_companies: List[str] = None,
                              limit: int = 5) -> List[Dict]:
        """Find matching companies"""
        results = []
        
        for company_id, company in self.companies.items():
            # Check industry match
            if industry:
                company_industry = company.get('industry', '').lower()
                if industry.lower() not in company_industry:
                    continue
            
            # Check location match  
            if location:
                company_location = company.get('location', '').lower()
                if location.lower() not in company_location:
                    continue
            
            # Check company type match
            if company_type:
                if company.get('company_type', '').lower() != company_type.lower():
                    continue
            
            # Check exclusions
            if exclude_companies:
                company_name = company.get('name', '').lower()
                if any(excl.lower() in company_name for excl in exclude_companies):
                    continue
            
            results.append(company)
            
            if len(results) >= limit:
                break
        
        return results
    
    def search_companies(self, query: str, fuzzy_match: bool = True, exclude_companies: List[str] = None) -> List[Dict]:
        """Search companies by name"""
        results = []
        query_lower = query.lower()
        
        for company_id, company in self.companies.items():
            company_name = company.get('name', '').lower()
            
            # Check exclusions
            if exclude_companies:
                if any(excl.lower() in company_name for excl in exclude_companies):
                    continue
            
            # Check name match
            if query_lower in company_name or (fuzzy_match and any(word in company_name for word in query_lower.split())):
                results.append(company)
        
        return results
    
    def normalize_industry(self, industry: str) -> str:
        """Normalize industry name"""
        if not industry:
            return industry
        
        industry_lower = industry.lower().strip()
        
        # Music technology variations
        if any(term in industry_lower for term in ['music tech', 'music technology', 'audio']):
            return "Music Technology"
        
        # General technology
        if any(term in industry_lower for term in ['tech', 'technology']):
            return "Technology"
        
        return industry.title()
