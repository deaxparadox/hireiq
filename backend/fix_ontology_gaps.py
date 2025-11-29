#!/usr/bin/env python3
"""
Fix Ontology Gaps Script
========================
Automatically adds missing synonyms to ontology files.
"""

import json
import os

os.chdir(os.path.dirname(os.path.abspath(__file__)))


# =============================================================================
# INDUSTRY FIXES - Map missing terms to existing categories
# =============================================================================

INDUSTRY_FIXES = {
    # Tech/Technology general terms -> Information Technology Services
    "information_technology_services": {
        "add_synonyms": ["tech", "technology", "software", "it"]
    },

    # Data terms -> Big Data Platforms
    "big_data_platforms": {
        "add_synonyms": ["data", "big data analytics"]
    },

    # Cloud providers -> Data Processing
    "data_processing": {
        "add_synonyms": ["aws", "amazon web services", "azure", "microsoft azure", "gcp", "google cloud platform", "cloud provider", "cloud infrastructure"]
    },

    # Security -> Cybersecurity
    "cybersecurity": {
        "add_synonyms": ["infosec", "information security", "it security", "cyber"]
    },

    # Fintech additions
    "financial_technology": {
        "add_synonyms": ["banking tech", "banking technology", "neobank", "neobanks"]
    },

    # Edtech
    "educational_technology": {
        "add_synonyms": ["education technology", "learning tech", "online learning"]
    },

    # Insurance tech -> need to add insurtech subcategory to finance
    "insurance": {
        "add_synonyms": ["insurtech", "insurance technology", "insuretech"]
    },

    # Legal tech -> need to add to professional services
    "legal": {
        "add_synonyms": ["legaltech", "legal technology", "legal tech", "law", "law firms"]
    },

    # HR tech
    "human_resources_consulting": {
        "add_synonyms": ["hrtech", "hr technology", "hr tech", "people tech", "people technology", "talent tech"]
    },

    # Marketing tech
    "advertising_agencies": {
        "add_synonyms": ["martech", "marketing technology", "marketing tech", "adtech", "advertising technology", "ad tech"]
    },

    # Clean/Green tech -> Climate Technology
    "climate_technology": {
        "add_synonyms": ["cleantech", "clean tech", "greentech", "green tech", "environmental tech"]
    },

    # Agtech/Foodtech
    "agricultural_technology": {
        "add_synonyms": ["agriculture technology", "agritech", "farming tech"]
    },
    "food_technology": {
        "add_synonyms": ["foodtech", "food tech", "food innovation"]
    },

    # Hardware/Electronics
    "computer_electronic": {
        "add_synonyms": ["hardware", "computer hardware", "electronic hardware", "tech hardware"]
    },

    # IoT
    "iot_digital_integration": {
        "add_synonyms": ["iot", "internet of things", "connected devices", "smart devices", "embedded systems", "embedded software"]
    },

    # Finance
    "investment_banking": {
        "add_synonyms": ["investment", "investments", "investment management"]
    },

    # Consulting
    "management_consulting": {
        "add_synonyms": ["strategy consulting", "consulting", "business consulting"]
    },

    # Healthcare
    "health_care_social": {
        "add_synonyms": ["health", "healthcare industry"]
    },

    # Pharma
    "biotechnology": {
        "add_synonyms": ["pharma", "pharmaceutical", "pharmaceuticals", "biopharma", "biopharmaceutical"]
    },

    # Retail/Commerce
    "retail_ecommerce": {
        "add_synonyms": ["commerce", "online commerce", "digital commerce"]
    },

    # Gaming
    "video_games": {
        "add_synonyms": ["games", "game development", "game studios"]
    },

    # Telecom
    "telecommunications": {
        "add_synonyms": ["telco", "telecom", "telcos"]
    },

    # Education/Academia
    "education": {
        "add_synonyms": ["academia", "academic", "universities", "higher education"]
    },

    # Nonprofit
    "nonprofit_social": {
        "add_synonyms": ["nonprofit", "non-profit", "ngo", "ngos", "charity", "charities"]
    },

    # Quantum
    "quantum_technology": {
        "add_synonyms": ["quantum", "quantum tech"]
    },

    # NFTs
    "nft_collectibles": {
        "add_synonyms": ["nfts", "nft marketplace", "digital collectibles"]
    },

    # Enterprise software
    "enterprise_software": {
        "add_synonyms": ["enterprise", "enterprise tech", "b2b software"]
    },

    # Developer tools
    "software_development": {
        "add_synonyms": ["developer tools", "devtools", "dev tools", "api", "apis", "developer platforms", "platform"]
    },
}

# Business model terms - add to cross_sector_themes
BUSINESS_MODEL_SYNONYMS = {
    "startup_ecosystem": {
        "add_synonyms": ["startup", "startups", "scaleup", "scaleups", "unicorn", "unicorns", "growth stage", "early stage"]
    },
    "b2b_services": {
        "add_synonyms": ["b2b", "business to business"]
    },
    "b2c_services": {
        "add_synonyms": ["b2c", "business to consumer", "consumer tech", "consumer technology"]
    }
}


# =============================================================================
# LOCATION FIXES
# =============================================================================

