#!/usr/bin/env python3
"""
Add Global University Programs to Education Ontology

This script adds comprehensive university program entries from the master list
covering all major academic disciplines, regional specializations (NL, India, USA),
and emerging fields.
"""

import json
import os
from datetime import datetime

# File paths
ONTOLOGIES_DIR = "ontologies"
EDUCATION_FILE = os.path.join(ONTOLOGIES_DIR, "education.json")
EDUCATION_TO_PROFESSIONS_FILE = os.path.join(ONTOLOGIES_DIR, "education_to_professions.json")
EDUCATION_TO_INDUSTRIES_FILE = os.path.join(ONTOLOGIES_DIR, "education_to_industries.json")

# ============================================================================
# UNIVERSITY PROGRAMS DEFINITIONS
# ============================================================================

# A. Business, Management & Economics Programs
BUSINESS_PROGRAMS = {
    "business_administration": {
        "programs": [
            {"name": "Business Administration", "synonyms": ["BBA", "Bachelor of Business Administration", "business admin"], "isced_code": "0413"},
            {"name": "International Management", "synonyms": ["global management", "international business management"], "isced_code": "0413"},
            {"name": "International Business & Trade", "synonyms": ["global business", "international commerce", "global trade"], "isced_code": "0413"},
            {"name": "Business Analytics", "synonyms": ["business data analytics", "commercial analytics"], "isced_code": "0411"},
            {"name": "Entrepreneurship & Innovation", "synonyms": ["startup management", "venture creation", "new venture management"], "isced_code": "0413"},
            {"name": "Operations & Supply Chain", "synonyms": ["supply chain management", "SCM", "logistics management"], "isced_code": "0413"},
            {"name": "Strategic Management", "synonyms": ["corporate strategy", "business strategy"], "isced_code": "0413"},
            {"name": "Human Resource Management", "synonyms": ["HRM", "HR management", "people management"], "isced_code": "0413"},
            {"name": "Organizational Behavior", "synonyms": ["OB", "organizational psychology"], "isced_code": "0413"},
        ]
    },
    "finance_banking": {
        "programs": [
            {"name": "Accounting & Finance", "synonyms": ["accountancy", "financial accounting", "corporate finance"], "isced_code": "0411"},
            {"name": "Actuarial Science", "synonyms": ["actuarial studies", "insurance mathematics", "risk mathematics"], "isced_code": "0411"},
            {"name": "Banking & Financial Services", "synonyms": ["banking studies", "financial services"], "isced_code": "0411"},
        ]
    },
    "marketing_advertising": {
        "programs": [
            {"name": "Marketing Management", "synonyms": ["marketing studies", "commercial marketing"], "isced_code": "0414"},
            {"name": "Digital Marketing", "synonyms": ["online marketing", "internet marketing"], "isced_code": "0414"},
            {"name": "Advertising & PR", "synonyms": ["public relations", "marketing communications"], "isced_code": "0414"},
        ]
    },
    "specialized_business": {
        "programs": [
            {"name": "Hospitality & Tourism Management", "synonyms": ["hotel management", "tourism studies", "BHMCT"], "isced_code": "1011"},
            {"name": "Real Estate Management", "synonyms": ["property management", "real estate studies"], "isced_code": "0413"},
            {"name": "Executive MBA", "synonyms": ["EMBA", "professional MBA"], "isced_code": "0413"},
            {"name": "Agribusiness Management", "synonyms": ["agricultural business", "farm management"], "isced_code": "0413"},
            {"name": "Sports Management", "synonyms": ["sports business", "athletic administration"], "isced_code": "1014"},
            {"name": "Retail & Fashion Management", "synonyms": ["retail management", "fashion business"], "isced_code": "0413"},
            {"name": "Maritime Economics & Logistics", "synonyms": ["shipping management", "port management", "maritime business"], "isced_code": "0413"},
        ]
    }
}

# B. Social Sciences Programs
SOCIAL_SCIENCES_PROGRAMS = {
    "core_social_sciences": {
        "programs": [
            {"name": "Economics", "synonyms": ["economic studies", "economic theory"], "isced_code": "0313"},
            {"name": "Political Science", "synonyms": ["politics", "political studies", "government"], "isced_code": "0312"},
            {"name": "International Relations", "synonyms": ["IR", "international affairs", "global politics"], "isced_code": "0312"},
            {"name": "European Studies", "synonyms": ["EU studies", "European affairs"], "isced_code": "0312"},
            {"name": "Development Studies", "synonyms": ["international development", "global development"], "isced_code": "0312"},
            {"name": "Public Policy", "synonyms": ["policy studies", "public administration"], "isced_code": "0312"},
            {"name": "Sociology", "synonyms": ["social studies", "sociological studies"], "isced_code": "0312"},
            {"name": "Anthropology", "synonyms": ["cultural anthropology", "social anthropology"], "isced_code": "0312"},
        ]
    },
    "geography_urban": {
        "programs": [
            {"name": "Human Geography", "synonyms": ["social geography", "cultural geography"], "isced_code": "0314"},
            {"name": "Urban Studies", "synonyms": ["urban planning", "city planning", "urban design"], "isced_code": "0314"},
        ]
    },
    "specialized_social": {
        "programs": [
            {"name": "Social Work", "synonyms": ["social welfare", "community work"], "isced_code": "0921"},
            {"name": "Criminology", "synonyms": ["criminal justice", "crime studies"], "isced_code": "0312"},
            {"name": "Global Governance", "synonyms": ["international governance", "global institutions"], "isced_code": "0312"},
            {"name": "Gender Studies", "synonyms": ["women's studies", "feminist studies"], "isced_code": "0312"},
            {"name": "Migration Studies", "synonyms": ["refugee studies", "mobility studies"], "isced_code": "0312"},
            {"name": "Peace & Conflict Studies", "synonyms": ["conflict resolution", "peace studies"], "isced_code": "0312"},
        ]
    }
}

