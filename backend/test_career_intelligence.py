#!/usr/bin/env python3
"""
Quick smoke test for Career Intelligence Service
"""

import sys
import logging

# Set up logging
logging.basicConfig(level=logging.INFO, format='%(message)s')
logger = logging.getLogger(__name__)

def test_career_intelligence():
    """Test that career intelligence service works"""

    logger.info("=" * 80)
    logger.info("CAREER INTELLIGENCE SERVICE - SMOKE TEST")
    logger.info("=" * 80)

    # Initialize ontology cache first
    try:
        from core.ontology_cache import init_ontology_cache
        logger.info("🔧 Initializing ontology cache...")
        stats = init_ontology_cache()
        logger.info(f"✅ Ontology cache initialized successfully")
    except Exception as e:
        logger.warning(f"⚠️ Ontology cache initialization warning: {e}")
        # Continue anyway - may work in server context

    try:
        from services.career_intelligence_service import compute_full_intelligence
        logger.info("✅ Service import successful")
    except ImportError as e:
        logger.error(f"❌ Import failed: {e}")
        return False

    # Test data
    user_profile = {
        "current_role": "Product Owner",
        "current_industry": "Banking",
        "skills": ["Agile", "Scrum", "Stakeholder Management", "Jira"],
        "years_experience": 5
    }

    company = {
        "name": "ING",
        "industry": "Banking & Financial Services"
    }

    logger.info(f"\n📊 Test Data:")
    logger.info(f"   User: {user_profile['current_role']} with {user_profile['years_experience']} years exp")
    logger.info(f"   Skills: {', '.join(user_profile['skills'])}")
    logger.info(f"   Company: {company['name']} - {company['industry']}")

    try:
        logger.info("\n🔄 Computing career intelligence...")
        result = compute_full_intelligence(user_profile, company, "Product Manager")

        logger.info("\n✅ Computation successful!")
        logger.info(f"\n📈 Results:")
        logger.info(f"   Overall Match Score: {result['overall_match_score']:.2f}")

        skill_gap = result.get('skill_gap', {})
        logger.info(f"\n   🎯 Skill Gap:")
        logger.info(f"      Match: {skill_gap.get('skill_match_percentage', 0)*100:.0f}%")
        logger.info(f"      Has skills: {len(skill_gap.get('has_skills', []))} skills")
        logger.info(f"      Missing required: {len(skill_gap.get('missing_required', []))} skills")
        logger.info(f"      Recommendation: {skill_gap.get('recommendation', 'N/A')}")

        career_path = result.get('career_path', {})
        logger.info(f"\n   📍 Career Path:")
        logger.info(f"      Current: {career_path.get('current_level')} - {career_path.get('current_level_name')}")
        logger.info(f"      Next: {career_path.get('next_level')} - {career_path.get('next_level_name')}")
        logger.info(f"      Timeline: {career_path.get('years_to_next_level')}")

        industry_fit = result.get('industry_fit', {})
        logger.info(f"\n   🏢 Industry Fit:")
        logger.info(f"      Category: {industry_fit.get('fit_category')}")
        logger.info(f"      Score: {industry_fit.get('fit_score', 0):.2f}")
        logger.info(f"      Explanation: {industry_fit.get('explanation', 'N/A')}")

        key_insights = result.get('key_insights', [])
        logger.info(f"\n   💡 Key Insights:")
        for i, insight in enumerate(key_insights, 1):
            logger.info(f"      {i}. {insight}")

        logger.info("\n" + "=" * 80)
        logger.info("✅ ALL TESTS PASSED")
        logger.info("=" * 80)
        return True

    except Exception as e:
        logger.error(f"\n❌ Computation failed: {e}")
        import traceback
        traceback.print_exc()
        logger.info("\n" + "=" * 80)
        logger.info("❌ TEST FAILED")
        logger.info("=" * 80)
        return False


if __name__ == "__main__":
    success = test_career_intelligence()
    sys.exit(0 if success else 1)
