# backend/graph/nodes/extraction_utils/extraction_predetect.py
"""
Pre-detection module for extraction pipeline.

Contains term detection functions that run BEFORE LLM extraction:
- detect_terms_with_ontology: Primary detection using OntologyService
- detect_raw_extractions: Raw term detection (no normalization)
- detect_known_acronyms: Acronym and phrase detection with fallbacks
- detect_career_transition: Career transition pattern detection

These functions provide deterministic, fast detection that:
1. Runs before the LLM call to provide hints/context
2. Catches terms the LLM might miss
3. Provides consistent detection for known patterns
"""

import re
import logging
from typing import Dict, Any, List

logger = logging.getLogger(__name__)

# ============================================
# ONTOLOGY SERVICE IMPORT
# ============================================
try:
    from core.ontology_cache import get_ontology_cache, DetectedTerm
    ONTOLOGY_SERVICE_AVAILABLE = True
except ImportError:
    logger.warning("OntologyService not available, falling back to KNOWN_ACRONYMS")
    ONTOLOGY_SERVICE_AVAILABLE = False


# ============================================
# NEGATIVE CONTEXT PATTERNS (Phase 4 Hardening - V4 fix)
# Used to detect when an entity is mentioned in negative context
# Consolidated from multiple duplicate definitions
# ============================================
NEGATIVE_CONTEXT_PATTERNS = [
    # Negation patterns
    r'\bnot\s+(\w+)',
    r'(\w+)\s+not\b',
    r'\bno\s+(\w+)',
    r"isn't\s+(\w+)",
    r"doesn't\s+(\w+)",
    r"didn't\s+(\w+)",
    r"won't\s+(\w+)",
    r"can't\s+(\w+)",
    r'\bnot\s+interested\s+in\s+(\w+)',
    r'\bno\s+experience\s+with\s+(\w+)',
    r'\bnot\s+related\s+to\s+(\w+)',
    r'\bnot\s+\w+\s+for\s+(\w+)',
    r'\bnot\s+\w+\s+(\w+)',
    # Exclusion patterns (V4 fix - were missing)
    r'\bexcept\s+(?:for\s+)?(\w+)',
    r'\bother\s+than\s+(\w+)',
    r'\bbesides\s+(\w+)',
    r'\bexcluding\s+(\w+)',
    r'\bapart\s+from\s+(\w+)',
    # Absence patterns
    r'\bwithout\s+(\w+)',
    r'\bnone\s+of\s+the\s+(\w+)',
    r'\bzero\s+(\w+)',
    # Avoidance patterns
    r'\bavoid\s+(\w+)',
    r'\bskip\s+(\w+)',
    r'\bignore\s+(\w+)',
    r'\bstay\s+away\s+from\s+(\w+)',
    r'\bsteer\s+clear\s+of\s+(\w+)',
    # Metaphorical patterns (false positives for professions)
    r'\ban?\s+(\w+)\s+at\s+heart',
    r'\bwannabe\s+(\w+)',
    r'\bneed\s+to\s+see\s+an?\s+(\w+)',
    r'\bmy\s+(\w+)\s+said',
    r'\bthe\s+(\w+)\s+(said|told|mentioned)',
    r'\bsoul\s+of\s+an?\s+(\w+)',
    r'\bhas\s+the\s+soul\s+of\s+an?\s+(\w+)',
    r'\bthinks?\s+like\s+an?\s+(\w+)',
    r'\bnatural\s+(\w+)',
    r'\bdream\s+of\s+being\s+an?\s+(\w+)',
    r'\bpassionate\s+about\s+being\s+an?\s+(\w+)',
    # Preference negation
    r'\brather\s+than\s+(\w+)',
    r'\binstead\s+of\s+(\w+)',
    # Medical/appointment context (false positives)
    r'\bneed\s+(\w+)\s+appointment',
    r'\bwant\s+an?\s+(\w+)\s+appointment',
    r'\bsee\s+an?\s+(\w+)\s+(today|tomorrow|soon|urgently)',
    r'\bcall\s+an?\s+(\w+)\s+(today|now|asap)',
    r'\bfind\s+an?\s+(\w+)\s+near\s+me',
    r'\bbook\s+an?\s+(\w+)\s+appointment',
]


# ============================================
# SPECIALIZED_TERMS: Company types and work arrangements
# Not in main ontologies, kept as module-level constant
# ============================================
NOT_AN_INDUSTRY = {
    "visa sponsorship", "remote work", "work from home",
    "dutch language", "english language", "german language",
    "french language", "spanish language",
}

SPECIALIZED_TERMS: Dict[str, Dict[str, str]] = {
    # Company types
    'ngo': {'field': 'target_company_type', 'value': 'Non-Governmental Organization'},
    'ngos': {'field': 'target_company_type', 'value': 'Non-Governmental Organization'},
    'npo': {'field': 'target_company_type', 'value': 'Not-for-Profit Organization'},
    'npos': {'field': 'target_company_type', 'value': 'Not-for-Profit Organization'},
    'sme': {'field': 'target_company_type', 'value': 'Small and Medium-sized Enterprise'},
    'smb': {'field': 'target_company_type', 'value': 'Small and Medium Business'},
    'startup': {'field': 'target_company_type', 'value': 'Startup'},
    'startups': {'field': 'target_company_type', 'value': 'Startup'},
    'mnc': {'field': 'target_company_type', 'value': 'Multinational Corporation'},
    'fortune 500': {'field': 'target_company_type', 'value': 'Fortune 500'},

    # Work arrangements
    'wfh': {'field': 'work_arrangement', 'value': 'remote'},
    'wfo': {'field': 'work_arrangement', 'value': 'onsite'},
    'remote': {'field': 'work_arrangement', 'value': 'remote'},
    'onsite': {'field': 'work_arrangement', 'value': 'onsite'},
    'on-site': {'field': 'work_arrangement', 'value': 'onsite'},
    'hybrid': {'field': 'work_arrangement', 'value': 'hybrid'},
    'flexible': {'field': 'work_arrangement', 'value': 'flexible'},
    'in office': {'field': 'work_arrangement', 'value': 'onsite'},
    'in-office': {'field': 'work_arrangement', 'value': 'onsite'},
    'work from home': {'field': 'work_arrangement', 'value': 'remote'},
}


