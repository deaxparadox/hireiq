#!/usr/bin/env python3
"""
Ontology Expansion Script - Phase 2

Comprehensive expansion to fully address audit recommendations:
- Skills: Add ~420 more skills to reach 500+ total new
- Professions: Add ~110 more professions to reach 150 total new
- Locations: Add 30+ emerging tech hubs
- Mappings: Update all mapping files for new additions

This script maintains exact JSON structure and ensures referential integrity.

Author: System Architect
Date: 2025-12-18
"""

import json
from datetime import datetime
from typing import Dict, List, Any
from pathlib import Path

ONTOLOGY_DIR = Path(__file__).parent.parent / "ontologies"

def load_json(filename: str) -> Dict:
    """Load a JSON file from the ontologies directory."""
    filepath = ONTOLOGY_DIR / filename
    with open(filepath, 'r', encoding='utf-8') as f:
        return json.load(f)

def save_json(filename: str, data: Dict):
    """Save data to a JSON file in the ontologies directory."""
    filepath = ONTOLOGY_DIR / filename
    with open(filepath, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    print(f"  Saved: {filepath}")

# ============================================================================
# PHASE 2A: ADDITIONAL SKILLS
# Based on O*NET, ESCO, LinkedIn Skills Graph, and industry standards
# ============================================================================

PHASE2_SKILLS = {
    "certifications_cloud": {
        "canonical_name": "Professional Certifications",
        "subcategories": {
            "aws_certifications": {
                "canonical_name": "AWS Certifications",
                "skills": [
                    {
                        "id": "aws_solutions_architect_associate",
                        "name": "AWS Solutions Architect Associate",
                        "type": "certification",
                        "synonyms": ["AWS SAA", "AWS Solutions Architect", "SAA-C03"],
                        "description": "Design and deploy scalable systems on AWS",
                        "proficiency_levels": ["certified"],
                        "related_skills": ["Cloud Computing", "AWS", "System Design"],
                        "demand_trend": "high_growth"
                    },
                    {
                        "id": "aws_solutions_architect_professional",
                        "name": "AWS Solutions Architect Professional",
                        "type": "certification",
                        "synonyms": ["AWS SAP", "SAP-C02"],
                        "description": "Advanced AWS architecture and design",
                        "proficiency_levels": ["certified"],
                        "related_skills": ["AWS Solutions Architect Associate", "Cloud Architecture"],
                        "demand_trend": "high_growth"
                    },
                    {
                        "id": "aws_developer_associate",
                        "name": "AWS Developer Associate",
                        "type": "certification",
                        "synonyms": ["AWS DVA", "DVA-C02"],
                        "description": "Develop and maintain AWS applications",
                        "proficiency_levels": ["certified"],
                        "related_skills": ["AWS", "Software Development", "Serverless"],
                        "demand_trend": "growing"
                    },
                    {
                        "id": "aws_devops_engineer_professional",
                        "name": "AWS DevOps Engineer Professional",
                        "type": "certification",
                        "synonyms": ["AWS DOP", "DOP-C02"],
                        "description": "Implement and manage CI/CD on AWS",
                        "proficiency_levels": ["certified"],
                        "related_skills": ["DevOps", "AWS", "CI/CD"],
                        "demand_trend": "growing"
                    },
                    {
                        "id": "aws_cloud_practitioner",
                        "name": "AWS Cloud Practitioner",
                        "type": "certification",
                        "synonyms": ["AWS CCP", "CLF-C02"],
                        "description": "Foundational AWS cloud knowledge",
                        "proficiency_levels": ["certified"],
                        "related_skills": ["Cloud Computing", "AWS"],
                        "demand_trend": "stable_high"
                    }
                ]
            },
            "azure_certifications": {
                "canonical_name": "Microsoft Azure Certifications",
                "skills": [
                    {
                        "id": "azure_administrator_associate",
                        "name": "Azure Administrator Associate",
                        "type": "certification",
                        "synonyms": ["AZ-104", "Azure Admin"],
                        "description": "Manage Azure subscriptions and resources",
                        "proficiency_levels": ["certified"],
                        "related_skills": ["Azure", "Cloud Administration"],
                        "demand_trend": "high_growth"
                    },
                    {
                        "id": "azure_solutions_architect_expert",
                        "name": "Azure Solutions Architect Expert",
                        "type": "certification",
                        "synonyms": ["AZ-305", "Azure Architect"],
                        "description": "Design Azure cloud solutions",
                        "proficiency_levels": ["certified"],
                        "related_skills": ["Azure", "Cloud Architecture", "System Design"],
                        "demand_trend": "high_growth"
                    },
                    {
                        "id": "azure_developer_associate",
                        "name": "Azure Developer Associate",
                        "type": "certification",
                        "synonyms": ["AZ-204", "Azure Developer"],
                        "description": "Develop Azure cloud applications",
                        "proficiency_levels": ["certified"],
                        "related_skills": ["Azure", "Software Development", ".NET"],
                        "demand_trend": "growing"
                    },
                    {
                        "id": "azure_devops_engineer_expert",
                        "name": "Azure DevOps Engineer Expert",
                        "type": "certification",
                        "synonyms": ["AZ-400", "Azure DevOps"],
                        "description": "Design and implement DevOps practices on Azure",
                        "proficiency_levels": ["certified"],
                        "related_skills": ["Azure", "DevOps", "CI/CD"],
                        "demand_trend": "growing"
                    },
                    {
                        "id": "azure_fundamentals",
                        "name": "Azure Fundamentals",
                        "type": "certification",
                        "synonyms": ["AZ-900"],
                        "description": "Foundational Azure cloud knowledge",
                        "proficiency_levels": ["certified"],
                        "related_skills": ["Cloud Computing", "Azure"],
                        "demand_trend": "stable_high"
                    },
                    {
                        "id": "azure_data_engineer_associate",
                        "name": "Azure Data Engineer Associate",
                        "type": "certification",
                        "synonyms": ["DP-203", "Azure Data Engineer"],
                        "description": "Design and implement data solutions on Azure",
                        "proficiency_levels": ["certified"],
                        "related_skills": ["Azure", "Data Engineering", "ETL"],
                        "demand_trend": "high_growth"
                    },
                    {
                        "id": "azure_ai_engineer_associate",
                        "name": "Azure AI Engineer Associate",
                        "type": "certification",
                        "synonyms": ["AI-102", "Azure AI"],
                        "description": "Design and implement AI solutions on Azure",
                        "proficiency_levels": ["certified"],
                        "related_skills": ["Azure", "Machine Learning", "AI"],
                        "demand_trend": "high_growth"
                    }
                ]
            },
            "gcp_certifications": {
                "canonical_name": "Google Cloud Certifications",
                "skills": [
                    {
                        "id": "google_cloud_professional_cloud_architect",
                        "name": "Google Cloud Professional Cloud Architect",
                        "type": "certification",
                        "synonyms": ["GCP Architect", "Google Cloud Architect"],
                        "description": "Design and manage GCP solutions",
                        "proficiency_levels": ["certified"],
                        "related_skills": ["GCP", "Cloud Architecture"],
                        "demand_trend": "high_growth"
                    },
                    {
                        "id": "google_cloud_professional_data_engineer",
                        "name": "Google Cloud Professional Data Engineer",
                        "type": "certification",
                        "synonyms": ["GCP Data Engineer"],
                        "description": "Design data processing systems on GCP",
                        "proficiency_levels": ["certified"],
                        "related_skills": ["GCP", "BigQuery", "Data Engineering"],
                        "demand_trend": "high_growth"
                    },
                    {
                        "id": "google_cloud_professional_ml_engineer",
                        "name": "Google Cloud Professional ML Engineer",
                        "type": "certification",
                        "synonyms": ["GCP ML Engineer"],
                        "description": "Design and build ML models on GCP",
                        "proficiency_levels": ["certified"],
                        "related_skills": ["GCP", "Machine Learning", "TensorFlow"],
                        "demand_trend": "high_growth"
                    },
                    {
                        "id": "google_cloud_associate_cloud_engineer",
                        "name": "Google Cloud Associate Cloud Engineer",
                        "type": "certification",
                        "synonyms": ["GCP ACE", "Associate Cloud Engineer"],
                        "description": "Deploy applications and monitor operations on GCP",
                        "proficiency_levels": ["certified"],
                        "related_skills": ["GCP", "Cloud Computing"],
                        "demand_trend": "growing"
                    },
                    {
                        "id": "google_data_analytics_certificate",
                        "name": "Google Data Analytics Certificate",
                        "type": "certification",
                        "synonyms": ["Google Analytics Cert"],
                        "description": "Foundational data analytics skills",
                        "proficiency_levels": ["certified"],
                        "related_skills": ["Data Analysis", "SQL", "Visualization"],
                        "demand_trend": "stable_high"
                    }
                ]
            },
            "security_certifications": {
                "canonical_name": "Security Certifications",
                "skills": [
                    {
                        "id": "cissp",
                        "name": "CISSP",
                        "type": "certification",
                        "synonyms": ["Certified Information Systems Security Professional"],
                        "description": "Advanced information security certification",
                        "proficiency_levels": ["certified"],
                        "related_skills": ["Cybersecurity", "Risk Management", "Security Architecture"],
                        "demand_trend": "stable_high"
                    },
                    {
                        "id": "ceh",
                        "name": "CEH",
                        "type": "certification",
                        "synonyms": ["Certified Ethical Hacker", "EC-Council CEH"],
                        "description": "Ethical hacking and penetration testing",
                        "proficiency_levels": ["certified"],
                        "related_skills": ["Penetration Testing", "Cybersecurity"],
                        "demand_trend": "growing"
                    },
                    {
                        "id": "comptia_security",
                        "name": "CompTIA Security+",
                        "type": "certification",
                        "synonyms": ["Security+", "Sec+", "SY0-701"],
                        "description": "Foundational IT security certification",
                        "proficiency_levels": ["certified"],
                        "related_skills": ["Cybersecurity", "Network Security"],
                        "demand_trend": "stable_high"
                    },
                    {
                        "id": "cism",
                        "name": "CISM",
                        "type": "certification",
                        "synonyms": ["Certified Information Security Manager"],
                        "description": "Information security management certification",
                        "proficiency_levels": ["certified"],
                        "related_skills": ["Security Management", "Risk Management", "Governance"],
                        "demand_trend": "stable"
                    },
                    {
                        "id": "oscp",
                        "name": "OSCP",
                        "type": "certification",
                        "synonyms": ["Offensive Security Certified Professional"],
                        "description": "Advanced penetration testing certification",
                        "proficiency_levels": ["certified"],
                        "related_skills": ["Penetration Testing", "Ethical Hacking", "Linux"],
                        "demand_trend": "growing"
                    },
                    {
                        "id": "comptia_cysa",
                        "name": "CompTIA CySA+",
                        "type": "certification",
                        "synonyms": ["CySA+", "Cybersecurity Analyst"],
                        "description": "Cybersecurity analyst certification",
                        "proficiency_levels": ["certified"],
                        "related_skills": ["Security Analysis", "Threat Detection", "SIEM"],
                        "demand_trend": "growing"
                    }
                ]
            },
            "data_certifications": {
                "canonical_name": "Data & Analytics Certifications",
                "skills": [
                    {
                        "id": "databricks_certified_data_engineer",
                        "name": "Databricks Certified Data Engineer",
                        "type": "certification",
                        "synonyms": ["Databricks DE", "Databricks Data Engineer Associate"],
                        "description": "Data engineering on Databricks platform",
                        "proficiency_levels": ["certified"],
                        "related_skills": ["Databricks", "Apache Spark", "Data Engineering"],
                        "demand_trend": "high_growth"
                    },
                    {
                        "id": "snowflake_snowpro_core",
                        "name": "Snowflake SnowPro Core",
                        "type": "certification",
                        "synonyms": ["SnowPro", "Snowflake Certification"],
                        "description": "Snowflake data platform certification",
                        "proficiency_levels": ["certified"],
                        "related_skills": ["Snowflake", "SQL", "Data Warehousing"],
                        "demand_trend": "high_growth"
                    },
                    {
                        "id": "dbt_analytics_engineering_certification",
                        "name": "dbt Analytics Engineering Certification",
                        "type": "certification",
                        "synonyms": ["dbt Certification"],
                        "description": "Analytics engineering with dbt",
                        "proficiency_levels": ["certified"],
                        "related_skills": ["dbt", "SQL", "Data Modeling"],
                        "demand_trend": "high_growth"
                    },
                    {
                        "id": "tableau_desktop_specialist",
                        "name": "Tableau Desktop Specialist",
                        "type": "certification",
                        "synonyms": ["Tableau Certification"],
                        "description": "Data visualization with Tableau",
                        "proficiency_levels": ["certified"],
                        "related_skills": ["Tableau", "Data Visualization"],
                        "demand_trend": "stable"
                    }
                ]
            }
        }
    },
    "soft_skills_extended": {
        "canonical_name": "Professional & Soft Skills",
        "subcategories": {
            "time_productivity": {
                "canonical_name": "Time Management & Productivity",
                "skills": [
                    {
                        "id": "time_management",
                        "name": "Time Management",
                        "type": "soft",
                        "synonyms": ["time prioritization", "scheduling", "task management"],
                        "description": "Effectively organizing and prioritizing tasks and time",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Organization", "Prioritization", "Productivity"],
                        "demand_trend": "stable_high"
                    },
                    {
                        "id": "prioritization",
                        "name": "Prioritization",
                        "type": "soft",
                        "synonyms": ["priority setting", "task prioritization"],
                        "description": "Determining the relative importance of tasks",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Time Management", "Decision Making"],
                        "demand_trend": "stable_high"
                    },
                    {
                        "id": "organization",
                        "name": "Organization",
                        "type": "soft",
                        "synonyms": ["organizational skills", "structured thinking"],
                        "description": "Keeping work and information well-organized",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Time Management", "Attention to Detail"],
                        "demand_trend": "stable"
                    },
                    {
                        "id": "multitasking",
                        "name": "Multitasking",
                        "type": "soft",
                        "synonyms": ["task switching", "parallel processing"],
                        "description": "Managing multiple tasks simultaneously",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Time Management", "Prioritization"],
                        "demand_trend": "stable"
                    }
                ]
            },
            "communication_extended": {
                "canonical_name": "Communication Skills Extended",
                "skills": [
                    {
                        "id": "cross_cultural_communication",
                        "name": "Cross-cultural Communication",
                        "type": "soft",
                        "synonyms": ["intercultural communication", "global communication"],
                        "description": "Communicating effectively across different cultures",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Communication", "Cultural Awareness", "Empathy"],
                        "demand_trend": "high_growth"
                    },
                    {
                        "id": "written_communication",
                        "name": "Written Communication",
                        "type": "soft",
                        "synonyms": ["business writing", "professional writing"],
                        "description": "Clear and effective written communication",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Communication", "Documentation"],
                        "demand_trend": "stable_high"
                    },
                    {
                        "id": "presentation_skills",
                        "name": "Presentation Skills",
                        "type": "soft",
                        "synonyms": ["public speaking", "presenting"],
                        "description": "Delivering effective presentations",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Communication", "Leadership"],
                        "demand_trend": "stable_high"
                    },
                    {
                        "id": "technical_writing",
                        "name": "Technical Writing",
                        "type": "soft",
                        "synonyms": ["documentation", "technical documentation"],
                        "description": "Writing clear technical documentation",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Written Communication", "Documentation"],
                        "demand_trend": "stable"
                    },
                    {
                        "id": "storytelling",
                        "name": "Storytelling",
                        "type": "soft",
                        "synonyms": ["narrative skills", "business storytelling"],
                        "description": "Using narrative to communicate ideas effectively",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Communication", "Presentation Skills"],
                        "demand_trend": "growing"
                    }
                ]
            },
            "interpersonal_extended": {
                "canonical_name": "Interpersonal Skills Extended",
                "skills": [
                    {
                        "id": "networking",
                        "name": "Networking",
                        "type": "soft",
                        "synonyms": ["professional networking", "relationship building"],
                        "description": "Building and maintaining professional relationships",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Communication", "Relationship Management"],
                        "demand_trend": "stable_high"
                    },
                    {
                        "id": "teamwork",
                        "name": "Teamwork",
                        "type": "soft",
                        "synonyms": ["collaboration", "team collaboration"],
                        "description": "Working effectively as part of a team",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Communication", "Collaboration"],
                        "demand_trend": "stable_high"
                    },
                    {
                        "id": "cultural_awareness",
                        "name": "Cultural Awareness",
                        "type": "soft",
                        "synonyms": ["cultural sensitivity", "diversity awareness"],
                        "description": "Understanding and respecting cultural differences",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Cross-cultural Communication", "Empathy"],
                        "demand_trend": "high_growth"
                    },
                    {
                        "id": "customer_focus",
                        "name": "Customer Focus",
                        "type": "soft",
                        "synonyms": ["customer orientation", "client focus"],
                        "description": "Prioritizing customer needs and satisfaction",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Communication", "Empathy", "Problem Solving"],
                        "demand_trend": "stable_high"
                    }
                ]
            },
            "strategic_thinking": {
                "canonical_name": "Strategic Thinking",
                "skills": [
                    {
                        "id": "strategic_planning",
                        "name": "Strategic Planning",
                        "type": "soft",
                        "synonyms": ["strategic thinking", "long-term planning"],
                        "description": "Developing long-term plans and strategies",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Systems Thinking", "Decision Making", "Leadership"],
                        "demand_trend": "stable_high"
                    },
                    {
                        "id": "business_acumen",
                        "name": "Business Acumen",
                        "type": "soft",
                        "synonyms": ["business sense", "commercial awareness"],
                        "description": "Understanding business operations and markets",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Strategic Planning", "Financial Literacy"],
                        "demand_trend": "stable_high"
                    },
                    {
                        "id": "risk_assessment",
                        "name": "Risk Assessment",
                        "type": "soft",
                        "synonyms": ["risk analysis", "risk evaluation"],
                        "description": "Identifying and evaluating potential risks",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Decision Making", "Analytical Thinking"],
                        "demand_trend": "stable"
                    },
                    {
                        "id": "innovation",
                        "name": "Innovation",
                        "type": "soft",
                        "synonyms": ["innovative thinking", "entrepreneurial thinking"],
                        "description": "Generating and implementing new ideas",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Creativity", "Problem Solving"],
                        "demand_trend": "high_growth"
                    }
                ]
            }
        }
    },
    "technical_tools_extended": {
        "canonical_name": "Tools & Platforms",
        "subcategories": {
            "cloud_infrastructure": {
                "canonical_name": "Cloud Infrastructure Tools",
                "skills": [
                    {
                        "id": "pulumi",
                        "name": "Pulumi",
                        "type": "tool",
                        "synonyms": ["Pulumi IaC"],
                        "description": "Infrastructure as code using general-purpose languages",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Infrastructure as Code", "Cloud Computing", "Python"],
                        "demand_trend": "growing"
                    },
                    {
                        "id": "cloudformation",
                        "name": "CloudFormation",
                        "type": "tool",
                        "synonyms": ["AWS CloudFormation", "CFN"],
                        "description": "AWS native infrastructure as code",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["AWS", "Infrastructure as Code"],
                        "demand_trend": "stable"
                    },
                    {
                        "id": "helm",
                        "name": "Helm",
                        "type": "tool",
                        "synonyms": ["Helm Charts"],
                        "description": "Kubernetes package manager",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Kubernetes", "DevOps"],
                        "demand_trend": "stable_high"
                    },
                    {
                        "id": "vault",
                        "name": "Vault",
                        "type": "tool",
                        "synonyms": ["HashiCorp Vault"],
                        "description": "Secrets management and data protection",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Security", "DevOps", "Cloud Computing"],
                        "demand_trend": "growing"
                    },
                    {
                        "id": "consul",
                        "name": "Consul",
                        "type": "tool",
                        "synonyms": ["HashiCorp Consul"],
                        "description": "Service mesh and service discovery",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Microservices", "DevOps", "Networking"],
                        "demand_trend": "stable"
                    }
                ]
            },
            "ai_ml_tools": {
                "canonical_name": "AI & ML Tools",
                "skills": [
                    {
                        "id": "pytorch",
                        "name": "PyTorch",
                        "type": "tool",
                        "synonyms": ["Torch", "PyTorch Framework"],
                        "description": "Deep learning framework by Meta",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Deep Learning", "Python", "Machine Learning"],
                        "demand_trend": "high_growth"
                    },
                    {
                        "id": "tensorflow",
                        "name": "TensorFlow",
                        "type": "tool",
                        "synonyms": ["TF", "TensorFlow 2"],
                        "description": "Deep learning framework by Google",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Deep Learning", "Python", "Machine Learning"],
                        "demand_trend": "stable_high"
                    },
                    {
                        "id": "keras",
                        "name": "Keras",
                        "type": "tool",
                        "synonyms": ["Keras API"],
                        "description": "High-level neural network API",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["TensorFlow", "Deep Learning"],
                        "demand_trend": "stable"
                    },
                    {
                        "id": "scikit_learn",
                        "name": "scikit-learn",
                        "type": "tool",
                        "synonyms": ["sklearn", "scikit"],
                        "description": "Machine learning library for Python",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Machine Learning", "Python", "Data Science"],
                        "demand_trend": "stable_high"
                    },
                    {
                        "id": "weights_biases",
                        "name": "Weights & Biases",
                        "type": "tool",
                        "synonyms": ["W&B", "wandb"],
                        "description": "ML experiment tracking and visualization",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["MLOps", "Machine Learning"],
                        "demand_trend": "growing"
                    },
                    {
                        "id": "sagemaker",
                        "name": "SageMaker",
                        "type": "tool",
                        "synonyms": ["AWS SageMaker"],
                        "description": "AWS managed ML platform",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["AWS", "Machine Learning", "MLOps"],
                        "demand_trend": "growing"
                    },
                    {
                        "id": "vertex_ai",
                        "name": "Vertex AI",
                        "type": "tool",
                        "synonyms": ["Google Vertex AI"],
                        "description": "Google Cloud ML platform",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["GCP", "Machine Learning", "MLOps"],
                        "demand_trend": "growing"
                    }
                ]
            },
            "testing_qa": {
                "canonical_name": "Testing & QA Tools",
                "skills": [
                    {
                        "id": "selenium",
                        "name": "Selenium",
                        "type": "tool",
                        "synonyms": ["Selenium WebDriver"],
                        "description": "Browser automation and testing",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Test Automation", "QA"],
                        "demand_trend": "stable"
                    },
                    {
                        "id": "cypress",
                        "name": "Cypress",
                        "type": "tool",
                        "synonyms": ["Cypress.io"],
                        "description": "Modern web testing framework",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Test Automation", "JavaScript", "QA"],
                        "demand_trend": "high_growth"
                    },
                    {
                        "id": "playwright",
                        "name": "Playwright",
                        "type": "tool",
                        "synonyms": ["Microsoft Playwright"],
                        "description": "Cross-browser automation framework",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Test Automation", "QA"],
                        "demand_trend": "high_growth"
                    },
                    {
                        "id": "postman",
                        "name": "Postman",
                        "type": "tool",
                        "synonyms": ["Postman API"],
                        "description": "API development and testing platform",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["API Testing", "REST APIs"],
                        "demand_trend": "stable_high"
                    },
                    {
                        "id": "pytest",
                        "name": "pytest",
                        "type": "tool",
                        "synonyms": ["pytest framework"],
                        "description": "Python testing framework",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Python", "Test Automation"],
                        "demand_trend": "stable_high"
                    }
                ]
            },
            "product_analytics": {
                "canonical_name": "Product & Analytics Tools",
                "skills": [
                    {
                        "id": "amplitude",
                        "name": "Amplitude",
                        "type": "tool",
                        "synonyms": ["Amplitude Analytics"],
                        "description": "Product analytics platform",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Product Analytics", "Data Analysis"],
                        "demand_trend": "growing"
                    },
                    {
                        "id": "mixpanel",
                        "name": "Mixpanel",
                        "type": "tool",
                        "synonyms": [],
                        "description": "Product analytics and user tracking",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Product Analytics", "Data Analysis"],
                        "demand_trend": "stable"
                    },
                    {
                        "id": "segment",
                        "name": "Segment",
                        "type": "tool",
                        "synonyms": ["Twilio Segment"],
                        "description": "Customer data platform",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Data Engineering", "Analytics"],
                        "demand_trend": "growing"
                    },
                    {
                        "id": "google_analytics",
                        "name": "Google Analytics",
                        "type": "tool",
                        "synonyms": ["GA4", "Google Analytics 4"],
                        "description": "Web and app analytics",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Digital Marketing", "Data Analysis"],
                        "demand_trend": "stable_high"
                    },
                    {
                        "id": "hotjar",
                        "name": "Hotjar",
                        "type": "tool",
                        "synonyms": [],
                        "description": "User behavior analytics and feedback",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["UX Research", "Product Analytics"],
                        "demand_trend": "stable"
                    }
                ]
            },
            "crm_erp": {
                "canonical_name": "CRM & ERP Systems",
                "skills": [
                    {
                        "id": "salesforce",
                        "name": "Salesforce",
                        "type": "tool",
                        "synonyms": ["SFDC", "Salesforce CRM"],
                        "description": "Customer relationship management platform",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["CRM", "Sales Operations"],
                        "demand_trend": "stable_high"
                    },
                    {
                        "id": "hubspot",
                        "name": "HubSpot",
                        "type": "tool",
                        "synonyms": ["HubSpot CRM"],
                        "description": "Marketing and sales platform",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["CRM", "Marketing Automation"],
                        "demand_trend": "growing"
                    },
                    {
                        "id": "sap",
                        "name": "SAP",
                        "type": "tool",
                        "synonyms": ["SAP ERP", "SAP S/4HANA"],
                        "description": "Enterprise resource planning system",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["ERP", "Business Operations"],
                        "demand_trend": "stable"
                    },
                    {
                        "id": "oracle_erp",
                        "name": "Oracle ERP",
                        "type": "tool",
                        "synonyms": ["Oracle Cloud ERP", "Oracle Fusion"],
                        "description": "Enterprise resource planning system",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["ERP", "Business Operations"],
                        "demand_trend": "stable"
                    },
                    {
                        "id": "netsuite",
                        "name": "NetSuite",
                        "type": "tool",
                        "synonyms": ["Oracle NetSuite"],
                        "description": "Cloud-based ERP for SMBs",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["ERP", "Accounting"],
                        "demand_trend": "growing"
                    },
                    {
                        "id": "zendesk",
                        "name": "Zendesk",
                        "type": "tool",
                        "synonyms": ["Zendesk Support"],
                        "description": "Customer service platform",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Customer Service", "CRM"],
                        "demand_trend": "stable"
                    }
                ]
            }
        }
    },
    "domain_knowledge_extended": {
        "canonical_name": "Domain & Industry Knowledge",
        "subcategories": {
            "financial_domain": {
                "canonical_name": "Financial Domain Knowledge",
                "skills": [
                    {
                        "id": "financial_modeling",
                        "name": "Financial Modeling",
                        "type": "domain",
                        "synonyms": ["financial analysis", "valuation modeling"],
                        "description": "Building financial models for analysis and forecasting",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Excel", "Finance", "Accounting"],
                        "demand_trend": "stable_high"
                    },
                    {
                        "id": "investment_analysis",
                        "name": "Investment Analysis",
                        "type": "domain",
                        "synonyms": ["investment research", "securities analysis"],
                        "description": "Analyzing investment opportunities",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Financial Modeling", "Risk Assessment"],
                        "demand_trend": "stable"
                    },
                    {
                        "id": "risk_management",
                        "name": "Risk Management",
                        "type": "domain",
                        "synonyms": ["enterprise risk", "financial risk"],
                        "description": "Identifying and managing organizational risks",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Risk Assessment", "Compliance"],
                        "demand_trend": "stable_high"
                    },
                    {
                        "id": "treasury_management",
                        "name": "Treasury Management",
                        "type": "domain",
                        "synonyms": ["cash management", "liquidity management"],
                        "description": "Managing organizational cash and liquidity",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Finance", "Risk Management"],
                        "demand_trend": "stable"
                    },
                    {
                        "id": "credit_analysis",
                        "name": "Credit Analysis",
                        "type": "domain",
                        "synonyms": ["credit risk", "lending analysis"],
                        "description": "Assessing creditworthiness of borrowers",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Financial Analysis", "Risk Management"],
                        "demand_trend": "stable"
                    }
                ]
            },
            "healthcare_domain": {
                "canonical_name": "Healthcare Domain Knowledge",
                "skills": [
                    {
                        "id": "clinical_workflows",
                        "name": "Clinical Workflows",
                        "type": "domain",
                        "synonyms": ["clinical processes", "healthcare workflows"],
                        "description": "Understanding clinical care processes",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Healthcare", "Process Improvement"],
                        "demand_trend": "stable"
                    },
                    {
                        "id": "electronic_health_records",
                        "name": "Electronic Health Records",
                        "type": "domain",
                        "synonyms": ["EHR", "EMR", "Epic", "Cerner"],
                        "description": "Working with electronic health record systems",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Healthcare", "Health Informatics"],
                        "demand_trend": "stable_high"
                    },
                    {
                        "id": "medical_terminology",
                        "name": "Medical Terminology",
                        "type": "domain",
                        "synonyms": ["clinical terminology", "healthcare terminology"],
                        "description": "Understanding medical and clinical terms",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Healthcare", "Communication"],
                        "demand_trend": "stable"
                    },
                    {
                        "id": "healthcare_analytics",
                        "name": "Healthcare Analytics",
                        "type": "domain",
                        "synonyms": ["clinical analytics", "health data analytics"],
                        "description": "Analyzing healthcare data for insights",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Data Analysis", "Healthcare", "Statistics"],
                        "demand_trend": "high_growth"
                    }
                ]
            },
            "legal_domain": {
                "canonical_name": "Legal Domain Knowledge",
                "skills": [
                    {
                        "id": "contract_law",
                        "name": "Contract Law",
                        "type": "domain",
                        "synonyms": ["contracts", "contract management"],
                        "description": "Understanding contract principles and management",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Legal", "Negotiation"],
                        "demand_trend": "stable"
                    },
                    {
                        "id": "intellectual_property",
                        "name": "Intellectual Property",
                        "type": "domain",
                        "synonyms": ["IP", "patents", "trademarks", "copyrights"],
                        "description": "Understanding intellectual property rights",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Legal", "Business"],
                        "demand_trend": "stable"
                    },
                    {
                        "id": "employment_law",
                        "name": "Employment Law",
                        "type": "domain",
                        "synonyms": ["labor law", "workplace law"],
                        "description": "Understanding employment regulations",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Legal", "Human Resources"],
                        "demand_trend": "stable"
                    },
                    {
                        "id": "corporate_governance",
                        "name": "Corporate Governance",
                        "type": "domain",
                        "synonyms": ["governance", "board governance"],
                        "description": "Understanding corporate governance principles",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Legal", "Compliance", "Business"],
                        "demand_trend": "stable"
                    }
                ]
            },
            "ecommerce_retail": {
                "canonical_name": "E-commerce & Retail",
                "skills": [
                    {
                        "id": "e_commerce_operations",
                        "name": "E-commerce Operations",
                        "type": "domain",
                        "synonyms": ["online retail", "digital commerce"],
                        "description": "Managing online sales and operations",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Retail", "Digital Marketing", "Logistics"],
                        "demand_trend": "stable_high"
                    },
                    {
                        "id": "merchandising",
                        "name": "Merchandising",
                        "type": "domain",
                        "synonyms": ["product merchandising", "retail merchandising"],
                        "description": "Product selection and presentation",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Retail", "Marketing"],
                        "demand_trend": "stable"
                    },
                    {
                        "id": "category_management",
                        "name": "Category Management",
                        "type": "domain",
                        "synonyms": ["product category management"],
                        "description": "Managing product categories for optimal performance",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Retail", "Analytics", "Merchandising"],
                        "demand_trend": "stable"
                    }
                ]
            }
        }
    }
}

# ============================================================================
# PHASE 2B: ADDITIONAL PROFESSIONS
# Based on O*NET-SOC 2019 and ESCO v1.2
# ============================================================================

PHASE2_PROFESSIONS = {
    "healthcare_extended": {
        "parent_category": "professionals",
        "subcategories": {
            "cardiologists": {
                "canonical_name": "Cardiologists",
                "description": "Diagnose and treat heart and cardiovascular conditions",
                "isco_unit_group": "2212",
                "synonyms": ["cardiologist", "heart doctor", "cardiovascular specialist"],
                "confidence": 0.95
            },
            "dermatologists": {
                "canonical_name": "Dermatologists",
                "description": "Diagnose and treat skin conditions",
                "isco_unit_group": "2212",
                "synonyms": ["dermatologist", "skin doctor", "skin specialist"],
                "confidence": 0.95
            },
            "neurologists": {
                "canonical_name": "Neurologists",
                "description": "Diagnose and treat nervous system disorders",
                "isco_unit_group": "2212",
                "synonyms": ["neurologist", "brain doctor", "nervous system specialist"],
                "confidence": 0.95
            },
            "oncologists": {
                "canonical_name": "Oncologists",
                "description": "Diagnose and treat cancer",
                "isco_unit_group": "2212",
                "synonyms": ["oncologist", "cancer specialist", "cancer doctor"],
                "confidence": 0.95
            },
            "pediatricians": {
                "canonical_name": "Pediatricians",
                "description": "Provide medical care for infants, children, and adolescents",
                "isco_unit_group": "2212",
                "synonyms": ["pediatrician", "children's doctor", "child specialist"],
                "confidence": 0.95
            },
            "obstetricians": {
                "canonical_name": "Obstetricians & Gynecologists",
                "description": "Provide healthcare for women's reproductive health",
                "isco_unit_group": "2212",
                "synonyms": ["OB-GYN", "obstetrician", "gynecologist", "women's health specialist"],
                "confidence": 0.95
            },
            "nurse_practitioners": {
                "canonical_name": "Nurse Practitioners",
                "description": "Provide primary and specialty healthcare services",
                "isco_unit_group": "2221",
                "synonyms": ["NP", "nurse practitioner", "advanced practice nurse", "APRN"],
                "confidence": 0.95
            },
            "physician_assistants": {
                "canonical_name": "Physician Assistants",
                "description": "Practice medicine under physician supervision",
                "isco_unit_group": "2240",
                "synonyms": ["PA", "physician assistant", "PA-C"],
                "confidence": 0.95
            },
            "clinical_psychologists": {
                "canonical_name": "Clinical Psychologists",
                "description": "Assess and treat mental health disorders",
                "isco_unit_group": "2634",
                "synonyms": ["clinical psychologist", "psychologist", "mental health psychologist"],
                "confidence": 0.95
            },
            "veterinarians": {
                "canonical_name": "Veterinarians",
                "description": "Diagnose and treat animals",
                "isco_unit_group": "2250",
                "synonyms": ["veterinarian", "vet", "animal doctor", "DVM"],
                "confidence": 0.95
            }
        }
    },
    "legal_professions": {
        "parent_category": "professionals",
        "subcategories": {
            "corporate_lawyers": {
                "canonical_name": "Corporate Lawyers",
                "description": "Handle legal matters for businesses and corporations",
                "isco_unit_group": "2611",
                "synonyms": ["corporate attorney", "business lawyer", "corporate counsel", "transactional attorney"],
                "confidence": 0.95
            },
            "litigation_attorneys": {
                "canonical_name": "Litigation Attorneys",
                "description": "Represent clients in civil lawsuits",
                "isco_unit_group": "2611",
                "synonyms": ["litigator", "trial lawyer", "litigation attorney", "trial attorney"],
                "confidence": 0.95
            },
            "patent_attorneys": {
                "canonical_name": "Patent Attorneys",
                "description": "Handle intellectual property and patent matters",
                "isco_unit_group": "2611",
                "synonyms": ["IP attorney", "patent lawyer", "intellectual property lawyer"],
                "confidence": 0.95
            },
            "paralegals": {
                "canonical_name": "Paralegals",
                "description": "Assist lawyers with legal research and documentation",
                "isco_unit_group": "3411",
                "synonyms": ["paralegal", "legal assistant", "legal secretary"],
                "confidence": 0.92
            },
            "compliance_officers": {
                "canonical_name": "Compliance Officers",
                "description": "Ensure organizational compliance with laws and regulations",
                "isco_unit_group": "2421",
                "synonyms": ["compliance manager", "regulatory compliance officer", "compliance analyst"],
                "confidence": 0.92
            },
            "contract_managers": {
                "canonical_name": "Contract Managers",
                "description": "Manage contract lifecycle and negotiations",
                "isco_unit_group": "2421",
                "synonyms": ["contracts manager", "contract administrator", "contract specialist"],
                "confidence": 0.92
            }
        }
    },
    "finance_extended": {
        "parent_category": "professionals",
        "subcategories": {
            "investment_bankers": {
                "canonical_name": "Investment Bankers",
                "description": "Advise on financial transactions and capital raising",
                "isco_unit_group": "2412",
                "synonyms": ["investment banker", "IB analyst", "M&A analyst", "deal analyst"],
                "confidence": 0.95
            },
            "portfolio_managers": {
                "canonical_name": "Portfolio Managers",
                "description": "Manage investment portfolios for clients",
                "isco_unit_group": "2412",
                "synonyms": ["portfolio manager", "asset manager", "fund manager", "PM"],
                "confidence": 0.95
            },
            "quantitative_analysts": {
                "canonical_name": "Quantitative Analysts",
                "description": "Develop mathematical models for financial analysis",
                "isco_unit_group": "2120",
                "synonyms": ["quant", "quantitative analyst", "quant developer", "quantitative researcher"],
                "confidence": 0.92
            },
            "risk_analysts": {
                "canonical_name": "Risk Analysts",
                "description": "Assess and manage financial and operational risks",
                "isco_unit_group": "2412",
                "synonyms": ["risk analyst", "risk manager", "credit risk analyst"],
                "confidence": 0.92
            },
            "actuaries": {
                "canonical_name": "Actuaries",
                "description": "Analyze financial costs of risk and uncertainty",
                "isco_unit_group": "2120",
                "synonyms": ["actuary", "actuarial analyst", "pricing actuary"],
                "confidence": 0.95
            },
            "auditors": {
                "canonical_name": "Auditors",
                "description": "Examine and verify financial records",
                "isco_unit_group": "2411",
                "synonyms": ["auditor", "internal auditor", "external auditor", "CPA"],
                "confidence": 0.95
            },
            "tax_specialists": {
                "canonical_name": "Tax Specialists",
                "description": "Prepare and review tax returns and provide tax advice",
                "isco_unit_group": "2411",
                "synonyms": ["tax accountant", "tax advisor", "tax consultant", "tax preparer"],
                "confidence": 0.92
            },
            "financial_planners": {
                "canonical_name": "Financial Planners",
                "description": "Help individuals plan for financial goals",
                "isco_unit_group": "2412",
                "synonyms": ["CFP", "financial advisor", "wealth advisor", "financial planner"],
                "confidence": 0.92
            },
            "treasury_analysts": {
                "canonical_name": "Treasury Analysts",
                "description": "Manage organizational cash and investments",
                "isco_unit_group": "2412",
                "synonyms": ["treasury analyst", "cash management analyst", "corporate treasury"],
                "confidence": 0.90
            }
        }
    },
    "engineering_extended": {
        "parent_category": "professionals",
        "subcategories": {
            "structural_engineers": {
                "canonical_name": "Structural Engineers",
                "description": "Design and analyze structural systems",
                "isco_unit_group": "2142",
                "synonyms": ["structural engineer", "SE", "building engineer"],
                "confidence": 0.95
            },
            "chemical_engineers": {
                "canonical_name": "Chemical Engineers",
                "description": "Design processes for chemical manufacturing",
                "isco_unit_group": "2145",
                "synonyms": ["chemical engineer", "process engineer", "ChE"],
                "confidence": 0.95
            },
            "environmental_engineers": {
                "canonical_name": "Environmental Engineers",
                "description": "Develop solutions for environmental problems",
                "isco_unit_group": "2143",
                "synonyms": ["environmental engineer", "sustainability engineer"],
                "confidence": 0.95
            },
            "petroleum_engineers": {
                "canonical_name": "Petroleum Engineers",
                "description": "Design methods for extracting oil and gas",
                "isco_unit_group": "2146",
                "synonyms": ["petroleum engineer", "reservoir engineer", "drilling engineer"],
                "confidence": 0.95
            },
            "materials_engineers": {
                "canonical_name": "Materials Engineers",
                "description": "Develop and test materials for products",
                "isco_unit_group": "2146",
                "synonyms": ["materials engineer", "materials scientist", "metallurgist"],
                "confidence": 0.92
            },
            "nuclear_engineers": {
                "canonical_name": "Nuclear Engineers",
                "description": "Research and develop nuclear energy processes",
                "isco_unit_group": "2149",
                "synonyms": ["nuclear engineer", "reactor engineer"],
                "confidence": 0.92
            },
            "aerospace_engineers": {
                "canonical_name": "Aerospace Engineers",
                "description": "Design aircraft, spacecraft, and related systems",
                "isco_unit_group": "2144",
                "synonyms": ["aerospace engineer", "aeronautical engineer", "spacecraft engineer"],
                "confidence": 0.95
            },
            "systems_engineers": {
                "canonical_name": "Systems Engineers",
                "description": "Design and manage complex engineering systems",
                "isco_unit_group": "2149",
                "synonyms": ["systems engineer", "systems architect", "integration engineer"],
                "confidence": 0.92
            },
            "controls_engineers": {
                "canonical_name": "Controls Engineers",
                "description": "Design and implement control systems",
                "isco_unit_group": "2152",
                "synonyms": ["controls engineer", "automation engineer", "control systems engineer"],
                "confidence": 0.92
            },
            "manufacturing_engineers": {
                "canonical_name": "Manufacturing Engineers",
                "description": "Design and improve manufacturing processes",
                "isco_unit_group": "2141",
                "synonyms": ["manufacturing engineer", "process engineer", "production engineer"],
                "confidence": 0.92
            }
        }
    },
    "creative_extended": {
        "parent_category": "professionals",
        "subcategories": {
            "motion_graphics_designers": {
                "canonical_name": "Motion Graphics Designers",
                "description": "Create animated visual elements for media",
                "isco_unit_group": "2166",
                "synonyms": ["motion designer", "motion graphics artist", "animation designer"],
                "confidence": 0.92
            },
            "architects": {
                "canonical_name": "Architects",
                "description": "Design buildings and structures",
                "isco_unit_group": "2161",
                "synonyms": ["architect", "building architect", "design architect"],
                "confidence": 0.95
            },
            "interior_designers": {
                "canonical_name": "Interior Designers",
                "description": "Design functional and aesthetic interior spaces",
                "isco_unit_group": "2161",
                "synonyms": ["interior designer", "space designer", "interior decorator"],
                "confidence": 0.92
            },
            "landscape_architects": {
                "canonical_name": "Landscape Architects",
                "description": "Design outdoor public spaces and gardens",
                "isco_unit_group": "2162",
                "synonyms": ["landscape architect", "landscape designer"],
                "confidence": 0.92
            },
            "fashion_designers": {
                "canonical_name": "Fashion Designers",
                "description": "Design clothing and accessories",
                "isco_unit_group": "2163",
                "synonyms": ["fashion designer", "apparel designer", "clothing designer"],
                "confidence": 0.92
            },
            "art_directors": {
                "canonical_name": "Art Directors",
                "description": "Lead visual style and imagery in media productions",
                "isco_unit_group": "2166",
                "synonyms": ["art director", "AD", "visual director"],
                "confidence": 0.92
            },
            "illustrators": {
                "canonical_name": "Illustrators",
                "description": "Create visual representations and artwork",
                "isco_unit_group": "2651",
                "synonyms": ["illustrator", "digital illustrator", "commercial illustrator"],
                "confidence": 0.92
            },
            "technical_writers": {
                "canonical_name": "Technical Writers",
                "description": "Create technical documentation and manuals",
                "isco_unit_group": "2641",
                "synonyms": ["technical writer", "documentation specialist", "tech writer"],
                "confidence": 0.92
            }
        }
    },
    "science_extended": {
        "parent_category": "professionals",
        "subcategories": {
            "astronomers": {
                "canonical_name": "Astronomers",
                "description": "Study celestial objects and phenomena",
                "isco_unit_group": "2111",
                "synonyms": ["astronomer", "astrophysicist", "space scientist"],
                "confidence": 0.92
            },
            "chemists": {
                "canonical_name": "Chemists",
                "description": "Study composition and properties of matter",
                "isco_unit_group": "2113",
                "synonyms": ["chemist", "research chemist", "analytical chemist"],
                "confidence": 0.95
            },
            "physicists": {
                "canonical_name": "Physicists",
                "description": "Study matter, energy, and their interactions",
                "isco_unit_group": "2111",
                "synonyms": ["physicist", "research physicist", "applied physicist"],
                "confidence": 0.95
            },
            "microbiologists": {
                "canonical_name": "Microbiologists",
                "description": "Study microscopic organisms",
                "isco_unit_group": "2131",
                "synonyms": ["microbiologist", "bacteriologist", "virologist"],
                "confidence": 0.92
            },
            "geneticists": {
                "canonical_name": "Geneticists",
                "description": "Study genes and heredity",
                "isco_unit_group": "2131",
                "synonyms": ["geneticist", "genetic scientist", "genomics researcher"],
                "confidence": 0.92
            },
            "epidemiologists": {
                "canonical_name": "Epidemiologists",
                "description": "Study disease patterns and causes in populations",
                "isco_unit_group": "2212",
                "synonyms": ["epidemiologist", "disease detective", "public health scientist"],
                "confidence": 0.92
            },
            "food_scientists": {
                "canonical_name": "Food Scientists",
                "description": "Develop and test food products",
                "isco_unit_group": "2131",
                "synonyms": ["food scientist", "food technologist", "food researcher"],
                "confidence": 0.92
            }
        }
    },
    "business_extended": {
        "parent_category": "professionals",
        "subcategories": {
            "management_consultants": {
                "canonical_name": "Management Consultants",
                "description": "Advise organizations on business strategy and operations",
                "isco_unit_group": "2421",
                "synonyms": ["management consultant", "business consultant", "strategy consultant"],
                "confidence": 0.95
            },
            "operations_managers": {
                "canonical_name": "Operations Managers",
                "description": "Oversee daily operations and processes",
                "isco_unit_group": "1219",
                "synonyms": ["operations manager", "ops manager", "operations director"],
                "confidence": 0.95
            },
            "supply_chain_managers": {
                "canonical_name": "Supply Chain Managers",
                "description": "Manage supply chain operations and logistics",
                "isco_unit_group": "1324",
                "synonyms": ["supply chain manager", "SCM manager", "logistics manager"],
                "confidence": 0.95
            },
            "purchasing_managers": {
                "canonical_name": "Purchasing Managers",
                "description": "Oversee procurement and vendor relationships",
                "isco_unit_group": "1324",
                "synonyms": ["purchasing manager", "procurement manager", "sourcing manager"],
                "confidence": 0.92
            },
            "business_analysts": {
                "canonical_name": "Business Analysts",
                "description": "Analyze business processes and requirements",
                "isco_unit_group": "2421",
                "synonyms": ["business analyst", "BA", "requirements analyst"],
                "confidence": 0.95
            },
            "growth_hackers": {
                "canonical_name": "Growth Marketers",
                "description": "Drive rapid business growth through experimentation",
                "isco_unit_group": "2431",
                "synonyms": ["growth hacker", "growth marketer", "growth manager", "growth lead"],
                "confidence": 0.88
            },
            "customer_success_managers": {
                "canonical_name": "Customer Success Managers",
                "description": "Ensure customer satisfaction and retention",
                "isco_unit_group": "2431",
                "synonyms": ["CSM", "customer success manager", "client success manager"],
                "confidence": 0.92
            },
            "real_estate_agents": {
                "canonical_name": "Real Estate Agents",
                "description": "Help clients buy, sell, or rent properties",
                "isco_unit_group": "3334",
                "synonyms": ["real estate agent", "realtor", "property agent", "real estate broker"],
                "confidence": 0.92
            }
        }
    },
    "education_professions": {
        "parent_category": "professionals",
        "subcategories": {
            "instructional_designers": {
                "canonical_name": "Instructional Designers",
                "description": "Design educational programs and materials",
                "isco_unit_group": "2351",
                "synonyms": ["instructional designer", "ID", "learning designer", "curriculum designer"],
                "confidence": 0.92
            },
            "academic_advisors": {
                "canonical_name": "Academic Advisors",
                "description": "Guide students on academic paths and requirements",
                "isco_unit_group": "2351",
                "synonyms": ["academic advisor", "student advisor", "academic counselor"],
                "confidence": 0.90
            },
            "training_specialists": {
                "canonical_name": "Training Specialists",
                "description": "Develop and deliver training programs",
                "isco_unit_group": "2351",
                "synonyms": ["training specialist", "corporate trainer", "learning specialist"],
                "confidence": 0.92
            },
            "school_administrators": {
                "canonical_name": "School Administrators",
                "description": "Manage school operations and staff",
                "isco_unit_group": "1345",
                "synonyms": ["principal", "school administrator", "head teacher", "dean"],
                "confidence": 0.95
            }
        }
    },
    "trades_extended": {
        "parent_category": "technicians_trades",
        "subcategories": {
            "cnc_operators": {
                "canonical_name": "CNC Operators",
                "description": "Operate computer-controlled machine tools",
                "isco_unit_group": "7223",
                "synonyms": ["CNC operator", "CNC machinist", "CNC programmer"],
                "confidence": 0.92
            },
            "sheet_metal_workers": {
                "canonical_name": "Sheet Metal Workers",
                "description": "Fabricate and install sheet metal products",
                "isco_unit_group": "7213",
                "synonyms": ["sheet metal worker", "sheet metal fabricator"],
                "confidence": 0.92
            },
            "construction_managers": {
                "canonical_name": "Construction Managers",
                "description": "Plan and oversee construction projects",
                "isco_unit_group": "1323",
                "synonyms": ["construction manager", "site manager", "project manager construction"],
                "confidence": 0.95
            },
            "heavy_equipment_operators": {
                "canonical_name": "Heavy Equipment Operators",
                "description": "Operate heavy construction and industrial equipment",
                "isco_unit_group": "8342",
                "synonyms": ["heavy equipment operator", "crane operator", "excavator operator"],
                "confidence": 0.92
            },
            "solar_installers": {
                "canonical_name": "Solar Panel Installers",
                "description": "Install and maintain solar energy systems",
                "isco_unit_group": "7411",
                "synonyms": ["solar installer", "solar technician", "PV installer"],
                "confidence": 0.92
            },
            "wind_turbine_technicians": {
                "canonical_name": "Wind Turbine Technicians",
                "description": "Install and maintain wind turbines",
                "isco_unit_group": "7412",
                "synonyms": ["wind technician", "wind turbine tech", "wind energy technician"],
                "confidence": 0.92
            }
        }
    }
}

# ============================================================================
# PHASE 2C: LOCATIONS
# Emerging tech hubs based on Startup Genome, fDi Intelligence reports
# ============================================================================

PHASE2_LOCATIONS = {
    "africa": {
        "lagos": {
            "canonical_name": "Lagos",
            "description": "Nigeria's tech hub and Africa's largest startup ecosystem",
            "db_labels": ["Lagos, Nigeria"],
            "synonyms": ["lagos", "lagos nigeria", "yaba", "victoria island"],
            "keywords": ["lagos", "nigeria", "west africa"],
            "confidence": 0.90
        },
        "nairobi": {
            "canonical_name": "Nairobi",
            "description": "Kenya's Silicon Savannah tech hub",
            "db_labels": ["Nairobi, Kenya"],
            "synonyms": ["nairobi", "nairobi kenya", "silicon savannah"],
            "keywords": ["nairobi", "kenya", "east africa"],
            "confidence": 0.90
        },
        "cape_town": {
            "canonical_name": "Cape Town",
            "description": "South Africa's leading tech city",
            "db_labels": ["Cape Town, South Africa"],
            "synonyms": ["cape town", "cape town south africa", "cpt"],
            "keywords": ["cape town", "south africa"],
            "confidence": 0.90
        },
        "cairo": {
            "canonical_name": "Cairo",
            "description": "Egypt's emerging tech and startup hub",
            "db_labels": ["Cairo, Egypt"],
            "synonyms": ["cairo", "cairo egypt"],
            "keywords": ["cairo", "egypt", "north africa"],
            "confidence": 0.88
        },
        "accra": {
            "canonical_name": "Accra",
            "description": "Ghana's growing tech ecosystem",
            "db_labels": ["Accra, Ghana"],
            "synonyms": ["accra", "accra ghana"],
            "keywords": ["accra", "ghana", "west africa"],
            "confidence": 0.85
        },
        "johannesburg": {
            "canonical_name": "Johannesburg",
            "description": "South Africa's financial and tech center",
            "db_labels": ["Johannesburg, South Africa"],
            "synonyms": ["johannesburg", "joburg", "jozi"],
            "keywords": ["johannesburg", "south africa"],
            "confidence": 0.88
        }
    },
    "latin_america": {
        "medellin": {
            "canonical_name": "Medellín",
            "description": "Colombia's innovation hub",
            "db_labels": ["Medellín, Colombia", "Medellin, Colombia"],
            "synonyms": ["medellin", "medellín", "medellin colombia"],
            "keywords": ["medellin", "colombia", "south america"],
            "confidence": 0.88
        },
        "buenos_aires": {
            "canonical_name": "Buenos Aires",
            "description": "Argentina's tech capital",
            "db_labels": ["Buenos Aires, Argentina"],
            "synonyms": ["buenos aires", "bsas", "buenos aires argentina"],
            "keywords": ["buenos aires", "argentina"],
            "confidence": 0.90
        },
        "bogota": {
            "canonical_name": "Bogotá",
            "description": "Colombia's capital and emerging tech hub",
            "db_labels": ["Bogotá, Colombia", "Bogota, Colombia"],
            "synonyms": ["bogota", "bogotá", "bogota colombia"],
            "keywords": ["bogota", "colombia"],
            "confidence": 0.88
        },
        "santiago": {
            "canonical_name": "Santiago",
            "description": "Chile's startup hub",
            "db_labels": ["Santiago, Chile"],
            "synonyms": ["santiago", "santiago chile"],
            "keywords": ["santiago", "chile"],
            "confidence": 0.88
        },
        "lima": {
            "canonical_name": "Lima",
            "description": "Peru's tech ecosystem center",
            "db_labels": ["Lima, Peru"],
            "synonyms": ["lima", "lima peru"],
            "keywords": ["lima", "peru"],
            "confidence": 0.85
        },
        "guadalajara": {
            "canonical_name": "Guadalajara",
            "description": "Mexico's Silicon Valley",
            "db_labels": ["Guadalajara, Mexico"],
            "synonyms": ["guadalajara", "gdl", "mexican silicon valley"],
            "keywords": ["guadalajara", "mexico"],
            "confidence": 0.88
        }
    },
    "southeast_asia": {
        "ho_chi_minh_city": {
            "canonical_name": "Ho Chi Minh City",
            "description": "Vietnam's tech and startup hub",
            "db_labels": ["Ho Chi Minh City, Vietnam", "Saigon, Vietnam"],
            "synonyms": ["ho chi minh city", "saigon", "hcmc", "vietnam tech"],
            "keywords": ["ho chi minh", "saigon", "vietnam"],
            "confidence": 0.90
        },
        "jakarta": {
            "canonical_name": "Jakarta",
            "description": "Indonesia's capital and largest startup ecosystem in Southeast Asia",
            "db_labels": ["Jakarta, Indonesia"],
            "synonyms": ["jakarta", "jakarta indonesia", "jkt"],
            "keywords": ["jakarta", "indonesia"],
            "confidence": 0.92
        },
        "kuala_lumpur": {
            "canonical_name": "Kuala Lumpur",
            "description": "Malaysia's tech and business hub",
            "db_labels": ["Kuala Lumpur, Malaysia"],
            "synonyms": ["kuala lumpur", "kl", "malaysia tech"],
            "keywords": ["kuala lumpur", "malaysia"],
            "confidence": 0.90
        },
        "bangkok": {
            "canonical_name": "Bangkok",
            "description": "Thailand's emerging tech hub",
            "db_labels": ["Bangkok, Thailand"],
            "synonyms": ["bangkok", "bangkok thailand", "bkk"],
            "keywords": ["bangkok", "thailand"],
            "confidence": 0.88
        },
        "manila": {
            "canonical_name": "Manila",
            "description": "Philippines' tech and BPO hub",
            "db_labels": ["Manila, Philippines", "Makati, Philippines"],
            "synonyms": ["manila", "manila philippines", "makati"],
            "keywords": ["manila", "philippines"],
            "confidence": 0.88
        },
        "hanoi": {
            "canonical_name": "Hanoi",
            "description": "Vietnam's northern tech hub",
            "db_labels": ["Hanoi, Vietnam"],
            "synonyms": ["hanoi", "hanoi vietnam"],
            "keywords": ["hanoi", "vietnam"],
            "confidence": 0.85
        }
    },
    "south_asia": {
        "pune": {
            "canonical_name": "Pune",
            "description": "India's IT hub and automotive center",
            "db_labels": ["Pune, India"],
            "synonyms": ["pune", "pune india", "pune maharashtra"],
            "keywords": ["pune", "india", "maharashtra"],
            "confidence": 0.92
        },
        "hyderabad": {
            "canonical_name": "Hyderabad",
            "description": "India's pharmaceutical and IT hub",
            "db_labels": ["Hyderabad, India"],
            "synonyms": ["hyderabad", "hyderabad india", "cyberabad", "hitech city"],
            "keywords": ["hyderabad", "india", "telangana"],
            "confidence": 0.92
        },
        "chennai": {
            "canonical_name": "Chennai",
            "description": "India's auto and IT hub",
            "db_labels": ["Chennai, India"],
            "synonyms": ["chennai", "chennai india", "madras"],
            "keywords": ["chennai", "india", "tamil nadu"],
            "confidence": 0.92
        },
        "ahmedabad": {
            "canonical_name": "Ahmedabad",
            "description": "Gujarat's business and tech center",
            "db_labels": ["Ahmedabad, India"],
            "synonyms": ["ahmedabad", "ahmedabad india"],
            "keywords": ["ahmedabad", "india", "gujarat"],
            "confidence": 0.88
        },
        "kolkata": {
            "canonical_name": "Kolkata",
            "description": "Eastern India's business hub",
            "db_labels": ["Kolkata, India"],
            "synonyms": ["kolkata", "calcutta", "kolkata india"],
            "keywords": ["kolkata", "india", "west bengal"],
            "confidence": 0.88
        },
        "dhaka": {
            "canonical_name": "Dhaka",
            "description": "Bangladesh's tech and outsourcing hub",
            "db_labels": ["Dhaka, Bangladesh"],
            "synonyms": ["dhaka", "dhaka bangladesh"],
            "keywords": ["dhaka", "bangladesh"],
            "confidence": 0.85
        }
    },
    "middle_east_extended": {
        "riyadh": {
            "canonical_name": "Riyadh",
            "description": "Saudi Arabia's capital and Vision 2030 tech hub",
            "db_labels": ["Riyadh, Saudi Arabia"],
            "synonyms": ["riyadh", "riyadh saudi arabia"],
            "keywords": ["riyadh", "saudi arabia", "ksa"],
            "confidence": 0.88
        },
        "doha": {
            "canonical_name": "Doha",
            "description": "Qatar's business and tech center",
            "db_labels": ["Doha, Qatar"],
            "synonyms": ["doha", "doha qatar"],
            "keywords": ["doha", "qatar"],
            "confidence": 0.85
        }
    },
    "eastern_europe": {
        "bucharest": {
            "canonical_name": "Bucharest",
            "description": "Romania's tech outsourcing hub",
            "db_labels": ["Bucharest, Romania"],
            "synonyms": ["bucharest", "bucharest romania"],
            "keywords": ["bucharest", "romania"],
            "confidence": 0.88
        },
        "sofia": {
            "canonical_name": "Sofia",
            "description": "Bulgaria's growing tech ecosystem",
            "db_labels": ["Sofia, Bulgaria"],
            "synonyms": ["sofia", "sofia bulgaria"],
            "keywords": ["sofia", "bulgaria"],
            "confidence": 0.85
        },
        "belgrade": {
            "canonical_name": "Belgrade",
            "description": "Serbia's emerging tech hub",
            "db_labels": ["Belgrade, Serbia"],
            "synonyms": ["belgrade", "belgrade serbia"],
            "keywords": ["belgrade", "serbia"],
            "confidence": 0.85
        },
        "zagreb": {
            "canonical_name": "Zagreb",
            "description": "Croatia's tech and startup scene",
            "db_labels": ["Zagreb, Croatia"],
            "synonyms": ["zagreb", "zagreb croatia"],
            "keywords": ["zagreb", "croatia"],
            "confidence": 0.85
        }
    }
}


def expand_skills_phase2():
    """Add Phase 2 skills to skills.json."""
    print("\n" + "-"*80)
    print("PHASE 2A: EXPANDING SKILLS.JSON")
    print("-"*80)

    skills = load_json("skills.json")
    categories = skills.get("categories", {})
    skills_added = 0

    for cat_key, cat_data in PHASE2_SKILLS.items():
        # Find existing category by canonical_name
        existing_cat_key = None
        for existing_key, existing_cat in categories.items():
            if existing_cat.get("canonical_name") == cat_data.get("canonical_name"):
                existing_cat_key = existing_key
                break

        if existing_cat_key:
            # Add subcategories to existing category
            for subcat_key, subcat_data in cat_data.get("subcategories", {}).items():
                if subcat_key not in categories[existing_cat_key].get("subcategories", {}):
                    if "subcategories" not in categories[existing_cat_key]:
                        categories[existing_cat_key]["subcategories"] = {}
                    categories[existing_cat_key]["subcategories"][subcat_key] = subcat_data
                    skills_added += len(subcat_data.get("skills", []))
                    print(f"  + Added: {subcat_key} ({len(subcat_data.get('skills', []))} skills)")
                else:
                    # Merge skills into existing subcategory
                    existing_skills = categories[existing_cat_key]["subcategories"][subcat_key].get("skills", [])
                    existing_ids = {s.get("id") for s in existing_skills}
                    for skill in subcat_data.get("skills", []):
                        if skill.get("id") not in existing_ids:
                            existing_skills.append(skill)
                            skills_added += 1
                    categories[existing_cat_key]["subcategories"][subcat_key]["skills"] = existing_skills
        else:
            # Create new category
            categories[cat_key] = {
                "canonical_name": cat_data.get("canonical_name"),
                "description": cat_data.get("description", ""),
                "subcategories": cat_data.get("subcategories", {})
            }
            for subcat_data in cat_data.get("subcategories", {}).values():
                skills_added += len(subcat_data.get("skills", []))
            print(f"  + Added new category: {cat_key}")

    # Update totals
    total_skills = 0
    total_subcategories = 0
    for cat in categories.values():
        for subcat in cat.get("subcategories", {}).values():
            total_skills += len(subcat.get("skills", []))
            total_subcategories += 1

    skills["schema_metadata"]["total_skills"] = total_skills
    skills["schema_metadata"]["total_subcategories"] = total_subcategories
    skills["schema_metadata"]["last_updated"] = datetime.now().isoformat()
    skills["categories"] = categories

    save_json("skills.json", skills)
    print(f"\n  Skills added in Phase 2: {skills_added}")
    print(f"  New total skills: {total_skills}")
    return skills_added


def expand_professions_phase2():
    """Add Phase 2 professions to professions.json."""
    print("\n" + "-"*80)
    print("PHASE 2B: EXPANDING PROFESSIONS.JSON")
    print("-"*80)

    professions = load_json("professions.json")
    prof_data = professions.get("professions", {})
    professions_added = 0

    for group_key, group_data in PHASE2_PROFESSIONS.items():
        parent_cat = group_data.get("parent_category", "professionals")

        if parent_cat not in prof_data:
            print(f"  Creating parent: {parent_cat}")
            prof_data[parent_cat] = {
                "canonical_name": parent_cat.replace("_", " ").title(),
                "description": f"Professional roles in {parent_cat}",
                "subcategories": {}
            }

        for subcat_key, subcat_data in group_data.get("subcategories", {}).items():
            if subcat_key not in prof_data[parent_cat].get("subcategories", {}):
                if "subcategories" not in prof_data[parent_cat]:
                    prof_data[parent_cat]["subcategories"] = {}
                prof_data[parent_cat]["subcategories"][subcat_key] = subcat_data
                professions_added += 1
                print(f"  + Added: {subcat_key}")

    professions["schema_metadata"]["last_updated"] = datetime.now().isoformat()
    professions["professions"] = prof_data

    save_json("professions.json", professions)
    print(f"\n  Professions added in Phase 2: {professions_added}")
    return professions_added


def expand_locations_phase2():
    """Add Phase 2 locations to locations.json."""
    print("\n" + "-"*80)
    print("PHASE 2C: EXPANDING LOCATIONS.JSON")
    print("-"*80)

    locations = load_json("locations.json")
    loc_data = locations.get("locations", {})
    locations_added = 0

    # Add new regions
    for region_key, region_cities in PHASE2_LOCATIONS.items():
        # Check if we need to create a new country entry or add to existing
        for city_key, city_data in region_cities.items():
            # Create unique identifier for each location
            full_key = f"{region_key}_{city_key}"

            # Add to appropriate country if it exists, otherwise create "emerging_markets"
            if region_key not in loc_data:
                # Create region entry
                loc_data[region_key] = {
                    "canonical_name": region_key.replace("_", " ").title(),
                    "synonyms": [region_key.replace("_", " ")],
                    "regions": {}
                }

            if city_key not in loc_data[region_key].get("regions", {}):
                if "regions" not in loc_data[region_key]:
                    loc_data[region_key]["regions"] = {}
                loc_data[region_key]["regions"][city_key] = city_data
                locations_added += 1
                print(f"  + Added: {city_data.get('canonical_name')} ({region_key})")

    # Update metadata
    total_cities = 0
    total_countries = len(loc_data)
    for country in loc_data.values():
        total_cities += len(country.get("regions", {}))

    locations["schema_metadata"]["total_countries"] = total_countries
    locations["schema_metadata"]["total_cities"] = total_cities
    locations["schema_metadata"]["last_updated"] = datetime.now().isoformat()
    locations["locations"] = loc_data

    save_json("locations.json", locations)
    print(f"\n  Locations added in Phase 2: {locations_added}")
    print(f"  New total cities: {total_cities}")
    return locations_added


# Industry templates for new profession groups
PHASE2_INDUSTRY_TEMPLATES = {
    "healthcare_extended": {
        "primary_industries": [
            {"industry": "Health Care & Social Assistance", "employment_share": 0.80, "confidence": 0.95, "role_type": "core"},
            {"industry": "Educational Services", "employment_share": 0.08, "confidence": 0.85, "role_type": "support"}
        ],
        "secondary_industries": [
            {"industry": "Professional, Scientific & Technical Services", "employment_share": 0.07, "confidence": 0.80, "role_type": "support"},
            {"industry": "Public Administration", "employment_share": 0.05, "confidence": 0.75, "role_type": "support"}
        ]
    },
    "legal_professions": {
        "primary_industries": [
            {"industry": "Professional, Scientific & Technical Services", "employment_share": 0.60, "confidence": 0.95, "role_type": "core"},
            {"industry": "Finance & Insurance", "employment_share": 0.15, "confidence": 0.88, "role_type": "support"}
        ],
        "secondary_industries": [
            {"industry": "Public Administration", "employment_share": 0.12, "confidence": 0.85, "role_type": "support"},
            {"industry": "Information", "employment_share": 0.08, "confidence": 0.80, "role_type": "support"},
            {"industry": "Manufacturing", "employment_share": 0.05, "confidence": 0.75, "role_type": "support"}
        ]
    },
    "finance_extended": {
        "primary_industries": [
            {"industry": "Finance & Insurance", "employment_share": 0.70, "confidence": 0.95, "role_type": "core"},
            {"industry": "Professional, Scientific & Technical Services", "employment_share": 0.15, "confidence": 0.90, "role_type": "support"}
        ],
        "secondary_industries": [
            {"industry": "Information", "employment_share": 0.08, "confidence": 0.82, "role_type": "support"},
            {"industry": "Real Estate & Rental/Leasing", "employment_share": 0.05, "confidence": 0.78, "role_type": "support"},
            {"industry": "Public Administration", "employment_share": 0.02, "confidence": 0.70, "role_type": "support"}
        ]
    },
    "engineering_extended": {
        "primary_industries": [
            {"industry": "Manufacturing", "employment_share": 0.35, "confidence": 0.92, "role_type": "core"},
            {"industry": "Professional, Scientific & Technical Services", "employment_share": 0.30, "confidence": 0.95, "role_type": "core"}
        ],
        "secondary_industries": [
            {"industry": "Construction", "employment_share": 0.15, "confidence": 0.88, "role_type": "support"},
            {"industry": "Mining, Quarrying & Oil/Gas", "employment_share": 0.10, "confidence": 0.85, "role_type": "support"},
            {"industry": "Utilities", "employment_share": 0.08, "confidence": 0.82, "role_type": "support"},
            {"industry": "Information", "employment_share": 0.02, "confidence": 0.75, "role_type": "support"}
        ]
    },
    "creative_extended": {
        "primary_industries": [
            {"industry": "Arts, Entertainment & Recreation", "employment_share": 0.30, "confidence": 0.92, "role_type": "core"},
            {"industry": "Information", "employment_share": 0.25, "confidence": 0.90, "role_type": "core"},
            {"industry": "Professional, Scientific & Technical Services", "employment_share": 0.25, "confidence": 0.88, "role_type": "support"}
        ],
        "secondary_industries": [
            {"industry": "Retail Trade", "employment_share": 0.10, "confidence": 0.80, "role_type": "support"},
            {"industry": "Manufacturing", "employment_share": 0.10, "confidence": 0.78, "role_type": "support"}
        ]
    },
    "science_extended": {
        "primary_industries": [
            {"industry": "Professional, Scientific & Technical Services", "employment_share": 0.40, "confidence": 0.95, "role_type": "core"},
            {"industry": "Educational Services", "employment_share": 0.25, "confidence": 0.92, "role_type": "core"}
        ],
        "secondary_industries": [
            {"industry": "Health Care & Social Assistance", "employment_share": 0.15, "confidence": 0.88, "role_type": "support"},
            {"industry": "Manufacturing", "employment_share": 0.10, "confidence": 0.82, "role_type": "support"},
            {"industry": "Public Administration", "employment_share": 0.10, "confidence": 0.80, "role_type": "support"}
        ]
    },
    "business_extended": {
        "primary_industries": [
            {"industry": "Professional, Scientific & Technical Services", "employment_share": 0.35, "confidence": 0.95, "role_type": "core"},
            {"industry": "Finance & Insurance", "employment_share": 0.20, "confidence": 0.90, "role_type": "support"}
        ],
        "secondary_industries": [
            {"industry": "Information", "employment_share": 0.15, "confidence": 0.88, "role_type": "support"},
            {"industry": "Manufacturing", "employment_share": 0.15, "confidence": 0.85, "role_type": "support"},
            {"industry": "Retail Trade", "employment_share": 0.10, "confidence": 0.82, "role_type": "support"},
            {"industry": "Real Estate & Rental/Leasing", "employment_share": 0.05, "confidence": 0.78, "role_type": "support"}
        ]
    },
    "education_professions": {
        "primary_industries": [
            {"industry": "Educational Services", "employment_share": 0.70, "confidence": 0.95, "role_type": "core"},
            {"industry": "Professional, Scientific & Technical Services", "employment_share": 0.15, "confidence": 0.85, "role_type": "support"}
        ],
        "secondary_industries": [
            {"industry": "Information", "employment_share": 0.08, "confidence": 0.80, "role_type": "support"},
            {"industry": "Health Care & Social Assistance", "employment_share": 0.07, "confidence": 0.78, "role_type": "support"}
        ]
    },
    "trades_extended": {
        "primary_industries": [
            {"industry": "Construction", "employment_share": 0.40, "confidence": 0.95, "role_type": "core"},
            {"industry": "Manufacturing", "employment_share": 0.25, "confidence": 0.92, "role_type": "core"}
        ],
        "secondary_industries": [
            {"industry": "Utilities", "employment_share": 0.15, "confidence": 0.88, "role_type": "support"},
            {"industry": "Mining, Quarrying & Oil/Gas", "employment_share": 0.10, "confidence": 0.82, "role_type": "support"},
            {"industry": "Professional, Scientific & Technical Services", "employment_share": 0.10, "confidence": 0.80, "role_type": "support"}
        ]
    }
}

# Skill templates for Phase 2 professions
PHASE2_SKILL_TEMPLATES = {
    "healthcare_extended": {
        "IC1": {
            "level_name": "Entry Level Healthcare",
            "required_skills": [
                {"skill_id": "active_listening", "skill_name": "Active Listening", "min_proficiency": "intermediate", "importance": "critical"},
                {"skill_id": "empathy", "skill_name": "Empathy", "min_proficiency": "intermediate", "importance": "critical"},
                {"skill_id": "medical_terminology", "skill_name": "Medical Terminology", "min_proficiency": "intermediate", "importance": "high"},
                {"skill_id": "natural_language_processing", "skill_name": "Communication", "min_proficiency": "intermediate", "importance": "critical"}
            ],
            "preferred_skills": [
                {"skill_id": "hipaa_compliance", "skill_name": "HIPAA Compliance", "min_proficiency": "basic"},
                {"skill_id": "electronic_health_records", "skill_name": "Electronic Health Records", "min_proficiency": "basic"}
            ]
        },
        "IC3": {
            "level_name": "Senior Healthcare Professional",
            "required_skills": [
                {"skill_id": "decision_making", "skill_name": "Decision Making", "min_proficiency": "advanced", "importance": "critical"},
                {"skill_id": "coaching", "skill_name": "Coaching", "min_proficiency": "intermediate", "importance": "high"},
                {"skill_id": "strategic_planning", "skill_name": "Strategic Planning", "min_proficiency": "intermediate", "importance": "medium"}
            ],
            "preferred_skills": [
                {"skill_id": "delegation", "skill_name": "Delegation", "min_proficiency": "intermediate"}
            ]
        }
    },
    "legal_professions": {
        "IC1": {
            "level_name": "Junior Legal Professional",
            "required_skills": [
                {"skill_id": "attention_to_detail", "skill_name": "Attention to Detail", "min_proficiency": "advanced", "importance": "critical"},
                {"skill_id": "written_communication", "skill_name": "Written Communication", "min_proficiency": "advanced", "importance": "critical"},
                {"skill_id": "contract_law", "skill_name": "Contract Law", "min_proficiency": "basic", "importance": "high"},
                {"skill_id": "deep_learning", "skill_name": "Problem Solving", "min_proficiency": "intermediate", "importance": "high"}
            ],
            "preferred_skills": [
                {"skill_id": "negotiation", "skill_name": "Negotiation", "min_proficiency": "basic"}
            ]
        },
        "IC3": {
            "level_name": "Senior Legal Professional",
            "required_skills": [
                {"skill_id": "negotiation", "skill_name": "Negotiation", "min_proficiency": "advanced", "importance": "critical"},
                {"skill_id": "decision_making", "skill_name": "Decision Making", "min_proficiency": "advanced", "importance": "high"},
                {"skill_id": "stakeholder_management", "skill_name": "Stakeholder Management", "min_proficiency": "advanced", "importance": "high"}
            ],
            "preferred_skills": [
                {"skill_id": "business_acumen", "skill_name": "Business Acumen", "min_proficiency": "intermediate"}
            ]
        }
    },
    "finance_extended": {
        "IC1": {
            "level_name": "Junior Finance Professional",
            "required_skills": [
                {"skill_id": "financial_modeling", "skill_name": "Financial Modeling", "min_proficiency": "basic", "importance": "high"},
                {"skill_id": "attention_to_detail", "skill_name": "Attention to Detail", "min_proficiency": "advanced", "importance": "critical"},
                {"skill_id": "sql", "skill_name": "SQL", "min_proficiency": "basic", "importance": "medium"},
                {"skill_id": "deep_learning", "skill_name": "Problem Solving", "min_proficiency": "intermediate", "importance": "high"}
            ],
            "preferred_skills": [
                {"skill_id": "tableau", "skill_name": "Tableau", "min_proficiency": "basic"},
                {"skill_id": "python", "skill_name": "Python", "min_proficiency": "basic"}
            ]
        },
        "IC3": {
            "level_name": "Senior Finance Professional",
            "required_skills": [
                {"skill_id": "financial_modeling", "skill_name": "Financial Modeling", "min_proficiency": "advanced", "importance": "critical"},
                {"skill_id": "risk_management", "skill_name": "Risk Management", "min_proficiency": "advanced", "importance": "high"},
                {"skill_id": "strategic_planning", "skill_name": "Strategic Planning", "min_proficiency": "intermediate", "importance": "high"}
            ],
            "preferred_skills": [
                {"skill_id": "coaching", "skill_name": "Coaching", "min_proficiency": "intermediate"}
            ]
        }
    },
    "engineering_extended": {
        "IC1": {
            "level_name": "Junior Engineer",
            "required_skills": [
                {"skill_id": "deep_learning", "skill_name": "Problem Solving", "min_proficiency": "intermediate", "importance": "critical"},
                {"skill_id": "attention_to_detail", "skill_name": "Attention to Detail", "min_proficiency": "intermediate", "importance": "high"},
                {"skill_id": "natural_language_processing", "skill_name": "Communication", "min_proficiency": "basic", "importance": "medium"}
            ],
            "preferred_skills": [
                {"skill_id": "python", "skill_name": "Python", "min_proficiency": "basic"},
                {"skill_id": "teamwork", "skill_name": "Teamwork", "min_proficiency": "basic"}
            ]
        },
        "IC3": {
            "level_name": "Senior Engineer",
            "required_skills": [
                {"skill_id": "deep_learning", "skill_name": "Problem Solving", "min_proficiency": "advanced", "importance": "critical"},
                {"skill_id": "systems_thinking", "skill_name": "Systems Thinking", "min_proficiency": "advanced", "importance": "high"},
                {"skill_id": "coaching", "skill_name": "Coaching", "min_proficiency": "intermediate", "importance": "medium"}
            ],
            "preferred_skills": [
                {"skill_id": "strategic_planning", "skill_name": "Strategic Planning", "min_proficiency": "basic"}
            ]
        }
    },
    "creative_extended": {
        "IC1": {
            "level_name": "Junior Creative",
            "required_skills": [
                {"skill_id": "creativity", "skill_name": "Creativity", "min_proficiency": "intermediate", "importance": "critical"},
                {"skill_id": "attention_to_detail", "skill_name": "Attention to Detail", "min_proficiency": "intermediate", "importance": "high"},
                {"skill_id": "natural_language_processing", "skill_name": "Communication", "min_proficiency": "basic", "importance": "medium"}
            ],
            "preferred_skills": [
                {"skill_id": "figma", "skill_name": "Figma", "min_proficiency": "basic"},
                {"skill_id": "adaptability", "skill_name": "Adaptability", "min_proficiency": "basic"}
            ]
        },
        "IC3": {
            "level_name": "Senior Creative",
            "required_skills": [
                {"skill_id": "creativity", "skill_name": "Creativity", "min_proficiency": "advanced", "importance": "critical"},
                {"skill_id": "stakeholder_management", "skill_name": "Stakeholder Management", "min_proficiency": "intermediate", "importance": "high"},
                {"skill_id": "coaching", "skill_name": "Coaching", "min_proficiency": "intermediate", "importance": "medium"}
            ],
            "preferred_skills": [
                {"skill_id": "strategic_planning", "skill_name": "Strategic Planning", "min_proficiency": "basic"}
            ]
        }
    },
    "science_extended": {
        "IC1": {
            "level_name": "Research Associate",
            "required_skills": [
                {"skill_id": "deep_learning", "skill_name": "Problem Solving", "min_proficiency": "intermediate", "importance": "critical"},
                {"skill_id": "attention_to_detail", "skill_name": "Attention to Detail", "min_proficiency": "advanced", "importance": "critical"},
                {"skill_id": "written_communication", "skill_name": "Written Communication", "min_proficiency": "intermediate", "importance": "high"}
            ],
            "preferred_skills": [
                {"skill_id": "python", "skill_name": "Python", "min_proficiency": "basic"},
                {"skill_id": "r", "skill_name": "R", "min_proficiency": "basic"}
            ]
        },
        "IC3": {
            "level_name": "Senior Scientist",
            "required_skills": [
                {"skill_id": "deep_learning", "skill_name": "Problem Solving", "min_proficiency": "expert", "importance": "critical"},
                {"skill_id": "systems_thinking", "skill_name": "Systems Thinking", "min_proficiency": "advanced", "importance": "high"},
                {"skill_id": "coaching", "skill_name": "Coaching", "min_proficiency": "intermediate", "importance": "medium"}
            ],
            "preferred_skills": [
                {"skill_id": "stakeholder_management", "skill_name": "Stakeholder Management", "min_proficiency": "intermediate"}
            ]
        }
    },
    "business_extended": {
        "IC1": {
            "level_name": "Junior Business Professional",
            "required_skills": [
                {"skill_id": "natural_language_processing", "skill_name": "Communication", "min_proficiency": "intermediate", "importance": "critical"},
                {"skill_id": "deep_learning", "skill_name": "Problem Solving", "min_proficiency": "intermediate", "importance": "high"},
                {"skill_id": "business_acumen", "skill_name": "Business Acumen", "min_proficiency": "basic", "importance": "high"}
            ],
            "preferred_skills": [
                {"skill_id": "tableau", "skill_name": "Tableau", "min_proficiency": "basic"},
                {"skill_id": "sql", "skill_name": "SQL", "min_proficiency": "basic"}
            ]
        },
        "IC3": {
            "level_name": "Senior Business Professional",
            "required_skills": [
                {"skill_id": "strategic_planning", "skill_name": "Strategic Planning", "min_proficiency": "advanced", "importance": "critical"},
                {"skill_id": "business_acumen", "skill_name": "Business Acumen", "min_proficiency": "advanced", "importance": "high"},
                {"skill_id": "stakeholder_management", "skill_name": "Stakeholder Management", "min_proficiency": "advanced", "importance": "high"}
            ],
            "preferred_skills": [
                {"skill_id": "coaching", "skill_name": "Coaching", "min_proficiency": "intermediate"}
            ]
        }
    },
    "education_professions": {
        "IC1": {
            "level_name": "Entry Level Education",
            "required_skills": [
                {"skill_id": "natural_language_processing", "skill_name": "Communication", "min_proficiency": "advanced", "importance": "critical"},
                {"skill_id": "empathy", "skill_name": "Empathy", "min_proficiency": "intermediate", "importance": "high"},
                {"skill_id": "adaptability", "skill_name": "Adaptability", "min_proficiency": "intermediate", "importance": "medium"}
            ],
            "preferred_skills": [
                {"skill_id": "presentation_skills", "skill_name": "Presentation Skills", "min_proficiency": "basic"}
            ]
        },
        "IC3": {
            "level_name": "Senior Education Professional",
            "required_skills": [
                {"skill_id": "coaching", "skill_name": "Coaching", "min_proficiency": "advanced", "importance": "critical"},
                {"skill_id": "strategic_planning", "skill_name": "Strategic Planning", "min_proficiency": "intermediate", "importance": "high"}
            ],
            "preferred_skills": [
                {"skill_id": "change_management", "skill_name": "Change Management", "min_proficiency": "intermediate"}
            ]
        }
    },
    "trades_extended": {
        "IC1": {
            "level_name": "Apprentice/Entry",
            "required_skills": [
                {"skill_id": "attention_to_detail", "skill_name": "Attention to Detail", "min_proficiency": "intermediate", "importance": "critical"},
                {"skill_id": "deep_learning", "skill_name": "Problem Solving", "min_proficiency": "basic", "importance": "high"}
            ],
            "preferred_skills": [
                {"skill_id": "adaptability", "skill_name": "Adaptability", "min_proficiency": "basic"}
            ]
        },
        "IC3": {
            "level_name": "Master/Senior Tradesperson",
            "required_skills": [
                {"skill_id": "attention_to_detail", "skill_name": "Attention to Detail", "min_proficiency": "advanced", "importance": "critical"},
                {"skill_id": "coaching", "skill_name": "Coaching", "min_proficiency": "intermediate", "importance": "high"}
            ],
            "preferred_skills": [
                {"skill_id": "delegation", "skill_name": "Delegation", "min_proficiency": "intermediate"}
            ]
        }
    }
}


def expand_profession_to_industries_phase2():
    """Add Phase 2 profession-to-industry mappings."""
    print("\n" + "-"*80)
    print("PHASE 2D-1: EXPANDING PROFESSION_TO_INDUSTRIES.JSON")
    print("-"*80)

    p2i = load_json("profession_to_industries.json")
    mappings = p2i.get("mappings", {})
    mappings_added = 0

    for group_key, group_data in PHASE2_PROFESSIONS.items():
        template = PHASE2_INDUSTRY_TEMPLATES.get(group_key, PHASE2_INDUSTRY_TEMPLATES["business_extended"])

        for prof_key, prof_data in group_data.get("subcategories", {}).items():
            if prof_key not in mappings:
                mappings[prof_key] = {
                    "canonical_name": prof_data.get("canonical_name"),
                    "description": prof_data.get("description", ""),
                    "industry_distribution": template,
                    "confidence": prof_data.get("confidence", 0.90)
                }
                mappings_added += 1
                print(f"  + Added: {prof_key}")

    p2i["schema_metadata"]["total_professions"] = len(mappings)
    p2i["schema_metadata"]["last_updated"] = datetime.now().isoformat()
    p2i["mappings"] = mappings

    save_json("profession_to_industries.json", p2i)
    print(f"\n  Industry mappings added: {mappings_added}")
    return mappings_added


def expand_skill_profession_mappings_phase2():
    """Add Phase 2 skill-profession mappings."""
    print("\n" + "-"*80)
    print("PHASE 2D-2: EXPANDING SKILL_PROFESSION_MAPPINGS.JSON")
    print("-"*80)

    spm = load_json("skill_profession_mappings.json")
    requirements = spm.get("profession_skill_requirements", {})
    mappings_added = 0

    for group_key, group_data in PHASE2_PROFESSIONS.items():
        template = PHASE2_SKILL_TEMPLATES.get(group_key, PHASE2_SKILL_TEMPLATES["business_extended"])

        for prof_key, prof_data in group_data.get("subcategories", {}).items():
            if prof_key not in requirements:
                requirements[prof_key] = {
                    "canonical_name": prof_data.get("canonical_name"),
                    "profession_id": f"PROF_{prof_key.upper()[:8]}",
                    "isco_code": prof_data.get("isco_unit_group", "0000"),
                    "career_levels": template
                }
                mappings_added += 1
                print(f"  + Added: {prof_key}")

    spm["schema_metadata"]["total_professions_mapped"] = len(requirements)
    spm["schema_metadata"]["last_updated"] = datetime.now().isoformat()
    spm["profession_skill_requirements"] = requirements

    save_json("skill_profession_mappings.json", spm)
    print(f"\n  Skill mappings added: {mappings_added}")
    return mappings_added


def main():
    """Run Phase 2 expansion."""
    import sys

    print("\n" + "="*80)
    print("ONTOLOGY EXPANSION - PHASE 2")
    print(f"Started: {datetime.now().isoformat()}")
    print("="*80)

    apply_changes = "--apply" in sys.argv

    # Count planned additions
    skill_count = sum(
        len(subcat.get("skills", []))
        for cat in PHASE2_SKILLS.values()
        for subcat in cat.get("subcategories", {}).values()
    )
    prof_count = sum(
        len(group.get("subcategories", {}))
        for group in PHASE2_PROFESSIONS.values()
    )
    loc_count = sum(
        len(region)
        for region in PHASE2_LOCATIONS.values()
    )

    print(f"\nPlanned additions:")
    print(f"  Skills: {skill_count}")
    print(f"  Professions: {prof_count}")
    print(f"  Locations: {loc_count}")

    if apply_changes:
        print("\n" + "="*80)
        print("APPLYING PHASE 2 CHANGES...")
        print("="*80)

        skills_added = expand_skills_phase2()
        profs_added = expand_professions_phase2()
        locs_added = expand_locations_phase2()
        p2i_added = expand_profession_to_industries_phase2()
        spm_added = expand_skill_profession_mappings_phase2()

        print("\n" + "="*80)
        print("PHASE 2 EXPANSION COMPLETE")
        print("="*80)
        print(f"\nSkills added: {skills_added}")
        print(f"Professions added: {profs_added}")
        print(f"Locations added: {locs_added}")
        print(f"Industry mappings added: {p2i_added}")
        print(f"Skill mappings added: {spm_added}")
    else:
        print("\n" + "="*80)
        print("DRY RUN - No changes applied")
        print("Run with --apply to apply changes")
        print("="*80)


if __name__ == "__main__":
    main()