LOCATION_FIXES = {
    # US Cities - add to appropriate regions
    "new_york": {
        "add_synonyms": ["new york", "new york state", "ny state"]
    },

    # Need to add new US cities/regions
    "us_additional_cities": {
        "miami": ["miami", "south florida", "miami area"],
        "san_diego": ["san diego", "sd"],
        "portland": ["portland", "portland oregon", "pdx"],
        "phoenix": ["phoenix", "phoenix arizona", "phx"],
        "dallas": ["dallas", "dfw", "dallas fort worth", "dallas texas"],
        "raleigh_durham": ["raleigh", "raleigh durham", "research triangle", "rtp", "durham"],
        "charlotte": ["charlotte", "charlotte nc"],
        "minneapolis": ["minneapolis", "twin cities", "minneapolis st paul"],
        "detroit": ["detroit", "motor city", "detroit michigan"]
    },

    # US States/Regions
    "us_states_regions": {
        "california": ["california", "ca state"],
        "texas": ["texas", "tx"],
        "florida": ["florida", "fl"],
        "east_coast": ["east coast", "eastern us", "eastern united states"],
        "west_coast": ["west coast", "western us", "pacific coast"],
        "midwest": ["midwest", "midwestern us", "middle america"],
        "south": ["south", "southern us", "southeast", "southwest"]
    },

    # Europe
    "united_kingdom": {
        "add_synonyms": ["united kingdom", "great britain", "britain"]
    },
    "vienna": {
        "cities": ["vienna"],
        "synonyms": ["vienna", "wien"]
    },
    "austria": {
        "add_country": True,
        "synonyms": ["austria", "at"]
    },
    "prague": {
        "add_synonyms": ["czech republic", "czechia"]
    },
    "brussels": {
        "cities": ["brussels"],
        "synonyms": ["brussels", "bruxelles"]
    },
    "belgium": {
        "add_country": True,
        "synonyms": ["belgium", "be"]
    },

    # Asia
    "south_korea": {
        "add_synonyms": ["south korea", "rok", "republic of korea"]
    },

    # Middle East
    "uae": {
        "add_synonyms": ["abu dhabi"]
    },

    # Work arrangements - add to cross_location_themes
    "remote_work": {
        "add_synonyms": ["remote work", "fully remote", "100% remote"]
    },
    "hybrid_work": {
        "add_entry": True,
        "canonical_name": "Hybrid Work",
        "synonyms": ["hybrid", "hybrid work", "flexible", "flex work", "part remote"]
    },
    "onsite_work": {
        "add_entry": True,
        "canonical_name": "On-site Work",
        "synonyms": ["onsite", "on-site", "in-office", "in office", "office based"]
    },
    "global_work": {
        "add_synonyms": ["global", "worldwide", "international"]
    },

    # Global regions - add to global_regions
    "global_regions_additions": {
        "emea": ["emea", "europe middle east africa"],
        "north_america": ["north america", "na"],
        "asia": ["asia", "asian markets"]
    }
}


# =============================================================================
# SKILL FIXES
# =============================================================================