# ============================================
# LEGACY KNOWN_PHRASES - For backwards compatibility
# Will be deprecated once all terms are in ontology
# ============================================
KNOWN_PHRASES = {
    # EV-related
    'ev charging': {'field': 'target_industry', 'value': 'Electric Vehicle Charging'},
    'ev infrastructure': {'field': 'target_industry', 'value': 'Electric Vehicle Infrastructure'},
    'ev infra': {'field': 'target_industry', 'value': 'Electric Vehicle Infrastructure'},
    'ev battery': {'field': 'target_industry', 'value': 'Electric Vehicle Battery'},

    # AI/ML combinations
    'ai ml': {'field': 'target_industry', 'value': 'Artificial Intelligence and Machine Learning'},
    'ai/ml': {'field': 'target_industry', 'value': 'Artificial Intelligence and Machine Learning'},
    'machine learning': {'field': 'target_industry', 'value': 'Machine Learning'},
    'artificial intelligence': {'field': 'target_industry', 'value': 'Artificial Intelligence'},
    'deep learning': {'field': 'target_industry', 'value': 'Deep Learning'},

    # Cloud/SaaS combinations
    'b2b saas': {'field': 'target_industry', 'value': 'Business-to-Business Software as a Service'},
    'b2c saas': {'field': 'target_industry', 'value': 'Business-to-Consumer Software as a Service'},
    'cloud computing': {'field': 'target_industry', 'value': 'Cloud Computing'},
    'cloud infrastructure': {'field': 'target_industry', 'value': 'Cloud Infrastructure'},

    # Supply chain
    'supply chain': {'field': 'target_industry', 'value': 'Supply Chain Management'},
    'supply chain management': {'field': 'target_industry', 'value': 'Supply Chain Management'},

    # Customer/Product
    'customer success': {'field': 'current_role', 'value': 'Customer Success'},
    'product management': {'field': 'current_role', 'value': 'Product Management'},
    'product marketing': {'field': 'current_role', 'value': 'Product Marketing'},

    # Healthcare Professionals
    'registered nurse': {'field': 'current_role', 'value': 'Nurse'},
    'medical technician': {'field': 'current_role', 'value': 'Medical Technician'},
    'research chemist': {'field': 'current_role', 'value': 'Chemist'},
    'financial analyst': {'field': 'current_role', 'value': 'Financial Analyst'},
    'sales manager': {'field': 'current_role', 'value': 'Sales Manager'},
    'advertising executive': {'field': 'current_role', 'value': 'Advertising Executive'},
    'business executive': {'field': 'current_role', 'value': 'Business Executive'},
    'market researcher': {'field': 'current_role', 'value': 'Market Researcher'},
    'graphic designer': {'field': 'current_role', 'value': 'Graphic Designer'},
    'ux designer': {'field': 'current_role', 'value': 'User Experience Designer'},
    'ui designer': {'field': 'current_role', 'value': 'User Interface Designer'},
    'product designer': {'field': 'current_role', 'value': 'Product Designer'},
    'creative director': {'field': 'current_role', 'value': 'Creative Director'},
    'design manager': {'field': 'current_role', 'value': 'Design Manager'},
    'interaction designer': {'field': 'current_role', 'value': 'Interaction Designer'},
    'industrial designer': {'field': 'current_role', 'value': 'Industrial Designer'},
    'design strategist': {'field': 'current_role', 'value': 'Design Strategist'},
    'interior designer': {'field': 'current_role', 'value': 'Interior Designer'},
    'experience designer': {'field': 'current_role', 'value': 'Experience Designer'},
    'design researcher': {'field': 'current_role', 'value': 'Design Researcher'},
    'prototype specialist': {'field': 'current_role', 'value': 'Prototype Specialist'},
    'visual designer': {'field': 'current_role', 'value': 'Visual Designer'},
    'brand designer': {'field': 'current_role', 'value': 'Brand Designer'},
    'content marketer': {'field': 'current_role', 'value': 'Content Marketer'},

    # Engineering Specializations - Software/Computing
    'software engineer': {'field': 'current_role', 'value': 'Software Engineer'},
    'systems software engineer': {'field': 'current_role', 'value': 'Systems Software Engineer'},
    'firmware engineer': {'field': 'current_role', 'value': 'Firmware Engineer'},
    'devops engineer': {'field': 'current_role', 'value': 'DevOps Engineer'},
    'machine learning engineer': {'field': 'current_role', 'value': 'Machine Learning Engineer'},
    'data engineer': {'field': 'current_role', 'value': 'Data Engineer'},
    'ai engineer': {'field': 'current_role', 'value': 'AI Engineer'},
    'artificial intelligence engineer': {'field': 'current_role', 'value': 'Artificial Intelligence Engineer'},
    'embedded software engineer': {'field': 'current_role', 'value': 'Embedded Software Engineer'},
    'full stack engineer': {'field': 'current_role', 'value': 'Full Stack Engineer'},
    'cloud infrastructure engineer': {'field': 'current_role', 'value': 'Cloud Infrastructure Engineer'},

    # Engineering Specializations - Mechanical/Industrial
    'mechanical engineer': {'field': 'current_role', 'value': 'Mechanical Engineer'},
    'mechatronics engineer': {'field': 'current_role', 'value': 'Mechatronics Engineer'},
    'aerospace engineer': {'field': 'current_role', 'value': 'Aerospace Engineer'},
    'automotive engineer': {'field': 'current_role', 'value': 'Automotive Engineer'},
    'robotics engineer': {'field': 'current_role', 'value': 'Robotics Engineer'},
    'industrial engineer': {'field': 'current_role', 'value': 'Industrial Engineer'},
    'manufacturing engineer': {'field': 'current_role', 'value': 'Manufacturing Engineer'},
    'product design engineer': {'field': 'current_role', 'value': 'Product Design Engineer'},
    'process engineer': {'field': 'current_role', 'value': 'Process Engineer'},
    'hvac engineer': {'field': 'current_role', 'value': 'HVAC Engineer'},
    'materials engineer': {'field': 'current_role', 'value': 'Materials Engineer'},
    'materials science engineer': {'field': 'current_role', 'value': 'Materials Science Engineer'},

    # Engineering Specializations - Electrical/Electronics
    'electrical engineer': {'field': 'current_role', 'value': 'Electrical Engineer'},
    'electronics engineer': {'field': 'current_role', 'value': 'Electronics Engineer'},
    'control systems engineer': {'field': 'current_role', 'value': 'Control Systems Engineer'},
    'power systems engineer': {'field': 'current_role', 'value': 'Power Systems Engineer'},
    'embedded systems engineer': {'field': 'current_role', 'value': 'Embedded Systems Engineer'},
    'instrumentation engineer': {'field': 'current_role', 'value': 'Instrumentation Engineer'},
    'energy systems engineer': {'field': 'current_role', 'value': 'Energy Systems Engineer'},

    # Engineering Specializations - Civil/Structural
    'civil engineer': {'field': 'current_role', 'value': 'Civil Engineer'},
    'structural engineer': {'field': 'current_role', 'value': 'Structural Engineer'},
    'geotechnical engineer': {'field': 'current_role', 'value': 'Geotechnical Engineer'},
    'construction engineer': {'field': 'current_role', 'value': 'Construction Engineer'},
    'water resources engineer': {'field': 'current_role', 'value': 'Water Resources Engineer'},
    'environmental engineer': {'field': 'current_role', 'value': 'Environmental Engineer'},

    # Engineering Specializations - Chemical/Biomedical/Specialized
    'chemical engineer': {'field': 'current_role', 'value': 'Chemical Engineer'},
    'biomedical engineer': {'field': 'current_role', 'value': 'Biomedical Engineer'},
    'marine engineer': {'field': 'current_role', 'value': 'Marine Engineer'},
    'aerospace propulsion engineer': {'field': 'current_role', 'value': 'Aerospace Propulsion Engineer'},
    'control engineer': {'field': 'current_role', 'value': 'Control Engineer'},
    'reliability engineer': {'field': 'current_role', 'value': 'Reliability Engineer'},
    'test engineer': {'field': 'current_role', 'value': 'Test Engineer'},
    'qa engineer': {'field': 'current_role', 'value': 'QA Engineer'},
    'automation engineer': {'field': 'current_role', 'value': 'Automation Engineer'},
    'simulation engineer': {'field': 'current_role', 'value': 'Simulation Engineer'},
    'computer programmer': {'field': 'current_role', 'value': 'Computer Programmer'},
    'educational coordinator': {'field': 'current_role', 'value': 'Educational Coordinator'},
    'police officer': {'field': 'current_role', 'value': 'Police Officer'},
    'army soldier': {'field': 'current_role', 'value': 'Army Soldier'},
    'air traffic controller': {'field': 'current_role', 'value': 'Air Traffic Controller'},

    # Data
    'data analytics': {'field': 'target_industry', 'value': 'Data Analytics'},
    'data science': {'field': 'target_industry', 'value': 'Data Science'},
    'data scientist': {'field': 'current_role', 'value': 'Data Scientist'},
    'data scientists': {'field': 'current_role', 'value': 'Data Scientist'},
    'big data': {'field': 'target_industry', 'value': 'Big Data'},

    # Renewable Energy
    'renewable energy': {'field': 'target_industry', 'value': 'Renewable Energy'},
    'clean energy': {'field': 'target_industry', 'value': 'Clean Energy'},
    'solar energy': {'field': 'target_industry', 'value': 'Solar Energy'},
    'wind energy': {'field': 'target_industry', 'value': 'Wind Energy'},
    'energy sector': {'field': 'target_industry', 'value': 'Energy Technology'},

    # IoT variations
    'industrial iot': {'field': 'target_industry', 'value': 'Industrial Internet of Things'},

    # Law & Legal
    'corporate law': {'field': 'target_industry', 'value': 'Corporate Law'},
    'intellectual property': {'field': 'target_industry', 'value': 'Intellectual Property Law'},
    'ip law': {'field': 'target_industry', 'value': 'Intellectual Property Law'},
    'legal services': {'field': 'target_industry', 'value': 'Legal Services'},
    'legal tech': {'field': 'target_industry', 'value': 'Legal Technology'},
    'compliance law': {'field': 'target_industry', 'value': 'Compliance Law'},
    'tax law': {'field': 'target_industry', 'value': 'Tax Law'},

    # Finance & Banking
    'investment banking': {'field': 'target_industry', 'value': 'Investment Banking'},
    'asset management': {'field': 'target_industry', 'value': 'Asset Management'},
    'wealth management': {'field': 'target_industry', 'value': 'Wealth Management'},
    'hedge fund': {'field': 'target_industry', 'value': 'Hedge Fund'},
    'private banking': {'field': 'target_industry', 'value': 'Private Banking'},
    'retail banking': {'field': 'target_industry', 'value': 'Retail Banking'},
    'commercial banking': {'field': 'target_industry', 'value': 'Commercial Banking'},
    'financial services': {'field': 'target_industry', 'value': 'Financial Services'},
    'financial planning': {'field': 'target_industry', 'value': 'Financial Planning'},

    # Marketing & Content
    'content creation': {'field': 'target_industry', 'value': 'Content Creation'},
    'social media': {'field': 'target_industry', 'value': 'Social Media'},
    'digital marketing': {'field': 'target_industry', 'value': 'Digital Marketing'},
    'performance marketing': {'field': 'target_industry', 'value': 'Performance Marketing'},
    'influencer marketing': {'field': 'target_industry', 'value': 'Influencer Marketing'},
    'content marketing': {'field': 'target_industry', 'value': 'Content Marketing'},
    'brand marketing': {'field': 'target_industry', 'value': 'Brand Marketing'},
    'growth marketing': {'field': 'target_industry', 'value': 'Growth Marketing'},

    # Education & Training
    'higher education': {'field': 'target_industry', 'value': 'Higher Education'},
    'online learning': {'field': 'target_industry', 'value': 'Online Learning'},
    'e-learning': {'field': 'target_industry', 'value': 'E-Learning'},
    'corporate training': {'field': 'target_industry', 'value': 'Corporate Training'},
    'educational technology': {'field': 'target_industry', 'value': 'Educational Technology'},
    'vocational training': {'field': 'target_industry', 'value': 'Vocational Training'},

    # Design & Creative
    'design thinking': {'field': 'target_industry', 'value': 'Design Thinking'},
    'design excellence': {'field': 'target_industry', 'value': 'Design Excellence'},
    'user-centered design': {'field': 'target_industry', 'value': 'User-Centered Design'},
    'design research': {'field': 'target_industry', 'value': 'Design Research'},
    'prototyping': {'field': 'target_industry', 'value': 'Prototyping'},

    # Core Design Industries
    'product design': {'field': 'target_industry', 'value': 'Product Design'},
    'industrial design': {'field': 'target_industry', 'value': 'Industrial Design'},
    'graphic design': {'field': 'target_industry', 'value': 'Graphic Design'},
    'web design': {'field': 'target_industry', 'value': 'Web Design'},
    'ui/ux design': {'field': 'target_industry', 'value': 'UI/UX Design'},
    'interior design': {'field': 'target_industry', 'value': 'Interior Design'},
    'fashion design': {'field': 'target_industry', 'value': 'Fashion Design'},
    'game design': {'field': 'target_industry', 'value': 'Game Design'},
    'service design': {'field': 'target_industry', 'value': 'Service Design'},
    'creative services': {'field': 'target_industry', 'value': 'Creative Services'},
    'advertising design': {'field': 'target_industry', 'value': 'Advertising Design'},
    'brand design': {'field': 'target_industry', 'value': 'Brand Design'},

    # Architecture & Planning
    'architecture': {'field': 'target_industry', 'value': 'Architecture'},
    'landscape architecture': {'field': 'target_industry', 'value': 'Landscape Architecture'},
    'urban planning': {'field': 'target_industry', 'value': 'Urban Planning'},
    'architectural design': {'field': 'target_industry', 'value': 'Architectural Design'},

    # Design + Technology combinations
    'design technology': {'field': 'target_industry', 'value': 'Design Technology'},
    'design engineering': {'field': 'target_industry', 'value': 'Design Engineering'},
    'design consulting': {'field': 'target_industry', 'value': 'Design Consulting'},

    # ESG / Sustainability / Social Impact
    'environmental social governance': {'field': 'target_industry', 'value': 'Environmental, Social & Governance'},
    'sustainable business': {'field': 'target_industry', 'value': 'Sustainable Business'},
    'green tech': {'field': 'target_industry', 'value': 'Green Technology'},
    'social impact': {'field': 'target_industry', 'value': 'Social Impact'},
    'social enterprise': {'field': 'target_industry', 'value': 'Social Enterprise'},
    'ethical business': {'field': 'target_industry', 'value': 'Ethical Business'},
    'corporate social responsibility': {'field': 'target_industry', 'value': 'Corporate Social Responsibility'},
    'climate action': {'field': 'target_industry', 'value': 'Climate Action'},
    'diversity equity inclusion': {'field': 'target_industry', 'value': 'Diversity, Equity & Inclusion'},
    'impact investing': {'field': 'target_industry', 'value': 'Impact Investing'},
    'social finance': {'field': 'target_industry', 'value': 'Social Finance'},
    'not-for-profit': {'field': 'target_company_type', 'value': 'Not-for-Profit'},
    'non-governmental organization': {'field': 'target_company_type', 'value': 'Non-Governmental Organization'},

    # Healthcare
    'mental health': {'field': 'target_industry', 'value': 'Mental Health'},
    'digital health': {'field': 'target_industry', 'value': 'Digital Health'},
    'healthcare services': {'field': 'target_industry', 'value': 'Healthcare Services'},
    'medical devices': {'field': 'target_industry', 'value': 'Medical Devices'},
    'pharmaceutical': {'field': 'target_industry', 'value': 'Pharmaceutical'},
    'clinical research': {'field': 'target_industry', 'value': 'Clinical Research'},

    # Real Estate & Construction
    'real estate': {'field': 'target_industry', 'value': 'Real Estate'},
    'commercial real estate': {'field': 'target_industry', 'value': 'Commercial Real Estate'},
    'property development': {'field': 'target_industry', 'value': 'Property Development'},
    'construction management': {'field': 'target_industry', 'value': 'Construction Management'},

    # Manufacturing & Industrial
    'advanced manufacturing': {'field': 'target_industry', 'value': 'Advanced Manufacturing'},
    'industrial automation': {'field': 'target_industry', 'value': 'Industrial Automation'},
    'process engineering': {'field': 'target_industry', 'value': 'Process Engineering'},

    # Experience Level Phrases
    'entry level': {'field': 'years_experience', 'value': '0-2'},
    'junior level': {'field': 'years_experience', 'value': '0-2'},
    'mid level': {'field': 'years_experience', 'value': '3-5'},
    'senior level': {'field': 'years_experience', 'value': '6+'},
    'graduate program': {'field': 'years_experience', 'value': '0'},
    'fresh graduate': {'field': 'years_experience', 'value': '0'},
    'fresh grad': {'field': 'years_experience', 'value': '0'},
    'internship': {'field': 'years_experience', 'value': '0'},

    # Work Arrangements
    'remote work': {'field': 'work_arrangement', 'value': 'remote'},
    'hybrid work': {'field': 'work_arrangement', 'value': 'hybrid'},
    'work from home': {'field': 'work_arrangement', 'value': 'remote'},
    'flexible work': {'field': 'work_arrangement', 'value': 'flexible'},

    # Other multi-word
    'cyber security': {'field': 'target_industry', 'value': 'Cybersecurity'},
    'venture capital': {'field': 'target_industry', 'value': 'Venture Capital'},
    'private equity': {'field': 'target_industry', 'value': 'Private Equity'},

    # NGO variations
    'non governmental organization': {'field': 'target_company_type', 'value': 'Non-Governmental Organization'},
}


