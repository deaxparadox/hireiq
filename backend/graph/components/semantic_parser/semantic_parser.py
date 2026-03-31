# backend/graph/nodes/semantic_parser.py
"""
Enhanced semantic parser with inline semantic logic and modular architecture
Combines dimension detection, pattern matching, and contextual understanding
"""

from graph.state import ConversationState
from core.metrics import track_node_execution
from middleware.error_handler import get_error_handler
import logging
from typing import Dict, List, Any, Tuple, Optional
from datetime import datetime
import re
from difflib import SequenceMatcher
import httpx
from postgrest.exceptions import APIError as PostgrestAPIError

logger = logging.getLogger(__name__)
error_handler = get_error_handler("semantic_parser")

# ================================
# MODULAR SEMANTIC PARSER CLASSES
# ================================

class PatternMatcher:
    """Handles regex pattern matching with confidence scoring"""
    
    def __init__(self):
        self.semantic_patterns = SEMANTIC_PATTERN_TAXONOMY
        self.pattern_weights = PATTERN_WEIGHTS
        self.compiled_patterns = self._compile_patterns()
    
    def _compile_patterns(self) -> Dict[str, Dict[str, List[re.Pattern]]]:
        """Pre-compile all regex patterns for performance"""
        compiled = {}
        for category, subcategories in self.semantic_patterns.items():
            compiled[category] = {}
            for subcategory, patterns in subcategories.items():
                compiled[category][subcategory] = [
                    re.compile(pattern, re.IGNORECASE) for pattern in patterns
                ]
        return compiled
    
    def match(self, message: str) -> Dict[str, Any]:
        """Find all pattern matches with confidence scores"""
        message_lower = message.lower()
        detected_categories = {}
        all_matches = []
        
        for category_name, category_patterns in self.compiled_patterns.items():
            category_matches = {}
            
            for subcategory, compiled_patterns in category_patterns.items():
                matches = []
                for pattern in compiled_patterns:
                    if pattern.search(message_lower):
                        matches.append(pattern.pattern)
                
                if matches:
                    weight = self.pattern_weights.get(subcategory, 0.5)
                    category_matches[subcategory] = {
                        "patterns": matches,
                        "count": len(matches),
                        "weight": weight,
                        "confidence": min(weight * len(matches), 1.0)
                    }
                    all_matches.extend(matches)
            
            if category_matches:
                detected_categories[category_name] = category_matches
        
        # Find strongest signal
        strongest_signal = self._find_strongest_signal(detected_categories)
        
        return {
            "categories": detected_categories,
            "all_matches": all_matches,
            "strongest_signal": strongest_signal,
            "total_patterns": len(all_matches),
            "match_confidence": strongest_signal["confidence"] if strongest_signal else 0.0
        }
    
    def _find_strongest_signal(self, categories: Dict) -> Optional[Dict]:
        """Find the pattern with highest confidence"""
        strongest = None
        highest_score = 0.0
        
        for category, subcategories in categories.items():
            for subcategory, data in subcategories.items():
                confidence = data["confidence"]
                if confidence > highest_score:
                    highest_score = confidence
                    strongest = {
                        "category": category,
                        "subcategory": subcategory,
                        "confidence": confidence,
                        "patterns_matched": data["patterns"]
                    }
        
        return strongest