# C. Humanities Programs
HUMANITIES_PROGRAMS = {
    "core_humanities": {
        "programs": [
            {"name": "History", "synonyms": ["historical studies", "historiography"], "isced_code": "0221"},
            {"name": "Philosophy", "synonyms": ["philosophical studies", "ethics"], "isced_code": "0223"},
            {"name": "Literature", "synonyms": ["literary studies", "comparative literature", "English literature"], "isced_code": "029"},
            {"name": "Linguistics", "synonyms": ["language studies", "applied linguistics"], "isced_code": "027"},
            {"name": "Cultural Studies", "synonyms": ["culture studies", "intercultural studies"], "isced_code": "0221"},
            {"name": "Theology", "synonyms": ["religious studies", "divinity", "theological studies"], "isced_code": "026"},
            {"name": "Classics", "synonyms": ["classical studies", "Greek and Roman studies", "Latin studies"], "isced_code": "0221"},
        ]
    },
    "area_studies": {
        "programs": [
            {"name": "Asian Studies", "synonyms": ["East Asian studies", "South Asian studies"], "isced_code": "0221"},
            {"name": "African Studies", "synonyms": ["Africana studies"], "isced_code": "0221"},
            {"name": "Middle Eastern Studies", "synonyms": ["Near Eastern studies", "Arabic studies"], "isced_code": "0221"},
            {"name": "Latin American Studies", "synonyms": ["Hispanic studies"], "isced_code": "0221"},
        ]
    },
    "heritage_archaeology": {
        "programs": [
            {"name": "Art History", "synonyms": ["history of art", "visual culture"], "isced_code": "0221"},
            {"name": "Archaeology", "synonyms": ["archaeological studies", "prehistory"], "isced_code": "0221"},
        ]
    }
}

# D. Law Programs
LAW_PROGRAMS = {
    "core_law": {
        "programs": [
            {"name": "LLB", "synonyms": ["Bachelor of Laws", "law degree", "legal studies"], "isced_code": "042"},
            {"name": "International & European Law", "synonyms": ["EU law", "international law"], "isced_code": "042"},
            {"name": "Global Law", "synonyms": ["transnational law", "comparative law"], "isced_code": "042"},
            {"name": "Corporate Law", "synonyms": ["business law", "commercial law", "company law"], "isced_code": "042"},
            {"name": "Criminal Law", "synonyms": ["penal law", "criminal justice law"], "isced_code": "042"},
        ]
    },
    "specialized_law": {
        "programs": [
            {"name": "Intellectual Property Law", "synonyms": ["IP law", "patent law", "copyright law"], "isced_code": "042"},
            {"name": "Environmental Law", "synonyms": ["ecological law", "green law"], "isced_code": "042"},
            {"name": "Human Rights Law", "synonyms": ["civil rights law", "humanitarian law"], "isced_code": "042"},
            {"name": "Tax Law", "synonyms": ["taxation law", "fiscal law"], "isced_code": "042"},
            {"name": "Regulatory Law", "synonyms": ["compliance law", "administrative law"], "isced_code": "042"},
            {"name": "Maritime Law", "synonyms": ["admiralty law", "shipping law", "ocean law"], "isced_code": "042"},
        ]
    }
}

# E. STEM - Engineering & Technology Programs
STEM_ENGINEERING_PROGRAMS = {
    "core_engineering": {
        "programs": [
            {"name": "Mechanical Engineering", "synonyms": ["mech eng", "mechanical systems"], "isced_code": "0714"},
            {"name": "Electrical Engineering", "synonyms": ["EE", "electrical systems"], "isced_code": "0713"},
            {"name": "Electronics Engineering", "synonyms": ["electronics", "electronic systems"], "isced_code": "0713"},
            {"name": "Civil Engineering", "synonyms": ["structural engineering", "infrastructure engineering"], "isced_code": "0732"},
            {"name": "Chemical Engineering", "synonyms": ["chem eng", "process engineering"], "isced_code": "0711"},
            {"name": "Aerospace Engineering", "synonyms": ["aeronautical engineering", "aviation engineering"], "isced_code": "0715"},
            {"name": "Industrial Engineering", "synonyms": ["IE", "manufacturing engineering"], "isced_code": "0714"},
        ]
    },
    "modern_engineering": {
        "programs": [
            {"name": "Mechatronics", "synonyms": ["robotics engineering", "automation engineering"], "isced_code": "0714"},
            {"name": "AI & Machine Learning", "synonyms": ["artificial intelligence", "ML engineering", "deep learning"], "isced_code": "0613"},
            {"name": "Data Science", "synonyms": ["data engineering", "big data"], "isced_code": "0613"},
            {"name": "Computer Science", "synonyms": ["CS", "computing", "computational science"], "isced_code": "0613"},
            {"name": "Software Engineering", "synonyms": ["software development", "programming"], "isced_code": "0613"},
            {"name": "Information Systems", "synonyms": ["IS", "MIS", "business systems"], "isced_code": "0612"},
        ]
    },
    "specialized_engineering": {
        "programs": [
            {"name": "Biomedical Engineering", "synonyms": ["biomed eng", "medical engineering"], "isced_code": "0719"},
            {"name": "Bioinformatics", "synonyms": ["computational biology", "genomics"], "isced_code": "0511"},
            {"name": "Energy Engineering", "synonyms": ["power engineering", "renewable energy"], "isced_code": "0712"},
            {"name": "Materials Science", "synonyms": ["materials engineering", "nanotechnology"], "isced_code": "0711"},
            {"name": "Automotive Engineering", "synonyms": ["vehicle engineering", "EV engineering"], "isced_code": "0714"},
            {"name": "Marine Engineering", "synonyms": ["naval engineering", "offshore engineering"], "isced_code": "0715"},
            {"name": "Environmental Engineering", "synonyms": ["green engineering", "sustainability engineering"], "isced_code": "0712"},
            {"name": "Nanotechnology", "synonyms": ["nanoscience", "nano-engineering"], "isced_code": "0711"},
        ]
    }
}