# ============================================
# LEGACY KNOWN_ACRONYMS - Single-word terms
# ============================================
KNOWN_ACRONYMS = {
    # Industries / Tech Domains
    'bess': {'field': 'target_industry', 'value': 'Battery Energy Storage Systems'},
    'ev': {'field': 'target_industry', 'value': 'Electric Vehicles'},
    'evs': {'field': 'target_industry', 'value': 'Electric Vehicles'},
    'evse': {'field': 'target_industry', 'value': 'Electric Vehicle Supply Equipment'},
    'ai': {'field': 'target_industry', 'value': 'Artificial Intelligence'},
    'ml': {'field': 'target_industry', 'value': 'Machine Learning'},
    'dl': {'field': 'target_industry', 'value': 'Deep Learning'},
    'iot': {'field': 'target_industry', 'value': 'Internet of Things'},
    'iiot': {'field': 'target_industry', 'value': 'Industrial Internet of Things'},
    'fintech': {'field': 'target_industry', 'value': 'Financial Technology'},
    'insurtech': {'field': 'target_industry', 'value': 'Insurance Technology'},
    'regtech': {'field': 'target_industry', 'value': 'Regulatory Technology'},
    'healthtech': {'field': 'target_industry', 'value': 'Health Technology'},
    'medtech': {'field': 'target_industry', 'value': 'Medical Technology'},
    'biotech': {'field': 'target_industry', 'value': 'Biotechnology'},
    'agritech': {'field': 'target_industry', 'value': 'Agricultural Technology'},
    'foodtech': {'field': 'target_industry', 'value': 'Food Technology'},
    'edtech': {'field': 'target_industry', 'value': 'Education Technology'},
    'proptech': {'field': 'target_industry', 'value': 'Property Technology'},
    'govtech': {'field': 'target_industry', 'value': 'Government Technology'},
    'cybersecurity': {'field': 'target_industry', 'value': 'Cybersecurity'},
    'martech': {'field': 'target_industry', 'value': 'Marketing Technology'},
    'adtech': {'field': 'target_industry', 'value': 'Advertising Technology'},
    'hrtech': {'field': 'target_industry', 'value': 'Human Resources Technology'},
    'logtech': {'field': 'target_industry', 'value': 'Logistics Technology'},
    'cleantech': {'field': 'target_industry', 'value': 'Clean Technology'},
    'greentech': {'field': 'target_industry', 'value': 'Green Technology'},
    'aerospace': {'field': 'target_industry', 'value': 'Aerospace'},
    'energytech': {'field': 'target_industry', 'value': 'Energy Technology'},
    'mobilitytech': {'field': 'target_industry', 'value': 'Mobility Technology'},
    'autotech': {'field': 'target_industry', 'value': 'Automotive Technology'},
    'web3': {'field': 'target_industry', 'value': 'Web3 / Decentralized Web'},
    'defi': {'field': 'target_industry', 'value': 'Decentralized Finance'},
    'blockchain': {'field': 'target_industry', 'value': 'Blockchain'},
    'crypto': {'field': 'target_industry', 'value': 'Cryptocurrency'},
    'nft': {'field': 'target_industry', 'value': 'Non-Fungible Token'},
    'ar': {'field': 'target_industry', 'value': 'Augmented Reality'},
    'vr': {'field': 'target_industry', 'value': 'Virtual Reality'},
    'xr': {'field': 'target_industry', 'value': 'Extended Reality'},

    # Business Models / Sectors
    'b2b': {'field': 'target_company_type', 'value': 'Business-to-Business'},
    'b2c': {'field': 'target_company_type', 'value': 'Business-to-Consumer'},
    'b2g': {'field': 'target_company_type', 'value': 'Business-to-Government'},
    'cpg': {'field': 'target_industry', 'value': 'Consumer Packaged Goods'},
    'fmcg': {'field': 'target_industry', 'value': 'Fast-Moving Consumer Goods'},
    'saas': {'field': 'target_company_type', 'value': 'Software as a Service'},
    'paas': {'field': 'target_industry', 'value': 'Platform as a Service'},
    'iaas': {'field': 'target_industry', 'value': 'Infrastructure as a Service'},
    'dbaas': {'field': 'target_industry', 'value': 'Database as a Service'},
    'xaas': {'field': 'target_industry', 'value': 'Anything as a Service'},
    'crm': {'field': 'target_industry', 'value': 'Customer Relationship Management'},
    'scm': {'field': 'target_industry', 'value': 'Supply Chain Management'},
    'cybersec': {'field': 'target_industry', 'value': 'Cybersecurity'},
    'infosec': {'field': 'target_industry', 'value': 'Information Security'},
    'ot': {'field': 'target_industry', 'value': 'Operational Technology'},

    # ESG / Sustainability
    'esg': {'field': 'target_industry', 'value': 'Environmental, Social & Governance'},
    'csr': {'field': 'target_industry', 'value': 'Corporate Social Responsibility'},
    'dei': {'field': 'target_industry', 'value': 'Diversity, Equity & Inclusion'},
    'sustainability': {'field': 'target_industry', 'value': 'Sustainability'},
    'nonprofit': {'field': 'target_company_type', 'value': 'Non-Profit Organization'},

    # Finance / Markets
    'vc': {'field': 'target_industry', 'value': 'Venture Capital'},
    'pe': {'field': 'target_industry', 'value': 'Private Equity'},
    'hft': {'field': 'target_industry', 'value': 'High-Frequency Trading'},
    'fx': {'field': 'target_industry', 'value': 'Foreign Exchange'},
    'ins': {'field': 'target_industry', 'value': 'Insurance'},

    # C-Suite Roles
    'ceo': {'field': 'target_role', 'value': 'Chief Executive Officer'},
    'cto': {'field': 'target_role', 'value': 'Chief Technology Officer'},
    'cfo': {'field': 'target_role', 'value': 'Chief Financial Officer'},
    'coo': {'field': 'target_role', 'value': 'Chief Operating Officer'},
    'cpo': {'field': 'target_role', 'value': 'Chief Product Officer'},
    'cmo': {'field': 'target_role', 'value': 'Chief Marketing Officer'},
    'cio': {'field': 'target_role', 'value': 'Chief Information Officer'},
    'chro': {'field': 'target_role', 'value': 'Chief Human Resources Officer'},
    'cso': {'field': 'target_role', 'value': 'Chief Security Officer'},
    'vp': {'field': 'current_role', 'value': 'Vice President'},
    'svp': {'field': 'current_role', 'value': 'Senior Vice President'},
    'evp': {'field': 'current_role', 'value': 'Executive Vice President'},
    'md': {'field': 'current_role', 'value': 'Managing Director'},
    'gm': {'field': 'current_role', 'value': 'General Manager'},
    'dir': {'field': 'current_role', 'value': 'Director'},

    # Product/Tech Roles
    'pm': {'field': 'current_role', 'value': 'Product Manager'},
    'po': {'field': 'current_role', 'value': 'Product Owner'},
    'pmc': {'field': 'current_role', 'value': 'Program Manager'},
    'sre': {'field': 'current_role', 'value': 'Site Reliability Engineer'},
    'swe': {'field': 'current_role', 'value': 'Software Engineer'},
    'devops': {'field': 'current_role', 'value': 'DevOps Engineer'},
    'mle': {'field': 'current_role', 'value': 'Machine Learning Engineer'},
    'de': {'field': 'current_role', 'value': 'Data Engineer'},
    'ds': {'field': 'current_role', 'value': 'Data Scientist'},
    'da': {'field': 'current_role', 'value': 'Data Analyst'},
    'ux': {'field': 'current_role', 'value': 'User Experience Designer'},
    'ui': {'field': 'current_role', 'value': 'User Interface Designer'},
    'qa': {'field': 'current_role', 'value': 'Quality Assurance'},

    # Sales/Marketing Roles
    'pmr': {'field': 'current_role', 'value': 'Product Marketing'},
    'bd': {'field': 'current_role', 'value': 'Business Development'},
    'bdm': {'field': 'current_role', 'value': 'Business Development Manager'},
    'sdr': {'field': 'current_role', 'value': 'Sales Development Representative'},
    'ae': {'field': 'current_role', 'value': 'Account Executive'},
    'csm': {'field': 'current_role', 'value': 'Customer Success Manager'},
    'hrbp': {'field': 'current_role', 'value': 'HR Business Partner'},

    # Professional Roles (Single Words)
    'doctor': {'field': 'current_role', 'value': 'Doctor'},
    'doctors': {'field': 'current_role', 'value': 'Doctor'},
    'nurse': {'field': 'current_role', 'value': 'Nurse'},
    'nurses': {'field': 'current_role', 'value': 'Nurse'},
    'pharmacist': {'field': 'current_role', 'value': 'Pharmacist'},
    'pharmacists': {'field': 'current_role', 'value': 'Pharmacist'},
    'therapist': {'field': 'current_role', 'value': 'Therapist'},
    'therapists': {'field': 'current_role', 'value': 'Therapist'},
    'engineer': {'field': 'current_role', 'value': 'Engineer'},
    'engineers': {'field': 'current_role', 'value': 'Engineer'},
    'scientist': {'field': 'current_role', 'value': 'Scientist'},
    'scientists': {'field': 'current_role', 'value': 'Scientist'},
    'accountant': {'field': 'current_role', 'value': 'Accountant'},
    'accountants': {'field': 'current_role', 'value': 'Accountant'},
    'designer': {'field': 'current_role', 'value': 'Designer'},
    'designers': {'field': 'current_role', 'value': 'Designer'},
    'consultant': {'field': 'current_role', 'value': 'Consultant'},
    'consultants': {'field': 'current_role', 'value': 'Consultant'},
    'analyst': {'field': 'current_role', 'value': 'Analyst'},
    'analysts': {'field': 'current_role', 'value': 'Analyst'},
    'developer': {'field': 'current_role', 'value': 'Developer'},
    'developers': {'field': 'current_role', 'value': 'Developer'},
    'programmer': {'field': 'current_role', 'value': 'Programmer'},
    'programmers': {'field': 'current_role', 'value': 'Programmer'},
    'lawyer': {'field': 'current_role', 'value': 'Lawyer'},
    'lawyers': {'field': 'current_role', 'value': 'Lawyer'},
    'teacher': {'field': 'current_role', 'value': 'Teacher'},
    'teachers': {'field': 'current_role', 'value': 'Teacher'},
    'manager': {'field': 'current_role', 'value': 'Manager'},
    'managers': {'field': 'current_role', 'value': 'Manager'},

    # Degrees / Education
    'ba': {'field': 'education', 'value': 'Bachelor of Arts'},
    'bsc': {'field': 'education', 'value': 'Bachelor of Science'},
    'bs': {'field': 'education', 'value': 'Bachelor of Science'},
    'bba': {'field': 'education', 'value': 'Bachelor of Business Administration'},
    'beng': {'field': 'education', 'value': 'Bachelor of Engineering'},
    'mba': {'field': 'education', 'value': 'Master of Business Administration'},
    'msc': {'field': 'education', 'value': 'Master of Science'},
    'ms': {'field': 'education', 'value': 'Master of Science'},
    'ma': {'field': 'education', 'value': 'Master of Arts'},
    'meng': {'field': 'education', 'value': 'Master of Engineering'},
    'mphil': {'field': 'education', 'value': 'Master of Philosophy'},
    'phd': {'field': 'education', 'value': 'Doctor of Philosophy'},
    'edd': {'field': 'education', 'value': 'Doctor of Education'},
    'jd': {'field': 'education', 'value': 'Juris Doctor'},
    'llm': {'field': 'education', 'value': 'Master of Laws'},
    'llb': {'field': 'education', 'value': 'Bachelor of Laws'},

    # Org Types
    'ngo': {'field': 'target_company_type', 'value': 'Non-Governmental Organization'},
    'ngos': {'field': 'target_company_type', 'value': 'Non-Governmental Organization'},
    'npo': {'field': 'target_company_type', 'value': 'Not-for-Profit Organization'},
    'npos': {'field': 'target_company_type', 'value': 'Not-for-Profit Organization'},
    'sme': {'field': 'target_company_type', 'value': 'Small and Medium-sized Enterprise'},
    'smb': {'field': 'target_company_type', 'value': 'Small and Medium Business'},
    'rnd': {'field': 'target_industry', 'value': 'Research & Development'},

    # Work Arrangements
    'wfh': {'field': 'work_arrangement', 'value': 'remote'},
    'wfo': {'field': 'work_arrangement', 'value': 'onsite'},
    'remote': {'field': 'work_arrangement', 'value': 'remote'},
    'onsite': {'field': 'work_arrangement', 'value': 'onsite'},
    'hybrid': {'field': 'work_arrangement', 'value': 'hybrid'},
    'flexible': {'field': 'work_arrangement', 'value': 'flexible'},
}


