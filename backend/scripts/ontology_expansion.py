#!/usr/bin/env python3
"""
Ontology Expansion Script

This script systematically expands the ontology files following strict structural rules:
1. Maintains exact JSON structure of each file
2. Uses canonical keys (snake_case)
3. Adds data based on O*NET, ESCO, and other authoritative sources
4. Ensures referential integrity across mapping files

Author: System Architect
Date: 2025-12-18
"""

import json
import os
from datetime import datetime
from typing import Dict, List, Any, Set
from pathlib import Path

# Base paths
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

def to_snake_case(text: str) -> str:
    """Convert text to snake_case canonical key."""
    return text.lower().replace(' ', '_').replace('-', '_').replace('/', '_').replace('&', 'and')

# ============================================================================
# SKILL EXPANSIONS - Based on O*NET Content Model & ESCO Skills Pillar
# ============================================================================

# New skills to add - organized by category/subcategory
# Each skill follows the exact structure: id, name, type, synonyms, description, proficiency_levels, related_skills, demand_trend

NEW_SKILLS_BY_CATEGORY = {
    "professional_soft_skills": {
        "canonical_name": "Professional & Soft Skills",
        "subcategories": {
            "emotional_intelligence": {
                "canonical_name": "Emotional Intelligence",
                "skills": [
                    {
                        "id": "emotional_intelligence",
                        "name": "Emotional Intelligence",
                        "type": "soft",
                        "synonyms": ["EQ", "emotional quotient", "emotional awareness", "empathy"],
                        "description": "Ability to recognize, understand, and manage emotions in oneself and others",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Communication", "Leadership", "Conflict Resolution"],
                        "demand_trend": "high_growth"
                    },
                    {
                        "id": "active_listening",
                        "name": "Active Listening",
                        "type": "soft",
                        "synonyms": ["attentive listening", "empathetic listening"],
                        "description": "Fully concentrating on what is being said rather than passively hearing",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Communication", "Emotional Intelligence"],
                        "demand_trend": "stable_high"
                    },
                    {
                        "id": "empathy",
                        "name": "Empathy",
                        "type": "soft",
                        "synonyms": ["understanding others", "perspective taking"],
                        "description": "Understanding and sharing the feelings of others",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Emotional Intelligence", "Communication"],
                        "demand_trend": "high_growth"
                    },
                    {
                        "id": "self_awareness",
                        "name": "Self-Awareness",
                        "type": "soft",
                        "synonyms": ["self-reflection", "introspection"],
                        "description": "Conscious knowledge of one's own character, feelings, and motivations",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Emotional Intelligence", "Leadership"],
                        "demand_trend": "growing"
                    }
                ]
            },
            "negotiation_influence": {
                "canonical_name": "Negotiation & Influence",
                "skills": [
                    {
                        "id": "negotiation",
                        "name": "Negotiation",
                        "type": "soft",
                        "synonyms": ["negotiating", "deal making", "bargaining"],
                        "description": "Reaching mutually beneficial agreements through discussion",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Communication", "Persuasion", "Conflict Resolution"],
                        "demand_trend": "stable_high"
                    },
                    {
                        "id": "persuasion",
                        "name": "Persuasion",
                        "type": "soft",
                        "synonyms": ["influencing", "convincing", "persuading others"],
                        "description": "Ability to convince others to adopt a particular viewpoint or take action",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Communication", "Negotiation", "Leadership"],
                        "demand_trend": "stable_high"
                    },
                    {
                        "id": "conflict_resolution",
                        "name": "Conflict Resolution",
                        "type": "soft",
                        "synonyms": ["conflict management", "dispute resolution", "mediation"],
                        "description": "Facilitating peaceful resolution of disagreements",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Communication", "Emotional Intelligence", "Negotiation"],
                        "demand_trend": "stable_high"
                    },
                    {
                        "id": "stakeholder_management",
                        "name": "Stakeholder Management",
                        "type": "soft",
                        "synonyms": ["stakeholder engagement", "relationship management"],
                        "description": "Managing relationships with all parties who have an interest in a project",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Communication", "Project Management", "Negotiation"],
                        "demand_trend": "growing"
                    }
                ]
            },
            "management_skills": {
                "canonical_name": "Management Skills",
                "skills": [
                    {
                        "id": "delegation",
                        "name": "Delegation",
                        "type": "soft",
                        "synonyms": ["task delegation", "work assignment"],
                        "description": "Assigning responsibilities and authority to others effectively",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Leadership", "Team Management", "Communication"],
                        "demand_trend": "stable"
                    },
                    {
                        "id": "coaching",
                        "name": "Coaching",
                        "type": "soft",
                        "synonyms": ["mentoring", "developing others", "talent development"],
                        "description": "Developing others through guidance and feedback",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Leadership", "Communication", "Emotional Intelligence"],
                        "demand_trend": "high_growth"
                    },
                    {
                        "id": "performance_management",
                        "name": "Performance Management",
                        "type": "soft",
                        "synonyms": ["performance reviews", "employee evaluation"],
                        "description": "Setting goals, providing feedback, and evaluating employee performance",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Leadership", "Communication", "Coaching"],
                        "demand_trend": "stable"
                    },
                    {
                        "id": "change_management",
                        "name": "Change Management",
                        "type": "soft",
                        "synonyms": ["organizational change", "transformation management"],
                        "description": "Managing transitions in organizations and processes",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Leadership", "Communication", "Project Management"],
                        "demand_trend": "high_growth"
                    },
                    {
                        "id": "team_building",
                        "name": "Team Building",
                        "type": "soft",
                        "synonyms": ["team development", "team formation"],
                        "description": "Creating and developing effective teams",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Leadership", "Communication", "Collaboration"],
                        "demand_trend": "stable_high"
                    }
                ]
            },
            "cognitive_extended": {
                "canonical_name": "Cognitive & Analytical",
                "skills": [
                    {
                        "id": "systems_thinking",
                        "name": "Systems Thinking",
                        "type": "soft",
                        "synonyms": ["holistic thinking", "big picture thinking"],
                        "description": "Understanding how parts of a system interrelate and work over time",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Critical Thinking", "Problem Solving", "Strategic Thinking"],
                        "demand_trend": "high_growth"
                    },
                    {
                        "id": "decision_making",
                        "name": "Decision Making",
                        "type": "soft",
                        "synonyms": ["decision analysis", "judgment"],
                        "description": "Selecting the best course of action among alternatives",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Critical Thinking", "Problem Solving", "Risk Assessment"],
                        "demand_trend": "stable_high"
                    },
                    {
                        "id": "creativity",
                        "name": "Creativity",
                        "type": "soft",
                        "synonyms": ["creative thinking", "innovation", "ideation"],
                        "description": "Generating novel and valuable ideas",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Problem Solving", "Design Thinking"],
                        "demand_trend": "high_growth"
                    },
                    {
                        "id": "adaptability",
                        "name": "Adaptability",
                        "type": "soft",
                        "synonyms": ["flexibility", "agility", "versatility"],
                        "description": "Adjusting to new conditions and changing circumstances",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Resilience", "Problem Solving"],
                        "demand_trend": "high_growth"
                    },
                    {
                        "id": "resilience",
                        "name": "Resilience",
                        "type": "soft",
                        "synonyms": ["grit", "perseverance", "mental toughness"],
                        "description": "Ability to recover quickly from difficulties",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Adaptability", "Emotional Intelligence"],
                        "demand_trend": "high_growth"
                    },
                    {
                        "id": "attention_to_detail",
                        "name": "Attention to Detail",
                        "type": "soft",
                        "synonyms": ["detail oriented", "thoroughness", "precision"],
                        "description": "Careful and thorough approach to work",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Quality Assurance", "Analytical Thinking"],
                        "demand_trend": "stable_high"
                    }
                ]
            }
        }
    },
    "tools_platforms": {
        "canonical_name": "Tools & Platforms",
        "subcategories": {
            "design_tools": {
                "canonical_name": "Design & Prototyping Tools",
                "skills": [
                    {
                        "id": "figma",
                        "name": "Figma",
                        "type": "tool",
                        "synonyms": ["Figma Design", "FigJam"],
                        "description": "Collaborative interface design tool",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["UI Design", "UX Design", "Prototyping"],
                        "demand_trend": "high_growth"
                    },
                    {
                        "id": "sketch",
                        "name": "Sketch",
                        "type": "tool",
                        "synonyms": ["Sketch App"],
                        "description": "Digital design platform for Mac",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["UI Design", "Figma"],
                        "demand_trend": "declining"
                    },
                    {
                        "id": "adobe_xd",
                        "name": "Adobe XD",
                        "type": "tool",
                        "synonyms": ["XD", "Experience Design"],
                        "description": "UI/UX design and prototyping tool",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["UI Design", "Adobe Creative Suite"],
                        "demand_trend": "stable"
                    },
                    {
                        "id": "invision",
                        "name": "InVision",
                        "type": "tool",
                        "synonyms": ["InVision Studio"],
                        "description": "Digital product design platform",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Prototyping", "UI Design"],
                        "demand_trend": "declining"
                    },
                    {
                        "id": "miro",
                        "name": "Miro",
                        "type": "tool",
                        "synonyms": ["Miro Board", "digital whiteboard"],
                        "description": "Online collaborative whiteboard platform",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Collaboration", "Design Thinking", "Brainstorming"],
                        "demand_trend": "high_growth"
                    }
                ]
            },
            "project_tools": {
                "canonical_name": "Project & Collaboration Tools",
                "skills": [
                    {
                        "id": "jira",
                        "name": "Jira",
                        "type": "tool",
                        "synonyms": ["Jira Software", "Atlassian Jira"],
                        "description": "Project tracking and issue management tool",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Project Management", "Agile", "Scrum"],
                        "demand_trend": "stable_high"
                    },
                    {
                        "id": "confluence",
                        "name": "Confluence",
                        "type": "tool",
                        "synonyms": ["Atlassian Confluence"],
                        "description": "Team collaboration and documentation tool",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Documentation", "Collaboration"],
                        "demand_trend": "stable"
                    },
                    {
                        "id": "asana",
                        "name": "Asana",
                        "type": "tool",
                        "synonyms": ["Asana Project Management"],
                        "description": "Work management platform for teams",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Project Management", "Task Management"],
                        "demand_trend": "growing"
                    },
                    {
                        "id": "monday_com",
                        "name": "Monday.com",
                        "type": "tool",
                        "synonyms": ["Monday", "monday.com"],
                        "description": "Work operating system for project management",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Project Management", "Workflow Automation"],
                        "demand_trend": "growing"
                    },
                    {
                        "id": "notion",
                        "name": "Notion",
                        "type": "tool",
                        "synonyms": ["Notion.so"],
                        "description": "All-in-one workspace for notes, docs, and projects",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Documentation", "Knowledge Management"],
                        "demand_trend": "high_growth"
                    },
                    {
                        "id": "airtable",
                        "name": "Airtable",
                        "type": "tool",
                        "synonyms": ["Airtable Database"],
                        "description": "Cloud-based database and spreadsheet hybrid",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Database Management", "No-Code"],
                        "demand_trend": "growing"
                    },
                    {
                        "id": "slack",
                        "name": "Slack",
                        "type": "tool",
                        "synonyms": ["Slack Messaging"],
                        "description": "Business communication platform",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Communication", "Collaboration"],
                        "demand_trend": "stable_high"
                    },
                    {
                        "id": "microsoft_teams",
                        "name": "Microsoft Teams",
                        "type": "tool",
                        "synonyms": ["MS Teams", "Teams"],
                        "description": "Business communication and collaboration platform",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Communication", "Microsoft 365"],
                        "demand_trend": "high_growth"
                    }
                ]
            },
            "data_tools": {
                "canonical_name": "Data & Analytics Tools",
                "skills": [
                    {
                        "id": "tableau",
                        "name": "Tableau",
                        "type": "tool",
                        "synonyms": ["Tableau Desktop", "Tableau Server"],
                        "description": "Business intelligence and data visualization platform",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Data Visualization", "Business Intelligence", "SQL"],
                        "demand_trend": "stable_high"
                    },
                    {
                        "id": "power_bi",
                        "name": "Power BI",
                        "type": "tool",
                        "synonyms": ["Microsoft Power BI", "PowerBI"],
                        "description": "Microsoft business analytics service",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Data Visualization", "Business Intelligence", "DAX"],
                        "demand_trend": "high_growth"
                    },
                    {
                        "id": "looker",
                        "name": "Looker",
                        "type": "tool",
                        "synonyms": ["Google Looker", "Looker Studio"],
                        "description": "Business intelligence and data analytics platform",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Data Visualization", "SQL", "LookML"],
                        "demand_trend": "growing"
                    },
                    {
                        "id": "databricks",
                        "name": "Databricks",
                        "type": "tool",
                        "synonyms": ["Databricks Platform"],
                        "description": "Unified analytics platform for data engineering and ML",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Apache Spark", "Data Engineering", "Machine Learning"],
                        "demand_trend": "high_growth"
                    },
                    {
                        "id": "snowflake",
                        "name": "Snowflake",
                        "type": "tool",
                        "synonyms": ["Snowflake Data Cloud"],
                        "description": "Cloud-based data warehousing platform",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["SQL", "Data Warehousing", "ETL"],
                        "demand_trend": "high_growth"
                    },
                    {
                        "id": "dbt",
                        "name": "dbt",
                        "type": "tool",
                        "synonyms": ["dbt Core", "dbt Cloud", "data build tool"],
                        "description": "Data transformation tool for analytics engineering",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["SQL", "Data Engineering", "Analytics Engineering"],
                        "demand_trend": "high_growth"
                    }
                ]
            },
            "infrastructure_tools": {
                "canonical_name": "Infrastructure & DevOps Tools",
                "skills": [
                    {
                        "id": "terraform",
                        "name": "Terraform",
                        "type": "tool",
                        "synonyms": ["HashiCorp Terraform", "TF"],
                        "description": "Infrastructure as code tool",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Infrastructure as Code", "Cloud Computing", "DevOps"],
                        "demand_trend": "high_growth"
                    },
                    {
                        "id": "ansible",
                        "name": "Ansible",
                        "type": "tool",
                        "synonyms": ["Red Hat Ansible"],
                        "description": "IT automation and configuration management tool",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Configuration Management", "DevOps", "Automation"],
                        "demand_trend": "stable"
                    },
                    {
                        "id": "prometheus",
                        "name": "Prometheus",
                        "type": "tool",
                        "synonyms": ["Prometheus Monitoring"],
                        "description": "Open-source monitoring and alerting toolkit",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Monitoring", "Observability", "Grafana"],
                        "demand_trend": "stable_high"
                    },
                    {
                        "id": "grafana",
                        "name": "Grafana",
                        "type": "tool",
                        "synonyms": ["Grafana Labs"],
                        "description": "Open-source analytics and monitoring platform",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Data Visualization", "Monitoring", "Prometheus"],
                        "demand_trend": "stable_high"
                    },
                    {
                        "id": "jenkins",
                        "name": "Jenkins",
                        "type": "tool",
                        "synonyms": ["Jenkins CI"],
                        "description": "Open-source automation server for CI/CD",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["CI/CD", "DevOps", "Automation"],
                        "demand_trend": "stable"
                    },
                    {
                        "id": "github_actions",
                        "name": "GitHub Actions",
                        "type": "tool",
                        "synonyms": ["GH Actions"],
                        "description": "CI/CD and automation platform integrated with GitHub",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["CI/CD", "Git", "DevOps"],
                        "demand_trend": "high_growth"
                    },
                    {
                        "id": "gitlab_ci",
                        "name": "GitLab CI",
                        "type": "tool",
                        "synonyms": ["GitLab CI/CD"],
                        "description": "CI/CD platform integrated with GitLab",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["CI/CD", "Git", "DevOps"],
                        "demand_trend": "growing"
                    },
                    {
                        "id": "argocd",
                        "name": "ArgoCD",
                        "type": "tool",
                        "synonyms": ["Argo CD"],
                        "description": "GitOps continuous delivery tool for Kubernetes",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Kubernetes", "GitOps", "DevOps"],
                        "demand_trend": "high_growth"
                    }
                ]
            }
        }
    },
    "domain_knowledge": {
        "canonical_name": "Domain & Industry Knowledge",
        "subcategories": {
            "compliance_regulatory": {
                "canonical_name": "Compliance & Regulatory",
                "skills": [
                    {
                        "id": "hipaa_compliance",
                        "name": "HIPAA Compliance",
                        "type": "domain",
                        "synonyms": ["HIPAA", "Health Insurance Portability"],
                        "description": "US healthcare data privacy and security regulations",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Healthcare", "Data Privacy", "Compliance"],
                        "demand_trend": "stable_high",
                        "industry_relevance": ["Health Care & Social Assistance", "Information"]
                    },
                    {
                        "id": "gdpr",
                        "name": "GDPR",
                        "type": "domain",
                        "synonyms": ["General Data Protection Regulation", "EU Data Privacy"],
                        "description": "European Union data protection and privacy regulation",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Data Privacy", "Compliance", "Legal"],
                        "demand_trend": "stable_high",
                        "industry_relevance": ["Information", "Finance & Insurance", "All"]
                    },
                    {
                        "id": "sox_compliance",
                        "name": "SOX Compliance",
                        "type": "domain",
                        "synonyms": ["Sarbanes-Oxley", "SOX", "SOC"],
                        "description": "US corporate financial reporting requirements",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Accounting", "Compliance", "Internal Audit"],
                        "demand_trend": "stable",
                        "industry_relevance": ["Finance & Insurance", "Public Companies"]
                    },
                    {
                        "id": "soc_2",
                        "name": "SOC 2",
                        "type": "domain",
                        "synonyms": ["SOC 2 Type II", "Service Organization Control"],
                        "description": "Security and compliance framework for service organizations",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Cybersecurity", "Compliance", "Audit"],
                        "demand_trend": "high_growth",
                        "industry_relevance": ["Information", "SaaS", "Cloud Services"]
                    },
                    {
                        "id": "pci_dss",
                        "name": "PCI DSS",
                        "type": "domain",
                        "synonyms": ["PCI", "Payment Card Industry Data Security Standard"],
                        "description": "Security standards for payment card data",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Cybersecurity", "Compliance", "Payment Processing"],
                        "demand_trend": "stable",
                        "industry_relevance": ["Finance & Insurance", "Retail Trade", "E-commerce"]
                    },
                    {
                        "id": "aml_kyc",
                        "name": "AML/KYC",
                        "type": "domain",
                        "synonyms": ["Anti-Money Laundering", "Know Your Customer"],
                        "description": "Financial crime prevention and customer verification",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Compliance", "Risk Management", "Financial Services"],
                        "demand_trend": "stable_high",
                        "industry_relevance": ["Finance & Insurance", "Banking"]
                    },
                    {
                        "id": "ccpa",
                        "name": "CCPA",
                        "type": "domain",
                        "synonyms": ["California Consumer Privacy Act", "California Privacy"],
                        "description": "California state data privacy law",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Data Privacy", "GDPR", "Compliance"],
                        "demand_trend": "growing",
                        "industry_relevance": ["Information", "All US Companies"]
                    },
                    {
                        "id": "iso_27001",
                        "name": "ISO 27001",
                        "type": "domain",
                        "synonyms": ["ISO 27001 Certification", "Information Security Management"],
                        "description": "International information security management standard",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Cybersecurity", "Compliance", "Risk Management"],
                        "demand_trend": "stable_high",
                        "industry_relevance": ["Information", "All"]
                    }
                ]
            },
            "supply_chain": {
                "canonical_name": "Supply Chain & Operations",
                "skills": [
                    {
                        "id": "supply_chain_management",
                        "name": "Supply Chain Management",
                        "type": "domain",
                        "synonyms": ["SCM", "supply chain", "logistics management"],
                        "description": "Management of flow of goods, services, and information",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Logistics", "Procurement", "Operations Management"],
                        "demand_trend": "stable_high",
                        "industry_relevance": ["Manufacturing", "Retail Trade", "Transportation"]
                    },
                    {
                        "id": "inventory_management",
                        "name": "Inventory Management",
                        "type": "domain",
                        "synonyms": ["stock management", "inventory control"],
                        "description": "Managing and controlling inventory levels and flow",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Supply Chain Management", "Operations", "ERP"],
                        "demand_trend": "stable",
                        "industry_relevance": ["Retail Trade", "Manufacturing", "E-commerce"]
                    },
                    {
                        "id": "procurement",
                        "name": "Procurement",
                        "type": "domain",
                        "synonyms": ["purchasing", "sourcing", "vendor management"],
                        "description": "Acquiring goods and services for an organization",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Supply Chain Management", "Negotiation", "Contract Management"],
                        "demand_trend": "stable",
                        "industry_relevance": ["All Industries"]
                    },
                    {
                        "id": "lean_manufacturing",
                        "name": "Lean Manufacturing",
                        "type": "domain",
                        "synonyms": ["lean", "lean production", "Toyota Production System"],
                        "description": "Systematic method for waste minimization in manufacturing",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Six Sigma", "Operations Management", "Process Improvement"],
                        "demand_trend": "stable",
                        "industry_relevance": ["Manufacturing", "Operations"]
                    },
                    {
                        "id": "six_sigma",
                        "name": "Six Sigma",
                        "type": "domain",
                        "synonyms": ["6 Sigma", "DMAIC", "process improvement"],
                        "description": "Data-driven approach to eliminate defects",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Lean Manufacturing", "Quality Management", "Statistics"],
                        "demand_trend": "stable",
                        "industry_relevance": ["Manufacturing", "Operations", "Healthcare"]
                    }
                ]
            }
        }
    },
    "ai_emerging": {
        "canonical_name": "AI & Emerging Technologies",
        "subcategories": {
            "generative_ai_extended": {
                "canonical_name": "Generative AI & LLMs",
                "skills": [
                    {
                        "id": "prompt_engineering",
                        "name": "Prompt Engineering",
                        "type": "technical",
                        "synonyms": ["prompt design", "LLM prompting"],
                        "description": "Designing effective prompts for large language models",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["LLM", "AI/ML", "Natural Language Processing"],
                        "demand_trend": "high_growth"
                    },
                    {
                        "id": "langchain",
                        "name": "LangChain",
                        "type": "tool",
                        "synonyms": ["Lang Chain", "LangChain Framework"],
                        "description": "Framework for developing LLM-powered applications",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Python", "LLM", "AI/ML"],
                        "demand_trend": "high_growth"
                    },
                    {
                        "id": "rag_architecture",
                        "name": "RAG Architecture",
                        "type": "technical",
                        "synonyms": ["Retrieval Augmented Generation", "RAG"],
                        "description": "Combining retrieval systems with generative AI",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["LLM", "Vector Databases", "Information Retrieval"],
                        "demand_trend": "high_growth"
                    },
                    {
                        "id": "vector_databases",
                        "name": "Vector Databases",
                        "type": "technical",
                        "synonyms": ["vector DB", "Pinecone", "Weaviate", "Milvus", "ChromaDB"],
                        "description": "Databases optimized for similarity search on vector embeddings",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["RAG Architecture", "Machine Learning", "Embeddings"],
                        "demand_trend": "high_growth"
                    },
                    {
                        "id": "llm_fine_tuning",
                        "name": "LLM Fine-tuning",
                        "type": "technical",
                        "synonyms": ["model fine-tuning", "transfer learning LLM"],
                        "description": "Adapting pre-trained language models to specific tasks",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Machine Learning", "NLP", "Deep Learning"],
                        "demand_trend": "high_growth"
                    },
                    {
                        "id": "openai_api",
                        "name": "OpenAI API",
                        "type": "tool",
                        "synonyms": ["GPT API", "ChatGPT API"],
                        "description": "Integration with OpenAI's language models",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["API Integration", "LLM", "Python"],
                        "demand_trend": "high_growth"
                    },
                    {
                        "id": "hugging_face",
                        "name": "Hugging Face",
                        "type": "tool",
                        "synonyms": ["HuggingFace", "Transformers Library"],
                        "description": "Platform and library for ML models",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Machine Learning", "NLP", "PyTorch"],
                        "demand_trend": "high_growth"
                    }
                ]
            },
            "mlops_extended": {
                "canonical_name": "MLOps & AI Infrastructure",
                "skills": [
                    {
                        "id": "mlops",
                        "name": "MLOps",
                        "type": "technical",
                        "synonyms": ["ML Operations", "Machine Learning Operations"],
                        "description": "DevOps practices for machine learning systems",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Machine Learning", "DevOps", "CI/CD"],
                        "demand_trend": "high_growth"
                    },
                    {
                        "id": "mlflow",
                        "name": "MLflow",
                        "type": "tool",
                        "synonyms": ["ML Flow"],
                        "description": "Platform for ML lifecycle management",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["MLOps", "Machine Learning", "Experiment Tracking"],
                        "demand_trend": "growing"
                    },
                    {
                        "id": "kubeflow",
                        "name": "Kubeflow",
                        "type": "tool",
                        "synonyms": ["Kubeflow Pipelines"],
                        "description": "ML toolkit for Kubernetes",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["Kubernetes", "MLOps", "Machine Learning"],
                        "demand_trend": "growing"
                    },
                    {
                        "id": "feature_store",
                        "name": "Feature Store",
                        "type": "technical",
                        "synonyms": ["Feature Engineering Platform", "Feast", "Tecton"],
                        "description": "Centralized repository for ML features",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["MLOps", "Data Engineering", "Machine Learning"],
                        "demand_trend": "growing"
                    },
                    {
                        "id": "model_serving",
                        "name": "Model Serving",
                        "type": "technical",
                        "synonyms": ["ML Model Deployment", "Model Inference"],
                        "description": "Deploying ML models for production inference",
                        "proficiency_levels": ["basic", "intermediate", "advanced", "expert"],
                        "related_skills": ["MLOps", "API Development", "Kubernetes"],
                        "demand_trend": "growing"
                    }
                ]
            }
        }
    },
    "certifications_extended": {
        "canonical_name": "Professional Certifications",
        "subcategories": {
            "agile_certifications": {
                "canonical_name": "Agile & Scrum Certifications",
                "skills": [
                    {
                        "id": "certified_scrum_master",
                        "name": "Certified Scrum Master",
                        "type": "certification",
                        "synonyms": ["CSM", "Scrum Master Certification"],
                        "description": "Scrum Alliance certification for Scrum Masters",
                        "proficiency_levels": ["certified"],
                        "related_skills": ["Scrum", "Agile", "Project Management"],
                        "demand_trend": "stable_high"
                    },
                    {
                        "id": "professional_scrum_master",
                        "name": "Professional Scrum Master",
                        "type": "certification",
                        "synonyms": ["PSM", "PSM I", "PSM II"],
                        "description": "Scrum.org certification for Scrum Masters",
                        "proficiency_levels": ["certified"],
                        "related_skills": ["Scrum", "Agile"],
                        "demand_trend": "stable"
                    },
                    {
                        "id": "safe_certification",
                        "name": "SAFe Certification",
                        "type": "certification",
                        "synonyms": ["SAFe Agilist", "Scaled Agile Framework"],
                        "description": "Scaled Agile Framework certification",
                        "proficiency_levels": ["certified"],
                        "related_skills": ["Agile", "Enterprise Agile", "Project Management"],
                        "demand_trend": "growing"
                    }
                ]
            },
            "six_sigma_certs": {
                "canonical_name": "Lean Six Sigma Certifications",
                "skills": [
                    {
                        "id": "six_sigma_green_belt",
                        "name": "Six Sigma Green Belt",
                        "type": "certification",
                        "synonyms": ["SSGB", "Green Belt"],
                        "description": "Six Sigma certification for team members",
                        "proficiency_levels": ["certified"],
                        "related_skills": ["Six Sigma", "Process Improvement", "Statistics"],
                        "demand_trend": "stable"
                    },
                    {
                        "id": "six_sigma_black_belt",
                        "name": "Six Sigma Black Belt",
                        "type": "certification",
                        "synonyms": ["SSBB", "Black Belt"],
                        "description": "Six Sigma certification for project leaders",
                        "proficiency_levels": ["certified"],
                        "related_skills": ["Six Sigma", "Process Improvement", "Leadership"],
                        "demand_trend": "stable"
                    }
                ]
            },
            "hr_certifications": {
                "canonical_name": "HR Certifications",
                "skills": [
                    {
                        "id": "shrm_cp",
                        "name": "SHRM-CP",
                        "type": "certification",
                        "synonyms": ["SHRM Certified Professional"],
                        "description": "Society for Human Resource Management certification",
                        "proficiency_levels": ["certified"],
                        "related_skills": ["Human Resources", "People Management"],
                        "demand_trend": "stable"
                    },
                    {
                        "id": "phr",
                        "name": "PHR",
                        "type": "certification",
                        "synonyms": ["Professional in Human Resources"],
                        "description": "HR Certification Institute credential",
                        "proficiency_levels": ["certified"],
                        "related_skills": ["Human Resources", "Employment Law"],
                        "demand_trend": "stable"
                    }
                ]
            }
        }
    }
}