# F. Natural Sciences Programs
NATURAL_SCIENCES_PROGRAMS = {
    "mathematics_statistics": {
        "programs": [
            {"name": "Mathematics", "synonyms": ["pure mathematics", "applied mathematics"], "isced_code": "054"},
            {"name": "Statistics", "synonyms": ["statistical science", "data statistics"], "isced_code": "055"},
        ]
    },
    "physical_sciences": {
        "programs": [
            {"name": "Physics", "synonyms": ["physical sciences", "theoretical physics", "applied physics"], "isced_code": "0533"},
            {"name": "Chemistry", "synonyms": ["chemical sciences", "analytical chemistry"], "isced_code": "0531"},
            {"name": "Biochemistry", "synonyms": ["biological chemistry", "molecular biology"], "isced_code": "0511"},
        ]
    },
    "earth_space_sciences": {
        "programs": [
            {"name": "Earth Sciences", "synonyms": ["geoscience", "geology"], "isced_code": "0532"},
            {"name": "Geology", "synonyms": ["geological science", "geophysics"], "isced_code": "0532"},
            {"name": "Climate Science", "synonyms": ["climatology", "atmospheric science"], "isced_code": "0532"},
            {"name": "Environmental Science", "synonyms": ["ecological science", "environmental studies"], "isced_code": "052"},
            {"name": "Marine Science", "synonyms": ["oceanography", "marine biology"], "isced_code": "0511"},
            {"name": "Astronomy", "synonyms": ["astrophysics", "space science"], "isced_code": "0533"},
        ]
    },
    "life_sciences": {
        "programs": [
            {"name": "Biology", "synonyms": ["biological sciences", "life sciences"], "isced_code": "0511"},
            {"name": "Neuroscience", "synonyms": ["brain science", "neural science"], "isced_code": "0511"},
            {"name": "Cognitive Science", "synonyms": ["cognitive studies", "mind science"], "isced_code": "0311"},
        ]
    }
}

# G. Life Sciences, Health & Medicine Programs
HEALTH_MEDICINE_PROGRAMS = {
    "medical_degrees": {
        "programs": [
            {"name": "Medicine", "synonyms": ["MBBS", "MD", "DO", "medical degree"], "isced_code": "0911"},
            {"name": "Dentistry", "synonyms": ["dental surgery", "dental science", "BDS"], "isced_code": "0912"},
            {"name": "Pharmacy", "synonyms": ["PharmD", "pharmaceutical sciences", "pharmacology"], "isced_code": "0916"},
            {"name": "Veterinary Science", "synonyms": ["veterinary medicine", "animal medicine"], "isced_code": "085"},
        ]
    },
    "nursing_allied": {
        "programs": [
            {"name": "Nursing", "synonyms": ["BSN", "nursing science", "registered nursing"], "isced_code": "0913"},
            {"name": "Midwifery", "synonyms": ["midwifery studies", "maternal care"], "isced_code": "0913"},
            {"name": "Physiotherapy", "synonyms": ["physical therapy", "kinesiology", "rehabilitation"], "isced_code": "0915"},
            {"name": "Occupational Therapy", "synonyms": ["OT", "rehabilitation therapy"], "isced_code": "0915"},
            {"name": "Speech & Hearing Sciences", "synonyms": ["audiology", "speech therapy", "communication disorders"], "isced_code": "0915"},
        ]
    },
    "public_health": {
        "programs": [
            {"name": "Public Health", "synonyms": ["population health", "community health", "MPH"], "isced_code": "0919"},
            {"name": "Nutrition & Dietetics", "synonyms": ["nutritional science", "dietetics"], "isced_code": "0915"},
            {"name": "Epidemiology", "synonyms": ["disease epidemiology", "infectious disease"], "isced_code": "0919"},
            {"name": "Health Informatics", "synonyms": ["medical informatics", "healthcare IT"], "isced_code": "0914"},
        ]
    },
    "biomedical_sciences": {
        "programs": [
            {"name": "Biomedical Sciences", "synonyms": ["biomed", "medical sciences"], "isced_code": "0511"},
            {"name": "Medical Biotechnology", "synonyms": ["biomedical technology", "medical biotech"], "isced_code": "0511"},
        ]
    }
}

# H. Education & Pedagogy Programs
EDUCATION_PROGRAMS = {
    "teacher_training": {
        "programs": [
            {"name": "Primary Education", "synonyms": ["elementary education", "primary teaching"], "isced_code": "013"},
            {"name": "Secondary Education", "synonyms": ["high school education", "secondary teaching"], "isced_code": "014"},
            {"name": "Special Needs Education", "synonyms": ["special education", "inclusive education"], "isced_code": "018"},
            {"name": "Early Childhood Education", "synonyms": ["preschool education", "kindergarten teaching"], "isced_code": "012"},
        ]
    },
    "educational_sciences": {
        "programs": [
            {"name": "Educational Psychology", "synonyms": ["learning psychology", "educational development"], "isced_code": "011"},
            {"name": "Curriculum & Instruction", "synonyms": ["instructional design", "curriculum development"], "isced_code": "011"},
            {"name": "TESOL", "synonyms": ["ESL", "English language teaching", "language education"], "isced_code": "014"},
            {"name": "International Teacher Education", "synonyms": ["global education", "international teaching"], "isced_code": "014"},
            {"name": "Higher Education Management", "synonyms": ["university administration", "academic management"], "isced_code": "011"},
        ]
    }
}

