#!/usr/bin/env python3
"""
Add 12 Specialized Industry Verticals to the Ontology.

Industries:
1. Energy, Oil & Gas (Corporate & Professional)
2. Mining & Metals (Corporate & Planning)
3. Aviation Management (Non-Pilot, White Collar)
4. Maritime, Ports & Shipping (Management & Commercial)
5. Sports Business & Management
6. Entertainment, Media Production & Film Business
7. Fashion, Luxury & Lifestyle (Business Side)
8. Hospitality & Tourism (Corporate / HQ Roles)
9. Retail Banking, Wealth Management & Private Banking
10. Telecom, Connectivity & Network Operators (Business/Commercial)
11. Agribusiness & Food Industry (Corporate Side)
12. Religious / Cultural Institutions Administration
"""

import json
from pathlib import Path
from datetime import datetime

ONTOLOGY_DIR = Path(__file__).parent / "ontologies"

# ============================================================================
# INDUSTRY DEFINITIONS (12 Specialized Verticals)
# ============================================================================

INDUSTRY_ADDITIONS = {
    "energy_oil_gas": {
        "canonical_name": "Energy, Oil & Gas",
        "gics_code": "10",
        "synonyms": [
            "oil and gas", "oil & gas", "o&g", "petroleum", "upstream oil",
            "downstream oil", "midstream", "energy sector", "energy industry",
            "oil industry", "gas industry", "fossil fuels", "hydrocarbons",
            "refining", "E&P", "exploration and production"
        ],
        "subcategories": {
            "upstream_commercial": {
                "name": "Upstream Commercial & Planning",
                "synonyms": ["upstream", "exploration", "E&P", "reserves", "production planning"]
            },
            "midstream_pipelines": {
                "name": "Midstream & Pipelines",
                "synonyms": ["pipelines", "midstream", "gas transmission", "capacity booking"]
            },
            "downstream_retail": {
                "name": "Downstream Retail & Trading",
                "synonyms": ["downstream", "refining", "petrochemicals", "fuel retail"]
            },
            "energy_trading": {
                "name": "Energy Trading & Risk Management",
                "synonyms": ["energy trading", "ETRM", "commodities trading", "power trading"]
            },
            "power_utilities": {
                "name": "Power & Utilities",
                "synonyms": ["power generation", "utilities", "electricity", "grid operations"]
            },
            "hse_management": {
                "name": "HSE Management",
                "synonyms": ["HSE", "health safety environment", "safety management", "EHS"]
            }
        }
    },
    "mining_metals": {
        "canonical_name": "Mining & Metals",
        "gics_code": "15",
        "synonyms": [
            "mining", "metals", "minerals", "extractives", "mining industry",
            "mineral extraction", "ore mining", "mining operations",
            "base metals", "precious metals", "coal mining"
        ],
        "subcategories": {
            "mine_planning": {
                "name": "Mine Planning & Optimization",
                "synonyms": ["mine planning", "LOM planning", "resource planning"]
            },
            "mining_sustainability": {
                "name": "Corporate Sustainability & ESG for Mining",
                "synonyms": ["mining ESG", "sustainability mining", "environmental mining"]
            },
            "resource_economics": {
                "name": "Resource Economics & Commodity Strategy",
                "synonyms": ["commodity strategy", "resource economics", "mining investment"]
            },
            "mining_procurement": {
                "name": "Mining Procurement & Contracts",
                "synonyms": ["mining contracts", "mining procurement", "mining services"]
            },
            "community_relations": {
                "name": "Community Relations & Social Performance",
                "synonyms": ["community relations", "social performance", "stakeholder mining"]
            }
        }
    },
    "aviation_management": {
        "canonical_name": "Aviation Management",
        "gics_code": "2030",
        "synonyms": [
            "aviation", "airline", "airlines", "airport", "airports",
            "aviation management", "airline operations", "air transport",
            "civil aviation", "airline industry", "aviation industry"
        ],
        "subcategories": {
            "airline_operations": {
                "name": "Airline Operations Management",
                "synonyms": ["airline ops", "flight operations", "OCC", "operations control"]
            },
            "ground_operations": {
                "name": "Ground Operations & Airport Management",
                "synonyms": ["ground handling", "airport ops", "ramp operations"]
            },
            "revenue_management": {
                "name": "Revenue Management & Network Planning",
                "synonyms": ["airline revenue", "yield management", "network planning"]
            },
            "aviation_safety": {
                "name": "Aviation Safety & Compliance",
                "synonyms": ["aviation safety", "SMS", "safety management system"]
            },
            "cargo_freight": {
                "name": "Cargo & Freight Management",
                "synonyms": ["air cargo", "air freight", "cargo operations"]
            }
        }
    },
    "maritime_shipping": {
        "canonical_name": "Maritime, Ports & Shipping",
        "gics_code": "2030",
        "synonyms": [
            "maritime", "shipping", "ports", "shipping industry",
            "maritime industry", "ocean freight", "sea transport",
            "container shipping", "bulk shipping", "tanker shipping"
        ],
        "subcategories": {
            "ship_management": {
                "name": "Ship Management",
                "synonyms": ["ship management", "vessel management", "fleet management"]
            },
            "chartering": {
                "name": "Chartering & Shipbroking",
                "synonyms": ["chartering", "shipbroking", "charter party"]
            },
            "port_operations": {
                "name": "Port & Terminal Operations",
                "synonyms": ["port ops", "terminal operations", "berth planning"]
            },
            "liner_trade": {
                "name": "Liner Trade & Container Shipping Strategy",
                "synonyms": ["liner shipping", "container strategy", "trade lane"]
            },
            "maritime_compliance": {
                "name": "Maritime Compliance & Insurance",
                "synonyms": ["P&I", "maritime law", "H&M insurance", "maritime compliance"]
            }
        }
    },
    "sports_business": {
        "canonical_name": "Sports Business & Management",
        "gics_code": "2540",
        "synonyms": [
            "sports business", "sports management", "sports industry",
            "professional sports", "sports marketing", "sports administration"
        ],
        "subcategories": {
            "club_management": {
                "name": "Club / Franchise Management",
                "synonyms": ["club management", "franchise management", "team management"]
            },
            "sports_marketing": {
                "name": "Sports Marketing & Sponsorship",
                "synonyms": ["sports marketing", "sponsorship", "sports sponsorship"]
            },
            "event_management": {
                "name": "Event & Tournament Management",
                "synonyms": ["sports events", "tournament management", "matchday ops"]
            },
            "athlete_representation": {
                "name": "Athlete Representation & Sports Agency",
                "synonyms": ["sports agency", "athlete management", "sports agent"]
            },
            "sports_governance": {
                "name": "Sports Governance & Compliance",
                "synonyms": ["sports governance", "federation management", "sports compliance"]
            }
        }
    },
    "entertainment_media": {
        "canonical_name": "Entertainment, Media Production & Film Business",
        "gics_code": "2540",
        "synonyms": [
            "entertainment", "media production", "film industry", "TV production",
            "content production", "studio", "production house", "film business",
            "media industry", "entertainment industry"
        ],
        "subcategories": {
            "film_production": {
                "name": "Film & TV Production Management",
                "synonyms": ["film production", "TV production", "content production"]
            },
            "line_production": {
                "name": "Line Production & Budgeting",
                "synonyms": ["line production", "production budget", "film budgeting"]
            },
            "talent_management": {
                "name": "Talent & Artist Management",
                "synonyms": ["talent management", "artist management", "celebrity management"]
            },
            "distribution_rights": {
                "name": "Distribution & Rights Management",
                "synonyms": ["content distribution", "rights management", "licensing"]
            },
            "streaming_acquisition": {
                "name": "Streaming & Content Acquisition",
                "synonyms": ["streaming", "content acquisition", "OTT", "digital distribution"]
            }
        }
    },
    "fashion_luxury": {
        "canonical_name": "Fashion, Luxury & Lifestyle",
        "gics_code": "2550",
        "synonyms": [
            "fashion", "luxury", "luxury goods", "fashion industry",
            "apparel", "high fashion", "luxury brands", "lifestyle brands",
            "premium brands", "designer brands"
        ],
        "subcategories": {
            "luxury_brand": {
                "name": "Luxury Brand Management",
                "synonyms": ["luxury branding", "premium brand", "maison management"]
            },
            "buying_merchandising": {
                "name": "Fashion Buying & Merchandising",
                "synonyms": ["fashion buying", "merchandising", "assortment planning"]
            },
            "retail_operations": {
                "name": "Retail & Boutique Operations",
                "synonyms": ["boutique management", "luxury retail", "flagship stores"]
            },
            "licensing_partnerships": {
                "name": "Licensing & Brand Partnerships",
                "synonyms": ["brand licensing", "collaborations", "co-branding"]
            },
            "clienteling": {
                "name": "CRM & Clienteling Strategy",
                "synonyms": ["clienteling", "luxury CRM", "VIP management"]
            }
        }
    },
    "hospitality_tourism": {
        "canonical_name": "Hospitality & Tourism",
        "gics_code": "2530",
        "synonyms": [
            "hospitality", "tourism", "hotels", "hotel industry",
            "travel industry", "tourism industry", "accommodation",
            "resorts", "hospitality industry"
        ],
        "subcategories": {
            "hotel_corporate": {
                "name": "Hotel Chain Corporate Management",
                "synonyms": ["hotel corporate", "hotel chain", "hospitality HQ"]
            },
            "hotel_revenue": {
                "name": "Revenue Management (Hotels, Resorts, Cruises)",
                "synonyms": ["hotel revenue", "REVPAR", "yield management hotels"]
            },
            "travel_product": {
                "name": "Travel Product Management",
                "synonyms": ["tour operators", "OTA", "travel product", "package design"]
            },
            "mice_events": {
                "name": "MICE & Corporate Events",
                "synonyms": ["MICE", "meetings", "incentives", "conferences", "exhibitions"]
            },
            "destination_marketing": {
                "name": "Destination Marketing & Tourism Boards",
                "synonyms": ["destination marketing", "tourism board", "DMO"]
            }
        }
    },
    "retail_banking_wealth": {
        "canonical_name": "Retail Banking, Wealth Management & Private Banking",
        "gics_code": "4010",
        "synonyms": [
            "retail banking", "wealth management", "private banking",
            "consumer banking", "personal banking", "HNI banking",
            "UHNI", "affluent banking", "priority banking"
        ],
        "subcategories": {
            "retail_products": {
                "name": "Retail Banking Products & Portfolio",
                "synonyms": ["retail products", "savings accounts", "consumer loans"]
            },
            "wealth_advisory": {
                "name": "Wealth Management / Investment Advisory",
                "synonyms": ["wealth advisory", "investment advisory", "portfolio management"]
            },
            "private_banking": {
                "name": "Private Banking (HNI / UHNI)",
                "synonyms": ["private banking", "HNI", "UHNI", "family office"]
            },
            "branch_network": {
                "name": "Branch Network & Distribution Strategy",
                "synonyms": ["branch banking", "distribution strategy", "channel management"]
            },
            "consumer_lending": {
                "name": "Consumer Lending & Cards",
                "synonyms": ["consumer lending", "credit cards", "personal loans", "mortgages"]
            }
        }
    },
    "telecom_connectivity": {
        "canonical_name": "Telecom, Connectivity & Network Operators",
        "gics_code": "5010",
        "synonyms": [
            "telecom", "telecommunications", "telco", "mobile operators",
            "network operators", "connectivity", "ISP", "broadband",
            "wireless carriers", "telecom industry"
        ],
        "subcategories": {
            "product_management_telecom": {
                "name": "Telecom Product Management",
                "synonyms": ["mobile products", "broadband products", "B2B connectivity"]
            },
            "pricing_tariff": {
                "name": "Pricing & Tariff Strategy",
                "synonyms": ["tariff design", "pricing strategy", "plan design"]
            },
            "wholesale_interconnect": {
                "name": "Wholesale & Interconnect",
                "synonyms": ["wholesale", "interconnect", "roaming", "carrier relations"]
            },
            "regulatory_spectrum": {
                "name": "Regulatory & Spectrum Affairs",
                "synonyms": ["spectrum", "regulatory affairs telecom", "telecom regulation"]
            },
            "customer_lifecycle": {
                "name": "Customer Lifecycle & Churn Management",
                "synonyms": ["churn management", "CVM", "retention", "customer value"]
            }
        }
    },
    "agribusiness_food": {
        "canonical_name": "Agribusiness & Food Industry",
        "gics_code": "3010",
        "synonyms": [
            "agribusiness", "agriculture", "food industry", "farming",
            "agri", "food business", "FMCG food", "food processing",
            "agricultural industry", "farming industry"
        ],
        "subcategories": {
            "commodity_trading": {
                "name": "Agribusiness Strategy & Commodity Trading",
                "synonyms": ["commodity trading", "grain trading", "agri commodities"]
            },
            "food_corporate": {
                "name": "Food & Beverage Corporate Development",
                "synonyms": ["food corporate", "F&B strategy", "food M&A"]
            },
            "input_seed": {
                "name": "Input & Seed Business Management",
                "synonyms": ["seed business", "agri inputs", "fertilizers", "crop protection"]
            },
            "farmer_services": {
                "name": "Farmer Services & Rural Marketing",
                "synonyms": ["farmer services", "rural marketing", "agri extension"]
            },
            "food_quality": {
                "name": "Food Quality & Regulatory",
                "synonyms": ["food safety", "food quality", "FSSAI", "FDA food"]
            }
        }
    },
    "religious_cultural": {
        "canonical_name": "Religious / Cultural Institutions Administration",
        "gics_code": "NA",
        "synonyms": [
            "religious institutions", "cultural institutions", "faith-based",
            "temple administration", "church administration", "mosque administration",
            "heritage management", "cultural centers", "religious organizations"
        ],
        "subcategories": {
            "religious_admin": {
                "name": "Religious Institution Administration",
                "synonyms": ["temple admin", "church admin", "mosque admin", "gurdwara admin"]
            },
            "cultural_center": {
                "name": "Cultural Center / Heritage Site Management",
                "synonyms": ["heritage management", "museum admin", "cultural center"]
            },
            "faith_ngo": {
                "name": "Faith-based NGO Operations & Fundraising",
                "synonyms": ["faith NGO", "religious charity", "religious fundraising"]
            }
        }
    }
}