# ============================================================================
# PROFESSION EXPANSIONS - Based on O*NET-SOC 2019 and ESCO v1.2
# ============================================================================

# New professions to add to professions.json
# These follow the exact structure with isco_unit_group, synonyms, confidence

NEW_PROFESSIONS = {
    "healthcare_detailed": {
        "parent_category": "professionals",
        "subcategories": {
            "pharmacists": {
                "canonical_name": "Pharmacists",
                "description": "Dispense medications and provide pharmaceutical care",
                "isco_unit_group": "2262",
                "synonyms": [
                    "pharmacist", "clinical pharmacist", "retail pharmacist",
                    "hospital pharmacist", "PharmD"
                ],
                "confidence": 0.95
            },
            "dentists": {
                "canonical_name": "Dentists",
                "description": "Diagnose and treat problems with teeth, gums, and related parts of the mouth",
                "isco_unit_group": "2261",
                "synonyms": [
                    "dentist", "dental surgeon", "orthodontist", "oral surgeon",
                    "periodontist", "endodontist", "DDS", "DMD"
                ],
                "confidence": 0.95
            },
            "optometrists": {
                "canonical_name": "Optometrists",
                "description": "Examine eyes and diagnose vision problems",
                "isco_unit_group": "2267",
                "synonyms": [
                    "optometrist", "eye doctor", "vision specialist", "OD"
                ],
                "confidence": 0.95
            },
            "physical_therapists": {
                "canonical_name": "Physical Therapists",
                "description": "Help injured or ill people improve movement and manage pain",
                "isco_unit_group": "2264",
                "synonyms": [
                    "physical therapist", "PT", "physiotherapist", "physio",
                    "rehabilitation specialist"
                ],
                "confidence": 0.95
            },
            "occupational_therapists": {
                "canonical_name": "Occupational Therapists",
                "description": "Help patients develop, recover, and improve skills for daily living",
                "isco_unit_group": "2269",
                "synonyms": [
                    "occupational therapist", "OT", "rehabilitation therapist"
                ],
                "confidence": 0.95
            },
            "speech_pathologists": {
                "canonical_name": "Speech-Language Pathologists",
                "description": "Diagnose and treat speech, language, and swallowing disorders",
                "isco_unit_group": "2266",
                "synonyms": [
                    "speech pathologist", "speech therapist", "SLP",
                    "language therapist"
                ],
                "confidence": 0.95
            },
            "radiologists": {
                "canonical_name": "Radiologists",
                "description": "Diagnose diseases using medical imaging",
                "isco_unit_group": "2212",
                "synonyms": [
                    "radiologist", "diagnostic radiologist", "interventional radiologist",
                    "medical imaging specialist"
                ],
                "confidence": 0.95
            },
            "anesthesiologists": {
                "canonical_name": "Anesthesiologists",
                "description": "Administer anesthesia and monitor patients during surgery",
                "isco_unit_group": "2212",
                "synonyms": [
                    "anesthesiologist", "anesthetist", "pain management specialist"
                ],
                "confidence": 0.95
            },
            "pathologists": {
                "canonical_name": "Pathologists",
                "description": "Diagnose diseases by examining tissues and body fluids",
                "isco_unit_group": "2212",
                "synonyms": [
                    "pathologist", "clinical pathologist", "anatomical pathologist",
                    "forensic pathologist"
                ],
                "confidence": 0.95
            },
            "psychiatrists": {
                "canonical_name": "Psychiatrists",
                "description": "Diagnose and treat mental health disorders",
                "isco_unit_group": "2212",
                "synonyms": [
                    "psychiatrist", "mental health physician", "psychiatric specialist"
                ],
                "confidence": 0.95
            },
            "surgeons": {
                "canonical_name": "Surgeons",
                "description": "Perform surgical operations to treat injuries and diseases",
                "isco_unit_group": "2212",
                "synonyms": [
                    "surgeon", "general surgeon", "orthopedic surgeon",
                    "cardiovascular surgeon", "neurosurgeon", "plastic surgeon"
                ],
                "confidence": 0.95
            },
            "medical_technologists": {
                "canonical_name": "Medical Laboratory Scientists",
                "description": "Perform complex medical laboratory tests",
                "isco_unit_group": "3212",
                "synonyms": [
                    "medical technologist", "clinical laboratory scientist",
                    "lab technician", "MLS", "MLT"
                ],
                "confidence": 0.92
            },
            "health_informatics": {
                "canonical_name": "Health Informatics Specialists",
                "description": "Manage health information systems and data",
                "isco_unit_group": "2529",
                "synonyms": [
                    "health informatics specialist", "clinical informatics",
                    "healthcare IT specialist", "health data analyst"
                ],
                "confidence": 0.92
            },
            "medical_coders": {
                "canonical_name": "Medical Coders",
                "description": "Assign diagnostic and procedural codes to medical records",
                "isco_unit_group": "3252",
                "synonyms": [
                    "medical coder", "clinical coder", "health information coder",
                    "medical billing specialist", "CPC", "CCS"
                ],
                "confidence": 0.92
            }
        }
    },
    "skilled_trades": {
        "parent_category": "technicians_trades",
        "subcategories": {
            "electricians": {
                "canonical_name": "Electricians",
                "description": "Install, maintain, and repair electrical systems",
                "isco_unit_group": "7411",
                "synonyms": [
                    "electrician", "electrical technician", "journeyman electrician",
                    "master electrician", "industrial electrician"
                ],
                "confidence": 0.95
            },
            "plumbers": {
                "canonical_name": "Plumbers",
                "description": "Install and repair piping systems for water, gas, and drainage",
                "isco_unit_group": "7126",
                "synonyms": [
                    "plumber", "pipefitter", "steamfitter", "plumbing technician"
                ],
                "confidence": 0.95
            },
            "hvac_technicians": {
                "canonical_name": "HVAC Technicians",
                "description": "Install and maintain heating, ventilation, and air conditioning systems",
                "isco_unit_group": "7127",
                "synonyms": [
                    "HVAC technician", "HVAC installer", "refrigeration technician",
                    "heating technician", "AC technician"
                ],
                "confidence": 0.95
            },
            "carpenters": {
                "canonical_name": "Carpenters",
                "description": "Construct, install, and repair structures made of wood",
                "isco_unit_group": "7115",
                "synonyms": [
                    "carpenter", "finish carpenter", "rough carpenter",
                    "cabinet maker", "woodworker"
                ],
                "confidence": 0.95
            },
            "welders": {
                "canonical_name": "Welders",
                "description": "Join metal parts using heat and pressure",
                "isco_unit_group": "7212",
                "synonyms": [
                    "welder", "welding technician", "MIG welder", "TIG welder",
                    "pipe welder", "structural welder"
                ],
                "confidence": 0.95
            },
            "machinists": {
                "canonical_name": "Machinists",
                "description": "Produce precision metal parts using machine tools",
                "isco_unit_group": "7223",
                "synonyms": [
                    "machinist", "CNC machinist", "precision machinist",
                    "tool and die maker", "machine operator"
                ],
                "confidence": 0.95
            },
            "automotive_technicians": {
                "canonical_name": "Automotive Service Technicians",
                "description": "Diagnose and repair automobiles and light trucks",
                "isco_unit_group": "7231",
                "synonyms": [
                    "auto mechanic", "automotive technician", "car mechanic",
                    "ASE certified technician", "vehicle technician"
                ],
                "confidence": 0.95
            },
            "industrial_maintenance": {
                "canonical_name": "Industrial Maintenance Technicians",
                "description": "Maintain and repair industrial machinery and equipment",
                "isco_unit_group": "7233",
                "synonyms": [
                    "maintenance technician", "industrial mechanic",
                    "equipment technician", "plant maintenance"
                ],
                "confidence": 0.92
            }
        }
    },
    "creative_media": {
        "parent_category": "professionals",
        "subcategories": {
            "animators": {
                "canonical_name": "Animators",
                "description": "Create animated images and visual effects",
                "isco_unit_group": "2166",
                "synonyms": [
                    "animator", "2D animator", "3D animator", "motion designer",
                    "character animator", "visual effects artist", "VFX artist"
                ],
                "confidence": 0.92
            },
            "game_designers": {
                "canonical_name": "Game Designers",
                "description": "Design gameplay, rules, and storylines for video games",
                "isco_unit_group": "2166",
                "synonyms": [
                    "game designer", "level designer", "gameplay designer",
                    "game developer", "narrative designer"
                ],
                "confidence": 0.92
            },
            "sound_engineers": {
                "canonical_name": "Sound Engineers",
                "description": "Record, edit, and mix audio for various media",
                "isco_unit_group": "3521",
                "synonyms": [
                    "sound engineer", "audio engineer", "recording engineer",
                    "mixing engineer", "mastering engineer", "sound technician"
                ],
                "confidence": 0.92
            },
            "video_editors": {
                "canonical_name": "Video Editors",
                "description": "Edit and assemble recorded footage into finished productions",
                "isco_unit_group": "2166",
                "synonyms": [
                    "video editor", "film editor", "post-production editor",
                    "multimedia editor", "content editor"
                ],
                "confidence": 0.92
            },
            "music_producers": {
                "canonical_name": "Music Producers",
                "description": "Oversee and manage the recording and production of music",
                "isco_unit_group": "2652",
                "synonyms": [
                    "music producer", "record producer", "beat maker",
                    "audio producer"
                ],
                "confidence": 0.92
            },
            "photographers": {
                "canonical_name": "Photographers",
                "description": "Produce and preserve images using cameras",
                "isco_unit_group": "3431",
                "synonyms": [
                    "photographer", "commercial photographer", "portrait photographer",
                    "photojournalist", "event photographer"
                ],
                "confidence": 0.92
            },
            "copywriters": {
                "canonical_name": "Copywriters",
                "description": "Write persuasive text for advertising and marketing",
                "isco_unit_group": "2641",
                "synonyms": [
                    "copywriter", "advertising writer", "content writer",
                    "creative writer", "marketing writer"
                ],
                "confidence": 0.92
            },
            "content_strategists": {
                "canonical_name": "Content Strategists",
                "description": "Plan and manage content creation and distribution",
                "isco_unit_group": "2431",
                "synonyms": [
                    "content strategist", "content manager", "editorial strategist",
                    "content director"
                ],
                "confidence": 0.92
            }
        }
    },
    "emerging_tech_roles": {
        "parent_category": "professionals",
        "subcategories": {
            "prompt_engineers": {
                "canonical_name": "Prompt Engineers",
                "description": "Design and optimize prompts for large language models",
                "isco_unit_group": "2512",
                "synonyms": [
                    "prompt engineer", "AI prompt specialist", "LLM engineer",
                    "prompt designer"
                ],
                "confidence": 0.88
            },
            "ai_ethics_officers": {
                "canonical_name": "AI Ethics Officers",
                "description": "Ensure responsible and ethical AI development and deployment",
                "isco_unit_group": "2529",
                "synonyms": [
                    "AI ethics officer", "responsible AI lead", "AI governance",
                    "ethics in AI specialist"
                ],
                "confidence": 0.85
            },
            "sustainability_managers": {
                "canonical_name": "Sustainability Managers",
                "description": "Develop and implement environmental sustainability programs",
                "isco_unit_group": "1213",
                "synonyms": [
                    "sustainability manager", "ESG manager", "environmental manager",
                    "CSR manager", "sustainability director"
                ],
                "confidence": 0.92
            },
            "blockchain_developers": {
                "canonical_name": "Blockchain Developers",
                "description": "Design and implement blockchain-based solutions",
                "isco_unit_group": "2512",
                "synonyms": [
                    "blockchain developer", "web3 developer", "smart contract developer",
                    "DeFi developer", "crypto developer"
                ],
                "confidence": 0.88
            },
            "vr_ar_developers": {
                "canonical_name": "VR/AR Developers",
                "description": "Create virtual and augmented reality applications",
                "isco_unit_group": "2512",
                "synonyms": [
                    "VR developer", "AR developer", "XR developer",
                    "immersive tech developer", "metaverse developer"
                ],
                "confidence": 0.88
            },
            "robotics_engineers": {
                "canonical_name": "Robotics Engineers",
                "description": "Design, build, and maintain robots and robotic systems",
                "isco_unit_group": "2144",
                "synonyms": [
                    "robotics engineer", "automation engineer", "robot programmer",
                    "mechatronics engineer"
                ],
                "confidence": 0.92
            },
            "iot_engineers": {
                "canonical_name": "IoT Engineers",
                "description": "Design and develop Internet of Things solutions",
                "isco_unit_group": "2152",
                "synonyms": [
                    "IoT engineer", "IoT developer", "embedded systems engineer",
                    "connected devices engineer"
                ],
                "confidence": 0.88
            },
            "quantum_computing": {
                "canonical_name": "Quantum Computing Scientists",
                "description": "Research and develop quantum computing algorithms and systems",
                "isco_unit_group": "2111",
                "synonyms": [
                    "quantum scientist", "quantum engineer", "quantum researcher",
                    "quantum computing specialist"
                ],
                "confidence": 0.85
            }
        }
    },
    "science_research": {
        "parent_category": "professionals",
        "subcategories": {
            "geologists": {
                "canonical_name": "Geologists",
                "description": "Study the Earth's structure, processes, and history",
                "isco_unit_group": "2114",
                "synonyms": [
                    "geologist", "geoscientist", "petroleum geologist",
                    "environmental geologist", "mining geologist"
                ],
                "confidence": 0.95
            },
            "meteorologists": {
                "canonical_name": "Meteorologists",
                "description": "Study atmospheric conditions and forecast weather",
                "isco_unit_group": "2112",
                "synonyms": [
                    "meteorologist", "weather forecaster", "climatologist",
                    "atmospheric scientist"
                ],
                "confidence": 0.95
            },
            "marine_biologists": {
                "canonical_name": "Marine Biologists",
                "description": "Study organisms in the ocean and other marine bodies of water",
                "isco_unit_group": "2131",
                "synonyms": [
                    "marine biologist", "oceanographer", "marine scientist",
                    "aquatic biologist"
                ],
                "confidence": 0.92
            },
            "environmental_scientists": {
                "canonical_name": "Environmental Scientists",
                "description": "Study and protect the natural environment",
                "isco_unit_group": "2133",
                "synonyms": [
                    "environmental scientist", "ecologist", "conservation scientist",
                    "environmental consultant"
                ],
                "confidence": 0.92
            },
            "biostatisticians": {
                "canonical_name": "Biostatisticians",
                "description": "Apply statistical methods to biological and health research",
                "isco_unit_group": "2120",
                "synonyms": [
                    "biostatistician", "statistical geneticist", "epidemiologist",
                    "clinical statistician"
                ],
                "confidence": 0.92
            },
            "bioinformatics": {
                "canonical_name": "Bioinformatics Scientists",
                "description": "Apply computational methods to analyze biological data",
                "isco_unit_group": "2131",
                "synonyms": [
                    "bioinformatics scientist", "computational biologist",
                    "genomics analyst", "bioinformatician"
                ],
                "confidence": 0.92
            }
        }
    }
}


