"""
Unit tests for Career Intelligence Service (Phase 3)
Tests skill gap analysis, career path projection, and industry fit scoring
"""

import pytest
from unittest.mock import Mock, patch
from services.career_intelligence_service import (
    compute_skill_gap,
    compute_career_path,
    compute_industry_fit,
    compute_full_intelligence
)


@pytest.fixture(autouse=True)
def mock_ontology_cache():
    """Mock the ontology cache for all tests"""
    with patch('services.career_intelligence_service.get_ontology_cache') as mock:
        cache = Mock()

        # Mock skill-profession mappings
        cache.get_profession_skills.return_value = {
            'required': ['Product Discovery', 'User Research', 'Roadmapping', 'Product Strategy', 'Prioritization Frameworks', 'Stakeholder Management', 'Data Analysis'],
            'preferred': ['A/B Testing', 'UX Design', 'SQL']
        }

        # Mock career levels
        cache.career_levels = {
            'ic': [
                {'level': 'IC1', 'title': 'Entry Level', 'typical_duration': '1-2 years'},
                {'level': 'IC2', 'title': 'Mid Level', 'typical_duration': '2-4 years'},
                {'level': 'IC3', 'title': 'Senior Professional', 'typical_duration': '3-5 years'},
                {'level': 'IC4', 'title': 'Staff Level', 'typical_duration': '3-5 years'},
                {'level': 'IC5', 'title': 'Principal Level', 'typical_duration': '4-6 years'},
                {'level': 'IC6', 'title': 'Distinguished Level', 'typical_duration': 'Exceptional only'}
            ]
        }

        # Mock profession-industry mappings
        cache.get_profession_industries.return_value = {
            'primary_industries': ['Financial Technology', 'Banking'],
            'employment_distribution': {
                'Financial Technology': 0.35,
                'Banking': 0.25
            }
        }

        mock.return_value = cache
        yield mock


class TestComputeSkillGap:
    """Test compute_skill_gap function"""

    def test_perfect_match(self):
        """Test when user has all required skills"""
        user_skills = ['Product Discovery', 'User Research', 'Roadmapping', 'Product Strategy',
                       'Prioritization Frameworks', 'Stakeholder Management', 'Data Analysis']
        result = compute_skill_gap(user_skills, 'Product Manager')

        assert result['skill_match_percentage'] == 1.0
        assert len(result['missing_required']) == 0
        assert 'Excellent fit' in result['recommendation']

    def test_partial_match(self):
        """Test when user has some skills"""
        user_skills = ['Agile', 'Scrum', 'Stakeholder Management', 'Jira']
        result = compute_skill_gap(user_skills, 'Product Manager')

        assert 0 < result['skill_match_percentage'] < 1.0
        assert len(result['has_skills']) > 0
        assert len(result['missing_required']) > 0
        assert 'Growth opportunity' in result['recommendation']

    def test_no_matching_skills(self):
        """Test when user has no matching skills"""
        user_skills = ['Cooking', 'Dancing', 'Painting']
        result = compute_skill_gap(user_skills, 'Product Manager')

        assert result['skill_match_percentage'] < 0.3
        assert len(result['missing_required']) > 0
        assert 'Significant upskilling needed' in result['recommendation']

    def test_empty_user_skills(self):
        """Test graceful handling of empty skills list"""
        result = compute_skill_gap([], 'Product Manager')

        assert result['skill_match_percentage'] == 0.5
        assert 'limited' in result['recommendation'].lower()

    def test_unknown_role(self):
        """Test graceful degradation for unknown role"""
        result = compute_skill_gap(['Python', 'Leadership'], 'Quantum Blockchain Ninja')

        assert result['skill_match_percentage'] == 0.5
        assert result['missing_required'] == []


class TestComputeCareerPath:
    """Test compute_career_path function"""

    def test_junior_developer(self):
        """Test career path for junior developer"""
        result = compute_career_path('Junior Software Engineer', years_experience=1, target_track='ic')

        assert result['current_level'] == 'IC1'
        assert result['next_level'] == 'IC2'
        assert result['can_switch_to_management'] == True
        assert len(result['long_term_path']) > 0

    def test_senior_professional(self):
        """Test career path for senior professional"""
        result = compute_career_path('Senior Product Owner', years_experience=5, target_track='ic')

        assert result['current_level'] == 'IC3'
        assert result['next_level'] == 'IC4'
        assert 'Senior Professional' in result['current_level_name']
        assert 'Staff Level' in result['next_level_name']

    def test_staff_level(self):
        """Test career path for staff level"""
        result = compute_career_path('Staff Engineer', years_experience=8, target_track='ic')

        assert result['current_level'] == 'IC4'
        assert result['next_level'] == 'IC5'

    def test_unknown_role_inference(self):
        """Test career level inference for unknown role"""
        result = compute_career_path('Mystery Role', years_experience=4, target_track='ic')

        assert result['current_level'] == 'IC2'  # Should infer from years_experience
        assert result['next_level'] == 'IC3'

    def test_no_experience_provided(self):
        """Test when no experience is provided"""
        result = compute_career_path('Software Engineer', target_track='ic')

        assert result['current_level'] in ['IC1', 'IC2']  # Default inference