SKILL_FIXES = {
    # Programming Languages
    "programming_languages": {
        "C": {
            "add_synonyms": ["c", "c lang", "c programming"]
        },
        "MATLAB": {
            "add_skill": True,
            "id": "SK350",
            "synonyms": ["matlab", "mat lab"],
            "related": ["NumPy", "R"]
        },
        "Perl": {
            "add_skill": True,
            "id": "SK351",
            "synonyms": ["perl", "perl programming"],
            "related": ["Python", "Ruby"]
        },
        "Bash": {
            "add_skill": True,
            "id": "SK352",
            "synonyms": ["bash", "bash scripting", "shell", "shell scripting", "zsh"],
            "related": ["Linux", "Unix"]
        }
    },

    # Web Technologies
    "web_technologies": {
        "HTML": {
            "add_skill": True,
            "id": "SK360",
            "synonyms": ["html", "html5"],
            "related": ["CSS", "JavaScript"]
        },
        "CSS": {
            "add_skill": True,
            "id": "SK361",
            "synonyms": ["css", "css3", "sass", "scss", "less", "stylesheets"],
            "related": ["HTML", "JavaScript"]
        },
        "NoSQL": {
            "add_synonyms": ["nosql", "nosql databases", "document databases"]
        }
    },

    # Frameworks
    "frameworks": {
        "Express.js": {
            "add_skill": True,
            "id": "SK370",
            "synonyms": ["express", "expressjs", "express.js"],
            "related": ["Node.js", "JavaScript"]
        },
        "Flask": {
            "add_skill": True,
            "id": "SK369",
            "synonyms": ["flask", "flask framework", "flask python"],
            "related": ["Python", "Web Development"]
        },
        "Ruby on Rails": {
            "add_skill": True,
            "id": "SK371",
            "synonyms": ["rails", "ruby on rails", "ror"],
            "related": ["Ruby"]
        },
        "Laravel": {
            "add_skill": True,
            "id": "SK372",
            "synonyms": ["laravel", "laravel framework"],
            "related": ["PHP"]
        },
        ".NET": {
            "add_skill": True,
            "id": "SK373",
            "synonyms": ["dotnet", ".net", "dot net", ".net core", "asp.net"],
            "related": ["C#"]
        },
        "Nuxt.js": {
            "add_skill": True,
            "id": "SK374",
            "synonyms": ["nuxt", "nuxtjs", "nuxt.js"],
            "related": ["Vue.js"]
        },
        "Gatsby": {
            "add_skill": True,
            "id": "SK375",
            "synonyms": ["gatsby", "gatsbyjs"],
            "related": ["React", "GraphQL"]
        },
        "Svelte": {
            "add_skill": True,
            "id": "SK376",
            "synonyms": ["svelte", "sveltekit"],
            "related": ["JavaScript"]
        }
    },

    # Data Science Libraries
    "data_science": {
        "Keras": {
            "add_skill": True,
            "id": "SK380",
            "synonyms": ["keras"],
            "related": ["TensorFlow", "Deep Learning"]
        },
        "Pandas": {
            "add_synonyms": ["pandas", "pandas library"]
        },
        "SciPy": {
            "add_skill": True,
            "id": "SK381",
            "synonyms": ["scipy", "sci py"],
            "related": ["NumPy", "Python"]
        },
        "Matplotlib": {
            "add_skill": True,
            "id": "SK382",
            "synonyms": ["matplotlib", "mpl"],
            "related": ["NumPy", "Pandas"]
        }
    },

    # Data Engineering
    "data_engineering": {
        "Apache Hive": {
            "add_skill": True,
            "id": "SK390",
            "synonyms": ["hive", "apache hive", "hiveql"],
            "related": ["Hadoop", "SQL"]
        },
        "dbt": {
            "add_skill": True,
            "id": "SK391",
            "synonyms": ["dbt", "data build tool"],
            "related": ["SQL", "Data Modeling"]
        },
        "Snowflake": {
            "add_skill": True,
            "id": "SK392",
            "synonyms": ["snowflake", "snowflake db"],
            "related": ["SQL", "Cloud"]
        },
        "Databricks": {
            "add_skill": True,
            "id": "SK395",
            "synonyms": ["databricks", "databricks platform", "databricks lakehouse"],
            "related": ["Apache Spark", "Data Engineering", "Machine Learning"]
        },
        "Redshift": {
            "add_skill": True,
            "id": "SK393",
            "synonyms": ["redshift", "amazon redshift", "aws redshift"],
            "related": ["SQL", "AWS"]
        },
        "Metabase": {
            "add_skill": True,
            "id": "SK394",
            "synonyms": ["metabase"],
            "related": ["SQL", "BI"]
        }
    },

    # AI/ML
    "ai_ml": {
        "LLM": {
            "add_synonyms": ["llm", "large language model"]
        },
        "GPT": {
            "add_skill": True,
            "id": "SK400",
            "synonyms": ["gpt", "gpt-4", "gpt-3", "chatgpt", "openai"],
            "related": ["LLM", "NLP"]
        },
        "Transformers": {
            "add_synonyms": ["transformers", "transformer models", "huggingface transformers"]
        }
    },

    # DevOps/CI-CD
    "devops": {
        "Jenkins": {
            "add_skill": True,
            "id": "SK410",
            "synonyms": ["jenkins", "jenkins ci"],
            "related": ["CI/CD", "DevOps"]
        },
        "CI/CD": {
            "add_synonyms": ["cicd", "ci cd", "continuous integration", "continuous deployment"]
        },
        "GitHub Actions": {
            "add_skill": True,
            "id": "SK411",
            "synonyms": ["github actions", "gh actions"],
            "related": ["GitHub", "CI/CD"]
        },
        "GitLab CI": {
            "add_skill": True,
            "id": "SK412",
            "synonyms": ["gitlab ci", "gitlab ci/cd"],
            "related": ["GitLab", "CI/CD"]
        }
    },

    # Systems/Infrastructure
    "systems": {
        "Linux": {
            "add_skill": True,
            "id": "SK420",
            "synonyms": ["linux", "linux administration", "ubuntu", "centos", "redhat", "rhel", "debian"],
            "related": ["Unix", "System Administration"]
        },
        "Unix": {
            "add_skill": True,
            "id": "SK421",
            "synonyms": ["unix", "unix administration"],
            "related": ["Linux"]
        },
        "Windows Server": {
            "add_skill": True,
            "id": "SK422",
            "synonyms": ["windows server", "windows administration", "active directory"],
            "related": ["System Administration"]
        },
        "Nginx": {
            "add_skill": True,
            "id": "SK423",
            "synonyms": ["nginx", "nginx server"],
            "related": ["Web Server", "Load Balancing"]
        },
        "Apache": {
            "add_synonyms": ["apache", "apache http server", "httpd"]
        },
        "Load Balancing": {
            "add_skill": True,
            "id": "SK424",
            "synonyms": ["load balancing", "load balancer", "lb"],
            "related": ["Nginx", "AWS"]
        }
    },

    # Databases
    "databases": {
        "PostgreSQL": {
            "add_skill": True,
            "id": "SK430",
            "synonyms": ["postgresql", "postgres", "psql"],
            "related": ["SQL"]
        },
        "MySQL": {
            "add_skill": True,
            "id": "SK431",
            "synonyms": ["mysql", "mariadb"],
            "related": ["SQL"]
        },
        "MongoDB": {
            "add_skill": True,
            "id": "SK432",
            "synonyms": ["mongodb", "mongo"],
            "related": ["NoSQL"]
        },
        "Elasticsearch": {
            "add_skill": True,
            "id": "SK433",
            "synonyms": ["elasticsearch", "elastic search", "elk"],
            "related": ["Search", "NoSQL"]
        },
        "Cassandra": {
            "add_skill": True,
            "id": "SK434",
            "synonyms": ["cassandra", "apache cassandra"],
            "related": ["NoSQL"]
        },
        "DynamoDB": {
            "add_skill": True,
            "id": "SK435",
            "synonyms": ["dynamodb", "amazon dynamodb", "aws dynamodb"],
            "related": ["NoSQL", "AWS"]
        },
        "Oracle": {
            "add_skill": True,
            "id": "SK436",
            "synonyms": ["oracle", "oracle db", "oracle database"],
            "related": ["SQL"]
        },
        "SQL Server": {
            "add_skill": True,
            "id": "SK437",
            "synonyms": ["sql server", "mssql", "microsoft sql server"],
            "related": ["SQL"]
        },
        "SQLite": {
            "add_skill": True,
            "id": "SK438",
            "synonyms": ["sqlite", "sqlite3"],
            "related": ["SQL"]
        },
        "Neo4j": {
            "add_skill": True,
            "id": "SK439",
            "synonyms": ["neo4j", "graph database"],
            "related": ["Graph", "NoSQL"]
        },
        "GraphQL": {
            "add_skill": True,
            "id": "SK440",
            "synonyms": ["graphql", "graph ql"],
            "related": ["API", "Apollo"]
        }
    },

    # Mobile
    "mobile": {
        "iOS Development": {
            "add_synonyms": ["ios", "iphone development"]
        },
        "Android Development": {
            "add_synonyms": ["android"]
        },
        "Xamarin": {
            "add_skill": True,
            "id": "SK450",
            "synonyms": ["xamarin"],
            "related": ["C#", "Mobile"]
        },
        "Objective-C": {
            "add_skill": True,
            "id": "SK451",
            "synonyms": ["objective-c", "obj-c", "objc"],
            "related": ["iOS", "Swift"]
        }
    },

    # Design
    "design": {
        "Adobe XD": {
            "add_synonyms": ["adobe xd", "xd"]
        },
        "UI/UX Design": {
            "add_synonyms": ["ui/ux", "ui ux", "uiux"]
        },
        "Product Design": {
            "add_skill": True,
            "id": "SK460",
            "synonyms": ["product design", "digital product design"],
            "related": ["UI Design", "UX Design"]
        }
    },

    # Soft Skills
    "soft_skills": {
        "Management": {
            "add_skill": True,
            "id": "SK468",
            "synonyms": ["management", "people management", "team management", "managing teams"],
            "related": ["Leadership", "Communication"]
        },
        "Presentation Skills": {
            "add_synonyms": ["presentation", "presentations", "public speaking"]
        },
        "Analytical Thinking": {
            "add_skill": True,
            "id": "SK469",
            "synonyms": ["analytical", "analytical skills", "analysis", "analytical thinking", "critical analysis"],
            "related": ["Problem Solving", "Critical Thinking"]
        },
        "Negotiation": {
            "add_skill": True,
            "id": "SK470",
            "synonyms": ["negotiation", "negotiation skills", "deal making"],
            "related": ["Communication", "Sales"]
        },
        "Conflict Resolution": {
            "add_skill": True,
            "id": "SK471",
            "synonyms": ["conflict resolution", "dispute resolution", "mediation"],
            "related": ["Communication", "Leadership"]
        }
    },

    # Business Tools
    "business_tools": {
        "PowerPoint": {
            "add_skill": True,
            "id": "SK480",
            "synonyms": ["powerpoint", "ppt", "microsoft powerpoint"],
            "related": ["Presentation Skills", "Microsoft Office"]
        },
        "Word": {
            "add_skill": True,
            "id": "SK481",
            "synonyms": ["word", "microsoft word", "ms word"],
            "related": ["Microsoft Office"]
        },
        "Google Sheets": {
            "add_skill": True,
            "id": "SK482",
            "synonyms": ["google sheets", "gsheets"],
            "related": ["Excel", "Google Workspace"]
        },
        "Salesforce": {
            "add_skill": True,
            "id": "SK483",
            "synonyms": ["salesforce", "sfdc", "salesforce crm"],
            "related": ["CRM", "Sales"]
        },
        "HubSpot": {
            "add_skill": True,
            "id": "SK484",
            "synonyms": ["hubspot", "hubspot crm"],
            "related": ["CRM", "Marketing"]
        },
        "Jira": {
            "add_skill": True,
            "id": "SK485",
            "synonyms": ["jira", "atlassian jira"],
            "related": ["Project Management", "Agile"]
        },
        "Confluence": {
            "add_skill": True,
            "id": "SK486",
            "synonyms": ["confluence", "atlassian confluence"],
            "related": ["Documentation", "Jira"]
        }
    },

    # Consulting
    "consulting_skills": {
        "Consulting": {
            "add_skill": True,
            "id": "SK490",
            "synonyms": ["consulting", "consultancy", "advisory"],
            "related": ["Strategy", "Business Analysis"]
        },
        "Client Management": {
            "add_skill": True,
            "id": "SK491",
            "synonyms": ["client management", "client relations", "account management"],
            "related": ["Communication", "Sales"]
        }
    }
}