def analyze_current_coverage():
    """Analyze current ontology coverage and identify gaps."""
    print("\n" + "="*80)
    print("ONTOLOGY COVERAGE ANALYSIS")
    print("="*80)

    # Load all relevant files
    skills = load_json("skills.json")
    professions = load_json("professions.json")
    profession_to_industries = load_json("profession_to_industries.json")
    skill_profession_mappings = load_json("skill_profession_mappings.json")

    # Count skills
    skill_count = 0
    for category in skills.get("categories", {}).values():
        for subcategory in category.get("subcategories", {}).values():
            skill_count += len(subcategory.get("skills", []))

    # Count professions in professions.json (subcategories)
    profession_keys = set()
    for major_group in professions.get("professions", {}).values():
        for subcat_key in major_group.get("subcategories", {}).keys():
            profession_keys.add(subcat_key)

    # Count professions in profession_to_industries.json
    mapped_professions = set(profession_to_industries.get("mappings", {}).keys())

    # Count professions in skill_profession_mappings.json
    skill_mapped_professions = set(skill_profession_mappings.get("profession_skill_requirements", {}).keys())

    print(f"\n1. SKILLS:")
    print(f"   Current count: {skill_count}")
    print(f"   O*NET has ~35,000 skills, ESCO has ~13,890")
    print(f"   Gap: Significant (only ~{skill_count/350:.1f}% of O*NET)")

    print(f"\n2. PROFESSIONS:")
    print(f"   In professions.json: {len(profession_keys)} subcategories")
    print(f"   In profession_to_industries.json: {len(mapped_professions)} mappings")
    print(f"   In skill_profession_mappings.json: {len(skill_mapped_professions)} mappings")

    # Find professions missing from mappings
    missing_from_industry_mapping = profession_keys - mapped_professions
    missing_from_skill_mapping = profession_keys - skill_mapped_professions

    if missing_from_industry_mapping:
        print(f"\n   Professions missing from profession_to_industries.json: {len(missing_from_industry_mapping)}")
        for p in list(missing_from_industry_mapping)[:10]:
            print(f"      - {p}")
        if len(missing_from_industry_mapping) > 10:
            print(f"      ... and {len(missing_from_industry_mapping) - 10} more")

    if missing_from_skill_mapping:
        print(f"\n   Professions missing from skill_profession_mappings.json: {len(missing_from_skill_mapping)}")
        for p in list(missing_from_skill_mapping)[:10]:
            print(f"      - {p}")
        if len(missing_from_skill_mapping) > 10:
            print(f"      ... and {len(missing_from_skill_mapping) - 10} more")

    return {
        "skill_count": skill_count,
        "profession_keys": profession_keys,
        "mapped_professions": mapped_professions,
        "skill_mapped_professions": skill_mapped_professions,
        "missing_industry_mappings": missing_from_industry_mapping,
        "missing_skill_mappings": missing_from_skill_mapping
    }