# ============================================================================
# PROFESSION DEFINITIONS FOR SPECIALIZED INDUSTRIES
# ============================================================================

PROFESSION_DEFINITIONS = {
    # Energy, Oil & Gas
    "Energy Commercial Manager": {
        "id": "PROF_ECM",
        "key": "energy_commercial_manager",
        "industries": ["energy_oil_gas", "mining_metals"],
        "skills": ["Production Forecasting", "PSC Contracts", "JOA", "Farm-out Agreements", "Reserves Economics"],
        "isco": "1321",
        "salary": "very_high",
        "demand": "high",
        "growth": "moderate_growth",
        "category": "energy_commercial"
    },
    "Energy Trader": {
        "id": "PROF_ET",
        "key": "energy_trader",
        "industries": ["energy_oil_gas"],
        "skills": ["Energy Trading", "Futures", "Options", "Physical Trading", "Paper Trading", "Risk Management"],
        "isco": "2411",
        "salary": "very_high",
        "demand": "high",
        "growth": "moderate_growth",
        "category": "trading"
    },
    "Pipeline Scheduler": {
        "id": "PROF_PS",
        "key": "pipeline_scheduler",
        "industries": ["energy_oil_gas"],
        "skills": ["Scheduling", "Nominations", "Capacity Booking", "Pipeline Operations", "SCADA"],
        "isco": "3112",
        "salary": "high",
        "demand": "moderate",
        "growth": "stable",
        "category": "operations"
    },
    "HSE Manager": {
        "id": "PROF_HSE",
        "key": "hse_manager",
        "industries": ["energy_oil_gas", "mining_metals", "manufacturing"],
        "skills": ["HSE", "Risk Assessment", "Incident Investigation", "NEBOSH", "ISO 45001"],
        "isco": "1321",
        "salary": "high",
        "demand": "high",
        "growth": "moderate_growth",
        "category": "safety"
    },
    "Energy Regulatory Affairs Manager": {
        "id": "PROF_ERAM",
        "key": "energy_regulatory_affairs_manager",
        "industries": ["energy_oil_gas"],
        "skills": ["FERC", "Ofgem", "Energy Regulation", "Regulatory Compliance", "Permit Management"],
        "isco": "2619",
        "salary": "high",
        "demand": "moderate",
        "growth": "stable",
        "category": "regulatory"
    },
    "Carbon & GHG Analyst": {
        "id": "PROF_CGA",
        "key": "carbon_ghg_analyst",
        "industries": ["energy_oil_gas", "mining_metals", "professional_scientific"],
        "skills": ["GHG Accounting", "Carbon Pricing", "Emissions Trading", "Carbon Footprint", "Net Zero"],
        "isco": "2133",
        "salary": "high",
        "demand": "very_high",
        "growth": "strong_growth",
        "category": "sustainability"
    },

    # Mining & Metals
    "Mine Planner": {
        "id": "PROF_MP",
        "key": "mine_planner",
        "industries": ["mining_metals"],
        "skills": ["LOM Modeling", "NPV Analysis", "Mine Planning", "Resource Estimation", "Feasibility Studies"],
        "isco": "2146",
        "salary": "high",
        "demand": "high",
        "growth": "moderate_growth",
        "category": "mining_planning"
    },
    "Mining Investment Analyst": {
        "id": "PROF_MIA",
        "key": "mining_investment_analyst",
        "industries": ["mining_metals", "finance_insurance"],
        "skills": ["Commodity Modeling", "Mining Valuation", "Mine Investment", "Resource Economics"],
        "isco": "2411",
        "salary": "very_high",
        "demand": "moderate",
        "growth": "moderate_growth",
        "category": "investment_analysis"
    },
    "Community Relations Manager": {
        "id": "PROF_CRM",
        "key": "community_relations_manager",
        "industries": ["mining_metals", "energy_oil_gas"],
        "skills": ["Social Impact Assessment", "Stakeholder Mapping", "Community Engagement", "Local Content Policy"],
        "isco": "2432",
        "salary": "high",
        "demand": "high",
        "growth": "moderate_growth",
        "category": "stakeholder_management"
    },

    # Aviation Management
    "Airline Operations Manager": {
        "id": "PROF_AOM",
        "key": "airline_operations_manager",
        "industries": ["aviation_management"],
        "skills": ["Slot Management", "Turnaround Coordination", "Hub Optimization", "OCC", "IROPS"],
        "isco": "1324",
        "salary": "high",
        "demand": "high",
        "growth": "moderate_growth",
        "category": "airline_operations"
    },
    "Airline Revenue Manager": {
        "id": "PROF_ARM",
        "key": "airline_revenue_manager",
        "industries": ["aviation_management"],
        "skills": ["Yield Management", "Fare Class Optimization", "Overbooking", "Route Profitability", "Fleet Assignment"],
        "isco": "2421",
        "salary": "very_high",
        "demand": "high",
        "growth": "moderate_growth",
        "category": "revenue_management"
    },
    "Airport Manager": {
        "id": "PROF_APM",
        "key": "airport_manager",
        "industries": ["aviation_management"],
        "skills": ["Airport Operations", "Ground Handling", "Terminal Management", "Aviation Safety", "Regulatory Compliance"],
        "isco": "1324",
        "salary": "high",
        "demand": "moderate",
        "growth": "moderate_growth",
        "category": "airport_management"
    },
    "Aviation Safety Manager": {
        "id": "PROF_ASM",
        "key": "aviation_safety_manager",
        "industries": ["aviation_management"],
        "skills": ["SMS", "ICAO Compliance", "Safety Audits", "IOSA", "Dangerous Goods"],
        "isco": "1321",
        "salary": "high",
        "demand": "high",
        "growth": "moderate_growth",
        "category": "safety"
    },
    "Air Cargo Manager": {
        "id": "PROF_ACM",
        "key": "air_cargo_manager",
        "industries": ["aviation_management", "transportation_warehousing"],
        "skills": ["Cargo Capacity Planning", "ULD Planning", "Interline Agreements", "Air Freight", "Cargo Revenue"],
        "isco": "1324",
        "salary": "high",
        "demand": "moderate",
        "growth": "moderate_growth",
        "category": "cargo"
    },

    # Maritime & Shipping
    "Ship Manager": {
        "id": "PROF_SM",
        "key": "ship_manager",
        "industries": ["maritime_shipping"],
        "skills": ["Vessel Management", "Technical Management", "Commercial Management", "Crew Management"],
        "isco": "1324",
        "salary": "high",
        "demand": "moderate",
        "growth": "stable",
        "category": "ship_management"
    },
    "Shipbroker": {
        "id": "PROF_SB",
        "key": "shipbroker",
        "industries": ["maritime_shipping"],
        "skills": ["Voyage Estimation", "TCE Calculations", "Charter Party", "Fixture Negotiations"],
        "isco": "3324",
        "salary": "very_high",
        "demand": "moderate",
        "growth": "stable",
        "category": "shipbroking"
    },
    "Port Manager": {
        "id": "PROF_POM",
        "key": "port_manager",
        "industries": ["maritime_shipping", "transportation_warehousing"],
        "skills": ["Berth Planning", "Terminal Operations", "Port Call Optimization", "Throughput Analysis"],
        "isco": "1324",
        "salary": "high",
        "demand": "moderate",
        "growth": "moderate_growth",
        "category": "port_operations"
    },
    "Bunker Trader": {
        "id": "PROF_BT",
        "key": "bunker_trader",
        "industries": ["maritime_shipping", "energy_oil_gas"],
        "skills": ["Bunker Trading", "Fuel Procurement", "Marine Fuel", "Price Hedging"],
        "isco": "3324",
        "salary": "high",
        "demand": "moderate",
        "growth": "stable",
        "category": "trading"
    },
    "Maritime Claims Handler": {
        "id": "PROF_MCH",
        "key": "maritime_claims_handler",
        "industries": ["maritime_shipping", "finance_insurance"],
        "skills": ["P&I Claims", "H&M Claims", "Cargo Claims", "Maritime Law", "Dispute Resolution"],
        "isco": "2619",
        "salary": "high",
        "demand": "moderate",
        "growth": "stable",
        "category": "maritime_legal"
    },

    # Sports Business
    "Sports Marketing Manager": {
        "id": "PROF_SMM_SPORTS",
        "key": "sports_marketing_manager",
        "industries": ["sports_business"],
        "skills": ["Sponsorship Acquisition", "Brand Partnerships", "Fan Engagement", "Sports Activation"],
        "isco": "1221",
        "salary": "high",
        "demand": "high",
        "growth": "moderate_growth",
        "category": "sports_marketing"
    },
    "Sports Event Manager": {
        "id": "PROF_SEM",
        "key": "sports_event_manager",
        "industries": ["sports_business"],
        "skills": ["Tournament Management", "Matchday Operations", "Event Logistics", "Ticketing Strategy"],
        "isco": "1431",
        "salary": "high",
        "demand": "high",
        "growth": "moderate_growth",
        "category": "event_management"
    },
    "Sports Agent": {
        "id": "PROF_SA",
        "key": "sports_agent",
        "industries": ["sports_business"],
        "skills": ["Athlete Contracts", "Endorsement Deals", "Talent Management", "Contract Negotiation"],
        "isco": "3339",
        "salary": "very_high",
        "demand": "moderate",
        "growth": "moderate_growth",
        "category": "talent_management"
    },
    "Club General Manager": {
        "id": "PROF_CGM",
        "key": "club_general_manager",
        "industries": ["sports_business"],
        "skills": ["Club Operations", "Franchise Management", "Sports Administration", "Stakeholder Management"],
        "isco": "1431",
        "salary": "very_high",
        "demand": "moderate",
        "growth": "moderate_growth",
        "category": "sports_management"
    },
    "Media Rights Manager": {
        "id": "PROF_MRM",
        "key": "media_rights_manager",
        "industries": ["sports_business", "entertainment_media"],
        "skills": ["Media Rights Valuation", "Broadcasting Rights", "Content Licensing", "Contract Negotiation"],
        "isco": "2432",
        "salary": "very_high",
        "demand": "high",
        "growth": "strong_growth",
        "category": "media_rights"
    },

    # Entertainment & Media
    "Film Producer": {
        "id": "PROF_FP",
        "key": "film_producer",
        "industries": ["entertainment_media"],
        "skills": ["Production Management", "Film Financing", "Co-production", "Distribution Deals"],
        "isco": "2654",
        "salary": "very_high",
        "demand": "moderate",
        "growth": "moderate_growth",
        "category": "production"
    },
    "Line Producer": {
        "id": "PROF_LP",
        "key": "line_producer",
        "industries": ["entertainment_media"],
        "skills": ["Production Budget", "Cost Tracking", "Production Schedule", "Union Rules", "Location Permits"],
        "isco": "2654",
        "salary": "high",
        "demand": "moderate",
        "growth": "moderate_growth",
        "category": "production"
    },
    "Talent Manager": {
        "id": "PROF_TM_ENT",
        "key": "talent_manager_entertainment",
        "industries": ["entertainment_media"],
        "skills": ["Talent Contracts", "Artist Development", "Celebrity Management", "Booking"],
        "isco": "3339",
        "salary": "high",
        "demand": "moderate",
        "growth": "moderate_growth",
        "category": "talent_management"
    },
    "Content Acquisition Manager": {
        "id": "PROF_CAM",
        "key": "content_acquisition_manager",
        "industries": ["entertainment_media"],
        "skills": ["Content Licensing", "OTT Strategy", "Rights Acquisition", "Programming"],
        "isco": "2432",
        "salary": "very_high",
        "demand": "very_high",
        "growth": "strong_growth",
        "category": "content_strategy"
    },
    "Distribution Manager (Film)": {
        "id": "PROF_DM_FILM",
        "key": "film_distribution_manager",
        "industries": ["entertainment_media"],
        "skills": ["Film Distribution", "Territory Rights", "Windowing", "Festival Strategy", "Pre-sales"],
        "isco": "2432",
        "salary": "high",
        "demand": "moderate",
        "growth": "moderate_growth",
        "category": "distribution"
    },

    # Fashion & Luxury
    "Luxury Brand Manager": {
        "id": "PROF_LBM",
        "key": "luxury_brand_manager",
        "industries": ["fashion_luxury", "retail_trade"],
        "skills": ["Luxury Brand Management", "Brand Positioning", "Heritage Marketing", "Premium Pricing"],
        "isco": "1221",
        "salary": "very_high",
        "demand": "high",
        "growth": "moderate_growth",
        "category": "brand_management"
    },
    "Fashion Buyer": {
        "id": "PROF_FB",
        "key": "fashion_buyer",
        "industries": ["fashion_luxury", "retail_trade"],
        "skills": ["Fashion Buying", "OTB Planning", "Assortment Planning", "Trend Analysis", "Vendor Negotiation"],
        "isco": "3323",
        "salary": "high",
        "demand": "high",
        "growth": "moderate_growth",
        "category": "buying"
    },
    "Merchandising Manager": {
        "id": "PROF_MM",
        "key": "merchandising_manager",
        "industries": ["fashion_luxury", "retail_trade"],
        "skills": ["Visual Merchandising", "Markdown Management", "Sell-through Analysis", "Inventory Optimization"],
        "isco": "1420",
        "salary": "high",
        "demand": "high",
        "growth": "moderate_growth",
        "category": "merchandising"
    },
    "Clienteling Manager": {
        "id": "PROF_CLM",
        "key": "clienteling_manager",
        "industries": ["fashion_luxury"],
        "skills": ["Clienteling", "VIP Management", "Luxury CRM", "Customer Lifetime Value", "Personal Shopping"],
        "isco": "1420",
        "salary": "high",
        "demand": "high",
        "growth": "strong_growth",
        "category": "client_relations"
    },
    "Licensing Manager": {
        "id": "PROF_LM",
        "key": "licensing_manager",
        "industries": ["fashion_luxury", "entertainment_media"],
        "skills": ["Brand Licensing", "Co-branding", "IP Management", "Royalty Management"],
        "isco": "2432",
        "salary": "high",
        "demand": "moderate",
        "growth": "moderate_growth",
        "category": "licensing"
    },

    # Hospitality & Tourism
    "Hotel Revenue Manager": {
        "id": "PROF_HRM",
        "key": "hotel_revenue_manager",
        "industries": ["hospitality_tourism"],
        "skills": ["REVPAR Optimization", "Dynamic Pricing", "GDS Management", "OTA Management", "Yield Management"],
        "isco": "1411",
        "salary": "high",
        "demand": "very_high",
        "growth": "strong_growth",
        "category": "revenue_management"
    },
    "Hotel General Manager": {
        "id": "PROF_HGM",
        "key": "hotel_general_manager",
        "industries": ["hospitality_tourism"],
        "skills": ["Hotel Operations", "Guest Experience", "P&L Management", "Staff Leadership"],
        "isco": "1411",
        "salary": "very_high",
        "demand": "high",
        "growth": "moderate_growth",
        "category": "hotel_management"
    },
    "MICE Manager": {
        "id": "PROF_MICE",
        "key": "mice_manager",
        "industries": ["hospitality_tourism"],
        "skills": ["MICE Sales", "Conference Planning", "Group Bookings", "Corporate Events"],
        "isco": "1431",
        "salary": "high",
        "demand": "high",
        "growth": "moderate_growth",
        "category": "events"
    },
    "Travel Product Manager": {
        "id": "PROF_TPM",
        "key": "travel_product_manager",
        "industries": ["hospitality_tourism"],
        "skills": ["Package Design", "Tour Operations", "Supplier Contracts", "GDS", "OTA Integration"],
        "isco": "1439",
        "salary": "moderate",
        "demand": "high",
        "growth": "moderate_growth",
        "category": "travel_products"
    },
    "Destination Marketing Manager": {
        "id": "PROF_DMM_TOURISM",
        "key": "destination_marketing_manager",
        "industries": ["hospitality_tourism", "public_administration"],
        "skills": ["Destination Branding", "Tourism Campaigns", "DMO Operations", "Visitor Analytics"],
        "isco": "1221",
        "salary": "high",
        "demand": "moderate",
        "growth": "moderate_growth",
        "category": "tourism_marketing"
    },

    # Retail Banking & Wealth Management
    "Wealth Manager": {
        "id": "PROF_WM",
        "key": "wealth_manager",
        "industries": ["retail_banking_wealth", "finance_insurance"],
        "skills": ["Portfolio Management", "Asset Allocation", "Investment Advisory", "Client Relationship"],
        "isco": "2412",
        "salary": "very_high",
        "demand": "high",
        "growth": "strong_growth",
        "category": "wealth_management"
    },
    "Private Banker": {
        "id": "PROF_PB",
        "key": "private_banker",
        "industries": ["retail_banking_wealth", "finance_insurance"],
        "skills": ["Private Banking", "HNI Management", "Family Office", "Wealth Planning"],
        "isco": "2412",
        "salary": "very_high",
        "demand": "high",
        "growth": "strong_growth",
        "category": "private_banking"
    },
    "Retail Banking Product Manager": {
        "id": "PROF_RBPM",
        "key": "retail_banking_product_manager",
        "industries": ["retail_banking_wealth", "finance_insurance"],
        "skills": ["Product Design", "Consumer Banking", "Loan Products", "Cards Products"],
        "isco": "1211",
        "salary": "high",
        "demand": "high",
        "growth": "moderate_growth",
        "category": "product_management"
    },
    "Branch Manager": {
        "id": "PROF_BRM",
        "key": "branch_manager",
        "industries": ["retail_banking_wealth", "finance_insurance"],
        "skills": ["Branch Operations", "Sales Management", "Customer Service", "Team Leadership"],
        "isco": "1346",
        "salary": "moderate",
        "demand": "moderate",
        "growth": "stable",
        "category": "branch_banking"
    },
    "Financial Advisor": {
        "id": "PROF_FA",
        "key": "financial_advisor",
        "industries": ["retail_banking_wealth", "finance_insurance"],
        "skills": ["Financial Planning", "CFP", "Mutual Funds", "Insurance Advisory", "Retirement Planning"],
        "isco": "2412",
        "salary": "high",
        "demand": "very_high",
        "growth": "strong_growth",
        "category": "financial_advisory"
    },

    # Telecom & Connectivity
    "Telecom Product Manager": {
        "id": "PROF_TCPM",
        "key": "telecom_product_manager",
        "industries": ["telecom_connectivity"],
        "skills": ["Mobile Products", "Tariff Design", "Bundling Strategy", "Product Lifecycle"],
        "isco": "1211",
        "salary": "high",
        "demand": "high",
        "growth": "moderate_growth",
        "category": "telecom_product"
    },
    "Pricing Manager (Telecom)": {
        "id": "PROF_PMT",
        "key": "telecom_pricing_manager",
        "industries": ["telecom_connectivity"],
        "skills": ["Tariff Strategy", "ARPU Optimization", "Pricing Analytics", "Competitive Pricing"],
        "isco": "2421",
        "salary": "high",
        "demand": "moderate",
        "growth": "moderate_growth",
        "category": "pricing"
    },
    "Wholesale Manager (Telecom)": {
        "id": "PROF_WMT",
        "key": "telecom_wholesale_manager",
        "industries": ["telecom_connectivity"],
        "skills": ["Interconnect Agreements", "Roaming Deals", "Carrier Relations", "Wholesale Pricing"],
        "isco": "1211",
        "salary": "high",
        "demand": "moderate",
        "growth": "stable",
        "category": "wholesale"
    },
    "Customer Value Manager": {
        "id": "PROF_CVM",
        "key": "customer_value_manager",
        "industries": ["telecom_connectivity"],
        "skills": ["Churn Management", "CVM", "Retention Strategy", "Customer Analytics", "Loyalty Programs"],
        "isco": "2421",
        "salary": "high",
        "demand": "high",
        "growth": "moderate_growth",
        "category": "customer_management"
    },
    "Spectrum Manager": {
        "id": "PROF_SPM",
        "key": "spectrum_manager",
        "industries": ["telecom_connectivity"],
        "skills": ["Spectrum Planning", "Auction Strategy", "Regulatory Affairs", "Frequency Coordination"],
        "isco": "2149",
        "salary": "high",
        "demand": "moderate",
        "growth": "stable",
        "category": "regulatory"
    },

    # Agribusiness & Food
    "Commodity Trader (Agri)": {
        "id": "PROF_CTA",
        "key": "agri_commodity_trader",
        "industries": ["agribusiness_food"],
        "skills": ["Commodity Hedging", "Grain Trading", "Futures Trading", "Physical Commodities"],
        "isco": "3324",
        "salary": "very_high",
        "demand": "high",
        "growth": "moderate_growth",
        "category": "trading"
    },
    "Agribusiness Strategy Manager": {
        "id": "PROF_ASM_AGRI",
        "key": "agribusiness_strategy_manager",
        "industries": ["agribusiness_food"],
        "skills": ["Agri Strategy", "Value Chain Analysis", "Farm Economics", "Rural Markets"],
        "isco": "1213",
        "salary": "high",
        "demand": "moderate",
        "growth": "moderate_growth",
        "category": "strategy"
    },
    "Rural Marketing Manager": {
        "id": "PROF_RMM",
        "key": "rural_marketing_manager",
        "industries": ["agribusiness_food"],
        "skills": ["Rural Marketing", "Dealer Network", "Farm Outreach", "Agronomic Support"],
        "isco": "1221",
        "salary": "moderate",
        "demand": "moderate",
        "growth": "moderate_growth",
        "category": "marketing"
    },
    "Food Safety Manager": {
        "id": "PROF_FSM",
        "key": "food_safety_manager",
        "industries": ["agribusiness_food", "manufacturing"],
        "skills": ["HACCP", "ISO 22000", "FSSAI", "FDA Compliance", "Food Auditing"],
        "isco": "1321",
        "salary": "high",
        "demand": "high",
        "growth": "moderate_growth",
        "category": "quality"
    },
    "Seed Business Manager": {
        "id": "PROF_SBM",
        "key": "seed_business_manager",
        "industries": ["agribusiness_food"],
        "skills": ["Seed Business", "Crop Protection", "Agri Inputs", "R&D Commercialization"],
        "isco": "1321",
        "salary": "high",
        "demand": "moderate",
        "growth": "moderate_growth",
        "category": "agri_inputs"
    },

    # Religious/Cultural Administration
    "Religious Institution Administrator": {
        "id": "PROF_RIA",
        "key": "religious_institution_administrator",
        "industries": ["religious_cultural"],
        "skills": ["Nonprofit Management", "Donor Management", "Volunteer Coordination", "Facility Management"],
        "isco": "1112",
        "salary": "moderate",
        "demand": "moderate",
        "growth": "stable",
        "category": "nonprofit_admin"
    },
    "Heritage Site Manager": {
        "id": "PROF_HSM",
        "key": "heritage_site_manager",
        "industries": ["religious_cultural", "public_administration"],
        "skills": ["Heritage Management", "Visitor Management", "Conservation", "Interpretation Planning"],
        "isco": "1431",
        "salary": "moderate",
        "demand": "moderate",
        "growth": "stable",
        "category": "cultural_management"
    },
    "Fundraising Manager (Nonprofit)": {
        "id": "PROF_FRM",
        "key": "fundraising_manager_nonprofit",
        "industries": ["religious_cultural", "health_care_social"],
        "skills": ["Fundraising", "Grant Writing", "Donor Relations", "CFRE", "Campaign Management"],
        "isco": "1114",
        "salary": "moderate",
        "demand": "moderate",
        "growth": "moderate_growth",
        "category": "fundraising"
    }
}