# I. Arts, Design & Media Programs
ARTS_DESIGN_PROGRAMS = {
    "fine_arts": {
        "programs": [
            {"name": "Fine Arts", "synonyms": ["BFA", "visual arts", "studio art", "painting", "sculpture"], "isced_code": "021"},
            {"name": "Graphic Design", "synonyms": ["visual design", "communication design"], "isced_code": "024"},
            {"name": "Photography", "synonyms": ["photographic arts", "visual photography"], "isced_code": "023"},
        ]
    },
    "digital_media": {
        "programs": [
            {"name": "Film & Media Studies", "synonyms": ["cinema studies", "media production", "filmmaking"], "isced_code": "023"},
            {"name": "Animation & Visual Effects", "synonyms": ["VFX", "motion graphics", "3D animation"], "isced_code": "023"},
            {"name": "Game Design", "synonyms": ["game development", "interactive entertainment"], "isced_code": "023"},
            {"name": "Digital Media & Communication", "synonyms": ["new media", "digital communications"], "isced_code": "032"},
        ]
    },
    "design_fields": {
        "programs": [
            {"name": "Interaction & UX Design", "synonyms": ["user experience", "UI design", "HCI"], "isced_code": "024"},
            {"name": "Fashion Design", "synonyms": ["fashion studies", "apparel design"], "isced_code": "024"},
            {"name": "Industrial Design", "synonyms": ["product design", "industrial arts"], "isced_code": "024"},
        ]
    },
    "performing_arts": {
        "programs": [
            {"name": "Theatre", "synonyms": ["drama", "performing arts", "theatrical arts"], "isced_code": "022"},
            {"name": "Music", "synonyms": ["music performance", "music composition", "music production"], "isced_code": "022"},
        ]
    },
    "media_communications": {
        "programs": [
            {"name": "Journalism", "synonyms": ["news media", "broadcast journalism", "print journalism"], "isced_code": "032"},
            {"name": "Advertising & PR", "synonyms": ["public relations", "marketing communications", "creative advertising"], "isced_code": "032"},
            {"name": "Creative Business", "synonyms": ["creative industries", "creative management"], "isced_code": "0413"},
        ]
    }
}

# J. Environmental, Agricultural & Planetary Sciences
ENVIRONMENTAL_PROGRAMS = {
    "ecology_environment": {
        "programs": [
            {"name": "Ecology", "synonyms": ["ecological science", "ecosystem science"], "isced_code": "052"},
            {"name": "Forestry", "synonyms": ["forest science", "forest management"], "isced_code": "083"},
            {"name": "Marine Ecology", "synonyms": ["marine conservation", "ocean ecology"], "isced_code": "052"},
        ]
    },
    "agriculture_food": {
        "programs": [
            {"name": "Agricultural Science", "synonyms": ["agronomy", "crop science", "BSc Agriculture"], "isced_code": "081"},
            {"name": "Horticulture", "synonyms": ["horticultural science", "plant science"], "isced_code": "082"},
            {"name": "Food Technology", "synonyms": ["food science", "food engineering"], "isced_code": "0721"},
        ]
    },
    "sustainability": {
        "programs": [
            {"name": "Sustainable Development", "synonyms": ["sustainability studies", "SDG studies"], "isced_code": "052"},
            {"name": "Environmental Governance", "synonyms": ["environmental policy", "environmental management"], "isced_code": "052"},
            {"name": "Water Management", "synonyms": ["hydrology", "water resources", "aquatic management"], "isced_code": "052"},
            {"name": "Climate Adaptation Science", "synonyms": ["climate resilience", "climate studies"], "isced_code": "052"},
            {"name": "Future Planet Studies", "synonyms": ["planetary science", "global change"], "isced_code": "052"},
        ]
    }
}

# K. Interdisciplinary & Emerging Fields
INTERDISCIPLINARY_PROGRAMS = {
    "liberal_arts": {
        "programs": [
            {"name": "Liberal Arts & Sciences", "synonyms": ["liberal studies", "general studies", "interdisciplinary studies"], "isced_code": "009"},
            {"name": "Cognitive Science", "synonyms": ["mind science", "cognitive studies"], "isced_code": "0311"},
        ]
    },
    "tech_society": {
        "programs": [
            {"name": "Human-Computer Interaction", "synonyms": ["HCI", "interaction design"], "isced_code": "0613"},
            {"name": "Data Science & Society", "synonyms": ["social data science", "computational social science"], "isced_code": "0613"},
            {"name": "Science, Technology & Society", "synonyms": ["STS", "technology studies"], "isced_code": "009"},
            {"name": "Digital Society", "synonyms": ["digital transformation", "digital culture"], "isced_code": "009"},
            {"name": "Ethical AI", "synonyms": ["tech ethics", "AI ethics", "responsible AI"], "isced_code": "0613"},
            {"name": "Smart Cities", "synonyms": ["urban technology", "urban informatics"], "isced_code": "0613"},
        ]
    },
    "health_innovation": {
        "programs": [
            {"name": "Global Health", "synonyms": ["international health", "world health"], "isced_code": "0919"},
            {"name": "Robotics & Human-Robot Interaction", "synonyms": ["social robotics", "HRI"], "isced_code": "0714"},
        ]
    },
    "emerging_fields": {
        "programs": [
            {"name": "Sustainability Science", "synonyms": ["sustainability studies", "sustainable systems"], "isced_code": "052"},
            {"name": "Policy Analytics", "synonyms": ["evidence-based policy", "policy data science"], "isced_code": "0312"},
            {"name": "Migration & Refugee Studies", "synonyms": ["forced migration", "displacement studies"], "isced_code": "0312"},
            {"name": "Forensic Studies", "synonyms": ["forensic science", "criminalistic studies"], "isced_code": "0312"},
            {"name": "Cybersecurity", "synonyms": ["information security", "cyber defense"], "isced_code": "0612"},
            {"name": "Innovation & Technology Management", "synonyms": ["tech management", "innovation studies"], "isced_code": "0413"},
        ]
    }
}