def expand_skills():
    """Add new skills to skills.json following exact structure."""
    print("\n" + "-"*80)
    print("EXPANDING SKILLS.JSON")
    print("-"*80)

    skills = load_json("skills.json")
    categories = skills.get("categories", {})

    skills_added = 0

    for cat_key, cat_data in NEW_SKILLS_BY_CATEGORY.items():
        # Check if this category exists (by canonical_name match)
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
                    print(f"  + Added subcategory: {subcat_key} ({len(subcat_data.get('skills', []))} skills)")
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
            # Add new category
            categories[cat_key] = {
                "canonical_name": cat_data.get("canonical_name"),
                "description": cat_data.get("description", ""),
                "subcategories": cat_data.get("subcategories", {})
            }
            for subcat_data in cat_data.get("subcategories", {}).values():
                skills_added += len(subcat_data.get("skills", []))
            print(f"  + Added new category: {cat_key}")

    # Update metadata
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
    print(f"\n  Total skills added: {skills_added}")
    print(f"  New total skills: {total_skills}")

    return skills_added


def expand_professions():
    """Add new professions to professions.json following exact structure."""
    print("\n" + "-"*80)
    print("EXPANDING PROFESSIONS.JSON")
    print("-"*80)

    professions = load_json("professions.json")
    prof_data = professions.get("professions", {})

    professions_added = 0

    for group_key, group_data in NEW_PROFESSIONS.items():
        parent_cat = group_data.get("parent_category", "professionals")

        # Find or create parent category
        if parent_cat not in prof_data:
            print(f"  Warning: Parent category '{parent_cat}' not found, creating it")
            prof_data[parent_cat] = {
                "canonical_name": parent_cat.replace("_", " ").title(),
                "description": f"Professional roles in {parent_cat}",
                "subcategories": {}
            }

        # Add subcategories
        for subcat_key, subcat_data in group_data.get("subcategories", {}).items():
            if subcat_key not in prof_data[parent_cat].get("subcategories", {}):
                if "subcategories" not in prof_data[parent_cat]:
                    prof_data[parent_cat]["subcategories"] = {}
                prof_data[parent_cat]["subcategories"][subcat_key] = subcat_data
                professions_added += 1
                print(f"  + Added profession: {subcat_key} -> {parent_cat}")

    # Update metadata
    professions["schema_metadata"]["last_updated"] = datetime.now().isoformat()
    professions["professions"] = prof_data

    save_json("professions.json", professions)
    print(f"\n  Total professions added: {professions_added}")

    return professions_added