# =============================================================================
# PROFESSION FIXES
# =============================================================================

PROFESSION_FIXES = {
    # Software Engineering
    "software_engineering": {
        "software_engineer": {
            "add_synonyms": ["software developer", "swe", "sde", "software dev", "dev"]
        },
        "frontend_developer": {
            "add_synonyms": ["frontend engineer", "front-end developer", "front-end engineer", "fe developer", "fe engineer"]
        },
        "backend_developer": {
            "add_synonyms": ["backend engineer", "back-end developer", "back-end engineer", "be developer", "be engineer"]
        },
        "fullstack_developer": {
            "add_synonyms": ["fullstack engineer", "full-stack developer", "full-stack engineer", "fs developer"]
        },
        "mobile_developer": {
            "add_synonyms": ["mobile engineer", "ios developer", "android developer", "app developer"]
        }
    },

    # DevOps/Infrastructure
    "devops_infrastructure": {
        "devops_engineer": {
            "add_synonyms": ["sre", "site reliability engineer", "infrastructure engineer", "platform engineer"]
        },
        "systems_administrator": {
            "add_synonyms": ["systems engineer", "system administrator", "sysadmin"]
        }
    },

    # QA/Testing
    "qa_testing": {
        "qa_engineer": {
            "add_synonyms": ["qa engineer", "test engineer", "sdet", "quality assurance", "quality assurance engineer", "qa analyst", "tester"]
        }
    },

    # Security
    "security": {
        "security_engineer": {
            "add_synonyms": ["cybersecurity engineer", "infosec engineer", "security analyst", "security specialist"]
        }
    },

    # Hardware/Embedded
    "hardware_embedded": {
        "embedded_engineer": {
            "add_synonyms": ["embedded engineer", "embedded software engineer", "firmware engineer", "embedded developer"]
        },
        "hardware_engineer": {
            "add_synonyms": ["hardware engineer", "hw engineer", "electronic engineer"]
        }
    },

    # Data
    "data_roles": {
        "data_engineer": {
            "add_synonyms": ["data engineer", "de", "data infrastructure engineer", "analytics engineer", "bi developer", "bi engineer"]
        },
        "machine_learning_engineer": {
            "add_synonyms": ["ml engineer", "ai engineer", "applied ml engineer"]
        },
        "research_scientist": {
            "add_synonyms": ["applied scientist", "research engineer", "ml researcher", "ai researcher"]
        }
    },

    # Product
    "product_roles": {
        "product_manager": {
            "add_synonyms": ["product manager", "pm", "product owner", "po"]
        },
        "program_manager": {
            "add_synonyms": ["program manager", "technical program manager", "tpm", "pgm"]
        }
    },

    # Design
    "design_roles": {
        "ux_designer": {
            "add_synonyms": ["ux researcher", "user researcher", "design researcher"]
        }
    },

    # Management
    "management_roles": {
        "engineering_manager": {
            "add_synonyms": ["engineering manager", "em", "tech lead", "team lead", "technical lead"]
        },
        "director": {
            "add_synonyms": ["director of engineering", "engineering director", "vp engineering", "vp of engineering", "vice president of engineering"]
        },
        "executive": {
            "add_synonyms": ["cto", "chief technology officer", "cio", "chief information officer", "head of engineering", "head of product", "vp product", "cpo", "chief product officer"]
        }
    },

    # Consulting/Business
    "consulting_business": {
        "consultant": {
            "add_profession": True,
            "canonical_name": "Consultant",
            "synonyms": ["consultant", "management consultant", "strategy consultant", "business consultant", "senior consultant", "associate consultant"]
        },
        "business_development": {
            "add_synonyms": ["business development", "bd", "biz dev", "business development manager"]
        },
        "sales_engineer": {
            "add_synonyms": ["sales engineer", "solutions engineer", "se", "pre-sales engineer", "presales"]
        },
        "account_executive": {
            "add_synonyms": ["account executive", "ae", "account manager", "am"]
        },
        "customer_success": {
            "add_synonyms": ["customer success", "csm", "customer success manager", "client success"]
        }
    },

    # Marketing
    "marketing_roles": {
        "marketing_manager": {
            "add_synonyms": ["growth manager", "growth marketer", "product marketing", "product marketing manager", "pmm"]
        }
    },

    # Technical Writing/DevRel
    "tech_writing_devrel": {
        "technical_writer": {
            "add_synonyms": ["technical writer", "tech writer", "documentation specialist"]
        },
        "developer_advocate": {
            "add_synonyms": ["developer advocate", "developer relations", "devrel", "dev advocate", "developer evangelist"]
        }
    },

    # Project Management
    "project_management": {
        "scrum_master": {
            "add_synonyms": ["scrum master", "agile coach", "scrum coach"]
        },
        "project_manager": {
            "add_synonyms": ["project manager", "pjm", "delivery manager"]
        },
        "implementation_engineer": {
            "add_synonyms": ["implementation engineer", "implementation specialist", "solutions consultant"]
        }
    }
}