# NL-Specific Programs
NL_SPECIFIC_PROGRAMS = {
    "dutch_specializations": {
        "programs": [
            {"name": "International Business & Management", "synonyms": ["IBM", "global business NL"], "isced_code": "0413"},
            {"name": "Creative Business", "synonyms": ["creative industries management"], "isced_code": "0413"},
            {"name": "Applied Psychology", "synonyms": ["practical psychology", "HBO psychology"], "isced_code": "0311"},
            {"name": "Communication & Multimedia Design", "synonyms": ["CMD", "digital communication design"], "isced_code": "024"},
            {"name": "European Studies", "synonyms": ["EU studies NL"], "isced_code": "0312"},
            {"name": "Global Project & Change Management", "synonyms": ["international project management"], "isced_code": "0413"},
            {"name": "Water Management & Delta Technology", "synonyms": ["delta management", "flood control"], "isced_code": "052"},
            {"name": "Logistics Engineering", "synonyms": ["supply chain engineering", "logistics technology"], "isced_code": "0413"},
            {"name": "Built Environment", "synonyms": ["building technology", "construction management"], "isced_code": "073"},
            {"name": "International Teacher Education for Primary Schools", "synonyms": ["ITEPS", "international primary teaching"], "isced_code": "013"},
            {"name": "Future Planet Studies", "synonyms": ["planetary sustainability"], "isced_code": "052"},
            {"name": "Applied Data Science", "synonyms": ["HBO data science", "practical data science"], "isced_code": "0613"},
            {"name": "International Tourism Management", "synonyms": ["tourism studies NL"], "isced_code": "1011"},
        ]
    }
}

# India-Specific Programs
INDIA_SPECIFIC_PROGRAMS = {
    "indian_degrees": {
        "programs": [
            {"name": "B.Com", "synonyms": ["Bachelor of Commerce", "commerce degree"], "isced_code": "0411"},
            {"name": "M.Com", "synonyms": ["Master of Commerce"], "isced_code": "0411"},
            {"name": "BBA", "synonyms": ["Bachelor of Business Administration India"], "isced_code": "0413"},
            {"name": "BBM", "synonyms": ["Bachelor of Business Management"], "isced_code": "0413"},
            {"name": "BMS", "synonyms": ["Bachelor of Management Studies"], "isced_code": "0413"},
            {"name": "BA LLB", "synonyms": ["integrated law degree", "5-year law"], "isced_code": "042"},
            {"name": "BCA", "synonyms": ["Bachelor of Computer Applications"], "isced_code": "0613"},
            {"name": "MCA", "synonyms": ["Master of Computer Applications"], "isced_code": "0613"},
            {"name": "B.Tech", "synonyms": ["Bachelor of Technology", "engineering India"], "isced_code": "071"},
            {"name": "B.Sc Forensic Science", "synonyms": ["forensic studies India"], "isced_code": "0312"},
            {"name": "B.Ed", "synonyms": ["Bachelor of Education India"], "isced_code": "011"},
            {"name": "M.Ed", "synonyms": ["Master of Education India"], "isced_code": "011"},
            {"name": "BHMCT", "synonyms": ["hotel management India", "hospitality India"], "isced_code": "1011"},
        ]
    },
    "ayush_programs": {
        "programs": [
            {"name": "BAMS", "synonyms": ["Ayurveda medicine", "Ayurvedic studies"], "isced_code": "0917"},
            {"name": "BHMS", "synonyms": ["Homeopathy", "homeopathic medicine"], "isced_code": "0917"},
            {"name": "BUMS", "synonyms": ["Unani medicine", "Unani studies"], "isced_code": "0917"},
            {"name": "BSMS", "synonyms": ["Siddha medicine", "Siddha studies"], "isced_code": "0917"},
        ]
    }
}

# USA-Specific Programs
USA_SPECIFIC_PROGRAMS = {
    "american_degrees": {
        "programs": [
            {"name": "Associate of Arts", "synonyms": ["AA degree", "community college arts"], "isced_code": "009"},
            {"name": "Associate of Science", "synonyms": ["AS degree", "community college science"], "isced_code": "009"},
            {"name": "Liberal Arts Major", "synonyms": ["liberal arts concentration", "humanities major"], "isced_code": "009"},
            {"name": "BSN", "synonyms": ["Bachelor of Science in Nursing", "nursing BSN"], "isced_code": "0913"},
            {"name": "Music Conservatory", "synonyms": ["conservatory studies", "music performance degree"], "isced_code": "022"},
            {"name": "Pre-Med", "synonyms": ["pre-medical studies", "medical preparation"], "isced_code": "0911"},
            {"name": "Pre-Law", "synonyms": ["pre-legal studies", "law preparation"], "isced_code": "042"},
        ]
    }
}


def load_json(filepath):
    """Load JSON file."""
    with open(filepath, 'r', encoding='utf-8') as f:
        return json.load(f)