# Industry distribution templates for different profession types
INDUSTRY_TEMPLATES = {
    "healthcare": {
        "primary_industries": [
            {"industry": "Health Care & Social Assistance", "employment_share": 0.75, "confidence": 0.95, "role_type": "core"},
            {"industry": "Educational Services", "employment_share": 0.10, "confidence": 0.85, "role_type": "support"},
            {"industry": "Professional, Scientific & Technical Services", "employment_share": 0.08, "confidence": 0.80, "role_type": "support"}
        ],
        "secondary_industries": [
            {"industry": "Public Administration", "employment_share": 0.05, "confidence": 0.75, "role_type": "support"},
            {"industry": "Manufacturing", "employment_share": 0.02, "confidence": 0.70, "role_type": "support"}
        ]
    },
    "trades": {
        "primary_industries": [
            {"industry": "Construction", "employment_share": 0.35, "confidence": 0.95, "role_type": "core"},
            {"industry": "Manufacturing", "employment_share": 0.25, "confidence": 0.92, "role_type": "core"},
            {"industry": "Utilities", "employment_share": 0.15, "confidence": 0.88, "role_type": "support"}
        ],
        "secondary_industries": [
            {"industry": "Real Estate & Rental/Leasing", "employment_share": 0.10, "confidence": 0.80, "role_type": "support"},
            {"industry": "Professional, Scientific & Technical Services", "employment_share": 0.08, "confidence": 0.78, "role_type": "support"},
            {"industry": "Retail Trade", "employment_share": 0.07, "confidence": 0.75, "role_type": "support"}
        ]
    },
    "creative": {
        "primary_industries": [
            {"industry": "Information", "employment_share": 0.30, "confidence": 0.92, "role_type": "core"},
            {"industry": "Arts, Entertainment & Recreation", "employment_share": 0.25, "confidence": 0.95, "role_type": "core"},
            {"industry": "Professional, Scientific & Technical Services", "employment_share": 0.20, "confidence": 0.88, "role_type": "support"}
        ],
        "secondary_industries": [
            {"industry": "Retail Trade", "employment_share": 0.10, "confidence": 0.80, "role_type": "support"},
            {"industry": "Educational Services", "employment_share": 0.08, "confidence": 0.78, "role_type": "support"},
            {"industry": "Manufacturing", "employment_share": 0.07, "confidence": 0.75, "role_type": "support"}
        ]
    },
    "emerging_tech": {
        "primary_industries": [
            {"industry": "Information", "employment_share": 0.40, "confidence": 0.95, "role_type": "core"},
            {"industry": "Professional, Scientific & Technical Services", "employment_share": 0.25, "confidence": 0.90, "role_type": "core"},
            {"industry": "Finance & Insurance", "employment_share": 0.15, "confidence": 0.85, "role_type": "support"}
        ],
        "secondary_industries": [
            {"industry": "Manufacturing", "employment_share": 0.10, "confidence": 0.82, "role_type": "support"},
            {"industry": "Health Care & Social Assistance", "employment_share": 0.05, "confidence": 0.78, "role_type": "support"},
            {"industry": "Educational Services", "employment_share": 0.05, "confidence": 0.75, "role_type": "support"}
        ]
    },
    "science": {
        "primary_industries": [
            {"industry": "Professional, Scientific & Technical Services", "employment_share": 0.35, "confidence": 0.95, "role_type": "core"},
            {"industry": "Educational Services", "employment_share": 0.25, "confidence": 0.92, "role_type": "core"},
            {"industry": "Health Care & Social Assistance", "employment_share": 0.15, "confidence": 0.88, "role_type": "support"}
        ],
        "secondary_industries": [
            {"industry": "Public Administration", "employment_share": 0.12, "confidence": 0.85, "role_type": "support"},
            {"industry": "Manufacturing", "employment_share": 0.08, "confidence": 0.80, "role_type": "support"},
            {"industry": "Mining, Quarrying & Oil/Gas", "employment_share": 0.05, "confidence": 0.78, "role_type": "support"}
        ]
    }
}