# ============================================
# DETECTION FUNCTIONS
# ============================================

def detect_terms_with_ontology(message: str) -> Dict[str, str]:
    """
    Detect industry/profession/education terms using OntologyService.

    This function replaces the iteration over KNOWN_PHRASES/KNOWN_ACRONYMS
    for main ontology types. It provides:
    - Context-aware field mapping (e.g., "I work in fintech" → current_industry)
    - Full ontology coverage (industries, cross_sector_themes, abbreviations)
    - Negative context filtering to prevent false positives

    Returns dict of {field_name: canonical_value} for detected terms.
    """
    if not ONTOLOGY_SERVICE_AVAILABLE:
        logger.debug("OntologyService not available, returning empty dict")
        return {}

    try:
        cache = get_ontology_cache()
    except RuntimeError:
        logger.debug("OntologyService not initialized yet")
        return {}

    extracted: Dict[str, str] = {}
    message_lower = message.lower()

    # Use consolidated negative context patterns (Phase 4 Hardening)
    def is_in_negative_context(term: str, start_pos: int, end_pos: int) -> bool:
        """Check if detected term is in a negative context"""
        window_start = max(0, start_pos - 30)
        window_end = min(len(message_lower), end_pos + 10)
        context_window = message_lower[window_start:window_end]

        for pattern in NEGATIVE_CONTEXT_PATTERNS:
            matches = re.finditer(pattern, context_window)
            for match in matches:
                captured = match.group(1).lower() if match.lastindex else ""
                if term.lower() in captured or captured in term.lower():
                    return True
        return False

    # Detect terms using OntologyService
    detected_terms = cache.detect_terms_in_message(
        message,
        detect_types=['industry', 'profession', 'education']
    )

    for detected in detected_terms:
        # Reject tokens shorter than 3 chars (e.g. "me" → "Mechanical Engineer")
        if len(detected.term) < 3:
            logger.debug(f"Skipping '{detected.term}' - token too short (<3 chars)")
            continue

        # Skip if in negative context
        if is_in_negative_context(detected.term, detected.position[0], detected.position[1]):
            logger.debug(f"Skipping '{detected.term}' - negative context detected")
            continue

        # Map to state field
        field_name = detected.state_field.value

        # Skip preference terms that are NOT industries
        if field_name == "target_industry" and any(
            excl in message_lower for excl in NOT_AN_INDUSTRY
            if detected.term.lower() in excl or excl in detected.term.lower()
        ):
            logger.info(f"⛔ Skipping '{detected.term}' → NOT an industry (preference term)")
            continue

        # Only set if not already set (first match wins for each field)
        if field_name not in extracted:
            extracted[field_name] = detected.canonical
            # TEMP: _raw_*_token is used only for LLM hinting.
            # Remove once hinting reads from raw_extractions directly.
            extracted[f'_raw_{field_name}_token'] = detected.term
            logger.info(
                f"✅ Ontology detected: '{detected.term}' → {field_name}: '{detected.canonical}' "
                f"(confidence: {detected.confidence:.2f}, method: {detected.match_method})"
            )

    return extracted