class DimensionDetector:
    """Detects career dimensions using patterns from extraction.py"""
    
    def __init__(self):
        self.dimension_patterns = self._load_dimension_patterns()
        self.dimension_phrase_banks = self._load_phrase_banks()
    
    def _load_dimension_patterns(self) -> Dict[str, Dict]:
        """Load comprehensive dimension patterns from extraction.py logic"""
        return {
            'industry_alignment': {
                'patterns': [
                    # Core industries (comprehensive)
                    r'fintech', r'healthtech', r'edtech', r'cleantech', r'proptech', r'martech',
                    r'adtech', r'regtech', r'legaltech', r'insurtech', r'biotech', r'medtech',
                    # Traditional industries
                    r'finance', r'banking', r'investment', r'consulting', r'retail', r'ecommerce',
                    r'healthcare', r'pharmaceutical', r'life.*sciences', r'medical.*device',
                    r'automotive', r'manufacturing', r'aerospace', r'defense', r'energy',
                    r'oil.*gas', r'renewable.*energy', r'solar', r'wind', r'nuclear',
                    # Tech sectors
                    r'software', r'hardware', r'semiconductor', r'cloud', r'saas', r'platform',
                    r'ai', r'artificial.*intelligence', r'machine.*learning', r'data.*science',
                    r'cybersecurity', r'security', r'logistics', r'supply.*chain', r'transportation',
                    # Pattern-based industry detection
                    r'companies in \w+', r'firms in \w+', r'\w+ companies', r'\w+ firms', r'\w+ sector',
                    r'b2b.*\w+', r'b2c.*\w+', r'enterprise.*\w+', r'consumer.*\w+',
                    # Impact-focused patterns
                    r'climate.*impact', r'social.*impact', r'impact.*driven', r'sustainability.*focus',
                    r'environmental.*impact', r'carbon.*footprint', r'green.*initiative', r'clean.*tech'
                ],
                'field_triggers': ['target_industry', 'current_role'],
                'weight': 0.25
            },
            'compensation_package': {
                'patterns': [
                    # Salary patterns from job boards
                    r'pay.*above', r'salary.*over', r'above.*\$\d+', r'\$\d+k', r'\$\d+,\d+', r'\$\d+\+',
                    r'competitive.*salary', r'competitive.*compensation', r'attractive.*package',
                    r'six.*figure', r'high.*paying', r'top.*dollar', r'well.*paid', r'lucrative',
                    # GPT-5 suggested missing patterns for common refinement phrases
                    r'high salarys?', r'good salarys?', r'pay.*well', r'well.*compensat',
                    r'that pay.*well', r'and.*high.*salar', r'with.*good.*pay',
                    r'competitive.*pay', r'good.*compensation', r'well.*compensated',
                    # Additional edge cases for complex sentence structures
                    r'offer.*competitive.*salar', r'provide.*good.*pay', r'companies.*pay.*well',
                    # Benefits from Glassdoor reviews
                    r'parental.*leave', r'child.*care', r'childcare', r'maternity.*leave', r'paternity.*leave',
                    r'stock.*option', r'equity.*package', r'rsu', r'vesting', r'ownership', r'shares',
                    r'bonus', r'performance.*bonus', r'signing.*bonus', r'retention.*bonus',
                    r'benefit', r'benefits.*package', r'comprehensive.*benefits', r'great.*benefits',
                    r'health.*insurance', r'medical.*coverage', r'dental', r'vision', r'401k', r'retirement',
                    r'pto', r'unlimited.*pto', r'vacation.*days', r'time.*off',
                    r'compensation', r'total.*comp', r'tc', r'package', r'perks', r'stipend'
                ],
                'field_triggers': ['salary_expectation', 'benefits_needed'],
                'weight': 0.15
            },
            'work_life_balance': {
                'patterns': [
                    # Work-life balance from wellness surveys
                    r'work.*life.*balance', r'work.*life.*integration', r'life.*balance',
                    r'balance', r'balanced.*life', r'personal.*time', r'family.*time',
                    r'flexible.*hours', r'flexible.*schedule', r'flextime', r'flex.*time',
                    # Burnout and stress
                    r'burnout', r'stress.*level', r'low.*stress', r'high.*stress', r'stressful',
                    r'overwhelmed', r'overworked', r'work.*pressure', r'deadline.*pressure',
                    # Wellness programs
                    r'wellness.*program', r'mental.*health', r'therapy', r'counseling',
                    r'meditation', r'mindfulness', r'yoga', r'fitness.*program', r'gym.*access',
                    # Time off patterns
                    r'time.*off', r'vacation', r'holiday', r'sabbatical', r'leave.*policy',
                    r'unlimited.*vacation', r'unlimited.*pto', r'generous.*pto',
                    # Remote and flexibility
                    r'remote.*work', r'work.*from.*home', r'wfh', r'distributed.*team',
                    r'flexible.*location', r'location.*independent', r'nomad.*friendly',
                    # Family-friendly
                    r'family.*friendly', r'parent.*friendly', r'parental.*support',
                    r'childcare', r'child.*care', r'daycare', r'maternity', r'paternity'
                ],
                'field_triggers': ['work_life_balance_pref', 'flexibility_needs'],
                'weight': 0.18
            },
            'location_flexibility': {
                'patterns': [
                    # Remote work patterns
                    r'remote.*work', r'work.*from.*home', r'wfh', r'remote.*first',
                    r'fully.*remote', r'100%.*remote', r'distributed.*team', r'location.*independent',
                    # Hybrid patterns
                    r'hybrid.*work', r'hybrid.*model', r'part.*remote', r'flexible.*location',
                    r'office.*optional', r'choose.*location', r'work.*anywhere',
                    # Location mentions
                    r'in\s+(?:[A-Z][a-z]+(?:\s+[A-Z][a-z]+)*)', r'based.*in', r'located.*in',
                    r'san.*francisco', r'new.*york', r'seattle', r'austin', r'boston', r'chicago',
                    r'london', r'berlin', r'amsterdam', r'toronto', r'vancouver',
                    # Nomad and travel
                    r'digital.*nomad', r'nomad.*friendly', r'travel.*friendly', r'visa.*support',
                    r'relocation.*assistance', r'relocation.*package'
                ],
                'field_triggers': ['location', 'remote_preference'],
                'weight': 0.15
            },
            'career_growth': {
                'patterns': [
                    # Growth opportunities
                    r'career.*growth', r'career.*development', r'professional.*growth',
                    r'advancement.*opportunities', r'promotion.*path', r'career.*ladder',
                    r'growth.*potential', r'upward.*mobility', r'leadership.*track',
                    # Learning and development
                    r'learning.*opportunities', r'skill.*development', r'training.*program',
                    r'professional.*development', r'continuing.*education', r'conference.*budget',
                    r'course.*reimbursement', r'certification.*support', r'learning.*budget',
                    # Mentorship
                    r'mentorship', r'mentor.*program', r'career.*mentor', r'coaching',
                    r'guidance', r'learning.*from.*leaders', r'strong.*mentorship',
                    # Leadership development
                    r'leadership.*development', r'leadership.*training', r'management.*track',
                    r'lead.*projects', r'project.*ownership', r'decision.*making.*authority'
                ],
                'field_triggers': ['target_role', 'growth_aspirations'],
                'weight': 0.12
            },
            'company_stability': {
                'patterns': [
                    # Layoff patterns from news/social media
                    r'no.*layoff', r'recent.*layoff', r'mass.*layoff', r'downsizing', r'rightsizing',
                    r'hiring.*freeze', r'budget.*cut', r'restructuring', r'workforce.*reduction',
                    # Funding from startup blogs
                    r'strong.*funding', r'well.*funded', r'series.*[abc]', r'venture.*capital', r'vc.*backed',
                    r'bootstrapped', r'profitable', r'cash.*flow.*positive', r'revenue.*growth',
                    # Financial health
                    r'financial.*stable', r'job.*security', r'stable.*company', r'established.*company',
                    r'fortune.*\d+', r'publicly.*traded', r'nasdaq', r'nyse', r'unicorn',
                    r'bankrupt', r'bankruptcy', r'failing', r'struggling', r'distressed',
                    r'ipo', r'going.*public', r'pre.*ipo', r'post.*ipo', r'public.*company',
                    r'revenue', r'stable', r'growth.*stage', r'mature.*company', r'startup.*risk'
                ],
                'field_triggers': ['company_financial_health', 'funding_status'],
                'weight': 0.14
            },
            'purpose_culture': {
                'patterns': [
                    # Mission and purpose
                    r'mission.*driven', r'purpose.*driven', r'meaningful.*work', r'impact.*work',
                    r'social.*good', r'make.*difference', r'change.*world', r'positive.*impact',
                    # Culture descriptions
                    r'company.*culture', r'team.*culture', r'work.*culture', r'culture.*fit',
                    r'collaborative.*culture', r'innovative.*culture', r'startup.*culture',
                    # Values alignment
                    r'shared.*values', r'core.*values', r'company.*values', r'ethical.*company',
                    r'integrity', r'transparency', r'authenticity', r'trust',
                    # Fun and engaging
                    r'fun.*work', r'enjoyable.*work', r'engaging.*work', r'exciting.*work',
                    r'passionate.*team', r'energetic.*environment', r'creative.*environment'
                ],
                'field_triggers': ['company_culture_pref', 'values_alignment'],
                'weight': 0.13
            },
            'tech_stack': {
                'patterns': [
                    # Programming languages
                    r'python', r'java', r'javascript', r'typescript', r'react', r'angular', r'vue',
                    r'node\.js', r'go', r'rust', r'c\+\+', r'c#', r'swift', r'kotlin',
                    # Technologies and frameworks
                    r'aws', r'azure', r'gcp', r'kubernetes', r'docker', r'microservices',
                    r'api', r'rest', r'graphql', r'sql', r'nosql', r'mongodb', r'postgresql',
                    # Development practices
                    r'agile', r'scrum', r'devops', r'ci/cd', r'testing', r'automation',
                    r'code.*review', r'pair.*programming', r'tdd', r'bdd'
                ],
                'field_triggers': ['technical_skills', 'preferred_tech'],
                'weight': 0.10
            }
        }
    
    def _load_phrase_banks(self) -> Dict[str, List[str]]:
        """Load comprehensive semantic phrase banks for similarity matching"""
        return {
            'industry_alignment': [
                "technology sector", "financial services", "healthcare industry", 
                "consulting field", "startup environment", "enterprise companies",
                "fintech space", "biotech companies", "cleantech firms",
                "software development", "artificial intelligence", "machine learning",
                "data science field", "cybersecurity sector", "renewable energy"
            ],
            'compensation_package': [
                "competitive salary", "high compensation", "good pay", 
                "attractive benefits", "stock options", "equity compensation",
                "performance bonus", "signing bonus", "comprehensive benefits",
                "health insurance", "retirement package", "unlimited pto",
                "well compensated", "lucrative position", "six figure salary"
            ],
            'work_life_balance': [
                "flexible schedules", "work life balance", "reasonable hours",
                "vacation policies", "mental health support", "wellness programs",
                "low stress environment", "burnout prevention", "family friendly",
                "parental leave", "flexible time", "personal time",
                "balanced lifestyle", "wellness benefits", "time off policies"
            ],
            'location_flexibility': [
                "remote work", "work from home", "flexible location",
                "distributed team", "location independent", "anywhere work",
                "hybrid model", "office optional", "remote first",
                "digital nomad", "relocation assistance", "flexible workplace",
                "work anywhere", "location freedom", "distributed company"
            ],
            'career_growth': [
                "career advancement", "professional growth", "learning opportunities",
                "mentorship programs", "leadership development", "skill building",
                "promotion path", "career ladder", "growth potential",
                "training programs", "conference budget", "certification support",
                "leadership track", "project ownership", "decision authority"
            ],
            'company_stability': [
                "financial stability", "job security", "stable company",
                "well funded", "profitable company", "established business",
                "no layoffs", "strong funding", "revenue growth",
                "publicly traded", "venture backed", "series funding",
                "cash flow positive", "mature company", "fortune 500"
            ],
            'purpose_culture': [
                "mission driven", "meaningful work", "positive impact",
                "company culture", "collaborative environment", "shared values",
                "purpose driven", "social good", "change the world",
                "innovative culture", "startup culture", "team culture",
                "ethical company", "transparency", "core values"
            ],
            'tech_stack': [
                "modern technology", "cutting edge tech", "latest frameworks",
                "python development", "javascript frameworks", "cloud platforms",
                "microservices architecture", "api development", "devops culture",
                "agile methodology", "continuous integration", "automated testing",
                "code quality", "technical excellence", "engineering practices"
            ]
        }
    
    def detect(self, message: str, extracted_fields: Dict = None) -> Dict[str, Any]:
        """Detect dimensions using pattern matching and field analysis"""
        message_lower = message.lower()
        dimension_scores = {}
        
        # Pattern-based detection
        for dim_name, dim_config in self.dimension_patterns.items():
            patterns = dim_config['patterns']
            weight = dim_config['weight']
            
            score = 0.0
            triggers = []
            matched_patterns = []
            
            for pattern in patterns:
                if re.search(pattern, message_lower):
                    score += 0.3  # Each pattern adds to score
                    triggers.append('pattern_match')
                    matched_patterns.append(pattern)
            
            # Field-based boosting
            if extracted_fields:
                score += self._boost_from_fields(dim_name, extracted_fields, triggers)
            
            # Semantic similarity (lightweight)
            semantic_score = self._calculate_semantic_similarity(message_lower, dim_name)
            score += semantic_score * 0.2  # 20% weight for semantic
            
            if score > 0.0:
                dimension_scores[dim_name] = {
                    'score': min(score, 1.0),
                    'triggers': list(set(triggers)),
                    'matched_patterns': matched_patterns,
                    'semantic_score': semantic_score,
                    'confidence': min(score * weight, 1.0)
                }
        
        return {
            'detected_dimensions': dimension_scores,
            'dimension_count': len(dimension_scores),
            'max_confidence': max([d['confidence'] for d in dimension_scores.values()], default=0.0)
        }
    
    def _boost_from_fields(self, dim_name: str, extracted_fields: Dict, triggers: List) -> float:
        """Boost dimension scores based on extracted fields"""
        boost = 0.0
        
        if dim_name == 'industry_alignment':
            if extracted_fields.get('target_industry'):
                boost += 0.8
                triggers.append('field_industry')
            if extracted_fields.get('current_role'):
                boost += 0.3
                triggers.append('field_role')
        
        elif dim_name == 'location_flexibility':
            if extracted_fields.get('location'):
                boost += 0.4
                triggers.append('field_location')
        
        elif dim_name == 'compensation_package':
            if any(field in extracted_fields for field in ['salary_expectation', 'salary_range']):
                boost += 0.6
                triggers.append('field_salary')
        
        return boost
    
    def _calculate_semantic_similarity(self, message: str, dim_name: str) -> float:
        """Calculate lightweight semantic similarity without external APIs"""
        phrases = self.dimension_phrase_banks.get(dim_name, [])
        if not phrases:
            return 0.0
        
        # Simple word overlap similarity
        message_words = set(message.lower().split())
        max_similarity = 0.0
        
        for phrase in phrases:
            phrase_words = set(phrase.lower().split())
            overlap = len(message_words.intersection(phrase_words))
            total_words = len(message_words.union(phrase_words))
            
            if total_words > 0:
                similarity = overlap / total_words
                max_similarity = max(max_similarity, similarity)
        
        return max_similarity