# ============================================================================
# SKILL DEFINITIONS FOR SPECIALIZED INDUSTRIES
# ============================================================================

SKILL_ADDITIONS = {
    # Energy & Oil/Gas Skills
    "energy": {
        "Production Forecasting": ["production forecast", "reserves forecast", "decline curves"],
        "Reserves Economics": ["reserves valuation", "resource economics", "P10 P50 P90"],
        "PSC Contracts": ["production sharing contract", "PSC", "concession agreements"],
        "JOA": ["joint operating agreement", "JOA", "joint venture agreements"],
        "Farm-out Agreements": ["farm-out", "farm-in", "farmout"],
        "Energy Trading": ["power trading", "gas trading", "electricity trading"],
        "Physical Trading": ["physical commodities", "spot trading", "physical delivery"],
        "Paper Trading": ["derivatives trading", "financial trading", "swaps"],
        "Scheduling": ["pipeline scheduling", "nominations", "gas scheduling"],
        "Capacity Booking": ["capacity reservation", "transportation capacity"],
        "FERC": ["federal energy regulatory", "FERC compliance"],
        "Ofgem": ["UK energy regulation", "Ofgem compliance"],
        "GHG Accounting": ["greenhouse gas accounting", "carbon accounting", "emissions inventory"],
        "Carbon Pricing": ["carbon tax", "ETS", "emissions trading"],
        "NEBOSH": ["nebosh igc", "health safety certification"],
        "ISO 50001": ["energy management system", "EnMS"],
    },

    # Mining Skills
    "mining": {
        "LOM Modeling": ["life of mine", "LOM planning", "mine life"],
        "NPV Analysis": ["net present value", "discounted cash flow mining"],
        "Mine Planning": ["pit optimization", "mine design", "block model"],
        "Resource Estimation": ["reserves estimation", "geological modeling"],
        "Feasibility Studies": ["bankable feasibility", "pre-feasibility", "DFS"],
        "Commodity Modeling": ["commodity prices", "price forecasting"],
        "Mining Valuation": ["mine valuation", "mineral asset valuation"],
        "Social Impact Assessment": ["SIA", "social baseline", "impact assessment"],
        "Stakeholder Mapping": ["stakeholder analysis", "community mapping"],
        "Local Content Policy": ["local content", "indigenous employment"],
    },

    # Aviation Skills
    "aviation": {
        "Slot Management": ["airport slots", "slot allocation", "slot trading"],
        "Turnaround Coordination": ["aircraft turnaround", "ground time", "OTP"],
        "Hub Optimization": ["hub operations", "connecting traffic", "wave planning"],
        "Yield Management": ["airline pricing", "revenue optimization", "RMS"],
        "Fare Class Optimization": ["booking class", "RBD", "inventory control"],
        "Overbooking": ["overbooking strategy", "denied boarding"],
        "Route Profitability": ["route analysis", "sector profitability"],
        "Fleet Assignment": ["fleet planning", "aircraft assignment"],
        "SMS": ["safety management system", "aviation SMS", "safety risk management"],
        "ICAO Compliance": ["ICAO standards", "SARPS", "annexes"],
        "IOSA": ["IATA operational safety audit", "airline safety audit"],
        "Dangerous Goods": ["DGR", "dangerous goods regulations", "hazmat aviation"],
        "ULD Planning": ["unit load device", "cargo containers", "ULD control"],
        "IROPS": ["irregular operations", "disruption management", "recovery planning"],
    },

    # Maritime Skills
    "maritime": {
        "Voyage Estimation": ["voyage calculation", "voyage P&L", "bunker calculation"],
        "TCE Calculations": ["time charter equivalent", "TCE", "daily earnings"],
        "Charter Party": ["charterparty", "voyage charter", "time charter", "bareboat"],
        "Fixture Negotiations": ["fixing", "fixture recap", "chartering negotiation"],
        "Berth Planning": ["berth allocation", "vessel scheduling"],
        "Port Call Optimization": ["port efficiency", "turnaround time"],
        "Bunker Trading": ["bunker procurement", "marine fuel", "VLSFO", "HSFO"],
        "P&I Claims": ["protection indemnity", "P&I club", "liability claims"],
        "H&M Claims": ["hull and machinery", "marine hull insurance"],
        "Cargo Claims": ["cargo damage", "shortage claims", "survey"],
        "Maritime Law": ["Hague-Visby", "SOLAS", "MARPOL", "admiralty law"],
        "ICS Qualifications": ["institute of chartered shipbrokers", "shipbroking diploma"],
    },

    # Sports Business Skills
    "sports": {
        "Sponsorship Acquisition": ["sponsor recruitment", "partnership development"],
        "Sports Activation": ["sponsorship activation", "brand activation sports"],
        "Fan Engagement": ["fan experience", "supporter engagement", "fan loyalty"],
        "Ticketing Strategy": ["ticket sales", "dynamic pricing tickets", "STH"],
        "Matchday Operations": ["gameday ops", "event day", "stadium operations"],
        "Tournament Management": ["competition management", "league operations"],
        "Athlete Contracts": ["player contracts", "transfer agreements"],
        "Endorsement Deals": ["athlete endorsements", "ambassador contracts"],
        "Media Rights Valuation": ["broadcast rights", "TV rights valuation"],
        "Sports Governance": ["federation management", "sports regulation"],
    },

    # Entertainment & Media Skills
    "entertainment": {
        "Production Management": ["film production", "production coordination"],
        "Film Financing": ["film investment", "production financing", "gap financing"],
        "Co-production": ["co-production treaties", "international co-production"],
        "Production Budget": ["above the line", "below the line", "production costs"],
        "Production Schedule": ["shooting schedule", "call sheets", "production calendar"],
        "Union Rules": ["SAG-AFTRA", "guild regulations", "union compliance"],
        "Location Permits": ["film permits", "location scouting", "location management"],
        "Content Licensing": ["content rights", "IP licensing", "format rights"],
        "OTT Strategy": ["streaming strategy", "SVOD", "AVOD"],
        "Rights Acquisition": ["content acquisition", "library deals"],
        "Windowing": ["release windows", "holdback periods", "theatrical window"],
        "Festival Strategy": ["film festivals", "festival premieres", "awards campaign"],
        "Pre-sales": ["pre-sales financing", "territory sales", "MG"],
    },

    # Fashion & Luxury Skills
    "fashion": {
        "Luxury Brand Management": ["heritage brand", "maison management", "luxury positioning"],
        "OTB Planning": ["open to buy", "buying budget", "OTB management"],
        "Assortment Planning": ["range planning", "product mix", "style/color planning"],
        "Trend Analysis": ["fashion forecasting", "trend research", "style direction"],
        "Visual Merchandising": ["VM", "store display", "window displays"],
        "Markdown Management": ["promotional pricing", "clearance strategy"],
        "Sell-through Analysis": ["sell-through rate", "STR", "sales velocity"],
        "Clienteling": ["personal shopping", "VIP service", "client book"],
        "Luxury CRM": ["HNW CRM", "luxury customer data"],
        "Customer Lifetime Value": ["CLV", "CLTV", "customer value"],
        "Brand Licensing": ["license agreements", "licensed products"],
        "Co-branding": ["brand collaborations", "partnership collections"],
    },

    # Hospitality & Tourism Skills
    "hospitality": {
        "REVPAR Optimization": ["revenue per available room", "REVPAR", "room revenue"],
        "Dynamic Pricing": ["variable pricing", "demand-based pricing hotels"],
        "GDS Management": ["Amadeus", "Sabre", "Travelport", "global distribution"],
        "OTA Management": ["Booking.com", "Expedia", "online travel agency"],
        "Package Design": ["tour packages", "holiday packages", "travel products"],
        "MICE Sales": ["meetings incentives conferences", "corporate events"],
        "Group Bookings": ["group sales", "block bookings", "allotments"],
        "Destination Branding": ["place branding", "tourism destination"],
        "DMO Operations": ["destination management organization", "tourism board"],
        "Mystery Audit": ["mystery shopping", "service audit", "quality audit"],
        "CMP": ["certified meeting professional", "event certification"],
    },

    # Wealth Management Skills
    "wealth": {
        "Portfolio Management": ["investment portfolio", "asset management"],
        "Asset Allocation": ["strategic allocation", "tactical allocation"],
        "Investment Advisory": ["investment advice", "securities advisory"],
        "Suitability Assessment": ["suitability", "appropriateness", "KYC investment"],
        "MiFID II": ["markets in financial instruments", "EU investment regulation"],
        "SEBI Regulations": ["SEBI", "Indian securities regulation"],
        "Cross-selling": ["product cross-sell", "relationship deepening"],
        "CFP": ["certified financial planner", "financial planning certification"],
        "NISM": ["national institute of securities markets", "NISM certification"],
        "Family Office": ["multi-family office", "single family office"],
        "Wealth Planning": ["estate planning", "wealth structuring"],
    },

    # Telecom Skills
    "telecom": {
        "Tariff Design": ["plan design", "rate plan", "tariff structure"],
        "ARPU Optimization": ["average revenue per user", "ARPU growth"],
        "Churn Analytics": ["churn prediction", "attrition analysis"],
        "Interconnect Agreements": ["interconnect", "ICA", "carrier interconnect"],
        "Roaming Deals": ["roaming agreements", "international roaming"],
        "MVNO Partnerships": ["mobile virtual network operator", "MVNO"],
        "Bundling Strategy": ["convergent offers", "triple play", "quad play"],
        "Spectrum Planning": ["frequency planning", "spectrum allocation"],
        "Auction Strategy": ["spectrum auction", "bidding strategy"],
        "NPS Telecom": ["net promoter score", "customer satisfaction telecom"],
        "CES": ["customer effort score", "service quality"],
    },

    # Agribusiness Skills
    "agribusiness": {
        "Commodity Hedging": ["futures hedging", "price risk management agri"],
        "Grain Trading": ["cereals trading", "oilseeds trading"],
        "Sourcing Strategies": ["procurement agri", "origin sourcing"],
        "Farm Economics": ["agricultural economics", "crop economics"],
        "Dealer Network": ["distributor management", "channel development rural"],
        "Rural Trade Marketing": ["rural distribution", "village marketing"],
        "Food Labeling": ["nutritional labeling", "regulatory labeling"],
        "FSSAI": ["food safety standards authority", "Indian food regulation"],
        "FDA Food": ["FDA food safety", "US food regulation"],
        "HACCP": ["hazard analysis critical control", "food safety system"],
        "ISO 22000": ["food safety management system", "FSMS"],
        "Value Chain Analysis": ["agricultural value chain", "farm to fork"],
    },

    # Nonprofit/Cultural Skills
    "nonprofit": {
        "Donor Management": ["donor relations", "donor stewardship", "major gifts"],
        "Fundraising Campaigns": ["capital campaigns", "annual fund"],
        "Grant Writing": ["grant applications", "proposal writing"],
        "Volunteer Coordination": ["volunteer management", "volunteer programs"],
        "Financial Stewardship": ["nonprofit finance", "fund accounting"],
        "Charity Compliance": ["charity law", "nonprofit regulation"],
        "Heritage Interpretation": ["cultural interpretation", "visitor interpretation"],
        "Conservation": ["preservation", "heritage conservation"],
        "CFRE": ["certified fund raising executive", "fundraising certification"],
    }
}