def save_json(filepath, data):
    """Save JSON file with pretty formatting."""
    with open(filepath, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def add_programs_to_education(education_data, program_category, category_key, field_key):
    """Add programs to education.json."""
    added_count = 0

    # Ensure field exists
    if field_key not in education_data.get("fields", {}):
        education_data["fields"][field_key] = {
            "canonical_name": category_key.replace("_", " ").title(),
            "description": f"Programs in {category_key.replace('_', ' ')}",
            "isced_broad_code": "00",
            "synonyms": [],
            "subcategories": {},
            "confidence": 0.90
        }

    field = education_data["fields"][field_key]
    if "subcategories" not in field:
        field["subcategories"] = {}

    for subcategory_key, subcategory_data in program_category.items():
        for program in subcategory_data.get("programs", []):
            program_key = program["name"].lower().replace(" ", "_").replace("&", "and").replace("/", "_")

            # Check if already exists
            exists = False
            for existing_key in field.get("subcategories", {}).keys():
                if existing_key == program_key:
                    # Add synonyms if not present
                    existing = field["subcategories"][existing_key]
                    for syn in program.get("synonyms", []):
                        if syn.lower() not in [s.lower() for s in existing.get("synonyms", [])]:
                            existing.setdefault("synonyms", []).append(syn)
                    exists = True
                    break

            if not exists:
                field["subcategories"][program_key] = {
                    "canonical_name": program["name"],
                    "description": f"University program in {program['name']}",
                    "isced_narrow_code": program.get("isced_code", "009"),
                    "synonyms": program.get("synonyms", []),
                    "confidence": 0.92
                }
                added_count += 1

    return added_count


def update_education_json():
    """Update education.json with all university programs."""
    education_data = load_json(EDUCATION_FILE)

    total_added = 0

    # Add Business Programs
    total_added += add_programs_to_education(education_data, BUSINESS_PROGRAMS, "Business, Management & Economics", "business_administration")

    # Add Social Sciences Programs
    total_added += add_programs_to_education(education_data, SOCIAL_SCIENCES_PROGRAMS, "Social Sciences", "social_sciences")

    # Add Humanities Programs
    total_added += add_programs_to_education(education_data, HUMANITIES_PROGRAMS, "Humanities", "arts_humanities")

    # Add Law Programs
    total_added += add_programs_to_education(education_data, LAW_PROGRAMS, "Law", "business_administration")

    # Add STEM/Engineering Programs
    total_added += add_programs_to_education(education_data, STEM_ENGINEERING_PROGRAMS, "Engineering & Technology", "engineering")

    # Add Natural Sciences Programs
    total_added += add_programs_to_education(education_data, NATURAL_SCIENCES_PROGRAMS, "Natural Sciences", "natural_sciences")

    # Add Health & Medicine Programs
    total_added += add_programs_to_education(education_data, HEALTH_MEDICINE_PROGRAMS, "Health & Medicine", "health_welfare")

    # Add Education Programs
    total_added += add_programs_to_education(education_data, EDUCATION_PROGRAMS, "Education", "education")

    # Add Arts & Design Programs
    total_added += add_programs_to_education(education_data, ARTS_DESIGN_PROGRAMS, "Arts, Design & Media", "arts_humanities")

    # Add Environmental Programs
    total_added += add_programs_to_education(education_data, ENVIRONMENTAL_PROGRAMS, "Environmental Sciences", "agriculture")

    # Add Interdisciplinary Programs
    total_added += add_programs_to_education(education_data, INTERDISCIPLINARY_PROGRAMS, "Interdisciplinary Fields", "information_technology")

    # Add NL-Specific Programs
    if "regional_specializations" not in education_data:
        education_data["regional_specializations"] = {}

    if "netherlands" not in education_data["regional_specializations"]:
        education_data["regional_specializations"]["netherlands"] = {
            "description": "Educational specializations particularly strong in the Netherlands",
            "specializations": {}
        }

    for subcategory_key, subcategory_data in NL_SPECIFIC_PROGRAMS.items():
        for program in subcategory_data.get("programs", []):
            program_key = program["name"].lower().replace(" ", "_").replace("&", "and")
            education_data["regional_specializations"]["netherlands"]["specializations"][program_key] = {
                "canonical_name": program["name"],
                "synonyms": program.get("synonyms", []),
                "isced_code": program.get("isced_code", "009"),
                "global_relevance": 0.85
            }
            total_added += 1

    # Add India-Specific Programs
    if "india" not in education_data.get("regional_specializations", {}):
        education_data["regional_specializations"]["india"] = {
            "description": "Educational programs specific to the Indian higher education system (UGC/AICTE)",
            "specializations": {}
        }

    for subcategory_key, subcategory_data in INDIA_SPECIFIC_PROGRAMS.items():
        for program in subcategory_data.get("programs", []):
            program_key = program["name"].lower().replace(" ", "_").replace(".", "")
            education_data["regional_specializations"]["india"]["specializations"][program_key] = {
                "canonical_name": program["name"],
                "synonyms": program.get("synonyms", []),
                "isced_code": program.get("isced_code", "009"),
                "global_relevance": 0.80
            }
            total_added += 1

    # Add USA-Specific Programs
    if "usa" not in education_data.get("regional_specializations", {}):
        education_data["regional_specializations"]["usa"] = {
            "description": "Educational programs specific to the US higher education system (AACSB, ABET)",
            "specializations": {}
        }

    for subcategory_key, subcategory_data in USA_SPECIFIC_PROGRAMS.items():
        for program in subcategory_data.get("programs", []):
            program_key = program["name"].lower().replace(" ", "_").replace("-", "_")
            education_data["regional_specializations"]["usa"]["specializations"][program_key] = {
                "canonical_name": program["name"],
                "synonyms": program.get("synonyms", []),
                "isced_code": program.get("isced_code", "009"),
                "global_relevance": 0.85
            }
            total_added += 1

    # Update metadata
    education_data["schema_metadata"]["last_updated"] = datetime.now().isoformat() + "Z"
    education_data["schema_metadata"]["version"] = "5.0.0"

    save_json(EDUCATION_FILE, education_data)

    return total_added


def update_education_to_professions():
    """Update education_to_professions.json with new program mappings."""
    data = load_json(EDUCATION_TO_PROFESSIONS_FILE)

    # Add new program-to-profession mappings for key programs
    new_mappings = {
        "business_analytics": {
            "canonical_name": "Business Analytics",
            "description": "Business analytics education leading to data-driven business roles",
            "professions": [
                {"profession": "Business Analyst", "confidence": 0.95, "pathway_type": "direct", "entry_level": "bachelor", "pathway_category": "analytics_professions", "pathway_name": "Business Analytics Professions"},
                {"profession": "Data Analyst", "confidence": 0.92, "pathway_type": "direct", "entry_level": "bachelor", "pathway_category": "analytics_professions", "pathway_name": "Business Analytics Professions"},
                {"profession": "Business Intelligence Analyst", "confidence": 0.90, "pathway_type": "direct", "entry_level": "bachelor", "pathway_category": "analytics_professions", "pathway_name": "Business Analytics Professions"},
                {"profession": "Management Consultant", "confidence": 0.85, "pathway_type": "progression", "entry_level": "master", "pathway_category": "analytics_professions", "pathway_name": "Business Analytics Professions"}
            ],
            "confidence": 0.92
        },
        "sports_management": {
            "canonical_name": "Sports Management",
            "description": "Sports management education leading to sports business careers",
            "professions": [
                {"profession": "Sports Manager", "confidence": 0.95, "pathway_type": "direct", "entry_level": "bachelor", "pathway_category": "sports_professions", "pathway_name": "Sports Business Professions"},
                {"profession": "Athletic Director", "confidence": 0.88, "pathway_type": "progression", "entry_level": "master", "pathway_category": "sports_professions", "pathway_name": "Sports Business Professions"},
                {"profession": "Sports Marketing Manager", "confidence": 0.85, "pathway_type": "direct", "entry_level": "bachelor", "pathway_category": "sports_professions", "pathway_name": "Sports Business Professions"},
                {"profession": "Event Manager", "confidence": 0.82, "pathway_type": "crossover", "entry_level": "bachelor", "pathway_category": "sports_professions", "pathway_name": "Sports Business Professions"}
            ],
            "confidence": 0.90
        },
        "maritime_economics": {
            "canonical_name": "Maritime Economics & Logistics",
            "description": "Maritime business education for shipping and port management careers",
            "professions": [
                {"profession": "Shipping Manager", "confidence": 0.95, "pathway_type": "direct", "entry_level": "bachelor", "pathway_category": "maritime_professions", "pathway_name": "Maritime Business Professions"},
                {"profession": "Port Operations Manager", "confidence": 0.92, "pathway_type": "direct", "entry_level": "bachelor", "pathway_category": "maritime_professions", "pathway_name": "Maritime Business Professions"},
                {"profession": "Maritime Logistics Specialist", "confidence": 0.90, "pathway_type": "direct", "entry_level": "bachelor", "pathway_category": "maritime_professions", "pathway_name": "Maritime Business Professions"},
                {"profession": "Chartering Broker", "confidence": 0.88, "pathway_type": "specialized", "entry_level": "bachelor", "pathway_category": "maritime_professions", "pathway_name": "Maritime Business Professions"}
            ],
            "confidence": 0.92
        },
        "international_relations": {
            "canonical_name": "International Relations",
            "description": "IR education leading to diplomacy and global affairs careers",
            "professions": [
                {"profession": "Diplomat", "confidence": 0.90, "pathway_type": "direct", "entry_level": "master", "pathway_category": "diplomatic_professions", "pathway_name": "Diplomatic & International Professions"},
                {"profession": "Policy Analyst", "confidence": 0.88, "pathway_type": "direct", "entry_level": "master", "pathway_category": "diplomatic_professions", "pathway_name": "Diplomatic & International Professions"},
                {"profession": "International Affairs Specialist", "confidence": 0.92, "pathway_type": "direct", "entry_level": "bachelor", "pathway_category": "diplomatic_professions", "pathway_name": "Diplomatic & International Professions"},
                {"profession": "NGO Program Manager", "confidence": 0.85, "pathway_type": "crossover", "entry_level": "bachelor", "pathway_category": "diplomatic_professions", "pathway_name": "Diplomatic & International Professions"}
            ],
            "confidence": 0.90
        },
        "game_design": {
            "canonical_name": "Game Design",
            "description": "Game design education for interactive entertainment careers",
            "professions": [
                {"profession": "Game Designer", "confidence": 0.95, "pathway_type": "direct", "entry_level": "bachelor", "pathway_category": "game_professions", "pathway_name": "Game Industry Professions"},
                {"profession": "Game Developer", "confidence": 0.92, "pathway_type": "direct", "entry_level": "bachelor", "pathway_category": "game_professions", "pathway_name": "Game Industry Professions"},
                {"profession": "Level Designer", "confidence": 0.88, "pathway_type": "direct", "entry_level": "bachelor", "pathway_category": "game_professions", "pathway_name": "Game Industry Professions"},
                {"profession": "Narrative Designer", "confidence": 0.85, "pathway_type": "specialized", "entry_level": "bachelor", "pathway_category": "game_professions", "pathway_name": "Game Industry Professions"}
            ],
            "confidence": 0.92
        }
    }

    # Add to mappings
    for key, mapping in new_mappings.items():
        if key not in data.get("mappings", {}):
            data["mappings"][key] = mapping

    # Update metadata
    data["schema_metadata"]["last_updated"] = datetime.now().isoformat() + "Z"
    data["schema_metadata"]["version"] = "5.0.0"

    save_json(EDUCATION_TO_PROFESSIONS_FILE, data)

    return len(new_mappings)


def update_education_to_industries():
    """Update education_to_industries.json with new program mappings."""
    data = load_json(EDUCATION_TO_INDUSTRIES_FILE)

    # Add new program-to-industry mappings
    new_mappings = {
        "maritime_economics": {
            "canonical_name": "Maritime Economics & Logistics",
            "description": "Maritime business education for shipping and logistics industries",
            "industries": [
                {"industry": "Maritime, Ports & Shipping", "relevance": 0.95, "entry_level": "bachelor", "industry_category": "maritime_sector", "category_name": "Maritime & Shipping"},
                {"industry": "Transportation & Warehousing", "relevance": 0.88, "entry_level": "bachelor", "industry_category": "maritime_sector", "category_name": "Maritime & Shipping"},
                {"industry": "Wholesale Trade", "relevance": 0.75, "entry_level": "bachelor", "industry_category": "maritime_sector", "category_name": "Maritime & Shipping"}
            ],
            "confidence": 0.92
        },
        "sports_management": {
            "canonical_name": "Sports Management",
            "description": "Sports business education for sports and entertainment industries",
            "industries": [
                {"industry": "Sports Business & Management", "relevance": 0.95, "entry_level": "bachelor", "industry_category": "sports_sector", "category_name": "Sports & Entertainment"},
                {"industry": "Arts, Entertainment & Recreation", "relevance": 0.90, "entry_level": "bachelor", "industry_category": "sports_sector", "category_name": "Sports & Entertainment"},
                {"industry": "Professional, Scientific & Technical Services", "relevance": 0.75, "entry_level": "bachelor", "industry_category": "sports_sector", "category_name": "Sports & Entertainment"}
            ],
            "confidence": 0.90
        },
        "fashion_design": {
            "canonical_name": "Fashion Design",
            "description": "Fashion education for luxury and retail industries",
            "industries": [
                {"industry": "Fashion, Luxury & Lifestyle", "relevance": 0.95, "entry_level": "bachelor", "industry_category": "fashion_sector", "category_name": "Fashion & Luxury"},
                {"industry": "Retail Trade", "relevance": 0.85, "entry_level": "bachelor", "industry_category": "fashion_sector", "category_name": "Fashion & Luxury"},
                {"industry": "Manufacturing", "relevance": 0.75, "entry_level": "bachelor", "industry_category": "fashion_sector", "category_name": "Fashion & Luxury"}
            ],
            "confidence": 0.90
        },
        "hospitality_tourism": {
            "canonical_name": "Hospitality & Tourism Management",
            "description": "Hospitality education for tourism and service industries",
            "industries": [
                {"industry": "Hospitality & Tourism", "relevance": 0.95, "entry_level": "bachelor", "industry_category": "hospitality_sector", "category_name": "Hospitality & Tourism"},
                {"industry": "Accommodation & Food Services", "relevance": 0.92, "entry_level": "bachelor", "industry_category": "hospitality_sector", "category_name": "Hospitality & Tourism"},
                {"industry": "Arts, Entertainment & Recreation", "relevance": 0.80, "entry_level": "bachelor", "industry_category": "hospitality_sector", "category_name": "Hospitality & Tourism"}
            ],
            "confidence": 0.92
        }
    }

    # Add to mappings
    for key, mapping in new_mappings.items():
        if key not in data.get("mappings", {}):
            data["mappings"][key] = mapping

    # Update metadata
    data["schema_metadata"]["last_updated"] = datetime.now().isoformat() + "Z"
    data["schema_metadata"]["version"] = "5.0.0"

    save_json(EDUCATION_TO_INDUSTRIES_FILE, data)

    return len(new_mappings)


def main():
    """Main function to run all updates."""
    print("=" * 70)
    print("  GLOBAL UNIVERSITY PROGRAMS ONTOLOGY UPDATE")
    print("=" * 70)
    print()

    # Update education.json
    print("Updating education.json...")
    education_added = update_education_json()
    print(f"  Added {education_added} university programs to education.json")

    # Update education_to_professions.json
    print("\nUpdating education_to_professions.json...")
    profession_mappings = update_education_to_professions()
    print(f"  Added {profession_mappings} education-to-profession mappings")

    # Update education_to_industries.json
    print("\nUpdating education_to_industries.json...")
    industry_mappings = update_education_to_industries()
    print(f"  Added {industry_mappings} education-to-industry mappings")

    print()
    print("=" * 70)
    print("  UPDATE COMPLETE")
    print("=" * 70)
    print()
    print(f"Total programs added: {education_added}")
    print(f"Total profession mappings: {profession_mappings}")
    print(f"Total industry mappings: {industry_mappings}")
    print()
    print("Categories covered:")
    print("  A. Business, Management & Economics")
    print("  B. Social Sciences")
    print("  C. Humanities")
    print("  D. Law")
    print("  E. STEM - Engineering & Technology")
    print("  F. Natural Sciences")
    print("  G. Life Sciences, Health & Medicine")
    print("  H. Education & Pedagogy")
    print("  I. Arts, Design & Media")
    print("  J. Environmental, Agricultural & Planetary Sciences")
    print("  K. Interdisciplinary & Emerging Fields")
    print("  + NL-Specific Programs")
    print("  + India-Specific Programs (UGC/AICTE)")
    print("  + USA-Specific Programs (AACSB, ABET)")


if __name__ == "__main__":
    main()