class FuzzyMatcher:
    """Handles typos, abbreviations, and variations"""
    
    def __init__(self):
        self.common_misspellings = {
            # Basic typos
            'teh': 'the',
            'adn': 'and',
            'compnay': 'company',
            'conpany': 'company',
            'salray': 'salary',
            'rmeote': 'remote',
            'strat': 'startup',
            
            # Common company name typos
            'googel': 'google',
            'gogle': 'google',
            'amazone': 'amazon',
            'amazom': 'amazon',
            'microsft': 'microsoft',
            'microsofy': 'microsoft',
            'aplpe': 'apple',
            'aplle': 'apple',
            'meta': 'facebook',
            'tesle': 'tesla',
            'netlix': 'netflix',
            'uber': 'uber',
            'aribnb': 'airbnb',
            
            # Technology/skill typos
            'machien': 'machine',
            'lerning': 'learning',
            'artifical': 'artificial',
            'inteligence': 'intelligence',
            'developement': 'development',
            'companyes': 'companies'
        }
        
        self.abbreviations = {
            'sf': 'san francisco',
            'ny': 'new york',
            'la': 'los angeles',
            'uk': 'united kingdom',
            'us': 'united states',
            'ai': 'artificial intelligence',
            'ml': 'machine learning',
            'wfh': 'work from home',
            'pto': 'paid time off'
        }
    
    def normalize_text(self, text: str) -> str:
        """Normalize text by fixing typos and expanding abbreviations"""
        words = text.lower().split()
        normalized_words = []
        
        for word in words:
            # Fix common misspellings
            if word in self.common_misspellings:
                word = self.common_misspellings[word]
            
            # Expand abbreviations
            elif word in self.abbreviations:
                word = self.abbreviations[word]
            
            normalized_words.append(word)
        
        return ' '.join(normalized_words)
    
    def fuzzy_match(self, text: str, candidates: List[str], threshold: float = 0.6) -> List[Tuple[str, float]]:
        """Find fuzzy matches using sequence matching"""
        matches = []
        normalized_text = self.normalize_text(text)
        
        for candidate in candidates:
            normalized_candidate = self.normalize_text(candidate)
            similarity = SequenceMatcher(None, normalized_text, normalized_candidate).ratio()
            
            if similarity >= threshold:
                matches.append((candidate, similarity))
        
        return sorted(matches, key=lambda x: x[1], reverse=True)