# Map profession groups to industry templates
GROUP_TO_TEMPLATE = {
    "healthcare_detailed": "healthcare",
    "skilled_trades": "trades",
    "creative_media": "creative",
    "emerging_tech_roles": "emerging_tech",
    "science_research": "science"
}


def expand_profession_to_industries():
    """Add industry mappings for all new professions."""
    print("\n" + "-"*80)
    print("EXPANDING PROFESSION_TO_INDUSTRIES.JSON")
    print("-"*80)

    p2i = load_json("profession_to_industries.json")
    mappings = p2i.get("mappings", {})

    mappings_added = 0

    for group_key, group_data in NEW_PROFESSIONS.items():
        template_key = GROUP_TO_TEMPLATE.get(group_key, "emerging_tech")
        template = INDUSTRY_TEMPLATES.get(template_key, INDUSTRY_TEMPLATES["emerging_tech"])

        for prof_key, prof_data in group_data.get("subcategories", {}).items():
            if prof_key not in mappings:
                mappings[prof_key] = {
                    "canonical_name": prof_data.get("canonical_name"),
                    "description": prof_data.get("description", ""),
                    "industry_distribution": template,
                    "confidence": prof_data.get("confidence", 0.90)
                }
                mappings_added += 1
                print(f"  + Added mapping: {prof_key}")

    # Update metadata
    p2i["schema_metadata"]["total_professions"] = len(mappings)
    p2i["schema_metadata"]["last_updated"] = datetime.now().isoformat()
    p2i["mappings"] = mappings

    save_json("profession_to_industries.json", p2i)
    print(f"\n  Total mappings added: {mappings_added}")
    print(f"  New total professions mapped: {len(mappings)}")

    return mappings_added