def update_industries_json():
    """Add new industries to industries.json"""
    filepath = ONTOLOGY_DIR / "industries.json"

    with open(filepath, 'r') as f:
        data = json.load(f)

    # industries.json uses "industries" dict, not "major_categories"
    if "industries" not in data:
        data["industries"] = {}

    added = 0
    for ind_key, ind_data in INDUSTRY_ADDITIONS.items():
        # Check if industry already exists
        if ind_key not in data["industries"]:
            new_industry = {
                "canonical_name": ind_data["canonical_name"],
                "description": f"{ind_data['canonical_name']} sector",
                "naics_codes": [ind_data["gics_code"]] if ind_data["gics_code"] != "NA" else [],
                "nace_codes": [],
                "synonyms": ind_data["synonyms"],
                "subcategories": {}
            }

            for subcat_key, subcat_data in ind_data.get("subcategories", {}).items():
                new_industry["subcategories"][subcat_key] = {
                    "canonical_name": subcat_data["name"],
                    "description": subcat_data["name"],
                    "naics_codes": [],
                    "synonyms": subcat_data["synonyms"],
                    "confidence": 0.9
                }

            data["industries"][ind_key] = new_industry
            added += 1
            print(f"  Added industry: {ind_data['canonical_name']}")

    # Update metadata
    data["schema_metadata"]["last_updated"] = datetime.now().isoformat()

    with open(filepath, 'w') as f:
        json.dump(data, f, indent=2)

    print(f"\nTotal industries added: {added}")
    return added