class ContextAnalyzer:
    """Analyzes conversation context for better understanding"""
    
    def __init__(self):
        pass
    
    def analyze_context(self, state: ConversationState) -> Dict[str, Any]:
        """Analyze conversation context for semantic understanding"""
        context = state.get("conversation_context", {})
        shown_companies = context.get("shown_companies", [])
        search_history = context.get("search_history", [])
        
        analysis = {
            "has_shown_companies": len(shown_companies) > 0,
            "companies_count": len(shown_companies),
            "has_search_history": len(search_history) > 0,
            "search_count": len(search_history),
            "context_richness": self._calculate_context_richness(context),
            "conversation_phase": self._infer_phase(state)
        }
        
        return analysis
    
    def _calculate_context_richness(self, context: Dict) -> float:
        """Calculate how rich the conversation context is"""
        richness = 0.0
        
        if context.get("shown_companies"):
            richness += 0.3
        if context.get("search_history"):
            richness += 0.2
        if context.get("current_search"):
            richness += 0.2
        if context.get("persistent_dimensions"):
            richness += 0.2
        if context.get("user_engagement"):
            richness += 0.1
        
        return min(richness, 1.0)
    
    def _infer_phase(self, state: ConversationState) -> str:
        """Infer current conversation phase"""
        context = state.get("conversation_context", {})
        messages = state.get("messages", [])
        
        if len(messages) <= 2:
            return "greeting"
        elif context.get("shown_companies"):
            return "exploring_results"
        elif context.get("search_history"):
            return "refining_search"
        else:
            return "gathering_info"