def detect_raw_extractions(message: str) -> List[Dict[str, Any]]:
    """
    Detect raw ontology terms WITHOUT normalizing them.

    CLEAN SEPARATION ARCHITECTURE:
    This function is for the new clean extraction architecture where:
    - EXTRACTION outputs RAW terms (this function)
    - NORMALIZATION converts to canonical forms (normalize_fields node)

    Returns:
        List of raw extraction dicts with:
        - term: Exactly as user wrote it (NOT canonical)
        - type_hint: "industry", "profession", "education"
        - field_hint: "current", "target", "general"
        - position: (start, end) tuple
        - detection_method: "ontology_match"
        - confidence: float 0.0-1.0
    """
    if not ONTOLOGY_SERVICE_AVAILABLE:
        logger.debug("OntologyService not available for raw extraction")
        return []

    try:
        cache = get_ontology_cache()
    except RuntimeError:
        logger.debug("OntologyService not initialized for raw extraction")
        return []

    message_lower = message.lower()

    # Use consolidated negative context patterns (Phase 4 Hardening)
    def is_in_negative_context(term: str, start_pos: int, end_pos: int) -> bool:
        """Check if detected term is in a negative context"""
        window_start = max(0, start_pos - 30)
        window_end = min(len(message_lower), end_pos + 10)
        context_window = message_lower[window_start:window_end]

        for pattern in NEGATIVE_CONTEXT_PATTERNS:
            matches = re.finditer(pattern, context_window)
            for match in matches:
                captured = match.group(1).lower() if match.lastindex else ""
                if term.lower() in captured or captured in term.lower():
                    return True
        return False

    # Use detect_raw_terms_in_message method
    raw_terms = cache.detect_raw_terms_in_message(
        message,
        detect_types=['industry', 'profession', 'education']
    )

    # Filter and convert to dicts
    raw_extractions: List[Dict[str, Any]] = []
    for raw in raw_terms:
        # Reject tokens shorter than 3 chars (e.g. "me" → "Mechanical Engineer")
        if len(raw.term) < 3:
            logger.debug(f"Skipping raw term '{raw.term}' - token too short (<3 chars)")
            continue

        if is_in_negative_context(raw.term, raw.position[0], raw.position[1]):
            logger.debug(f"Skipping raw term '{raw.term}' - negative context detected")
            continue

        # Skip preference terms that are NOT industries
        if raw.type_hint == "industry" and any(
            excl in message_lower for excl in NOT_AN_INDUSTRY
            if raw.term.lower() in excl or excl in raw.term.lower()
        ):
            logger.info(f"⛔ Skipping raw '{raw.term}' → NOT an industry (preference term)")
            continue

        raw_extractions.append({
            'term': raw.term,
            'type_hint': raw.type_hint,
            'field_hint': raw.field_hint,
            'position': raw.position,
            'detection_method': raw.detection_method,
            'confidence': raw.confidence
        })

        logger.info(
            f"📝 RAW extraction: '{raw.term}' (type: {raw.type_hint}, "
            f"field: {raw.field_hint}, confidence: {raw.confidence:.2f})"
        )

    # Also check SPECIALIZED_TERMS
    for term, mapping in sorted(SPECIALIZED_TERMS.items(), key=lambda x: -len(x[0])):
        if ' ' in term:
            pattern = re.escape(term)
        else:
            pattern = rf'\b{re.escape(term)}\b'

        match = re.search(pattern, message_lower)
        if match:
            start, end = match.start(), match.end()
            if is_in_negative_context(term, start, end):
                continue

            raw_extractions.append({
                'term': match.group(),
                'type_hint': 'specialized',
                'field_hint': mapping['field'],
                'position': (start, end),
                'detection_method': 'specialized_terms',
                'confidence': 0.95,
                '_specialized_value': mapping['value']
            })

            logger.info(f"📝 RAW specialized term: '{match.group()}' → {mapping['field']}")

    logger.debug(
        f"Raw extraction complete: {len(raw_extractions)} terms found "
        f"(no normalization - that's next node's job)"
    )
    return raw_extractions