# Skill requirements templates for different profession types
SKILL_REQUIREMENTS_TEMPLATES = {
    "healthcare": {
        "IC1": {
            "level_name": "Entry Level",
            "required_skills": [
                {"skill_id": "active_listening", "skill_name": "Active Listening", "min_proficiency": "intermediate", "importance": "critical"},
                {"skill_id": "empathy", "skill_name": "Empathy", "min_proficiency": "intermediate", "importance": "critical"},
                {"skill_id": "deep_learning", "skill_name": "Problem Solving", "min_proficiency": "basic", "importance": "high"},
                {"skill_id": "natural_language_processing", "skill_name": "Communication", "min_proficiency": "intermediate", "importance": "critical"}
            ],
            "preferred_skills": [
                {"skill_id": "hipaa_compliance", "skill_name": "HIPAA Compliance", "min_proficiency": "basic"},
                {"skill_id": "attention_to_detail", "skill_name": "Attention to Detail", "min_proficiency": "intermediate"}
            ]
        },
        "IC3": {
            "level_name": "Senior Level",
            "required_skills": [
                {"skill_id": "active_listening", "skill_name": "Active Listening", "min_proficiency": "advanced", "importance": "critical"},
                {"skill_id": "empathy", "skill_name": "Empathy", "min_proficiency": "advanced", "importance": "critical"},
                {"skill_id": "deep_learning", "skill_name": "Problem Solving", "min_proficiency": "advanced", "importance": "high"},
                {"skill_id": "decision_making", "skill_name": "Decision Making", "min_proficiency": "advanced", "importance": "high"}
            ],
            "preferred_skills": [
                {"skill_id": "coaching", "skill_name": "Coaching", "min_proficiency": "intermediate"},
                {"skill_id": "delegation", "skill_name": "Delegation", "min_proficiency": "intermediate"}
            ]
        }
    },
    "trades": {
        "IC1": {
            "level_name": "Apprentice/Entry",
            "required_skills": [
                {"skill_id": "attention_to_detail", "skill_name": "Attention to Detail", "min_proficiency": "intermediate", "importance": "critical"},
                {"skill_id": "deep_learning", "skill_name": "Problem Solving", "min_proficiency": "basic", "importance": "high"},
                {"skill_id": "natural_language_processing", "skill_name": "Communication", "min_proficiency": "basic", "importance": "medium"}
            ],
            "preferred_skills": [
                {"skill_id": "adaptability", "skill_name": "Adaptability", "min_proficiency": "basic"}
            ]
        },
        "IC3": {
            "level_name": "Journeyman/Senior",
            "required_skills": [
                {"skill_id": "attention_to_detail", "skill_name": "Attention to Detail", "min_proficiency": "advanced", "importance": "critical"},
                {"skill_id": "deep_learning", "skill_name": "Problem Solving", "min_proficiency": "advanced", "importance": "high"},
                {"skill_id": "coaching", "skill_name": "Coaching", "min_proficiency": "intermediate", "importance": "medium"}
            ],
            "preferred_skills": [
                {"skill_id": "delegation", "skill_name": "Delegation", "min_proficiency": "basic"}
            ]
        }
    },
    "creative": {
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
                {"skill_id": "decision_making", "skill_name": "Decision Making", "min_proficiency": "advanced", "importance": "high"},
                {"skill_id": "stakeholder_management", "skill_name": "Stakeholder Management", "min_proficiency": "intermediate", "importance": "high"}
            ],
            "preferred_skills": [
                {"skill_id": "coaching", "skill_name": "Coaching", "min_proficiency": "intermediate"}
            ]
        }
    },
    "emerging_tech": {
        "IC1": {
            "level_name": "Junior Engineer",
            "required_skills": [
                {"skill_id": "python", "skill_name": "Python", "min_proficiency": "basic", "importance": "high"},
                {"skill_id": "deep_learning", "skill_name": "Problem Solving", "min_proficiency": "intermediate", "importance": "critical"},
                {"skill_id": "natural_language_processing", "skill_name": "Communication", "min_proficiency": "basic", "importance": "medium"}
            ],
            "preferred_skills": [
                {"skill_id": "prompt_engineering", "skill_name": "Prompt Engineering", "min_proficiency": "basic"},
                {"skill_id": "git", "skill_name": "Git", "min_proficiency": "basic"}
            ]
        },
        "IC3": {
            "level_name": "Senior Engineer",
            "required_skills": [
                {"skill_id": "python", "skill_name": "Python", "min_proficiency": "advanced", "importance": "high"},
                {"skill_id": "system_design", "skill_name": "System Design", "min_proficiency": "intermediate", "importance": "high"},
                {"skill_id": "mlops", "skill_name": "MLOps", "min_proficiency": "intermediate", "importance": "high"}
            ],
            "preferred_skills": [
                {"skill_id": "coaching", "skill_name": "Coaching", "min_proficiency": "basic"},
                {"skill_id": "systems_thinking", "skill_name": "Systems Thinking", "min_proficiency": "intermediate"}
            ]
        }
    },
    "science": {
        "IC1": {
            "level_name": "Research Associate",
            "required_skills": [
                {"skill_id": "deep_learning", "skill_name": "Problem Solving", "min_proficiency": "intermediate", "importance": "critical"},
                {"skill_id": "attention_to_detail", "skill_name": "Attention to Detail", "min_proficiency": "advanced", "importance": "critical"},
                {"skill_id": "natural_language_processing", "skill_name": "Communication", "min_proficiency": "basic", "importance": "medium"}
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
                {"skill_id": "decision_making", "skill_name": "Decision Making", "min_proficiency": "advanced", "importance": "high"},
                {"skill_id": "systems_thinking", "skill_name": "Systems Thinking", "min_proficiency": "advanced", "importance": "high"}
            ],
            "preferred_skills": [
                {"skill_id": "coaching", "skill_name": "Coaching", "min_proficiency": "intermediate"},
                {"skill_id": "stakeholder_management", "skill_name": "Stakeholder Management", "min_proficiency": "intermediate"}
            ]
        }
    }
}