def apply_industry_fixes():
    """Apply fixes to industries.json"""
    print("\n=== Fixing Industries ===")

    with open('ontologies/industries.json', 'r') as f:
        data = json.load(f)

    fixes_applied = 0

    # Fix main industries and subcategories
    for sector_key, sector in data.get('industries', {}).items():
        if sector_key in INDUSTRY_FIXES:
            fix = INDUSTRY_FIXES[sector_key]
            existing = set(s.lower() for s in sector.get('synonyms', []))
            new_synonyms = [s for s in fix.get('add_synonyms', []) if s.lower() not in existing]
            if new_synonyms:
                sector['synonyms'] = sector.get('synonyms', []) + new_synonyms
                print(f"  Added {len(new_synonyms)} synonyms to {sector_key}")
                fixes_applied += len(new_synonyms)

        # Check subcategories
        for subcat_key, subcat in sector.get('subcategories', {}).items():
            if subcat_key in INDUSTRY_FIXES:
                fix = INDUSTRY_FIXES[subcat_key]
                existing = set(s.lower() for s in subcat.get('synonyms', []))
                new_synonyms = [s for s in fix.get('add_synonyms', []) if s.lower() not in existing]
                if new_synonyms:
                    subcat['synonyms'] = subcat.get('synonyms', []) + new_synonyms
                    print(f"  Added {len(new_synonyms)} synonyms to {subcat_key}")
                    fixes_applied += len(new_synonyms)

    # Fix cross-sector themes
    for theme_key, theme in data.get('cross_sector_themes', {}).items():
        if theme_key in INDUSTRY_FIXES:
            fix = INDUSTRY_FIXES[theme_key]
            existing = set(s.lower() for s in theme.get('synonyms', []))
            new_synonyms = [s for s in fix.get('add_synonyms', []) if s.lower() not in existing]
            if new_synonyms:
                theme['synonyms'] = theme.get('synonyms', []) + new_synonyms
                print(f"  Added {len(new_synonyms)} synonyms to cross-sector {theme_key}")
                fixes_applied += len(new_synonyms)

        # Check subcategories within themes
        for subcat_key, subcat in theme.get('subcategories', {}).items():
            if subcat_key in INDUSTRY_FIXES:
                fix = INDUSTRY_FIXES[subcat_key]
                existing = set(s.lower() for s in subcat.get('synonyms', []))
                new_synonyms = [s for s in fix.get('add_synonyms', []) if s.lower() not in existing]
                if new_synonyms:
                    subcat['synonyms'] = subcat.get('synonyms', []) + new_synonyms
                    print(f"  Added {len(new_synonyms)} synonyms to {subcat_key}")
                    fixes_applied += len(new_synonyms)

    # Fix emerging sectors
    for sector_key, sector in data.get('emerging_sectors', {}).items():
        if sector_key in INDUSTRY_FIXES:
            fix = INDUSTRY_FIXES[sector_key]
            existing = set(s.lower() for s in sector.get('synonyms', []))
            new_synonyms = [s for s in fix.get('add_synonyms', []) if s.lower() not in existing]
            if new_synonyms:
                sector['synonyms'] = sector.get('synonyms', []) + new_synonyms
                print(f"  Added {len(new_synonyms)} synonyms to emerging {sector_key}")
                fixes_applied += len(new_synonyms)

    # Add business model synonyms to cross_sector_themes
    if 'cross_sector_themes' not in data:
        data['cross_sector_themes'] = {}

    for theme_key, theme_data in BUSINESS_MODEL_SYNONYMS.items():
        if theme_key not in data['cross_sector_themes']:
            # Add new theme
            data['cross_sector_themes'][theme_key] = {
                "canonical_name": theme_key.replace('_', ' ').title(),
                "synonyms": theme_data['add_synonyms'],
                "keywords": theme_data['add_synonyms']
            }
            print(f"  Added new cross-sector theme: {theme_key}")
            fixes_applied += len(theme_data['add_synonyms'])
        else:
            existing = set(s.lower() for s in data['cross_sector_themes'][theme_key].get('synonyms', []))
            new_synonyms = [s for s in theme_data['add_synonyms'] if s.lower() not in existing]
            if new_synonyms:
                data['cross_sector_themes'][theme_key]['synonyms'] = data['cross_sector_themes'][theme_key].get('synonyms', []) + new_synonyms
                print(f"  Added {len(new_synonyms)} synonyms to {theme_key}")
                fixes_applied += len(new_synonyms)

    with open('ontologies/industries.json', 'w') as f:
        json.dump(data, f, indent=2)

    print(f"\n  Total industry fixes applied: {fixes_applied}")
    return fixes_applied