def update_skills_json():
    """Add new skills to skills.json"""
    filepath = ONTOLOGY_DIR / "skills.json"

    with open(filepath, 'r') as f:
        data = json.load(f)

    if "skills" not in data:
        data["skills"] = {}
    if "categories" not in data:
        data["categories"] = {}

    flat_skills = data["skills"]
    categories = data["categories"]
    added = 0

    for category_name, skills in SKILL_ADDITIONS.items():
        # Ensure category metadata exists
        if category_name not in categories:
            categories[category_name] = {
                "canonical_name": category_name.replace("_", " ").title(),
                "subcategories": {}
            }

        subcat_key = f"{category_name}_skills"
        if subcat_key not in categories[category_name].get("subcategories", {}):
            if "subcategories" not in categories[category_name]:
                categories[category_name]["subcategories"] = {}
            categories[category_name]["subcategories"][subcat_key] = {
                "canonical_name": f"{category_name.replace('_', ' ').title()} Skills"
            }

        existing_names = {
            s.get("name", "").lower() for s in flat_skills.values()
            if s.get("category") == category_name and s.get("subcategory") == subcat_key
        }

        for skill_name, synonyms in skills.items():
            if skill_name.lower() not in existing_names:
                sid = f"SK_{skill_name.upper().replace(' ', '_').replace('-', '_')[:15]}"
                flat_skills[sid] = {
                    "id": sid,
                    "name": skill_name,
                    "synonyms": synonyms,
                    "related_skills": [],
                    "category": category_name,
                    "subcategory": subcat_key,
                }
                added += 1

    data["schema_metadata"]["last_updated"] = datetime.now().isoformat()

    with open(filepath, 'w') as f:
        json.dump(data, f, indent=2)

    print(f"\nTotal skills added: {added}")
    return added