class SemanticScorer:
    """Lightweight semantic scoring without external APIs"""
    
    def __init__(self):
        self.cache = {}  # Simple cache for computed similarities
        self.cache_size_limit = 1000
    
    def compute_similarity(self, text1: str, text2: str, use_cache: bool = True) -> float:
        """Compute semantic similarity using lightweight methods"""
        if use_cache:
            cache_key = (text1.lower(), text2.lower())
            if cache_key in self.cache:
                return self.cache[cache_key]
        
        # TF-IDF like similarity
        similarity = self._tfidf_similarity(text1, text2)
        
        if use_cache and len(self.cache) < self.cache_size_limit:
            self.cache[cache_key] = similarity
        
        return similarity
    
    def _tfidf_similarity(self, text1: str, text2: str) -> float:
        """Calculate TF-IDF-like similarity"""
        words1 = set(text1.lower().split())
        words2 = set(text2.lower().split())
        
        if not words1 or not words2:
            return 0.0
        
        intersection = words1.intersection(words2)
        union = words1.union(words2)
        
        # Jaccard similarity with length normalization
        jaccard = len(intersection) / len(union) if union else 0.0
        
        # Boost for exact phrase matches
        if text1.lower() in text2.lower() or text2.lower() in text1.lower():
            jaccard += 0.2
        
        return min(jaccard, 1.0)