def apply_location_fixes():
    """Apply fixes to locations.json"""
    print("\n=== Fixing Locations ===")

    with open('ontologies/locations.json', 'r') as f:
        data = json.load(f)

    fixes_applied = 0

    # Fix existing regions
    for country_key, country in data.get('locations', {}).items():
        for region_key, region in country.get('regions', {}).items():
            if region_key in LOCATION_FIXES and 'add_synonyms' in LOCATION_FIXES[region_key]:
                fix = LOCATION_FIXES[region_key]
                existing = set(s.lower() for s in region.get('synonyms', []))
                new_synonyms = [s for s in fix['add_synonyms'] if s.lower() not in existing]
                if new_synonyms:
                    region['synonyms'] = region.get('synonyms', []) + new_synonyms
                    print(f"  Added {len(new_synonyms)} synonyms to {region_key}")
                    fixes_applied += len(new_synonyms)

    # Add new US regions/cities
    if 'united_states' in data.get('locations', {}):
        us_regions = data['locations']['united_states'].get('regions', {})

        # Add missing cities as new regions
        new_us_cities = LOCATION_FIXES.get('us_additional_cities', {})
        for city_key, synonyms in new_us_cities.items():
            if city_key not in us_regions:
                us_regions[city_key] = {
                    "canonical_name": synonyms[0].title(),
                    "cities": [synonyms[0].title()],
                    "synonyms": synonyms
                }
                print(f"  Added new US region: {city_key}")
                fixes_applied += len(synonyms)

        # Add US states/regions
        us_states = LOCATION_FIXES.get('us_states_regions', {})
        for state_key, synonyms in us_states.items():
            if state_key not in us_regions:
                us_regions[state_key] = {
                    "canonical_name": synonyms[0].title(),
                    "synonyms": synonyms
                }
                print(f"  Added new US state/region: {state_key}")
                fixes_applied += len(synonyms)

    # Fix cross_location_themes
    if 'cross_location_themes' not in data:
        data['cross_location_themes'] = {}

    themes = data['cross_location_themes']

    # Add remote work synonyms
    if 'remote_work' in themes and 'add_synonyms' in LOCATION_FIXES.get('remote_work', {}):
        fix = LOCATION_FIXES['remote_work']
        existing = set(s.lower() for s in themes['remote_work'].get('synonyms', []))
        new_synonyms = [s for s in fix['add_synonyms'] if s.lower() not in existing]
        if new_synonyms:
            themes['remote_work']['synonyms'] = themes['remote_work'].get('synonyms', []) + new_synonyms
            print(f"  Added {len(new_synonyms)} synonyms to remote_work")
            fixes_applied += len(new_synonyms)

    # Add hybrid work theme
    if 'hybrid_work' not in themes:
        fix = LOCATION_FIXES.get('hybrid_work', {})
        if fix.get('add_entry'):
            themes['hybrid_work'] = {
                "canonical_name": fix['canonical_name'],
                "description": "Flexible work arrangements combining remote and office work",
                "synonyms": fix['synonyms'],
                "database_behavior": "flexible_location"
            }
            print(f"  Added new theme: hybrid_work")
            fixes_applied += len(fix['synonyms'])

    # Add onsite work theme
    if 'onsite_work' not in themes:
        fix = LOCATION_FIXES.get('onsite_work', {})
        if fix.get('add_entry'):
            themes['onsite_work'] = {
                "canonical_name": fix['canonical_name'],
                "description": "In-office work arrangements",
                "synonyms": fix['synonyms'],
                "database_behavior": "requires_location"
            }
            print(f"  Added new theme: onsite_work")
            fixes_applied += len(fix['synonyms'])

    # Fix global tech hubs
    if 'global_tech_hubs' in themes:
        fix = LOCATION_FIXES.get('global_work', {})
        if 'add_synonyms' in fix:
            existing = set(s.lower() for s in themes['global_tech_hubs'].get('synonyms', []))
            new_synonyms = [s for s in fix['add_synonyms'] if s.lower() not in existing]
            if new_synonyms:
                themes['global_tech_hubs']['synonyms'] = themes['global_tech_hubs'].get('synonyms', []) + new_synonyms
                print(f"  Added {len(new_synonyms)} synonyms to global_tech_hubs")
                fixes_applied += len(new_synonyms)

    # Add global regions
    if 'global_regions' not in data:
        data['global_regions'] = {}

    global_regions = LOCATION_FIXES.get('global_regions_additions', {})
    for region_key, synonyms in global_regions.items():
        if region_key not in data['global_regions']:
            data['global_regions'][region_key] = {
                "canonical_name": synonyms[0].upper() if len(synonyms[0]) <= 4 else synonyms[0].title(),
                "synonyms": synonyms
            }
            print(f"  Added global region: {region_key}")
            fixes_applied += len(synonyms)

    with open('ontologies/locations.json', 'w') as f:
        json.dump(data, f, indent=2)

    print(f"\n  Total location fixes applied: {fixes_applied}")
    return fixes_applied