def update_professions_json():
    """Add new professions to professions.json"""
    filepath = ONTOLOGY_DIR / "professions.json"

    with open(filepath, 'r') as f:
        data = json.load(f)

    # professions.json uses "professions" dict with category keys
    if "professions" not in data:
        data["professions"] = {}

    # Find professionals category or use managers (which has most industry-specific roles)
    # Actually, better to add to a new specialized_professionals category
    if "specialized_professionals" not in data["professions"]:
        data["professions"]["specialized_professionals"] = {
            "canonical_name": "Specialized Industry Professionals",
            "description": "Professionals in specialized industry verticals including energy, mining, aviation, maritime, sports, entertainment, fashion, hospitality, telecom, and agribusiness",
            "isco_major_group": "2",
            "synonyms": ["specialized", "industry professionals", "niche professionals"],
            "subcategories": {}
        }

    prof_category = data["professions"]["specialized_professionals"]

    # Create subcategory for each industry vertical
    industry_categories = {
        "energy_oil_gas": "Energy, Oil & Gas Professionals",
        "mining_metals": "Mining & Metals Professionals",
        "aviation": "Aviation Professionals",
        "maritime": "Maritime & Shipping Professionals",
        "sports": "Sports Business Professionals",
        "entertainment": "Entertainment & Media Professionals",
        "fashion_luxury": "Fashion & Luxury Professionals",
        "hospitality": "Hospitality & Tourism Professionals",
        "wealth_management": "Wealth Management Professionals",
        "telecom": "Telecom & Connectivity Professionals",
        "agribusiness": "Agribusiness & Food Professionals",
        "nonprofit": "Nonprofit & Cultural Professionals"
    }

    for subcat_key, subcat_name in industry_categories.items():
        if subcat_key not in prof_category.get("subcategories", {}):
            if "subcategories" not in prof_category:
                prof_category["subcategories"] = {}
            prof_category["subcategories"][subcat_key] = {
                "canonical_name": subcat_name,
                "description": f"{subcat_name} roles",
                "isco_minor_group": "21",
                "synonyms": [subcat_key.replace("_", " ")],
                "confidence": 0.9
            }

    # Add profession names as synonyms to appropriate subcategories
    added = 0
    for prof_name, prof_data in PROFESSION_DEFINITIONS.items():
        # Determine which subcategory based on category
        category_map = {
            "energy_commercial": "energy_oil_gas",
            "trading": "energy_oil_gas",
            "operations": "energy_oil_gas",
            "safety": "energy_oil_gas",
            "regulatory": "energy_oil_gas",
            "sustainability": "energy_oil_gas",
            "mining_planning": "mining_metals",
            "investment_analysis": "mining_metals",
            "stakeholder_management": "mining_metals",
            "airline_operations": "aviation",
            "revenue_management": "aviation",
            "airport_management": "aviation",
            "cargo": "aviation",
            "ship_management": "maritime",
            "shipbroking": "maritime",
            "port_operations": "maritime",
            "maritime_legal": "maritime",
            "sports_marketing": "sports",
            "event_management": "sports",
            "talent_management": "entertainment",
            "sports_management": "sports",
            "media_rights": "entertainment",
            "production": "entertainment",
            "content_strategy": "entertainment",
            "distribution": "entertainment",
            "brand_management": "fashion_luxury",
            "buying": "fashion_luxury",
            "merchandising": "fashion_luxury",
            "client_relations": "fashion_luxury",
            "licensing": "fashion_luxury",
            "hotel_management": "hospitality",
            "events": "hospitality",
            "travel_products": "hospitality",
            "tourism_marketing": "hospitality",
            "wealth_management": "wealth_management",
            "private_banking": "wealth_management",
            "product_management": "wealth_management",
            "branch_banking": "wealth_management",
            "financial_advisory": "wealth_management",
            "telecom_product": "telecom",
            "pricing": "telecom",
            "wholesale": "telecom",
            "customer_management": "telecom",
            "agri_inputs": "agribusiness",
            "strategy": "agribusiness",
            "quality": "agribusiness",
            "marketing": "agribusiness",
            "nonprofit_admin": "nonprofit",
            "cultural_management": "nonprofit",
            "fundraising": "nonprofit"
        }

        subcat_key = category_map.get(prof_data["category"], "energy_oil_gas")

        # Add profession name as synonym to subcategory
        subcat = prof_category["subcategories"].get(subcat_key, {})
        if "synonyms" not in subcat:
            subcat["synonyms"] = []

        if prof_name.lower() not in [s.lower() for s in subcat.get("synonyms", [])]:
            subcat["synonyms"].append(prof_name.lower())
            subcat["synonyms"].append(prof_data["key"].replace("_", " "))
            added += 1
            print(f"  Added profession: {prof_name} → {subcat_key}")

    # Update metadata
    data["schema_metadata"]["last_updated"] = datetime.now().isoformat()

    with open(filepath, 'w') as f:
        json.dump(data, f, indent=2)

    print(f"\nTotal professions added: {added}")
    return added