def detect_known_acronyms(message: str) -> Dict[str, str]:
    """
    Detect known acronyms AND multi-word phrases.

    ARCHITECTURE (2024-11-29):
    This function now uses a layered detection approach:
    1. PRIMARY: OntologyService detection (industry/profession/education)
       - Uses context-aware field mapping
       - Full ontology coverage with synonyms
    2. FALLBACK: SPECIALIZED_TERMS (company types, work arrangements)
       - For terms not in main ontologies
    3. LEGACY: KNOWN_PHRASES/KNOWN_ACRONYMS (for backwards compatibility only)
       - Will be removed once migration is complete

    Enhanced with negative context detection to prevent false positives.
    """
    message_lower = message.lower()
    extracted = {}

    # ========================================
    # STEP 1: Use OntologyService for primary detection
    # ========================================
    ontology_extracted = detect_terms_with_ontology(message)
    extracted.update(ontology_extracted)

    logger.debug(f"Ontology detection found {len(ontology_extracted)} terms: {list(ontology_extracted.keys())}")

    # ========================================
    # STEP 2: Check SPECIALIZED_TERMS
    # Phase 1 Hardening (V6 fix): Ensure case-insensitive matching
    # ========================================
    for term, mapping in sorted(SPECIALIZED_TERMS.items(), key=lambda x: -len(x[0])):
        # Ensure term is lowercase for pattern matching (defensive)
        term_lower = term.lower()
        if ' ' in term_lower:
            pattern = re.escape(term_lower)
        else:
            pattern = rf'\b{re.escape(term_lower)}\b'

        if re.search(pattern, message_lower):
            field = mapping['field']
            value = mapping['value']

            if field not in extracted:
                extracted[field] = value
                logger.info(f"✅ Specialized term detected: '{term}' → {field}: '{value}'")

    # ========================================
    # STEP 3: LEGACY - KNOWN_PHRASES/KNOWN_ACRONYMS fallback
    # ========================================

    # LEGACY negative context patterns - INTENTIONALLY SEPARATE from NEGATIVE_CONTEXT_PATTERNS
    # These detect NON-CAREER-SEEKING mentions (e.g., "need to see a doctor", "engineer at heart")
    # whereas NEGATIVE_CONTEXT_PATTERNS detects EXCLUSIONS (e.g., "except fintech", "not London")
    # DO NOT MERGE - different semantic purposes
    negative_patterns = [
        r'\bnot\s+(\w+)',
        r'(\w+)\s+not\b',
        r'\bno\s+(\w+)',
        r"isn't\s+(\w+)",
        r'\bnot\s+\w+\s+for\s+(\w+)',
        r'\bnot\s+\w+\s+(\w+)',
        r'\bnot\s+interested\s+in\s+(\w+)',
        r'\bno\s+experience\s+with\s+(\w+)',
        r'\bnot\s+related\s+to\s+(\w+)',
        r'\ban?\s+(\w+)\s+at\s+heart',
        r'(\w+)\s+at\s+heart',
        r'\bsoul\s+of\s+an?\s+(\w+)',
        r'\bhas\s+the\s+soul\s+of\s+an?\s+(\w+)',
        r'\bthinks?\s+like\s+an?\s+(\w+)',
        r'\ban?\s+natural\s+(\w+)',
        r'\bnatural\s+(\w+)',
        r'\bdream\s+of\s+being\s+an?\s+(\w+)',
        r'\bpassionate\s+about\s+being\s+an?\s+(\w+)',
        r'\bwannabe\s+(\w+)',
        r'\bneed\s+to\s+see\s+an?\s+(\w+)',
        r'\bneed\s+(\w+)\s+appointment',
        r'\bwant\s+an?\s+(\w+)\s+appointment',
        r'\bsee\s+an?\s+(\w+)\s+(today|tomorrow|soon|urgently)',
        r'\bcall\s+an?\s+(\w+)\s+(today|now|asap)',
        r'\bfind\s+an?\s+(\w+)\s+near\s+me',
        r'\bbook\s+an?\s+(\w+)\s+appointment',
        r'\bmy\s+(\w+)\s+said',
        r'\bthe\s+(\w+)\s+(said|told|mentioned)',
    ]

    def has_negative_context(term: str) -> bool:
        """Check if term appears in negative context"""
        for pattern in negative_patterns:
            matches = re.finditer(pattern, message_lower)
            for match in matches:
                if match.group(1).lower() == term.lower():
                    return True
        return False

    # LEGACY Step 3a: Check multi-word phrases
    # Phase 1 Hardening (V6 fix): Ensure case-insensitive matching
    for phrase, mapping in sorted(KNOWN_PHRASES.items(), key=lambda x: -len(x[0])):
        phrase_lower = phrase.lower()  # Defensive: ensure lowercase
        if phrase_lower in message_lower:
            if has_negative_context(phrase_lower):
                continue

            field = mapping['field']
            value = mapping['value']

            if field not in extracted:
                extracted[field] = value
                logger.info(f"✅ Legacy phrase detected: '{phrase}' → {field}: '{value}'")

    # LEGACY Step 3b: Check single-word acronyms with transition detection
    transition_patterns = [
        r'looking for', r'seeking', r'interested in', r'transitioning to', r'moving to',
        r'opportunities in', r'switching to', r'pivot to', r'career change to'
    ]

    has_transition_language = any(re.search(pattern, message_lower) for pattern in transition_patterns)

    # LEGACY Step 3b loop
    # Phase 1 Hardening (V6 fix): Ensure case-insensitive matching throughout
    for acronym, mapping in KNOWN_ACRONYMS.items():
        acronym_lower = acronym.lower()  # Defensive: ensure lowercase
        if has_negative_context(acronym_lower):
            continue

        regular_pattern = rf'\b{acronym_lower}\b'
        separated_pattern = r'\b' + r'\.?\s*'.join(acronym.upper()) + r'\.?\b'
        char_dot_pattern = r'\b' + r'\.?'.join(list(acronym.upper())) + r'\.?\b'

        if (re.search(regular_pattern, message_lower) or
            re.search(separated_pattern, message_lower, re.IGNORECASE) or
            re.search(char_dot_pattern, message_lower, re.IGNORECASE)):
            field = mapping['field']
            value = mapping['value']

            if field not in extracted:
                extracted[field] = value
                logger.info(f"✅ Legacy acronym detected: '{acronym}' → {field}: '{value}'")
            elif has_transition_language and field == 'target_industry':
                acronym_position = message_lower.find(acronym_lower)
                transition_position = min([message_lower.find(pattern) for pattern in transition_patterns if pattern in message_lower])

                if acronym_position > transition_position:
                    extracted[field] = value
                    logger.info(f"✅ Pre-detected transition target: '{acronym}' → {field}: '{value}' (overriding previous)")

    return extracted