def apply_skill_fixes():
    """Apply fixes to skills.json"""
    print("\n=== Fixing Skills ===")

    with open('ontologies/skills.json', 'r') as f:
        data = json.load(f)

    fixes_applied = 0

    # Build skill name -> skill reference map
    skill_map = {}
    for cat_key, category in data.get('categories', {}).items():
        for subcat_key, subcategory in category.get('subcategories', {}).items():
            for skill in subcategory.get('skills', []):
                skill_map[skill['name'].lower()] = skill

    # Apply fixes
    for category_name, category_fixes in SKILL_FIXES.items():
        for skill_name, fix in category_fixes.items():
            skill_name_lower = skill_name.lower()

            if 'add_synonyms' in fix:
                # Find and update existing skill
                if skill_name_lower in skill_map:
                    skill = skill_map[skill_name_lower]
                    existing = set(s.lower() for s in skill.get('synonyms', []))
                    new_synonyms = [s for s in fix['add_synonyms'] if s.lower() not in existing]
                    if new_synonyms:
                        skill['synonyms'] = skill.get('synonyms', []) + new_synonyms
                        print(f"  Added {len(new_synonyms)} synonyms to {skill_name}")
                        fixes_applied += len(new_synonyms)

            elif fix.get('add_skill'):
                # Add new skill - find appropriate category
                target_category = None
                target_subcategory = None

                # Map category names to actual category keys
                category_mapping = {
                    'programming_languages': ('technical', 'programming'),
                    'web_technologies': ('technical', 'web_development'),
                    'frameworks': ('technical', 'frameworks_libraries'),
                    'data_science': ('data', 'data_science'),
                    'data_engineering': ('data', 'data_engineering'),
                    'ai_ml': ('data', 'machine_learning'),
                    'devops': ('technical', 'devops'),
                    'systems': ('technical', 'systems_infrastructure'),
                    'databases': ('technical', 'databases'),
                    'mobile': ('technical', 'mobile_development'),
                    'design': ('design', 'ux_ui_design'),
                    'soft_skills': ('soft_skills', 'communication'),
                    'business_tools': ('business', 'tools'),
                    'consulting_skills': ('business', 'consulting')
                }

                if category_name in category_mapping:
                    cat_key, subcat_key = category_mapping[category_name]

                    # Ensure category exists
                    if cat_key not in data['categories']:
                        data['categories'][cat_key] = {
                            "name": cat_key.replace('_', ' ').title(),
                            "subcategories": {}
                        }

                    # Ensure subcategory exists
                    if subcat_key not in data['categories'][cat_key]['subcategories']:
                        data['categories'][cat_key]['subcategories'][subcat_key] = {
                            "name": subcat_key.replace('_', ' ').title(),
                            "skills": []
                        }

                    target_subcategory = data['categories'][cat_key]['subcategories'][subcat_key]

                    # Check if skill already exists
                    existing_names = [s['name'].lower() for s in target_subcategory.get('skills', [])]
                    if skill_name.lower() not in existing_names:
                        new_skill = {
                            "id": fix['id'],
                            "name": skill_name,
                            "synonyms": fix.get('synonyms', []),
                            "related_skills": fix.get('related', [])
                        }
                        target_subcategory['skills'].append(new_skill)
                        print(f"  Added new skill: {skill_name}")
                        fixes_applied += 1

    with open('ontologies/skills.json', 'w') as f:
        json.dump(data, f, indent=2)

    print(f"\n  Total skill fixes applied: {fixes_applied}")
    return fixes_applied