# ================================
# MAIN SEMANTIC PARSER CLASS
# ================================

class SemanticParser:
    """Main semantic parser orchestrating all components"""
    
    def __init__(self):
        self.pattern_matcher = PatternMatcher()
        self.dimension_detector = DimensionDetector()
        self.fuzzy_matcher = FuzzyMatcher()
        self.semantic_scorer = SemanticScorer()
        self.context_analyzer = ContextAnalyzer()
        
        logger.info("SemanticParser initialized with modular architecture")
    
    def analyze(self, state: ConversationState) -> Dict[str, Any]:
        """Main analysis method combining all components"""
        current_message = state.get("current_message", "")
        extracted_fields = state.get("extracted_fields", {})
        
        # Normalize message first
        normalized_message = self.fuzzy_matcher.normalize_text(current_message)
        
        # Run all analysis components
        pattern_results = self.pattern_matcher.match(normalized_message)
        dimension_results = self.dimension_detector.detect(normalized_message, extracted_fields)
        context_results = self.context_analyzer.analyze_context(state)
        
        # Reference analysis if companies are shown
        reference_results = self._analyze_references(state, normalized_message)
        
        # Combine results with confidence scoring
        combined_analysis = {
            "query": current_message,
            "normalized_query": normalized_message,
            "timestamp": datetime.now().isoformat(),
            
            # Component results
            "patterns": pattern_results,
            "dimensions": dimension_results, 
            "context": context_results,
            "references": reference_results,
            
            # Action inference
            "action_signals": self._infer_action_signals(
                pattern_results, dimension_results, context_results, reference_results
            ),
            
            # Overall confidence
            "confidence_factors": self._calculate_confidence(
                pattern_results, dimension_results, context_results
            )
        }
        
        return combined_analysis
    
    def _analyze_references(self, state: ConversationState, message: str) -> Dict[str, Any]:
        """Analyze references to shown companies"""
        context = state.get("conversation_context", {})
        shown_companies = context.get("shown_companies", [])
        
        if not shown_companies:
            return {"has_references": False}
        
        # Simple reference detection
        reference_patterns = [
            r'\b(?:this|that|these|those)\s+(?:company|one)\b',
            r'\b(?:first|second|third|last)\s+(?:company|one)\b',
            r'\b(?:like|similar)\s+(?:this|that)\b'
        ]
        
        has_references = any(re.search(pattern, message.lower()) for pattern in reference_patterns)
        
        return {
            "has_references": has_references,
            "companies_count": len(shown_companies),
            "reference_confidence": 0.8 if has_references else 0.0
        }
    
    def _infer_action_signals(self, patterns: Dict, dimensions: Dict, 
                            context: Dict, references: Dict) -> Dict[str, Any]:
        """Infer action signals from combined analysis"""
        
        # Default action
        suggested_action = "search"
        confidence = 0.4
        reasoning = ["default_search"]
        
        # Pattern-based action inference
        strongest_pattern = patterns.get("strongest_signal")
        if strongest_pattern:
            category = strongest_pattern["category"]
            subcategory = strongest_pattern["subcategory"]
            
            if category == "reference_patterns" and context["has_shown_companies"]:
                suggested_action = "reference"
                confidence = 0.8
                reasoning = ["reference_pattern_with_companies"]
            
            elif category == "filter_patterns":
                if context["has_shown_companies"]:
                    suggested_action = "filter" 
                    confidence = 0.75
                    reasoning = ["filter_pattern_with_results"]
                else:
                    suggested_action = "search"
                    confidence = 0.6
                    reasoning = ["filter_pattern_new_search"]
            
            elif category == "expansion_patterns":
                suggested_action = "expand_search"
                confidence = 0.7
                reasoning = ["expansion_pattern"]
        
        # Dimension-based boosting
        if dimensions.get("dimension_count", 0) > 0:
            confidence = min(confidence + 0.1, 0.95)
            reasoning.append("dimensions_detected")
        
        return {
            "suggested_action": suggested_action,
            "confidence": confidence,
            "reasoning": reasoning,
            "alternative_actions": self._get_alternative_actions(suggested_action)
        }
    
    def _get_alternative_actions(self, primary_action: str) -> List[str]:
        """Get alternative actions based on primary action"""
        alternatives = {
            "search": ["clarify", "expand_search"],
            "filter": ["search", "reference"],
            "reference": ["search", "expand_search"],
            "expand_search": ["search", "filter"],
            "clarify": ["search", "reference"]
        }
        return alternatives.get(primary_action, ["search"])
    
    def _calculate_confidence(self, patterns: Dict, dimensions: Dict, context: Dict) -> Dict[str, float]:
        """Calculate confidence factors"""
        factors = {
            "pattern_confidence": patterns.get("match_confidence", 0.0),
            "dimension_confidence": dimensions.get("max_confidence", 0.0),
            "context_confidence": context.get("context_richness", 0.0),
            "overall_confidence": 0.0
        }
        
        # Weighted overall confidence
        weights = [0.4, 0.3, 0.3]  # Pattern, dimension, context
        values = [factors["pattern_confidence"], factors["dimension_confidence"], factors["context_confidence"]]
        
        factors["overall_confidence"] = sum(w * v for w, v in zip(weights, values))
        
        return factors