def detect_career_transition(message: str) -> Dict[str, str]:
    """
    Detect career transition patterns and extract current_role and target_role.
    Patterns: "transition from X to Y", "switch from X to Y", "move from X to Y", etc.

    Returns dict with 'current_role' and 'target_role' if transition detected.
    """
    message_lower = message.lower()
    extracted = {}

    # Career transition patterns - capture "from X to Y" structures
    transition_patterns = [
        r'(?:transitioning|switching|moving|pivoting)\s+from\s+([a-zA-Z\s]+?)\s+to\s+([a-zA-Z\s]+?)(?:\s*[,.]|\s+(?:and|what|which|where|how|companies|opportunities)|$)',
        r'(?:transition|switch|move|pivot|change|shifting)\s+from\s+([a-zA-Z\s]+?)\s+to\s+([a-zA-Z\s]+?)(?:\s*[,.]|\s+(?:and|what|which|where|how|companies|opportunities)|$)',
        r'from\s+([a-zA-Z\s]+?)\s+to\s+([a-zA-Z\s]+?)\s+(?:transition|switch|move|pivot|change)',
        r"(?:currently|i'm)\s+(?:a\s+)?([a-zA-Z\s]+?)\s*[,.]?\s*(?:want|looking|trying|hoping)\s+to\s+(?:become|be|work as|get into)\s+(?:a\s+)?([a-zA-Z\s]+?)(?:\s*[,.]|\s+(?:and|what|which)|$)",
        r"(?:i'm|i am)\s+(?:a\s+)?([a-zA-Z\s]+?)\s+(?:looking|wanting|trying|hoping)\s+to\s+(?:move|transition|switch|get)\s+(?:into|to)\s+([a-zA-Z\s]+?)(?:\s*[,.]|\s+(?:and|what|which)|$)",
        r'([a-zA-Z\s]+?)\s+(?:transitioning|switching|moving|pivoting)\s+to\s+([a-zA-Z\s]+?)(?:\s*[,.]|\s+(?:and|what|which|companies|opportunities)|$)',
        r'transition\s+from\s+([a-zA-Z\s]+?)\s+to\s+([a-zA-Z\s]+)',
        r'transitioning\s+from\s+([a-zA-Z\s]+?)\s+to\s+([a-zA-Z\s]+)',
        r'switch\s+from\s+([a-zA-Z\s]+?)\s+to\s+([a-zA-Z\s]+)',
        r'move\s+from\s+([a-zA-Z\s]+?)\s+to\s+([a-zA-Z\s]+)',
        r'pivot\s+from\s+([a-zA-Z\s]+?)\s+to\s+([a-zA-Z\s]+)',
    ]

    for pattern in transition_patterns:
        match = re.search(pattern, message_lower)
        if match:
            current = match.group(1).strip()
            target = match.group(2).strip()

            # Clean up the extracted roles
            noise_words = ['a', 'an', 'the', 'role', 'position', 'job', 'career']
            for noise in noise_words:
                current = re.sub(rf'\b{noise}\b', '', current).strip()
                target = re.sub(rf'\b{noise}\b', '', target).strip()

            # Capitalize properly
            current = ' '.join(word.capitalize() for word in current.split())
            target = ' '.join(word.capitalize() for word in target.split())

            if current and target and len(current) > 1 and len(target) > 1:
                extracted['current_role'] = current
                extracted['target_role'] = target
                logger.info(f"🔄 CAREER TRANSITION DETECTED: '{current}' → '{target}'")
                return extracted

    return extracted


__all__ = [
    # Constants
    'NOT_AN_INDUSTRY',
    'SPECIALIZED_TERMS',
    'KNOWN_PHRASES',
    'KNOWN_ACRONYMS',
    'ONTOLOGY_SERVICE_AVAILABLE',
    # Functions
    'detect_terms_with_ontology',
    'detect_raw_extractions',
    'detect_known_acronyms',
    'detect_career_transition',
]