def expand_skill_profession_mappings():
    """Add skill requirements for all new professions."""
    print("\n" + "-"*80)
    print("EXPANDING SKILL_PROFESSION_MAPPINGS.JSON")
    print("-"*80)

    spm = load_json("skill_profession_mappings.json")
    requirements = spm.get("profession_skill_requirements", {})

    mappings_added = 0

    for group_key, group_data in NEW_PROFESSIONS.items():
        template_key = GROUP_TO_TEMPLATE.get(group_key, "emerging_tech")
        template = SKILL_REQUIREMENTS_TEMPLATES.get(template_key, SKILL_REQUIREMENTS_TEMPLATES["emerging_tech"])

        for prof_key, prof_data in group_data.get("subcategories", {}).items():
            if prof_key not in requirements:
                requirements[prof_key] = {
                    "canonical_name": prof_data.get("canonical_name"),
                    "profession_id": f"PROF_{prof_key.upper()[:8]}",
                    "isco_code": prof_data.get("isco_unit_group", "0000"),
                    "career_levels": template
                }
                mappings_added += 1
                print(f"  + Added skill mapping: {prof_key}")

    # Update metadata
    spm["schema_metadata"]["total_professions_mapped"] = len(requirements)
    spm["schema_metadata"]["last_updated"] = datetime.now().isoformat()
    spm["profession_skill_requirements"] = requirements

    save_json("skill_profession_mappings.json", spm)
    print(f"\n  Total mappings added: {mappings_added}")
    print(f"  New total professions with skill requirements: {len(requirements)}")

    return mappings_added


def verify_referential_integrity():
    """Verify all files have consistent references."""
    print("\n" + "-"*80)
    print("VERIFYING REFERENTIAL INTEGRITY")
    print("-"*80)

    # Load all files
    professions = load_json("professions.json")
    p2i = load_json("profession_to_industries.json")
    spm = load_json("skill_profession_mappings.json")

    # Get all profession keys
    profession_keys = set()
    for major_group in professions.get("professions", {}).values():
        for subcat_key in major_group.get("subcategories", {}).keys():
            profession_keys.add(subcat_key)

    p2i_keys = set(p2i.get("mappings", {}).keys())
    spm_keys = set(spm.get("profession_skill_requirements", {}).keys())

    # Check consistency
    missing_in_p2i = profession_keys - p2i_keys
    missing_in_spm = profession_keys - spm_keys
    extra_in_p2i = p2i_keys - profession_keys
    extra_in_spm = spm_keys - profession_keys

    issues = []

    if missing_in_p2i:
        issues.append(f"  Professions missing from profession_to_industries.json: {len(missing_in_p2i)}")
    if missing_in_spm:
        issues.append(f"  Professions missing from skill_profession_mappings.json: {len(missing_in_spm)}")
    if extra_in_p2i:
        issues.append(f"  Extra entries in profession_to_industries.json (not in professions.json): {len(extra_in_p2i)}")
    if extra_in_spm:
        issues.append(f"  Extra entries in skill_profession_mappings.json (not in professions.json): {len(extra_in_spm)}")

    if issues:
        print("\n  ISSUES FOUND:")
        for issue in issues:
            print(issue)
    else:
        print("\n  All references are consistent!")

    print(f"\n  Professions in professions.json: {len(profession_keys)}")
    print(f"  Professions in profession_to_industries.json: {len(p2i_keys)}")
    print(f"  Professions in skill_profession_mappings.json: {len(spm_keys)}")

    return len(issues) == 0


def main():
    """Main function to run the ontology expansion."""
    import sys

    print("\n" + "="*80)
    print("ONTOLOGY EXPANSION SCRIPT")
    print(f"Started: {datetime.now().isoformat()}")
    print("="*80)

    # Check for --apply flag
    apply_changes = "--apply" in sys.argv

    # Step 1: Analyze current coverage
    analysis = analyze_current_coverage()

    print("\n" + "-"*80)
    print("EXPANSION SUMMARY")
    print("-"*80)

    # Count new skills
    new_skill_count = 0
    for category in NEW_SKILLS_BY_CATEGORY.values():
        for subcategory in category.get("subcategories", {}).values():
            new_skill_count += len(subcategory.get("skills", []))

    # Count new professions
    new_profession_count = 0
    for group in NEW_PROFESSIONS.values():
        new_profession_count += len(group.get("subcategories", {}))

    print(f"\nNew skills to add: {new_skill_count}")
    print(f"New professions to add: {new_profession_count}")

    if apply_changes:
        print("\n" + "="*80)
        print("APPLYING CHANGES...")
        print("="*80)

        # Phase 1: Expand skills
        skills_added = expand_skills()

        # Phase 2: Expand professions
        professions_added = expand_professions()

        # Phase 3: Expand profession_to_industries mappings
        p2i_added = expand_profession_to_industries()

        # Phase 4: Expand skill_profession_mappings
        spm_added = expand_skill_profession_mappings()

        # Phase 5: Verify referential integrity
        is_consistent = verify_referential_integrity()

        print("\n" + "="*80)
        print("EXPANSION COMPLETE")
        print("="*80)
        print(f"\nSkills added: {skills_added}")
        print(f"Professions added: {professions_added}")
        print(f"Industry mappings added: {p2i_added}")
        print(f"Skill mappings added: {spm_added}")
        print(f"Referential integrity: {'PASS' if is_consistent else 'ISSUES FOUND'}")
    else:
        print("\n" + "="*80)
        print("DRY RUN - No changes applied")
        print("Run with --apply to apply changes")
        print("="*80)


if __name__ == "__main__":
    main()