# ================================
# PATTERN DEFINITIONS
# ================================

# Enhanced pattern taxonomy combining semantic + dimension patterns
SEMANTIC_PATTERN_TAXONOMY = {
    "reference_patterns": {
        "demonstrative": [
            r'\b(?:this|that|these|those)\s+(?:company|companies|one|ones?|startup|firm|place)\b',
            r'\b(?:this|that)\s+(?:specific\s+)?(?:company|startup|firm|organization)\b'
        ],
        "positional": [
            r'\b(?:the\s+)?(?:first|1st|second|2nd|third|3rd|fourth|4th|fifth|5th)\s+(?:company|one|result|option)\b',
            r'\b(?:last|final|previous)\s+(?:company|one|result|option)\b',
            r'\b(?:top|best|next)\s+(?:company|one|result|option)\b'
        ],
        "descriptive": [
            r'\b(?:show|tell)\s+me\s+(?:more\s+)?(?:about|regarding)\b',
            r'\b(?:similar|like)\s+(?:this|that|these|those|the)\b',
            r'\b(?:more\s+)?(?:companies\s+)?(?:like|similar\s+to)\s+(?:this|that|these)\b'
        ]
    },
    
    "filter_patterns": {
        "explicit_filtering": [
            r'\b(?:filter|narrow|refine|limit|restrict)\s+(?:by|to|for|down)\b',
            r'\b(?:only|just)\s+(?:show|display|list|companies?)\b',
            r'\b(?:exclude|remove|without|except)\s+(?:companies?)\b'
        ],
        "location_filtering": [
            r'\b(?:in|located|based|situated)\s+(?:in|at|around|near)\b',
            r'\b(?:from|within)\s+(?:[A-Z][a-z]+|\d+\s*(?:km|miles?))\b'
        ],
        "industry_filtering": [
            r'\b(?:in|within)\s+(?:the\s+)?(?:fintech|healthtech|edtech|cleantech|ai|ml|blockchain)\b',
            r'\b(?:focus|specializing|working)\s+(?:on|in)\s+(?:\w+\s*){1,3}\b'
        ]
    },
    
    "expansion_patterns": {
        "quantity_expansion": [
            r'\b(?:more|additional|other|different|alternative)\s+(?:companies?|options?)\b',
            r'\b(?:show|find|get)\s+me\s+(?:more|other|additional)\b',
            r'\b(?:any|are\s+there)\s+(?:other|more|additional)\b'
        ],
        "scope_expansion": [
            r'\b(?:broaden|expand|widen)\s+(?:the\s+)?(?:search|scope|criteria)\b',
            r'\b(?:look\s+)?(?:beyond|outside|apart\s+from)\b'
        ]
    },
    
    "information_patterns": {
        "clarification_requests": [
            r'\b(?:what|how|why|when|where)\s+(?:is|are|does|do|can|should)\b',
            r'\b(?:explain|describe|tell\s+me\s+about|help\s+me\s+understand)\b'
        ],
        "status_inquiries": [
            r'\b(?:how|what)\s+(?:is|are)\s+(?:my|the)\s+(?:profile|status|progress)\b',
            r'\b(?:show|display|review)\s+(?:my|the)\s+(?:profile|information)\b'
        ]
    },
    
    "action_patterns": {
        "creation_requests": [
            r'\b(?:create|generate|build|make|prepare)\s+(?:a\s+)?(?:portfolio|cv|resume)\b',
            r'\b(?:help\s+me\s+)?(?:write|draft|compose)\s+(?:a\s+)?(?:portfolio|cv|resume)\b'
        ],
        "preference_changes": [
            r'\b(?:actually|thinking\s+about\s+it|on\s+second\s+thought)\b',
            r'\b(?:forget|ignore|change\s+my\s+mind|rather)\b',
            r'\b(?:instead|alternatively|better\s+yet)\b'
        ]
    }
}