def update_skill_profession_mappings():
    """Add profession-skill mappings"""
    filepath = ONTOLOGY_DIR / "skill_profession_mappings.json"

    with open(filepath, 'r') as f:
        data = json.load(f)

    existing_keys = set(data.get("profession_skill_requirements", {}).keys())

    added = 0
    for prof_name, prof_data in PROFESSION_DEFINITIONS.items():
        prof_key = prof_data["key"]
        if prof_key not in existing_keys:
            required_skills = []
            preferred_skills = []

            for i, skill in enumerate(prof_data["skills"]):
                skill_entry = {
                    "skill_id": f"SK_{skill.upper().replace(' ', '_').replace('&', 'AND')[:12]}",
                    "skill_name": skill,
                    "min_proficiency": "intermediate" if i < 3 else "basic",
                    "importance": "critical" if i < 2 else "high" if i < 4 else "medium"
                }
                if i < 4:
                    required_skills.append(skill_entry)
                else:
                    preferred_skills.append(skill_entry)

            new_mapping = {
                "canonical_name": prof_name,
                "profession_id": prof_data["id"],
                "isco_code": prof_data["isco"],
                "career_levels": {
                    "IC1": {
                        "level_name": f"Junior {prof_name}",
                        "required_skills": required_skills[:2],
                        "preferred_skills": required_skills[2:4]
                    },
                    "IC2": {
                        "level_name": prof_name,
                        "required_skills": required_skills,
                        "preferred_skills": preferred_skills
                    },
                    "IC3": {
                        "level_name": f"Senior {prof_name}",
                        "required_skills": required_skills + preferred_skills[:1],
                        "preferred_skills": preferred_skills[1:]
                    }
                }
            }

            data["profession_skill_requirements"][prof_key] = new_mapping
            added += 1

    data["schema_metadata"]["last_updated"] = datetime.now().isoformat()

    with open(filepath, 'w') as f:
        json.dump(data, f, indent=2)

    print(f"\nTotal skill-profession mappings added: {added}")
    return added


