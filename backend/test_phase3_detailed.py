#!/usr/bin/env python3
"""
Detailed testing for Phase 3: Career Intelligence Service
Tests edge cases and shows actual output structure
"""

import sys
import json
import logging

# Set up logging
logging.basicConfig(level=logging.INFO, format='%(message)s')
logger = logging.getLogger(__name__)

def test_normal_case():
    """Test with typical user profile"""
    logger.info("=" * 80)
    logger.info("TEST 1: NORMAL CASE - Product Owner at Banking")
    logger.info("=" * 80)

    from services.career_intelligence_service import compute_full_intelligence

    profile = {
        "current_role": "Product Owner",
        "current_industry": "Banking",
        "skills": ["Agile", "Scrum", "Stakeholder Management", "Jira"],
        "years_experience": 5
    }
    company = {
        "name": "Adyen",
        "industry": "Financial Technology"
    }

    result = compute_full_intelligence(profile, company, "Product Manager")

    logger.info(f"\n📊 Input:")
    logger.info(f"   Profile: {profile['current_role']}, {profile['years_experience']} years")
    logger.info(f"   Company: {company['name']} - {company['industry']}")
    logger.info(f"   Target Role: Product Manager")

    logger.info(f"\n📈 Output Structure:")
    logger.info(json.dumps(result, indent=2))

    return result


def test_empty_profile():
    """Test with empty profile"""
    logger.info("\n" + "=" * 80)
    logger.info("TEST 2: EDGE CASE - Empty Profile")
    logger.info("=" * 80)

    from services.career_intelligence_service import compute_full_intelligence

    profile = {}
    company = {"name": "TechCo", "industry": "Technology"}

    result = compute_full_intelligence(profile, company)

    logger.info(f"\n📊 Input:")
    logger.info(f"   Profile: (empty)")
    logger.info(f"   Company: {company['name']} - {company['industry']}")

    logger.info(f"\n📈 Output:")
    logger.info(f"   Overall Score: {result.get('overall_match_score', 'N/A')}")
    logger.info(f"   Skill Match: {result.get('skill_gap', {}).get('skill_match_percentage', 'N/A')}")
    logger.info(f"   Industry Fit: {result.get('industry_fit', {}).get('fit_score', 'N/A')}")
    logger.info(f"   Key Insights: {len(result.get('key_insights', []))} insights")

    return result


def test_unknown_role():
    """Test with unknown/invalid role"""
    logger.info("\n" + "=" * 80)
    logger.info("TEST 3: EDGE CASE - Unknown Role")
    logger.info("=" * 80)

    from services.career_intelligence_service import compute_full_intelligence

    profile = {
        "current_role": "Quantum Blockchain Ninja",  # Fake role
        "skills": ["Python", "Leadership"],
        "years_experience": 3
    }
    company = {"name": "StartupXYZ", "industry": "Technology"}

    result = compute_full_intelligence(profile, company, "Chief Innovation Officer")

    logger.info(f"\n📊 Input:")
    logger.info(f"   Profile: {profile['current_role']} (unknown role)")
    logger.info(f"   Company: {company['name']} - {company['industry']}")
    logger.info(f"   Target Role: Chief Innovation Officer")

    logger.info(f"\n📈 Output:")
    logger.info(f"   Overall Score: {result.get('overall_match_score', 'N/A')}")
    logger.info(f"   Career Path Current: {result.get('career_path', {}).get('current_level', 'N/A')}")
    logger.info(f"   Industry Fit: {result.get('industry_fit', {}).get('fit_category', 'N/A')}")
    logger.info(f"   Graceful degradation: {result.get('overall_match_score', 0) == 0.5}")

    return result


def test_software_engineer():
    """Test with Software Engineer profile"""
    logger.info("\n" + "=" * 80)
    logger.info("TEST 4: SOFTWARE ENGINEER - Amsterdam Tech")
    logger.info("=" * 80)

    from services.career_intelligence_service import compute_full_intelligence

    profile = {
        "current_role": "Software Engineer",
        "current_industry": "Technology",
        "skills": ["Python", "JavaScript", "React", "Node.js", "Docker", "Kubernetes"],
        "years_experience": 4
    }
    company = {
        "name": "Booking.com",
        "industry": "Travel & Tourism Technology"
    }

    result = compute_full_intelligence(profile, company, "Senior Software Engineer")

    logger.info(f"\n📊 Input:")
    logger.info(f"   Profile: {profile['current_role']}, {profile['years_experience']} years")
    logger.info(f"   Skills: {', '.join(profile['skills'])}")
    logger.info(f"   Company: {company['name']} - {company['industry']}")

    logger.info(f"\n📈 Results:")
    logger.info(f"   Overall Score: {result.get('overall_match_score', 0):.2f}")
    logger.info(f"   Skill Match: {result.get('skill_gap', {}).get('skill_match_percentage', 0)*100:.0f}%")
    logger.info(f"   Career Path: {result.get('career_path', {}).get('current_level')} → {result.get('career_path', {}).get('next_level')}")
    logger.info(f"   Industry Fit: {result.get('industry_fit', {}).get('fit_category')} ({result.get('industry_fit', {}).get('fit_score', 0):.2f})")

    skill_gap = result.get('skill_gap', {})
    logger.info(f"\n   🎯 Skill Details:")
    logger.info(f"      Has: {len(skill_gap.get('has_skills', []))} skills")
    logger.info(f"      Missing Required: {skill_gap.get('missing_required', [])[:3]}...")
    logger.info(f"      Priority to Learn: {skill_gap.get('priority_skills_to_learn', [])[:3]}")

    logger.info(f"\n   💡 Key Insights:")
    for i, insight in enumerate(result.get('key_insights', []), 1):
        logger.info(f"      {i}. {insight}")

    return result


def test_data_scientist():
    """Test with Data Scientist profile"""
    logger.info("\n" + "=" * 80)
    logger.info("TEST 5: DATA SCIENTIST - AI/ML Company")
    logger.info("=" * 80)

    from services.career_intelligence_service import compute_full_intelligence

    profile = {
        "current_role": "Data Scientist",
        "current_industry": "Technology",
        "skills": ["Python", "Machine Learning", "Statistics", "SQL", "TensorFlow"],
        "years_experience": 6
    }
    company = {
        "name": "DeepMind",
        "industry": "Artificial Intelligence"
    }

    result = compute_full_intelligence(profile, company, "Senior Data Scientist")

    logger.info(f"\n📊 Input:")
    logger.info(f"   Profile: {profile['current_role']}, {profile['years_experience']} years")
    logger.info(f"   Company: {company['name']} - {company['industry']}")

    logger.info(f"\n📈 Results:")
    logger.info(f"   Overall Score: {result.get('overall_match_score', 0):.2f}")
    logger.info(f"   Recommendation: {result.get('skill_gap', {}).get('recommendation', 'N/A')}")

    return result


if __name__ == "__main__":
    # Initialize ontology cache first
    try:
        from core.ontology_cache import init_ontology_cache
        logger.info("🔧 Initializing ontology cache...")
        init_ontology_cache()
        logger.info("✅ Ontology cache ready\n")
    except Exception as e:
        logger.error(f"❌ Failed to initialize ontology cache: {e}")
        sys.exit(1)

    try:
        # Run all tests
        test_normal_case()
        test_empty_profile()
        test_unknown_role()
        test_software_engineer()
        test_data_scientist()

        logger.info("\n" + "=" * 80)
        logger.info("✅ ALL DETAILED TESTS COMPLETED")
        logger.info("=" * 80)
        sys.exit(0)

    except Exception as e:
        logger.error(f"\n❌ Test failed: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