# Pattern confidence weights
PATTERN_WEIGHTS = {
    "explicit_filtering": 0.90,
    "positional": 0.85,
    "demonstrative": 0.80,
    "creation_requests": 0.85,
    "preference_changes": 0.75,
    "clarification_requests": 0.70,
    "quantity_expansion": 0.65,
    "location_filtering": 0.60,
    "descriptive": 0.55
}

# ================================
# MAIN NODE FUNCTION
# ================================

# Global semantic parser instance
_semantic_parser = None

def get_semantic_parser() -> SemanticParser:
    """Get singleton semantic parser instance"""
    global _semantic_parser
    if _semantic_parser is None:
        _semantic_parser = SemanticParser()
    return _semantic_parser


@track_node_execution("semantic_parser")
async def analyze_semantic_context(state: ConversationState) -> ConversationState:
    """
    Enhanced semantic analysis with inline processing and modular architecture
    
    This replaces the old external-dependency approach with:
    - Inline dimension detection
    - Lightweight semantic scoring  
    - Fuzzy matching for variations
    - Modular, testable components
    """
    thread_id = state.get("thread_id", "unknown")
    
    logger.info(f"\n{'='*80}")
    logger.info(f"SEMANTIC PARSER - ENHANCED INLINE ANALYSIS") 
    logger.info(f"Thread ID: {thread_id}")
    logger.info(f"{'='*80}")
    
    try:
        # CRITICAL: Log semantic_parser ENTRY
        # FIXED: Changed from logger.error to logger.debug (was incorrectly using ERROR level for debug output)
        current_search_entry = state.get("conversation_context", {}).get("current_search", {})
        logger.debug(f"🔵 SEMANTIC_PARSER ENTRY: current_search = {current_search_entry}")

        # Get semantic parser instance
        parser = get_semantic_parser()
        
        # Perform comprehensive analysis
        semantic_analysis = parser.analyze(state)
        
        # Update state
        state["semantic_analysis"] = semantic_analysis
        
        # Log analysis results
        _log_semantic_analysis(semantic_analysis, thread_id)
        
        return state
        
    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; semantic parser should only fall back on expected transport/shape errors.
        error_id = error_handler.capture_error(
            e, 
            thread_id=thread_id,
            context={"stage": "semantic_parser", "message": state.get("current_message", "")}
        )
        
        logger.error(f"[{thread_id}] Semantic parser error: {error_id}")
        
        # Minimal fallback analysis
        state["semantic_analysis"] = {
            "query": state.get("current_message", ""),
            "error": error_id,
            "fallback": True,
            "action_signals": {"confidence": 0.0, "suggested_action": "search"}
        }
        
        return state


def _log_semantic_analysis(analysis: Dict[str, Any], thread_id: str):
    """Log semantic analysis results with enhanced detail"""
    
    logger.info(f"[{thread_id}] SEMANTIC ANALYSIS COMPLETE:")
    logger.info(f"  Query: {analysis['query']}")
    logger.info(f"  Normalized: {analysis.get('normalized_query', 'N/A')}")
    
    # Pattern results
    patterns = analysis.get("patterns", {})
    strongest = patterns.get("strongest_signal")
    if strongest:
        logger.info(f"  Strongest Pattern: {strongest['subcategory']} "
                   f"(confidence: {strongest['confidence']:.3f})")
    
    # Dimension results  
    dimensions = analysis.get("dimensions", {})
    dim_count = dimensions.get("dimension_count", 0)
    if dim_count > 0:
        logger.info(f"  Dimensions Detected: {dim_count}")
        detected = dimensions.get("detected_dimensions", {})
        for dim_name, dim_data in detected.items():
            logger.info(f"    - {dim_name}: {dim_data['confidence']:.3f}")
    
    # Action signals
    action_signals = analysis.get("action_signals", {})
    logger.info(f"  Suggested Action: {action_signals.get('suggested_action')} "
               f"(confidence: {action_signals.get('confidence', 0):.3f})")
    
    # Overall confidence
    confidence_factors = analysis.get("confidence_factors", {})
    overall_confidence = confidence_factors.get("overall_confidence", 0)
    logger.info(f"  Overall Confidence: {overall_confidence:.3f}")
    
    # Context analysis
    context = analysis.get("context", {})
    logger.info(f"  Context Richness: {context.get('context_richness', 0):.3f}")
    logger.info(f"  Conversation Phase: {context.get('conversation_phase', 'unknown')}")