def update_profession_to_industries():
    """Add profession-to-industry mappings"""
    filepath = ONTOLOGY_DIR / "profession_to_industries.json"

    with open(filepath, 'r') as f:
        data = json.load(f)

    existing_keys = set(data.get("mappings", {}).keys())

    added = 0
    for prof_name, prof_data in PROFESSION_DEFINITIONS.items():
        prof_key = prof_data["key"]
        if prof_key not in existing_keys:
            primary = []
            secondary = []

            for i, ind in enumerate(prof_data["industries"]):
                ind_name = INDUSTRY_ADDITIONS.get(ind, {}).get("canonical_name", ind.replace("_", " ").title())
                ind_entry = {
                    "industry": ind_name,
                    "employment_share": round(0.3 - (i * 0.1), 2) if i < 3 else 0.1,
                    "confidence": round(0.95 - (i * 0.05), 2),
                    "role_type": prof_data["category"],
                    "description": f"{prof_name} roles in {ind_name} sector"
                }
                if i < 2:
                    primary.append(ind_entry)
                else:
                    secondary.append(ind_entry)

            data["mappings"][prof_key] = {
                "canonical_name": prof_name,
                "description": f"{prof_name} - {prof_data['category'].replace('_', ' ').title()} professional",
                "industry_distribution": {
                    "primary_industries": primary,
                    "secondary_industries": secondary
                },
                "confidence": 0.9
            }
            added += 1

    data["schema_metadata"]["last_updated"] = datetime.now().isoformat()

    with open(filepath, 'w') as f:
        json.dump(data, f, indent=2)

    print(f"\nTotal profession-to-industry mappings added: {added}")
    return added


def update_industry_to_professions():
    """Add industry-to-profession mappings"""
    filepath = ONTOLOGY_DIR / "industry_to_professions.json"

    with open(filepath, 'r') as f:
        data = json.load(f)

    added = 0
    for prof_name, prof_data in PROFESSION_DEFINITIONS.items():
        for industry in prof_data["industries"]:
            # Ensure industry exists in mappings
            if industry not in data.get("mappings", {}):
                ind_name = INDUSTRY_ADDITIONS.get(industry, {}).get("canonical_name", industry.replace("_", " ").title())
                data["mappings"][industry] = {
                    "canonical_name": ind_name,
                    "description": f"{ind_name} industry sector",
                    "profession_opportunities": {}
                }

            category = prof_data["category"]

            # Ensure category exists
            if category not in data["mappings"][industry]["profession_opportunities"]:
                data["mappings"][industry]["profession_opportunities"][category] = {
                    "category_name": category.replace("_", " ").title(),
                    "professions": []
                }

            # Check if profession already exists
            existing_profs = {p.get("profession", "").lower() for p in data["mappings"][industry]["profession_opportunities"][category]["professions"]}

            if prof_name.lower() not in existing_profs:
                data["mappings"][industry]["profession_opportunities"][category]["professions"].append({
                    "profession": prof_name,
                    "demand_level": prof_data["demand"],
                    "growth_trend": prof_data["growth"],
                    "salary_range": prof_data["salary"],
                    "employment_share": 0.03,
                    "entry_paths": ["Bachelor's Degree", "Industry Experience"],
                    "description": f"{prof_name} in {INDUSTRY_ADDITIONS.get(industry, {}).get('canonical_name', industry)} sector"
                })
                added += 1

    data["schema_metadata"]["last_updated"] = datetime.now().isoformat()

    with open(filepath, 'w') as f:
        json.dump(data, f, indent=2)

    print(f"\nTotal industry-to-profession mappings added: {added}")
    return added


def main():
    print("="*70)
    print("ADDING 12 SPECIALIZED INDUSTRY VERTICALS TO ONTOLOGY")
    print("="*70)

    print("\n1. Updating industries.json...")
    update_industries_json()

    print("\n2. Updating skills.json...")
    update_skills_json()

    print("\n3. Updating professions.json...")
    update_professions_json()

    print("\n4. Updating skill_profession_mappings.json...")
    update_skill_profession_mappings()

    print("\n5. Updating profession_to_industries.json...")
    update_profession_to_industries()

    print("\n6. Updating industry_to_professions.json...")
    update_industry_to_professions()

    print("\n" + "="*70)
    print("SPECIALIZED INDUSTRY UPDATE COMPLETE")
    print("="*70)
    print("\nIndustries added:")
    for ind_key, ind_data in INDUSTRY_ADDITIONS.items():
        print(f"  - {ind_data['canonical_name']}")
    print(f"\nProfessions added: {len(PROFESSION_DEFINITIONS)}")
    print(f"Skill categories added: {len(SKILL_ADDITIONS)}")


if __name__ == "__main__":
    main()
