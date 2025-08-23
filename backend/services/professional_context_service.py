# backend/services/professional_context_service.py
"""
Professional Context Service - Understanding and maintaining professional context
Eliminates tech bias and provides profession-aware search and responses
"""

import json
import os
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any
from dataclasses import dataclass
import logging
import re

logger = logging.getLogger(__name__)

@dataclass
class ProfessionalContext:
    """Professional context extracted from user interaction"""
    education_background: Optional[str] = None
    current_profession: Optional[str] = None
    target_profession: Optional[str] = None
    relevant_industries: List[str] = None
    professional_skills: List[str] = None
    experience_level: Optional[str] = None
    confidence: float = 0.0
    detected_from: str = "unknown"  # "education", "experience", "explicit"
    
    def __post_init__(self):
        if self.relevant_industries is None:
            self.relevant_industries = []
        if self.professional_skills is None:
            self.professional_skills = []

@dataclass 
class SearchContextEnhancement:
    """Enhancement to search context with professional understanding"""
    profession_specific_terms: List[str]
    relevant_employer_types: List[str]
    exclude_terms: List[str]
    industry_priorities: List[str]
    response_template_key: Optional[str] = None

class ProfessionalContextService:
    """
    Service for detecting, maintaining, and applying professional context
    across conversation turns to eliminate tech bias and provide relevant results
    """
    
    def __init__(self, domains_path: str = "ontologies/professional_domains.json"):
        self.domains_path = Path(domains_path)
        self.domains_data = {}
        self.professional_context_cache = {}  # Cache professional context by thread_id
        
        # Load comprehensive taxonomies
        self.education_taxonomy = {}
        self.industry_taxonomy = {}
        self.education_to_profession = {}
        self.profession_to_industry = {}
        
        self._load_domains()
        self._load_comprehensive_taxonomies()
    
    def _load_domains(self):
        """Load professional domain knowledge base"""
        try:
            if self.domains_path.exists():
                with open(self.domains_path, 'r', encoding='utf-8') as f:
                    self.domains_data = json.load(f)
                logger.info(f"✅ Loaded professional domains: {self.domains_data.get('metadata', {}).get('total_professions', 0)} professions")
            else:
                logger.error(f"❌ Professional domains file not found: {self.domains_path}")
                self.domains_data = self._create_minimal_fallback()
        except Exception as e:
            logger.error(f"❌ Failed to load professional domains: {e}")
            self.domains_data = self._create_minimal_fallback()
    
    def _load_comprehensive_taxonomies(self):
        """Load comprehensive taxonomy files with fallback handling"""
        try:
            # Load education taxonomy
            education_path = Path("ontologies/education_taxonomy_comprehensive.json")
            if education_path.exists():
                with open(education_path, 'r', encoding='utf-8') as f:
                    self.education_taxonomy = json.load(f)
                logger.info(f"✅ Loaded comprehensive education taxonomy: {len(self.education_taxonomy.get('education_fields', {}))} fields")
            
            # Load industry taxonomy 
            industry_path = Path("ontologies/industry_taxonomy_comprehensive.json")
            if industry_path.exists():
                with open(industry_path, 'r', encoding='utf-8') as f:
                    self.industry_taxonomy = json.load(f)
                logger.info(f"✅ Loaded comprehensive industry taxonomy: {len(self.industry_taxonomy.get('industries', {}))} industries")
            
            # Load education to profession mapping
            edu_prof_path = Path("ontologies/education_to_profession_comprehensive.json")
            if edu_prof_path.exists():
                with open(edu_prof_path, 'r', encoding='utf-8') as f:
                    self.education_to_profession = json.load(f)
                logger.info(f"✅ Loaded education-to-profession mapping: {len(self.education_to_profession.get('mappings', {}))} mappings")
            
            # Load profession to industry mapping
            prof_ind_path = Path("ontologies/profession_to_industry_comprehensive.json")
            if prof_ind_path.exists():
                with open(prof_ind_path, 'r', encoding='utf-8') as f:
                    self.profession_to_industry = json.load(f)
                logger.info(f"✅ Loaded profession-to-industry mapping: {len(self.profession_to_industry.get('profession_mappings', {}))} profession mappings")
            
        except Exception as e:
            logger.error(f"❌ Failed to load comprehensive taxonomies: {e}")
    
    def _create_minimal_fallback(self):
        """Create minimal fallback data structure"""
        return {
            "education_to_profession_mapping": {},
            "profession_to_industry_mapping": {},
            "industry_to_employers": {},
            "professional_context_keywords": {},
            "sector_specific_search_contexts": {},
            "response_templates": {}
        }
    
    def detect_professional_context(self, 
                                  user_message: str,
                                  extracted_fields: Dict[str, Any],
                                  existing_context: Optional[ProfessionalContext] = None) -> ProfessionalContext:
        """
        Detect professional context from user message and extracted fields
        Maintains context across conversation turns
        """
        
        # Start with existing context or create new
        context = existing_context or ProfessionalContext()
        
        # Analyze message for educational background
        education = self._detect_education_background(user_message)
        if education and not context.education_background:
            context.education_background = education
            context.detected_from = "education"
            context.confidence = max(context.confidence, 0.9)
            
            # Map education to professions
            professions = self._map_education_to_professions(education)
            if professions:
                context.current_profession = context.current_profession or professions[0]
                context.relevant_industries.extend(
                    self._map_profession_to_industries(professions[0])
                )
        
        # Analyze for current profession/role
        current_role = self._detect_current_profession(user_message, extracted_fields)
        if current_role and not context.current_profession:
            context.current_profession = current_role
            context.detected_from = "experience"
            context.confidence = max(context.confidence, 0.85)
            
            # Map to industries
            industries = self._map_profession_to_industries(current_role)
            context.relevant_industries.extend(industries)
        
        # Analyze for target profession from extracted fields
        target_role = extracted_fields.get('career_goal')
        if target_role:
            context.target_profession = target_role
            context.confidence = max(context.confidence, 0.8)
        
        # Extract professional skills
        skills = self._extract_professional_skills(user_message, context.current_profession)
        context.professional_skills.extend(skills)
        
        # Deduplicate lists
        context.relevant_industries = list(set(context.relevant_industries))
        context.professional_skills = list(set(context.professional_skills))
        
        logger.info(f"🎯 PROFESSIONAL CONTEXT DETECTED: {context}")
        
        return context
    
    def _detect_education_background(self, message: str) -> Optional[str]:
        """Detect educational background from user message using comprehensive taxonomy with fallback"""
        message_lower = message.lower()
        
        try:
            # LEVEL 1: Use comprehensive education taxonomy
            if self.education_taxonomy:
                result = self._detect_education_comprehensive(message_lower)
                if result:
                    return result
            
            # LEVEL 2: Fallback to basic domains data
            result = self._detect_education_basic(message_lower)
            if result:
                return result
            
            # LEVEL 3: Legacy hardcoded patterns
            return self._detect_education_legacy(message_lower)
            
        except Exception as e:
            logger.error(f"❌ Error detecting education background: {e}")
            return None
    
    def _detect_education_comprehensive(self, message_lower: str) -> Optional[str]:
        """Detect education using comprehensive taxonomy"""
        education_fields = self.education_taxonomy.get("education_fields", {})
        
        # Direct field matching
        for field_code, field_data in education_fields.items():
            canonical_name = field_data.get("canonical_name", "").lower()
            
            # Check for direct mentions
            if canonical_name in message_lower:
                return field_data.get("canonical_name")
            
            # Check alternative names
            alternative_names = field_data.get("alternative_names", [])
            for alt_name in alternative_names:
                if alt_name.lower() in message_lower:
                    return field_data.get("canonical_name")
            
            # Check keywords
            keywords = field_data.get("keywords", [])
            for keyword in keywords:
                if len(keyword) > 3 and keyword.lower() in message_lower:
                    return field_data.get("canonical_name")
            
            # Check study patterns
            study_patterns = [
                f"studied {canonical_name}",
                f"{canonical_name} degree",
                f"bachelor in {canonical_name}",
                f"master in {canonical_name}",
                f"phd in {canonical_name}",
                f"{canonical_name} background",
                f"{canonical_name} graduate"
            ]
            
            if any(pattern in message_lower for pattern in study_patterns):
                return field_data.get("canonical_name")
        
        return None
    
    def _detect_education_basic(self, message_lower: str) -> Optional[str]:
        """Detect education using basic domains data (fallback)"""
        education_mappings = self.domains_data.get("education_to_profession_mapping", {})
        
        for edu_key, edu_data in education_mappings.items():
            canonical_name = edu_data.get("canonical_name", "").lower()
            
            # Check for direct mentions
            if canonical_name in message_lower:
                return edu_data["canonical_name"]
            
            # Check for study patterns
            study_patterns = [
                f"studied {canonical_name}",
                f"{canonical_name} degree", 
                f"bachelor in {canonical_name}",
                f"master in {canonical_name}",
                f"{canonical_name} background"
            ]
            
            if any(pattern in message_lower for pattern in study_patterns):
                return edu_data["canonical_name"]
        
        return None
    
    def _detect_education_legacy(self, message_lower: str) -> Optional[str]:
        """Legacy hardcoded education detection patterns"""
        
        # Civil engineering patterns (fix the tech bias)
        if any(pattern in message_lower for pattern in [
            "civil engineering", "civil engineer", "studied civil", "civil degree",
            "infrastructure engineering", "construction engineering"
        ]):
            return "Civil Engineering"
        
        # Other common patterns
        education_patterns = {
            "Computer Science": ["computer science", "cs degree", "studied computer", "software engineering"],
            "Business Administration": ["business administration", "mba", "business degree", "management studies"],
            "Medicine": ["medical school", "medicine degree", "studied medicine", "medical studies"],
            "Law": ["law school", "law degree", "studied law", "legal studies"],
            "Engineering": ["engineering degree", "studied engineering", "engineering background"]
        }
        
        for education, patterns in education_patterns.items():
            if any(pattern in message_lower for pattern in patterns):
                return education
        
        
        return None
    
    def _detect_current_profession(self, message: str, extracted_fields: Dict) -> Optional[str]:
        """Detect current profession from message and extracted fields"""
        
        # Check extracted fields first
        current_role = extracted_fields.get('current_role')
        if current_role:
            # Map to canonical profession
            return self._normalize_profession(current_role)
        
        # Analyze message for profession indicators
        message_lower = message.lower()
        
        # Look for "I am a..." patterns
        profession_patterns = [
            r"i am a[n]?\s+(\w+(?:\s+\w+)*)",
            r"i work as a[n]?\s+(\w+(?:\s+\w+)*)",
            r"currently working as a[n]?\s+(\w+(?:\s+\w+)*)",
            r"my role as a[n]?\s+(\w+(?:\s+\w+)*)"
        ]
        
        for pattern in profession_patterns:
            match = re.search(pattern, message_lower)
            if match:
                profession = match.group(1).strip()
                normalized = self._normalize_profession(profession)
                if normalized:
                    return normalized
        
        return None
    
    def _normalize_profession(self, profession_text: str) -> Optional[str]:
        """Normalize profession text to canonical profession"""
        if not profession_text:
            return None
            
        profession_lower = profession_text.lower().strip()
        
        profession_mappings = self.domains_data.get("profession_to_industry_mapping", {})
        
        # Direct match
        if profession_lower in profession_mappings:
            return profession_mappings[profession_lower]["canonical_name"]
        
        # Fuzzy matching for common variations
        profession_variations = {
            "pm": "project_manager",
            "project manager": "project_manager", 
            "software engineer": "software_engineer",
            "civil engineer": "civil_engineer",
            "architect": "architect",
            "consultant": "management_consultant",
            "data scientist": "data_scientist"
        }
        
        normalized_key = profession_variations.get(profession_lower)
        if normalized_key and normalized_key in profession_mappings:
            return profession_mappings[normalized_key]["canonical_name"]
        
        return profession_text.title()  # Return as-is with title case
    
    def _map_education_to_professions(self, education: str) -> List[str]:
        """Map education to list of relevant professions"""
        education_mappings = self.domains_data.get("education_to_profession_mapping", {})
        
        for edu_key, edu_data in education_mappings.items():
            if edu_data.get("canonical_name") == education:
                primary = edu_data.get("primary_professions", [])
                secondary = edu_data.get("secondary_professions", [])
                return primary + secondary[:2]  # Return primary + top 2 secondary
        
        return []
    
    def _map_profession_to_industries(self, profession: str) -> List[str]:
        """Map profession to relevant industries"""
        if not profession:
            return []
            
        profession_mappings = self.domains_data.get("profession_to_industry_mapping", {})
        
        # Try normalized profession key
        profession_lower = profession.lower().replace(" ", "_")
        
        if profession_lower in profession_mappings:
            prof_data = profession_mappings[profession_lower]
            primary = prof_data.get("primary_industries", [])
            secondary = prof_data.get("secondary_industries", [])
            return primary + secondary[:2]  # Primary + top 2 secondary
        
        return []
    
    def _extract_professional_skills(self, message: str, profession: Optional[str]) -> List[str]:
        """Extract professional skills relevant to the profession"""
        if not profession:
            return []
            
        profession_lower = profession.lower().replace(" ", "_")
        profession_mappings = self.domains_data.get("profession_to_industry_mapping", {})
        
        if profession_lower in profession_mappings:
            prof_data = profession_mappings[profession_lower]
            return prof_data.get("skills", [])
        
        return []
    
    def enhance_search_context(self, 
                             search_context: Dict[str, Any], 
                             professional_context: ProfessionalContext,
                             intent: str) -> SearchContextEnhancement:
        """
        Enhance search context with professional understanding using comprehensive taxonomies
        This is the key method that eliminates tech bias
        """
        
        profession = professional_context.current_profession or professional_context.target_profession
        target_industry = search_context.get("industry") or search_context.get("target_industry")
        location = search_context.get("location")
        education = professional_context.education_background
        
        try:
            # LEVEL 1: Use comprehensive taxonomies
            enhancement = self._enhance_search_comprehensive(profession, target_industry, education, location, intent)
            if enhancement and (enhancement.profession_specific_terms or enhancement.relevant_employer_types):
                logger.info(f"🔍 COMPREHENSIVE SEARCH ENHANCEMENT: {enhancement}")
                return enhancement
            
            # LEVEL 2: Fallback to basic domains  
            enhancement = self._enhance_search_basic(search_context, professional_context, intent)
            logger.info(f"🔍 BASIC SEARCH ENHANCEMENT: {enhancement}")
            return enhancement
            
        except Exception as e:
            logger.error(f"❌ Error enhancing search context: {e}")
            # LEVEL 3: Final fallback
            return self._enhance_search_fallback(professional_context)
    
    def _enhance_search_comprehensive(self, profession: str, target_industry: str, 
                                    education: str, location: str, intent: str) -> Optional[SearchContextEnhancement]:
        """Enhance search using comprehensive taxonomies"""
        
        if not (self.education_to_profession and self.profession_to_industry):
            return None
        
        profession_specific_terms = []
        relevant_employer_types = []
        exclude_terms = []
        industry_priorities = []
        
        # Map education to relevant professions and industries
        if education:
            mappings = self.education_to_profession.get("mappings", {})
            for edu_code, edu_data in mappings.items():
                if edu_data.get("canonical_name", "").lower() == education.lower():
                    primary_professions = edu_data.get("primary_career_paths", [])
                    for prof_path in primary_professions:
                        prof_name = prof_path.get("profession")
                        if prof_name:
                            profession_specific_terms.extend([
                                prof_name,
                                f"{prof_name} positions",
                                f"{prof_name} jobs",
                                f"{prof_name} opportunities"
                            ])
                    break
        
        # Map profession to relevant industries and employers
        if profession:
            prof_mappings = self.profession_to_industry.get("profession_mappings", {})
            for prof_key, prof_data in prof_mappings.items():
                if profession.lower() in prof_data.get("profession_name", "").lower():
                    primary_industries = prof_data.get("primary_industries", [])
                    for industry_match in primary_industries:
                        industry_name = industry_match.get("industry")
                        if industry_name:
                            industry_priorities.append(industry_name)
                            # Add specific employer types
                            employer_types = industry_match.get("typical_employers", [])
                            relevant_employer_types.extend(employer_types)
                    
                    # Add exclude terms to prevent tech bias
                    exclude_terms.extend(prof_data.get("exclude_terms", []))
                    break
        
        # Special handling for civil engineering + government
        if profession and "civil" in profession.lower():
            if target_industry and "government" in target_industry.lower():
                profession_specific_terms.extend([
                    "government civil engineer",
                    "public works engineer", 
                    "municipal engineering",
                    "infrastructure engineering",
                    "transportation engineering"
                ])
                relevant_employer_types.extend([
                    "government agencies",
                    "municipal government",
                    "public works departments",
                    "transportation authorities",
                    "infrastructure companies"
                ])
                exclude_terms.extend([
                    "software", "programming", "tech startup", "IT", "digital"
                ])
        
        return SearchContextEnhancement(
            profession_specific_terms=profession_specific_terms,
            relevant_employer_types=relevant_employer_types,
            exclude_terms=exclude_terms,
            industry_priorities=industry_priorities
        )
    
    def _enhance_search_basic(self, search_context: Dict[str, Any], 
                            professional_context: ProfessionalContext, intent: str) -> SearchContextEnhancement:
        """Fallback to basic search enhancement"""
        
        profession = professional_context.current_profession or professional_context.target_profession
        target_industry = search_context.get("industry") or search_context.get("target_industry")
        location = search_context.get("location")
        
        # Generate search context key for specific scenarios
        context_key = self._generate_context_key(profession, target_industry, intent)
        
        # Get sector-specific search context
        search_contexts = self.domains_data.get("sector_specific_search_contexts", {})
        specific_context = search_contexts.get(context_key, {})
        
        # Build enhancement
        enhancement = SearchContextEnhancement(
            profession_specific_terms=specific_context.get("search_terms", []),
            relevant_employer_types=specific_context.get("employer_types", []),
            exclude_terms=specific_context.get("exclude_terms", []),
            industry_priorities=professional_context.relevant_industries.copy()
        )
        
        # Add profession-specific search terms
        if profession:
            profession_terms = self._get_profession_search_terms(profession, target_industry)
            enhancement.profession_specific_terms.extend(profession_terms)
        
        # Add industry-specific employer types
        if target_industry:
            employer_types = self._get_industry_employers(target_industry, location)
            enhancement.relevant_employer_types.extend(employer_types)
        
        # Set response template
        enhancement.response_template_key = self._get_response_template_key(
            target_industry, profession
        )
        
        return enhancement
    
    def _enhance_search_fallback(self, professional_context: ProfessionalContext) -> SearchContextEnhancement:
        """Final fallback search enhancement"""
        return SearchContextEnhancement(
            profession_specific_terms=[],
            relevant_employer_types=[],
            exclude_terms=[],
            industry_priorities=professional_context.relevant_industries.copy()
        )
    
    def _generate_context_key(self, profession: str, industry: str, intent: str) -> Optional[str]:
        """Generate context key for sector-specific search contexts"""
        if not profession or not industry:
            return None
            
        # Civil engineering + government specific
        if "civil" in profession.lower() and "government" in industry.lower():
            return "government_civil_engineering"
        
        # Architecture + social impact specific  
        if "architect" in profession.lower() and "social" in industry.lower():
            return "architecture_social_impact"
        
        return None
    
    def _get_profession_search_terms(self, profession: str, industry: str) -> List[str]:
        """Get profession-specific search terms"""
        terms = []
        
        if profession and industry:
            terms.append(f"{profession} {industry} jobs")
            terms.append(f"{industry} {profession} positions")
            terms.append(f"{profession} opportunities {industry}")
        
        return terms
    
    def _get_industry_employers(self, industry: str, location: str) -> List[str]:
        """Get relevant employer types for industry and location"""
        industry_employers = self.domains_data.get("industry_to_employers", {})
        
        industry_lower = industry.lower().replace(" ", "_")
        if industry_lower in industry_employers:
            employer_data = industry_employers[industry_lower]
            
            # Prefer location-specific employers
            if location and "netherlands" in location.lower():
                netherlands_employers = employer_data.get("netherlands_specific", [])
                if netherlands_employers:
                    return netherlands_employers
            
            return employer_data.get("global_types", [])
        
        return []
    
    def _get_response_template_key(self, industry: str, profession: str) -> Optional[str]:
        """Get response template key for professional responses"""
        response_templates = self.domains_data.get("response_templates", {})
        
        if industry and industry.lower() in response_templates:
            industry_templates = response_templates[industry.lower()]
            
            if profession:
                profession_key = profession.lower().replace(" ", "_")
                if profession_key in industry_templates:
                    return f"{industry.lower()}.{profession_key}"
        
        return None
    
    def get_professional_response_template(self, template_key: str, context: Dict = None) -> Optional[str]:
        """Get professional response template"""
        if not template_key:
            return None
            
        response_templates = self.domains_data.get("response_templates", {})
        
        # Navigate nested template structure
        keys = template_key.split('.')
        template_data = response_templates
        
        for key in keys:
            if isinstance(template_data, dict) and key in template_data:
                template_data = template_data[key]
            else:
                return None
        
        if isinstance(template_data, str):
            return template_data
        
        return None
    
    def cache_professional_context(self, thread_id: str, context: ProfessionalContext):
        """Cache professional context for thread"""
        self.professional_context_cache[thread_id] = context
        logger.info(f"💾 Cached professional context for thread {thread_id}")
    
    def get_cached_professional_context(self, thread_id: str) -> Optional[ProfessionalContext]:
        """Get cached professional context for thread"""
        return self.professional_context_cache.get(thread_id)
    
    def merge_professional_context(self, 
                                 existing: Optional[ProfessionalContext],
                                 new: ProfessionalContext) -> ProfessionalContext:
        """Merge professional contexts, preserving existing info"""
        if not existing:
            return new
        
        # Create merged context
        merged = ProfessionalContext(
            education_background=existing.education_background or new.education_background,
            current_profession=existing.current_profession or new.current_profession,
            target_profession=new.target_profession or existing.target_profession,  # Prefer new target
            relevant_industries=list(set(existing.relevant_industries + new.relevant_industries)),
            professional_skills=list(set(existing.professional_skills + new.professional_skills)),
            experience_level=existing.experience_level or new.experience_level,
            confidence=max(existing.confidence, new.confidence),
            detected_from=existing.detected_from if existing.confidence > new.confidence else new.detected_from
        )
        
        return merged
    
    def get_analytics_summary(self) -> Dict[str, Any]:
        """Get analytics summary for monitoring"""
        return {
            'cached_contexts': len(self.professional_context_cache),
            'domains_loaded': bool(self.domains_data),
            'total_professions': len(self.domains_data.get('profession_to_industry_mapping', {})),
            'total_industries': len(self.domains_data.get('industry_to_employers', {})),
            'education_mappings': len(self.domains_data.get('education_to_profession_mapping', {}))
        }

# Singleton instance  
professional_context_service = ProfessionalContextService()