def apply_profession_fixes():
    """Apply fixes to professions.json"""
    print("\n=== Fixing Professions ===")

    with open('ontologies/professions.json', 'r') as f:
        data = json.load(f)

    fixes_applied = 0

    # Build profession name -> profession reference map
    profession_map = {}

    for major_key, major in data.get('professions', {}).items():
        profession_map[major_key.lower()] = major
        for subcat_key, subcat in major.get('subcategories', {}).items():
            profession_map[subcat_key.lower()] = subcat
            for niche_key, niche in subcat.get('niches', {}).items():
                profession_map[niche_key.lower()] = niche

    # Apply fixes
    for category_name, category_fixes in PROFESSION_FIXES.items():
        for prof_name, fix in category_fixes.items():
            prof_name_lower = prof_name.lower()

            if 'add_synonyms' in fix:
                # Find and update existing profession
                if prof_name_lower in profession_map:
                    profession = profession_map[prof_name_lower]
                    existing = set(s.lower() for s in profession.get('synonyms', []))
                    new_synonyms = [s for s in fix['add_synonyms'] if s.lower() not in existing]
                    if new_synonyms:
                        profession['synonyms'] = profession.get('synonyms', []) + new_synonyms
                        print(f"  Added {len(new_synonyms)} synonyms to {prof_name}")
                        fixes_applied += len(new_synonyms)

            elif fix.get('add_profession'):
                # Add new profession to business_and_administration major group
                target_major = 'business_and_administration'
                if target_major in data.get('professions', {}):
                    # Add to consulting subcategory if exists, else create
                    target_subcat = 'management_consulting'
                    major = data['professions'][target_major]
                    if 'subcategories' not in major:
                        major['subcategories'] = {}

                    if target_subcat not in major['subcategories']:
                        major['subcategories'][target_subcat] = {
                            "canonical_name": "Management Consulting",
                            "description": "Management and strategy consulting professionals",
                            "synonyms": fix.get('synonyms', []),
                            "niches": {}
                        }
                        print(f"  Added new subcategory: {target_subcat}")
                        fixes_applied += len(fix.get('synonyms', []))
                    else:
                        # Add synonyms to existing
                        existing = set(s.lower() for s in major['subcategories'][target_subcat].get('synonyms', []))
                        new_synonyms = [s for s in fix.get('synonyms', []) if s.lower() not in existing]
                        if new_synonyms:
                            major['subcategories'][target_subcat]['synonyms'] = major['subcategories'][target_subcat].get('synonyms', []) + new_synonyms
                            print(f"  Added {len(new_synonyms)} synonyms to {target_subcat}")
                            fixes_applied += len(new_synonyms)

    with open('ontologies/professions.json', 'w') as f:
        json.dump(data, f, indent=2)

    print(f"\n  Total profession fixes applied: {fixes_applied}")
    return fixes_applied


if __name__ == "__main__":
    print("="*60)
    print("  ONTOLOGY GAP FIXER")
    print("="*60)

    total_fixes = 0
    total_fixes += apply_industry_fixes()
    total_fixes += apply_location_fixes()
    total_fixes += apply_skill_fixes()
    total_fixes += apply_profession_fixes()

    print("\n" + "="*60)
    print(f"  TOTAL FIXES APPLIED: {total_fixes}")
    print("="*60)
    print("\nRun test_ontology_coverage.py to verify coverage improvements.")
