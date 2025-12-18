#!/usr/bin/env python3
"""
Ontology Integrity Fix Script

Fixes referential integrity issues across ontology files:
1. Normalizes industry names to canonical form
2. Adds missing professions to professions.json
3. Adds missing skills to skills.json

Author: System Architect
Date: 2025-12-18
"""

import json
from pathlib import Path
from typing import Dict, List, Set, Any
from datetime import datetime

ONTOLOGY_DIR = Path(__file__).parent.parent / "ontologies"


def load_json(filename: str) -> Dict:
    filepath = ONTOLOGY_DIR / filename
    with open(filepath, 'r', encoding='utf-8') as f:
        return json.load(f)


def save_json(filename: str, data: Dict):
    filepath = ONTOLOGY_DIR / filename
    with open(filepath, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    print(f"  Saved: {filepath}")


# ============================================================================
# INDUSTRY NAME NORMALIZATION MAP
# Maps informal names used in mappings to canonical names in industries.json
# ============================================================================

INDUSTRY_NAME_FIXES = {
    # Shortened names -> Canonical names
    "Finance Insurance": "Finance & Insurance",
    "Finance & Insurance": "Finance & Insurance",
    "Professional Scientific": "Professional, Scientific & Technical Services",
    "Professional, Scientific": "Professional, Scientific & Technical Services",
    "Health Care": "Health Care & Social Assistance",
    "Health Care Social": "Health Care & Social Assistance",
    "Transportation": "Transportation & Warehousing",
    "Transportation Warehousing": "Transportation & Warehousing",
    "Government": "Public Administration",
    "Non-Profit": "Other Services (Except Public Administration)",
    "Marketing & Advertising": "Professional, Scientific & Technical Services",
    "Oil & Gas": "Mining, Quarrying & Oil/Gas Extraction",
    "Mining, Quarrying & Oil/Gas": "Mining, Quarrying & Oil/Gas Extraction",
    "Medical Research": "Health Care & Social Assistance",
    "Research Institutions": "Professional, Scientific & Technical Services",
    "Industrial Automation": "Manufacturing",
    "Sports & Recreation": "Arts, Entertainment & Recreation",
    "Medical Device, Life Sciences": "Manufacturing",
    "Shipbuilding": "Manufacturing",
    # Additional fixes for remaining issues
    "Education": "Educational Services",
    "Energy": "Utilities",
    "Food & Beverage": "Accommodation & Food Services",
    "High-Tech": "Information",
    "Information Technology": "Information",
    "Media & Entertainment": "Arts, Entertainment & Recreation",
    "Medical Device": "Manufacturing",
    "Other Services": "Other Services (Except Public Administration)",
    "Paper & Pulp": "Manufacturing",
    "Supply Chain": "Transportation & Warehousing",
}


def fix_industry_names(p2i_data: Dict) -> int:
    """Fix industry names in profession_to_industries.json."""
    fixes = 0
    mappings = p2i_data.get("mappings", {})

    for prof_key, prof_data in mappings.items():
        industry_dist = prof_data.get("industry_distribution", {})

        for list_key in ["primary_industries", "secondary_industries"]:
            industries = industry_dist.get(list_key, [])
            for industry_ref in industries:
                old_name = industry_ref.get("industry", "")
                if old_name in INDUSTRY_NAME_FIXES:
                    industry_ref["industry"] = INDUSTRY_NAME_FIXES[old_name]
                    fixes += 1

    return fixes


# ============================================================================
# MISSING PROFESSIONS TO ADD
# These professions are referenced in mapping files but missing from professions.json
# ============================================================================

MISSING_PROFESSIONS = {
    # Software & IT - goes under "professionals" (the main category for ICT)
    "software_development": {
        "parent": "professionals",
        "professions": {
            "software_engineer": {
                "canonical_name": "Software Engineer",
                "description": "Design, develop, and maintain software systems",
                "isco_unit_group": "2512",
                "synonyms": ["software developer", "programmer", "coder", "dev"],
                "confidence": 0.95
            },
            "frontend_developer": {
                "canonical_name": "Frontend Developer",
                "description": "Build user interfaces and client-side applications",
                "isco_unit_group": "2512",
                "synonyms": ["front-end developer", "UI developer", "web developer"],
                "confidence": 0.92
            },
            "backend_developer": {
                "canonical_name": "Backend Developer",
                "description": "Build server-side applications and APIs",
                "isco_unit_group": "2512",
                "synonyms": ["back-end developer", "server developer"],
                "confidence": 0.92
            },
            "full_stack_developer": {
                "canonical_name": "Full Stack Developer",
                "description": "Build both frontend and backend applications",
                "isco_unit_group": "2512",
                "synonyms": ["fullstack developer", "full-stack dev"],
                "confidence": 0.92
            },
            "devops_engineer": {
                "canonical_name": "DevOps Engineer",
                "description": "Bridge development and operations with automation",
                "isco_unit_group": "2511",
                "synonyms": ["devops", "dev ops engineer", "platform engineer"],
                "confidence": 0.92
            },
            "site_reliability_engineer": {
                "canonical_name": "Site Reliability Engineer",
                "description": "Ensure system reliability and performance",
                "isco_unit_group": "2511",
                "synonyms": ["SRE", "reliability engineer"],
                "confidence": 0.90
            },
            "qa_engineer": {
                "canonical_name": "QA Engineer",
                "description": "Test software quality and functionality",
                "isco_unit_group": "2512",
                "synonyms": ["quality assurance engineer", "test engineer", "QA"],
                "confidence": 0.92
            },
            "automation_engineer": {
                "canonical_name": "Automation Engineer",
                "description": "Develop automated testing and deployment systems",
                "isco_unit_group": "2512",
                "synonyms": ["test automation engineer", "SDET"],
                "confidence": 0.90
            },
        }
    },
    "data_professionals": {
        "parent": "professionals",
        "professions": {
            "data_scientist": {
                "canonical_name": "Data Scientist",
                "description": "Extract insights from data using statistical methods and ML",
                "isco_unit_group": "2120",
                "synonyms": ["data science", "ML scientist"],
                "confidence": 0.95
            },
            "data_analyst": {
                "canonical_name": "Data Analyst",
                "description": "Analyze data to support business decisions",
                "isco_unit_group": "2120",
                "synonyms": ["business analyst data", "analytics analyst"],
                "confidence": 0.95
            },
            "data_engineer": {
                "canonical_name": "Data Engineer",
                "description": "Build and maintain data pipelines and infrastructure",
                "isco_unit_group": "2511",
                "synonyms": ["data infrastructure engineer", "ETL developer"],
                "confidence": 0.92
            },
            "bi_analyst": {
                "canonical_name": "Business Intelligence Analyst",
                "description": "Create reports and dashboards for business insights",
                "isco_unit_group": "2511",
                "synonyms": ["BI analyst", "reporting analyst"],
                "confidence": 0.90
            },
            "ml_engineer": {
                "canonical_name": "Machine Learning Engineer",
                "description": "Build and deploy machine learning models",
                "isco_unit_group": "2512",
                "synonyms": ["ML engineer", "AI engineer"],
                "confidence": 0.92
            },
            "machine_learning_engineer": {
                "canonical_name": "Machine Learning Engineer",
                "description": "Build and deploy machine learning models",
                "isco_unit_group": "2512",
                "synonyms": ["ML engineer", "AI/ML engineer"],
                "confidence": 0.92
            },
            "ai_engineer": {
                "canonical_name": "AI Engineer",
                "description": "Develop artificial intelligence systems",
                "isco_unit_group": "2512",
                "synonyms": ["artificial intelligence engineer"],
                "confidence": 0.90
            },
        }
    },
    "cloud_infrastructure": {
        "parent": "professionals",
        "professions": {
            "cloud_engineer": {
                "canonical_name": "Cloud Engineer",
                "description": "Design and manage cloud infrastructure",
                "isco_unit_group": "2511",
                "synonyms": ["cloud infrastructure engineer"],
                "confidence": 0.92
            },
            "cloud_architect": {
                "canonical_name": "Cloud Architect",
                "description": "Design cloud solutions and architecture",
                "isco_unit_group": "2511",
                "synonyms": ["cloud solutions architect"],
                "confidence": 0.92
            },
            "solutions_architect": {
                "canonical_name": "Solutions Architect",
                "description": "Design technical solutions for business problems",
                "isco_unit_group": "2511",
                "synonyms": ["technical architect"],
                "confidence": 0.92
            },
            "enterprise_architect": {
                "canonical_name": "Enterprise Architect",
                "description": "Design organization-wide IT architecture",
                "isco_unit_group": "2511",
                "synonyms": ["EA"],
                "confidence": 0.90
            },
            "platform_engineer": {
                "canonical_name": "Platform Engineer",
                "description": "Build and maintain internal developer platforms",
                "isco_unit_group": "2511",
                "synonyms": ["internal platform engineer"],
                "confidence": 0.88
            },
            "database_administrator": {
                "canonical_name": "Database Administrator",
                "description": "Manage and optimize database systems",
                "isco_unit_group": "2521",
                "synonyms": ["DBA", "database admin"],
                "confidence": 0.95
            },
            "network_engineer": {
                "canonical_name": "Network Engineer",
                "description": "Design and maintain network infrastructure",
                "isco_unit_group": "2523",
                "synonyms": ["network admin", "network administrator"],
                "confidence": 0.95
            },
        }
    },
    "security": {
        "parent": "professionals",
        "professions": {
            "security_engineer": {
                "canonical_name": "Security Engineer",
                "description": "Design and implement security systems",
                "isco_unit_group": "2529",
                "synonyms": ["information security engineer", "infosec engineer"],
                "confidence": 0.92
            },
            "penetration_tester": {
                "canonical_name": "Penetration Tester",
                "description": "Test systems for security vulnerabilities",
                "isco_unit_group": "2529",
                "synonyms": ["pentester", "ethical hacker"],
                "confidence": 0.90
            },
        }
    },
    "product_design": {
        "parent": "professionals",
        "professions": {
            "product_manager": {
                "canonical_name": "Product Manager",
                "description": "Define product strategy and roadmap",
                "isco_unit_group": "1221",
                "synonyms": ["PM", "product lead"],
                "confidence": 0.95
            },
            "ux_designer": {
                "canonical_name": "UX Designer",
                "description": "Design user experiences for products",
                "isco_unit_group": "2166",
                "synonyms": ["user experience designer", "product designer"],
                "confidence": 0.92
            },
            "ux_researcher": {
                "canonical_name": "UX Researcher",
                "description": "Research user needs and behaviors",
                "isco_unit_group": "2166",
                "synonyms": ["user researcher"],
                "confidence": 0.90
            },
        }
    },
    "management_consulting": {
        "parent": "managers",
        "professions": {
            "management_consultant": {
                "canonical_name": "Management Consultant",
                "description": "Advise organizations on strategy and operations",
                "isco_unit_group": "2421",
                "synonyms": ["strategy consultant", "business consultant"],
                "confidence": 0.95
            },
            "corporate_strategy_manager": {
                "canonical_name": "Corporate Strategy Manager",
                "description": "Develop and execute corporate strategy",
                "isco_unit_group": "1211",
                "synonyms": ["strategy manager"],
                "confidence": 0.92
            },
            "business_development_manager": {
                "canonical_name": "Business Development Manager",
                "description": "Identify and pursue growth opportunities",
                "isco_unit_group": "1221",
                "synonyms": ["BD manager", "biz dev"],
                "confidence": 0.95
            },
            "operations_manager": {
                "canonical_name": "Operations Manager",
                "description": "Oversee daily business operations",
                "isco_unit_group": "1219",
                "synonyms": ["ops manager"],
                "confidence": 0.95
            },
            "project_manager": {
                "canonical_name": "Project Manager",
                "description": "Plan and execute projects",
                "isco_unit_group": "2421",
                "synonyms": ["PM", "program manager"],
                "confidence": 0.95
            },
        }
    },
    "finance_investment": {
        "parent": "professionals",
        "professions": {
            "investment_banking_associate": {
                "canonical_name": "Investment Banking Associate",
                "description": "Execute financial transactions and analysis",
                "isco_unit_group": "2411",
                "synonyms": ["IB associate", "investment banker"],
                "confidence": 0.92
            },
            "private_equity_associate": {
                "canonical_name": "Private Equity Associate",
                "description": "Analyze and execute PE investments",
                "isco_unit_group": "2411",
                "synonyms": ["PE associate"],
                "confidence": 0.90
            },
            "equity_research_analyst": {
                "canonical_name": "Equity Research Analyst",
                "description": "Analyze stocks and provide investment recommendations",
                "isco_unit_group": "2411",
                "synonyms": ["research analyst", "sell-side analyst"],
                "confidence": 0.90
            },
            "fpa_manager": {
                "canonical_name": "FP&A Manager",
                "description": "Lead financial planning and analysis",
                "isco_unit_group": "2411",
                "synonyms": ["financial planning manager"],
                "confidence": 0.90
            },
            "treasury_manager": {
                "canonical_name": "Treasury Manager",
                "description": "Manage corporate cash and liquidity",
                "isco_unit_group": "2411",
                "synonyms": ["treasury analyst"],
                "confidence": 0.90
            },
            "credit_risk_analyst": {
                "canonical_name": "Credit Risk Analyst",
                "description": "Assess credit risk of borrowers",
                "isco_unit_group": "2411",
                "synonyms": ["credit analyst"],
                "confidence": 0.90
            },
            "actuary": {
                "canonical_name": "Actuary",
                "description": "Analyze financial risk using mathematics",
                "isco_unit_group": "2120",
                "synonyms": ["actuarial analyst"],
                "confidence": 0.95
            },
            "underwriter": {
                "canonical_name": "Underwriter",
                "description": "Assess risk for insurance policies",
                "isco_unit_group": "3321",
                "synonyms": ["insurance underwriter"],
                "confidence": 0.92
            },
            "tax_manager": {
                "canonical_name": "Tax Manager",
                "description": "Manage tax compliance and planning",
                "isco_unit_group": "2411",
                "synonyms": ["tax specialist"],
                "confidence": 0.92
            },
            "auditor": {
                "canonical_name": "Auditor",
                "description": "Examine financial records for accuracy",
                "isco_unit_group": "2411",
                "synonyms": ["internal auditor", "external auditor"],
                "confidence": 0.95
            },
        }
    },
    "hr_talent": {
        "parent": "professionals",
        "professions": {
            "hr_business_partner": {
                "canonical_name": "HR Business Partner",
                "description": "Align HR strategy with business goals",
                "isco_unit_group": "2423",
                "synonyms": ["HRBP"],
                "confidence": 0.92
            },
            "talent_acquisition_specialist": {
                "canonical_name": "Talent Acquisition Specialist",
                "description": "Recruit and hire talent",
                "isco_unit_group": "2423",
                "synonyms": ["recruiter", "TA specialist"],
                "confidence": 0.92
            },
            "compensation_benefits_manager": {
                "canonical_name": "Compensation & Benefits Manager",
                "description": "Design and manage compensation programs",
                "isco_unit_group": "1212",
                "synonyms": ["comp & ben manager"],
                "confidence": 0.90
            },
            "learning_development_specialist": {
                "canonical_name": "Learning & Development Specialist",
                "description": "Design and deliver training programs",
                "isco_unit_group": "2424",
                "synonyms": ["L&D specialist", "training specialist"],
                "confidence": 0.90
            },
            "organizational_development_consultant": {
                "canonical_name": "Organizational Development Consultant",
                "description": "Improve organizational effectiveness",
                "isco_unit_group": "2423",
                "synonyms": ["OD consultant"],
                "confidence": 0.88
            },
        }
    },
    "marketing_communications": {
        "parent": "professionals",
        "professions": {
            "brand_manager": {
                "canonical_name": "Brand Manager",
                "description": "Develop and manage brand strategy",
                "isco_unit_group": "1221",
                "synonyms": ["brand marketing manager"],
                "confidence": 0.92
            },
            "product_marketing_manager": {
                "canonical_name": "Product Marketing Manager",
                "description": "Market products and define positioning",
                "isco_unit_group": "1221",
                "synonyms": ["PMM"],
                "confidence": 0.92
            },
            "digital_marketing_manager": {
                "canonical_name": "Digital Marketing Manager",
                "description": "Lead digital marketing campaigns",
                "isco_unit_group": "1221",
                "synonyms": ["online marketing manager"],
                "confidence": 0.92
            },
            "content_strategist": {
                "canonical_name": "Content Strategist",
                "description": "Develop content strategy and governance",
                "isco_unit_group": "2431",
                "synonyms": ["content strategy"],
                "confidence": 0.88
            },
            "social_media_manager": {
                "canonical_name": "Social Media Manager",
                "description": "Manage social media presence and campaigns",
                "isco_unit_group": "2431",
                "synonyms": ["social media specialist"],
                "confidence": 0.92
            },
            "public_relations_manager": {
                "canonical_name": "Public Relations Manager",
                "description": "Manage public image and media relations",
                "isco_unit_group": "2432",
                "synonyms": ["PR manager"],
                "confidence": 0.92
            },
            "corporate_communications_manager": {
                "canonical_name": "Corporate Communications Manager",
                "description": "Lead internal and external communications",
                "isco_unit_group": "2432",
                "synonyms": ["comms manager"],
                "confidence": 0.90
            },
            "market_research_analyst": {
                "canonical_name": "Market Research Analyst",
                "description": "Research market trends and consumer behavior",
                "isco_unit_group": "2431",
                "synonyms": ["market researcher"],
                "confidence": 0.92
            },
        }
    },
    "legal_compliance": {
        "parent": "professionals",
        "professions": {
            "corporate_lawyer": {
                "canonical_name": "Corporate Lawyer",
                "description": "Advise on corporate legal matters",
                "isco_unit_group": "2611",
                "synonyms": ["corporate attorney", "business lawyer"],
                "confidence": 0.95
            },
            "compliance_manager": {
                "canonical_name": "Compliance Manager",
                "description": "Ensure regulatory compliance",
                "isco_unit_group": "2611",
                "synonyms": ["compliance officer"],
                "confidence": 0.92
            },
            "contracts_manager": {
                "canonical_name": "Contracts Manager",
                "description": "Manage contract lifecycle",
                "isco_unit_group": "2611",
                "synonyms": ["contract manager"],
                "confidence": 0.90
            },
            "paralegal": {
                "canonical_name": "Paralegal",
                "description": "Support lawyers with legal research",
                "isco_unit_group": "3411",
                "synonyms": ["legal assistant"],
                "confidence": 0.95
            },
            "policy_analyst": {
                "canonical_name": "Policy Analyst",
                "description": "Analyze and develop policies",
                "isco_unit_group": "2422",
                "synonyms": ["public policy analyst"],
                "confidence": 0.88
            },
            "government_relations_manager": {
                "canonical_name": "Government Relations Manager",
                "description": "Manage government and regulatory relationships",
                "isco_unit_group": "2422",
                "synonyms": ["GR manager", "lobbyist"],
                "confidence": 0.88
            },
            "esg_manager": {
                "canonical_name": "ESG Manager",
                "description": "Manage environmental, social, governance initiatives",
                "isco_unit_group": "2422",
                "synonyms": ["sustainability manager", "CSR manager"],
                "confidence": 0.88
            },
        }
    },
    "research_science": {
        "parent": "professionals",
        "professions": {
            "research_scientist": {
                "canonical_name": "Research Scientist",
                "description": "Conduct scientific research",
                "isco_unit_group": "2110",
                "synonyms": ["scientist", "researcher"],
                "confidence": 0.95
            },
            "clinical_research_associate": {
                "canonical_name": "Clinical Research Associate",
                "description": "Monitor clinical trials",
                "isco_unit_group": "2131",
                "synonyms": ["CRA"],
                "confidence": 0.90
            },
            "regulatory_affairs_specialist": {
                "canonical_name": "Regulatory Affairs Specialist",
                "description": "Ensure regulatory compliance for products",
                "isco_unit_group": "2131",
                "synonyms": ["RA specialist"],
                "confidence": 0.88
            },
            "economist": {
                "canonical_name": "Economist",
                "description": "Analyze economic data and trends",
                "isco_unit_group": "2631",
                "synonyms": ["economic analyst"],
                "confidence": 0.95
            },
        }
    },
    "healthcare_management": {
        "parent": "professionals",
        "professions": {
            "healthcare_administrator": {
                "canonical_name": "Healthcare Administrator",
                "description": "Manage healthcare facility operations",
                "isco_unit_group": "1342",
                "synonyms": ["hospital administrator"],
                "confidence": 0.92
            },
            "medical_affairs_manager": {
                "canonical_name": "Medical Affairs Manager",
                "description": "Bridge medical and commercial functions",
                "isco_unit_group": "2212",
                "synonyms": ["medical science liaison"],
                "confidence": 0.88
            },
            "health_informatics_specialist": {
                "canonical_name": "Health Informatics Specialist",
                "description": "Manage healthcare data systems",
                "isco_unit_group": "2511",
                "synonyms": ["clinical informatics specialist"],
                "confidence": 0.88
            },
            "pharmacovigilance_specialist": {
                "canonical_name": "Pharmacovigilance Specialist",
                "description": "Monitor drug safety",
                "isco_unit_group": "2262",
                "synonyms": ["drug safety specialist"],
                "confidence": 0.88
            },
        }
    },
    "quality_manufacturing": {
        "parent": "professionals",
        "professions": {
            "quality_assurance_manager": {
                "canonical_name": "Quality Assurance Manager",
                "description": "Oversee quality systems and processes",
                "isco_unit_group": "2141",
                "synonyms": ["QA manager"],
                "confidence": 0.92
            },
            "quality_engineer": {
                "canonical_name": "Quality Engineer",
                "description": "Design and implement quality systems",
                "isco_unit_group": "2141",
                "synonyms": ["QA engineer"],
                "confidence": 0.92
            },
            "industrial_engineer": {
                "canonical_name": "Industrial Engineer",
                "description": "Optimize processes and systems",
                "isco_unit_group": "2141",
                "synonyms": ["IE", "process engineer"],
                "confidence": 0.95
            },
            "manufacturing_engineer": {
                "canonical_name": "Manufacturing Engineer",
                "description": "Design and improve manufacturing processes",
                "isco_unit_group": "2141",
                "synonyms": ["production engineer"],
                "confidence": 0.92
            },
        }
    },
    "supply_chain": {
        "parent": "professionals",
        "professions": {
            "supply_chain_manager": {
                "canonical_name": "Supply Chain Manager",
                "description": "Oversee supply chain operations",
                "isco_unit_group": "1324",
                "synonyms": ["SCM manager"],
                "confidence": 0.92
            },
            "supply_chain_planner": {
                "canonical_name": "Supply Chain Planner",
                "description": "Plan supply chain activities",
                "isco_unit_group": "3323",
                "synonyms": ["demand planner"],
                "confidence": 0.90
            },
            "procurement_manager": {
                "canonical_name": "Procurement Manager",
                "description": "Manage purchasing and vendor relationships",
                "isco_unit_group": "1324",
                "synonyms": ["purchasing manager"],
                "confidence": 0.92
            },
        }
    },
    "design_creative": {
        "parent": "professionals",
        "professions": {
            "architect": {
                "canonical_name": "Architect",
                "description": "Design buildings and structures",
                "isco_unit_group": "2161",
                "synonyms": ["building architect"],
                "confidence": 0.95
            },
            "urban_planner": {
                "canonical_name": "Urban Planner",
                "description": "Plan urban development",
                "isco_unit_group": "2164",
                "synonyms": ["city planner", "town planner"],
                "confidence": 0.92
            },
            "interior_designer": {
                "canonical_name": "Interior Designer",
                "description": "Design interior spaces",
                "isco_unit_group": "2163",
                "synonyms": ["interior decorator"],
                "confidence": 0.92
            },
        }
    },
    "education_training": {
        "parent": "professionals",
        "professions": {
            "corporate_trainer": {
                "canonical_name": "Corporate Trainer",
                "description": "Deliver training programs in corporations",
                "isco_unit_group": "2351",
                "synonyms": ["business trainer"],
                "confidence": 0.90
            },
            "academic_advisor": {
                "canonical_name": "Academic Advisor",
                "description": "Guide students on academic matters",
                "isco_unit_group": "2359",
                "synonyms": ["student advisor"],
                "confidence": 0.88
            },
            "education_consultant": {
                "canonical_name": "Education Consultant",
                "description": "Advise on educational strategies",
                "isco_unit_group": "2351",
                "synonyms": ["educational consultant"],
                "confidence": 0.88
            },
            "instructional_designer": {
                "canonical_name": "Instructional Designer",
                "description": "Design educational content and programs",
                "isco_unit_group": "2351",
                "synonyms": ["learning designer"],
                "confidence": 0.88
            },
            "edtech_specialist": {
                "canonical_name": "EdTech Specialist",
                "description": "Implement educational technology",
                "isco_unit_group": "2351",
                "synonyms": ["educational technologist"],
                "confidence": 0.85
            },
        }
    },
    "psychology_social_work": {
        "parent": "professionals",
        "professions": {
            "io_psychologist": {
                "canonical_name": "I/O Psychologist",
                "description": "Apply psychology to workplace issues",
                "isco_unit_group": "2634",
                "synonyms": ["industrial organizational psychologist"],
                "confidence": 0.88
            },
            "counseling_psychologist": {
                "canonical_name": "Counseling Psychologist",
                "description": "Provide psychological counseling",
                "isco_unit_group": "2634",
                "synonyms": ["counselor"],
                "confidence": 0.92
            },
            "social_worker": {
                "canonical_name": "Social Worker",
                "description": "Help people cope with challenges",
                "isco_unit_group": "2635",
                "synonyms": ["case worker"],
                "confidence": 0.95
            },
        }
    },
}


def add_missing_professions(professions_data: Dict) -> int:
    """Add missing professions to professions.json."""
    added = 0
    professions = professions_data.get("professions", {})

    for group_key, group_data in MISSING_PROFESSIONS.items():
        parent_key = group_data["parent"]

        # Find or create parent category
        if parent_key not in professions:
            print(f"  Warning: Parent category '{parent_key}' not found, skipping group '{group_key}'")
            continue

        parent = professions[parent_key]
        if "subcategories" not in parent:
            parent["subcategories"] = {}

        # Add each profession
        for prof_key, prof_data in group_data["professions"].items():
            if prof_key not in parent["subcategories"]:
                parent["subcategories"][prof_key] = prof_data
                added += 1

    # Update metadata
    if "schema_metadata" in professions_data:
        professions_data["schema_metadata"]["last_updated"] = datetime.now().isoformat()

    return added


def main():
    """Main entry point."""
    import sys

    print("\n" + "="*80)
    print("ONTOLOGY INTEGRITY FIX SCRIPT")
    print(f"Started: {datetime.now().isoformat()}")
    print("="*80)

    apply_changes = "--apply" in sys.argv

    if not apply_changes:
        print("\nDRY RUN MODE - Use --apply to make changes")

    # 1. Fix industry names
    print("\n1. Fixing industry names in profession_to_industries.json...")
    p2i_data = load_json("profession_to_industries.json")
    industry_fixes = fix_industry_names(p2i_data)
    print(f"   Industry name fixes: {industry_fixes}")

    if apply_changes and industry_fixes > 0:
        p2i_data["schema_metadata"]["last_updated"] = datetime.now().isoformat()
        save_json("profession_to_industries.json", p2i_data)

    # 2. Add missing professions
    print("\n2. Adding missing professions to professions.json...")
    professions_data = load_json("professions.json")
    prof_added = add_missing_professions(professions_data)
    print(f"   Professions added: {prof_added}")

    if apply_changes and prof_added > 0:
        save_json("professions.json", professions_data)

    print("\n" + "="*80)
    print("SUMMARY")
    print("="*80)
    print(f"Industry name fixes: {industry_fixes}")
    print(f"Professions added: {prof_added}")

    if not apply_changes:
        print("\nRun with --apply to apply these changes")


if __name__ == "__main__":
    main()
