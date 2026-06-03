"""
Unit tests for Career Intelligence Service (Phase 3)
Tests skill gap analysis, career path projection, and industry fit scoring
"""

import pytest
from unittest.mock import Mock, patch
from services.intelligence.career_intelligence_service import (
    compute_skill_gap,
    compute_career_path,
    compute_industry_fit,
    compute_full_intelligence
)


@pytest.fixture(autouse=True)
def mock_ontology_cache():
    """Mock the ontology cache for all tests.

    Note: We patch _get_ontology (the wrapper function) rather than get_ontology_cache
    because get_ontology_cache is imported inside _get_ontology(), not at module level.

    The mock data structures must match what the service actually expects from the ontology.
    """
    cache = Mock()

    # Mock get_skill_profession_mappings() - matches service's expected structure
    # NOTE: canonical_name is required to prevent fuzzy matching bugs (empty string matches all)
    cache.get_skill_profession_mappings.return_value = {
        'mappings': {
            'product_manager': {
                'canonical_name': 'Product Manager',  # Required for fuzzy matching
                'career_levels': {
                    'IC2': {
                        'required_skills': [
                            {'to_name': 'Product Discovery', 'to_key': 'product_discovery'},
                            {'to_name': 'User Research', 'to_key': 'user_research'},
                            {'to_name': 'Roadmapping', 'to_key': 'roadmapping'},
                            {'to_name': 'Product Strategy', 'to_key': 'product_strategy'},
                            {'to_name': 'Prioritization Frameworks', 'to_key': 'prioritization_frameworks'},
                            {'to_name': 'Stakeholder Management', 'to_key': 'stakeholder_management'},
                            {'to_name': 'Data Analysis', 'to_key': 'data_analysis'}
                        ],
                        'preferred_skills': [
                            {'to_name': 'A/B Testing', 'to_key': 'a_b_testing'},
                            {'to_name': 'UX Design', 'to_key': 'ux_design'},
                            {'to_name': 'SQL', 'to_key': 'sql'}
                        ]
                    }
                }
            }
        }
    }

    # Mock get_career_levels() - matches service's expected structure
    cache.get_career_levels.return_value = {
        'career_tracks': {
            'individual_contributor': {
                'levels': {
                    'IC1': {
                        'canonical_name': 'Entry Level',
                        'progression_requirements': {'typical_duration': '1-2 years', 'criteria': []}
                    },
                    'IC2': {
                        'canonical_name': 'Mid Level',
                        'progression_requirements': {'typical_duration': '2-4 years', 'criteria': []}
                    },
                    'IC3': {
                        'canonical_name': 'Senior Professional',
                        'progression_requirements': {'typical_duration': '3-5 years', 'criteria': []}
                    },
                    'IC4': {
                        'canonical_name': 'Staff Level',
                        'progression_requirements': {'typical_duration': '3-5 years', 'criteria': []}
                    },
                    'IC5': {
                        'canonical_name': 'Principal Level',
                        'progression_requirements': {'typical_duration': '4-6 years', 'criteria': []}
                    },
                    'IC6': {
                        'canonical_name': 'Distinguished Level',
                        'progression_requirements': {'typical_duration': 'Exceptional only', 'criteria': []}
                    }
                }
            },
            'management': {
                'levels': {
                    'M1': {'canonical_name': 'Team Lead', 'progression_requirements': {}},
                    'M2': {'canonical_name': 'Manager', 'progression_requirements': {}},
                    'M3': {'canonical_name': 'Senior Manager', 'progression_requirements': {}},
                    'M4': {'canonical_name': 'Director', 'progression_requirements': {}},
                    'M5': {'canonical_name': 'VP', 'progression_requirements': {}},
                    'M6': {'canonical_name': 'C-Level', 'progression_requirements': {}}
                }
            }
        }
    }

    # Mock get_profession_to_industry_mappings() - matches service's expected structure
    cache.get_profession_to_industry_mappings.return_value = {
        'mappings': {
            'product_manager': {
                'canonical_name': 'Product Manager',
                'industry_distribution': {
                    'primary_industries': [
                        {'industry': 'Financial Technology', 'employment_share': 0.35, 'confidence': 0.9},
                        {'industry': 'Banking', 'employment_share': 0.25, 'confidence': 0.85}
                    ],
                    'secondary_industries': [
                        {'industry': 'Technology', 'employment_share': 0.15, 'confidence': 0.8}
                    ]
                }
            }
        }
    }

    with patch('services.intelligence.career_intelligence_service._get_ontology', return_value=cache):
        yield cache


class TestComputeSkillGap:
    """Test compute_skill_gap function"""

    def test_perfect_match(self):
        """Test when user has all required skills"""
        user_skills = ['Product Discovery', 'User Research', 'Roadmapping', 'Product Strategy',
                       'Prioritization Frameworks', 'Stakeholder Management', 'Data Analysis']
        result = compute_skill_gap(user_skills, 'Product Manager')

        assert result['skill_match_percentage'] == 1.0
        assert len(result['missing_required']) == 0
        assert 'Excellent skill match' in result['recommendation']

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
        # Service returns "Growth opportunity" for low match scores
        assert 'Growth opportunity' in result['recommendation']

    def test_empty_user_skills(self):
        """Test graceful handling of empty skills list"""
        result = compute_skill_gap([], 'Product Manager')

        # With valid role but no user skills, match is 0.0
        assert result['skill_match_percentage'] == 0.0
        # Service returns growth-focused message
        assert 'Growth opportunity' in result['recommendation']

    def test_unknown_role(self):
        """Test graceful degradation for unknown role"""
        result = compute_skill_gap(['Python', 'Leadership'], 'Quantum Blockchain Ninja')

        # Unknown role returns default response with 0.5 (neutral)
        assert result['skill_match_percentage'] == 0.5
        assert result['missing_required'] == []
        assert 'role not found' in result['recommendation'].lower()


class TestComputeCareerPath:
    """Test compute_career_path function"""

    def test_junior_developer(self):
        """Test career path for junior developer"""
        result = compute_career_path('Junior Software Engineer', years_experience=1, target_track='ic')

        assert result['current_level'] == 'IC1'
        assert result['next_level'] == 'IC2'
        # IC1 level (level_num=1) cannot switch to management (requires IC3+)
        assert result['can_switch_to_management'] == False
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
        """Test handling of empty/None values - use empty dicts instead of None
        since the service expects dict-like objects for profile/company.
        """
        result = compute_full_intelligence({}, {})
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