class TestComputeIndustryFit:
    """Test compute_industry_fit function"""

    def test_primary_industry_match(self):
        """Test when role perfectly matches industry"""
        result = compute_industry_fit('Product Manager', 'Financial Technology')

        assert result['fit_category'] == 'primary'
        assert result['fit_score'] >= 0.8
        assert result['confidence'] >= 0.8

    def test_unknown_role(self):
        """Test graceful degradation for unknown role"""
        result = compute_industry_fit('Quantum Ninja', 'Technology')

        assert result['fit_category'] == 'unknown'
        assert result['fit_score'] == 0.5
        assert 'limited data' in result['explanation'].lower()

    def test_empty_inputs(self):
        """Test graceful handling of empty inputs"""
        result = compute_industry_fit('', '')

        assert result['fit_category'] == 'unknown'
        assert result['fit_score'] == 0.5


class TestComputeFullIntelligence:
    """Test compute_full_intelligence main function"""

    def test_complete_profile(self):
        """Test with complete user profile"""
        profile = {
            'current_role': 'Product Owner',
            'current_industry': 'Banking',
            'skills': ['Agile', 'Scrum', 'Stakeholder Management', 'Jira'],
            'years_experience': 5
        }
        company = {
            'name': 'Adyen',
            'industry': 'Financial Technology'
        }

        result = compute_full_intelligence(profile, company, 'Product Manager')

        assert 'skill_gap' in result
        assert 'career_path' in result
        assert 'industry_fit' in result
        assert 'overall_match_score' in result
        assert 'key_insights' in result

        assert 0 <= result['overall_match_score'] <= 1.0
        assert len(result['key_insights']) >= 1

    def test_minimal_profile(self):
        """Test with minimal profile data"""
        profile = {'current_role': 'Engineer'}
        company = {'industry': 'Technology'}

        result = compute_full_intelligence(profile, company)

        assert result['overall_match_score'] >= 0
        assert len(result['key_insights']) >= 1

    def test_empty_profile(self):
        """Test graceful degradation with empty profile"""
        result = compute_full_intelligence({}, {'industry': 'Tech'})

        assert result['overall_match_score'] == 0.5
        assert result['skill_gap']['skill_match_percentage'] == 0.5
        assert result['industry_fit']['fit_score'] == 0.5

    def test_weighted_score_calculation(self):
        """Test that overall score is weighted average"""
        profile = {
            'current_role': 'Data Scientist',
            'skills': ['Python', 'Machine Learning'],
            'years_experience': 4
        }
        company = {'industry': 'Artificial Intelligence'}

        result = compute_full_intelligence(profile, company)

        skill_score = result['skill_gap']['skill_match_percentage']
        industry_score = result['industry_fit']['fit_score']
        overall_score = result['overall_match_score']

        # Check weighted average (50% skill, 50% industry)
        expected = (0.5 * skill_score) + (0.5 * industry_score)
        assert abs(overall_score - expected) < 0.01

    def test_key_insights_generation(self):
        """Test that key insights are relevant and actionable"""
        profile = {
            'current_role': 'Software Engineer',
            'skills': ['Python', 'JavaScript'],
            'years_experience': 3
        }
        company = {'industry': 'Technology'}

        result = compute_full_intelligence(profile, company, 'Senior Engineer')

        insights = result['key_insights']
        assert len(insights) >= 1
        assert len(insights) <= 3

        # Check insights contain actionable information
        insights_text = ' '.join(insights)
        assert any(keyword in insights_text.lower() for keyword in
                   ['skill', 'learn', 'develop', 'next', 'focus', 'step'])


class TestEdgeCases:
    """Test edge cases and error handling"""

    def test_none_values(self):
        """Test handling of None values"""
        result = compute_full_intelligence(None, None)
        assert result['overall_match_score'] == 0.5

    def test_malformed_profile(self):
        """Test handling of malformed profile data"""
        profile = {
            'current_role': 123,  # Should be string
            'skills': 'Python',  # Should be list
            'years_experience': 'five'  # Should be int
        }
        company = {'industry': 'Tech'}

        # Should not crash
        result = compute_full_intelligence(profile, company)
        assert 'overall_match_score' in result

    def test_special_characters(self):
        """Test handling of special characters in input"""
        profile = {
            'current_role': 'Product Manager @ Tech Co. (Senior)',
            'skills': ['C++', 'C#', '.NET']
        }
        company = {'industry': 'Software & IT Services'}

        result = compute_full_intelligence(profile, company)
        assert result['overall_match_score'] > 0


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
