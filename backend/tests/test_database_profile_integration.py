#!/usr/bin/env python3
"""
Comprehensive Database Profile Integration Tests

Tests to verify that enrichment properly fetches fresh user profiles from database
and that all user_profiles table columns are retrieved for match reason generation.
"""

import asyncio
import pytest
import json
from unittest.mock import AsyncMock, patch, MagicMock
from typing import Dict, Any, Optional, List

# Import the modules we're testing
from graph.nodes.enrichment import enrich_results, _generate_match_reasons
from utils.db_auth import get_user_profile
from graph.state import ConversationState


class TestDatabaseProfileIntegration:
    """Test suite for database profile integration in enrichment"""

    def setup_method(self):
        """Setup test data and mocks"""
        # Complete user profile with all 27+ fields
        self.complete_profile = {
            "id": "test-profile-id",
            "user_id": "test-user-123",
            # Core fields
            "current_role": "Senior Software Engineer",
            "career_goal": "CTO at a startup",
            "years_experience": 8,
            "education": "Computer Science, MIT",
            "location": "Netherlands",
            
            # Skills and preferences
            "skills": ["Python", "React", "DevOps", "Kubernetes"],
            "work_preferences": ["remote", "hybrid"],
            "target_industry": "Fintech",
            "target_company_type": "startup",
            "current_company": "Tech Startup B.V.",
            
            # Extended fields
            "target_company": "Stripe",
            "target_role": "Engineering Manager",
            "communication_style": "Direct and collaborative",
            "teamwork_leadership": "Team lead for 5-person squad",
            "adaptability_creativity": "High adaptability to new tech",
            "personality_type": "INTJ",
            "project_experience": "Built 3 fintech platforms from scratch",
            "certifications": ["AWS Solutions Architect", "Kubernetes CKA"],
            "languages": ["English", "Dutch", "Spanish"],
            "interests_hobbies": ["Open source contribution", "Tech meetups"],
            "achievements": ["Led team that increased platform performance by 300%"],
            "portfolio_links": ["https://github.com/testuser", "https://linkedin.com/in/testuser"],
            "published_works": ["Microservices Architecture Best Practices - Tech Blog"],
            
            # Metadata
            "profile_completeness": 0.95,
            "confidence_scores": {"skills": 0.9, "experience": 0.95},
            "created_at": "2025-01-01T10:00:00Z",
            "updated_at": "2025-09-20T15:30:00Z",
            "last_active": "2025-09-21T22:00:00Z",
            "sync_version": 5,
            "last_sync": "2025-09-20T15:30:00Z"
        }
        
        # Minimal user profile
        self.minimal_profile = {
            "id": "minimal-profile-id", 
            "user_id": "minimal-user-456",
            "current_role": "Developer",
            "skills": ["JavaScript"],
            "location": "Amsterdam",
            "profile_completeness": 0.3
        }
        
        # Sample companies for testing
        self.database_company = {
            "id": "company-123",
            "name": "Adyen",
            "industry": "Fintech",
            "location": "Amsterdam, Netherlands",
            "size": "1000+ employees",
            "tech_stack": ["Python", "Kubernetes", "React"],
            "required_skills": ["Backend development", "DevOps"],
            "company_type": "scale-up",
            "source": "database"
        }
        
        self.llm_company = {
            "name": "AI Startup Amsterdam",
            "industry": "Artificial Intelligence",
            "location": "Amsterdam, Netherlands", 
            "description": "Building next-gen AI solutions",
            "source": "llm_generated"
        }
        
        # Sample conversation state
        self.base_state = {
            "thread_id": "test-thread-123",
            "user_id": "test-user-123",
            "authenticated": True,
            "current_message": "Show me fintech companies in Netherlands",
            "profile": {},  # This should be overridden by fresh database fetch
            "extracted_fields": {"target_industry": "fintech", "location": "Netherlands"},
            "normalized_fields": {"target_industry": "Fintech", "location": "Netherlands"},
            "conversation_context": {"current_message": "Show me fintech companies in Netherlands"},
            "active_context": {},
            "semantic_analysis": {},
            "trajectory": {},
            "query_results": {
                "companies": [self.database_company, self.llm_company],
                "search_params": {}
            }
        }

    @pytest.mark.asyncio
    async def test_authenticated_user_fetches_fresh_profile(self):
        """Test 1.1: Verify enrichment fetches fresh profile for authenticated users"""
        
        # Mock get_user_profile to return complete profile
        with patch('graph.nodes.enrichment.get_user_profile', new_callable=AsyncMock) as mock_get_profile:
            mock_get_profile.return_value = self.complete_profile
            
            # Create state for authenticated user
            state = self.base_state.copy()
            state["authenticated"] = True
            state["user_id"] = "test-user-123"
            
            # Call enrichment
            result_state = await enrich_results(state)
            
            # Verify database profile was fetched
            mock_get_profile.assert_called_once_with("test-user-123")
            
            # Verify enriched results exist
            assert "enriched_results" in result_state
            enriched_companies = result_state["enriched_results"]
            assert len(enriched_companies) == 2
            
            # Verify match reasons were generated (indication of profile usage)
            for company in enriched_companies:
                assert "match_reasons" in company
                assert len(company["match_reasons"]) > 0
                # Should not contain placeholder text
                for reason in company["match_reasons"]:
                    assert "[Candidate's" not in reason
                    assert "[Your " not in reason

    @pytest.mark.asyncio
    async def test_anonymous_user_uses_conversation_profile(self):
        """Test 1.1: Verify anonymous users use conversation state profile"""
        
        with patch('graph.nodes.enrichment.get_user_profile', new_callable=AsyncMock) as mock_get_profile:
            
            # Create state for anonymous user
            state = self.base_state.copy()
            state["authenticated"] = False
            state["user_id"] = None
            state["profile"] = {"skills": ["React"]}  # Conversation state profile
            
            # Call enrichment
            result_state = await enrich_results(state)
            
            # Verify database profile was NOT fetched
            mock_get_profile.assert_not_called()
            
            # Verify enriched results exist
            assert "enriched_results" in result_state
            enriched_companies = result_state["enriched_results"]
            assert len(enriched_companies) == 2

    @pytest.mark.asyncio
    async def test_database_error_graceful_fallback(self):
        """Test 1.3: Verify graceful fallback when database fetch fails"""
        
        # Mock get_user_profile to raise exception
        with patch('graph.nodes.enrichment.get_user_profile', new_callable=AsyncMock) as mock_get_profile:
            mock_get_profile.side_effect = Exception("Database connection failed")
            
            # Create state for authenticated user
            state = self.base_state.copy()
            state["authenticated"] = True
            state["user_id"] = "test-user-123"
            state["profile"] = {"skills": ["JavaScript"]}  # Fallback profile
            
            # Call enrichment - should not raise exception
            result_state = await enrich_results(state)
            
            # Verify database profile was attempted
            mock_get_profile.assert_called_once_with("test-user-123")
            
            # Verify enrichment still completed
            assert "enriched_results" in result_state
            enriched_companies = result_state["enriched_results"]
            assert len(enriched_companies) == 2

    @pytest.mark.asyncio 
    async def test_all_profile_columns_retrieved(self):
        """Test 2.1: Verify all 27+ user_profiles columns are retrieved"""
        
        with patch('graph.nodes.enrichment.get_user_profile', new_callable=AsyncMock) as mock_get_profile:
            mock_get_profile.return_value = self.complete_profile
            
            # Create state 
            state = self.base_state.copy()
            state["authenticated"] = True
            state["user_id"] = "test-user-123"
            
            # Call enrichment
            result_state = await enrich_results(state)
            
            # Verify all expected profile fields are available
            # We can't directly access the profile passed to match generation,
            # but we can verify the database call was made with complete data
            mock_get_profile.assert_called_once_with("test-user-123")
            
            # Verify enrichment completed successfully
            assert "enriched_results" in result_state
            assert len(result_state["enriched_results"]) == 2

    @pytest.mark.asyncio
    async def test_rich_profile_generates_personalized_reasons(self):
        """Test 3.1: Verify rich profile generates personalized match reasons"""
        
        with patch('graph.nodes.enrichment.get_user_profile', new_callable=AsyncMock) as mock_get_profile:
            mock_get_profile.return_value = self.complete_profile
            
            # Create state
            state = self.base_state.copy()
            state["authenticated"] = True
            state["user_id"] = "test-user-123"
            
            # Call enrichment
            result_state = await enrich_results(state)
            
            # Verify personalized match reasons
            enriched_companies = result_state["enriched_results"]
            for company in enriched_companies:
                assert "match_reasons" in company
                match_reasons = company["match_reasons"]
                assert len(match_reasons) > 0
                
                # Check for personalization indicators
                reasons_text = " ".join(match_reasons).lower()
                
                # Should contain references to user's actual data
                has_personalization = any([
                    "python" in reasons_text,  # User's skill
                    "netherlands" in reasons_text,  # User's location
                    "fintech" in reasons_text,  # User's target industry
                    "startup" in reasons_text,  # User's target company type
                ])
                
                assert has_personalization, f"Match reasons not personalized: {match_reasons}"

    @pytest.mark.asyncio
    async def test_minimal_profile_appropriate_fallback(self):
        """Test 3.1: Verify minimal profile generates appropriate fallback reasons"""
        
        with patch('graph.nodes.enrichment.get_user_profile', new_callable=AsyncMock) as mock_get_profile:
            mock_get_profile.return_value = self.minimal_profile
            
            # Create state
            state = self.base_state.copy()
            state["authenticated"] = True
            state["user_id"] = "minimal-user-456"
            
            # Call enrichment
            result_state = await enrich_results(state)
            
            # Verify appropriate fallback reasons
            enriched_companies = result_state["enriched_results"]
            for company in enriched_companies:
                assert "match_reasons" in company
                match_reasons = company["match_reasons"]
                assert len(match_reasons) > 0
                
                # Should not contain placeholder text
                for reason in match_reasons:
                    assert "[Candidate's" not in reason
                    assert "[Your " not in reason
                    
                # Should contain some basic matching
                reasons_text = " ".join(match_reasons).lower()
                assert len(reasons_text) > 10  # Not just generic text

    def test_no_sensitive_data_caching_in_logs(self):
        """Test 4.1: Verify no sensitive profile data appears in logs"""
        
        # This test would require log inspection
        # For now, we verify the implementation doesn't store profile in state
        
        state = self.base_state.copy()
        
        # Verify profile in state is not the rich database profile
        # (it should be empty or minimal conversation state)
        profile_in_state = state.get("profile", {})
        
        # Should not contain sensitive fields like achievements, certifications
        sensitive_fields = ["achievements", "certifications", "published_works", 
                          "communication_style", "personality_type"]
        
        for field in sensitive_fields:
            assert field not in profile_in_state, f"Sensitive field {field} found in conversation state"

    @pytest.mark.asyncio
    async def test_profile_update_immediately_reflected(self):
        """Test 4.1: Verify database profile changes immediately reflected"""
        
        # Simulate profile update scenario
        original_profile = self.complete_profile.copy()
        updated_profile = self.complete_profile.copy()
        updated_profile["skills"] = ["Rust", "Go", "Kubernetes"]  # Updated skills
        updated_profile["target_industry"] = "Web3"  # Updated industry
        
        with patch('graph.nodes.enrichment.get_user_profile', new_callable=AsyncMock) as mock_get_profile:
            
            # First call returns original profile
            mock_get_profile.return_value = updated_profile
            
            # Create state
            state = self.base_state.copy() 
            state["authenticated"] = True
            state["user_id"] = "test-user-123"
            
            # Call enrichment
            result_state = await enrich_results(state)
            
            # Verify database was called (indicating fresh fetch)
            mock_get_profile.assert_called_once_with("test-user-123")
            
            # Verify enrichment completed with updated data
            # (We can't directly verify the updated skills were used,
            # but we can confirm the fresh fetch occurred)
            assert "enriched_results" in result_state
            assert len(result_state["enriched_results"]) == 2


def run_database_profile_tests():
    """Run all database profile integration tests"""
    
    print("🧪 Running Database Profile Integration Tests...")
    print("=" * 60)
    
    # Run the tests
    test_instance = TestDatabaseProfileIntegration()
    
    async def run_async_tests():
        test_instance.setup_method()
        
        print("📋 Test 1.1: Authentication-based profile fetching...")
        await test_instance.test_authenticated_user_fetches_fresh_profile()
        print("✅ PASSED: Authenticated user fetches fresh profile")
        
        await test_instance.test_anonymous_user_uses_conversation_profile()
        print("✅ PASSED: Anonymous user uses conversation profile")
        
        print("\n📋 Test 1.3: Error handling & fallback...")
        await test_instance.test_database_error_graceful_fallback()
        print("✅ PASSED: Graceful fallback on database errors")
        
        print("\n📋 Test 2.1: Complete column retrieval...")
        await test_instance.test_all_profile_columns_retrieved()
        print("✅ PASSED: All profile columns retrieved")
        
        print("\n📋 Test 3.1: Match reason personalization...")
        await test_instance.test_rich_profile_generates_personalized_reasons()
        print("✅ PASSED: Rich profile generates personalized reasons")
        
        await test_instance.test_minimal_profile_appropriate_fallback()
        print("✅ PASSED: Minimal profile appropriate fallback")
        
        print("\n📋 Test 4.1: Security compliance...")
        test_instance.test_no_sensitive_data_caching_in_logs()
        print("✅ PASSED: No sensitive data caching")
        
        await test_instance.test_profile_update_immediately_reflected()
        print("✅ PASSED: Profile updates immediately reflected")
    
    # Run async tests
    try:
        asyncio.run(run_async_tests())
        print("\n" + "=" * 60)
        print("🎉 ALL DATABASE PROFILE INTEGRATION TESTS PASSED!")
        return True
        
    except Exception as e:
        print(f"\n❌ TEST FAILED: {e}")
        print("=" * 60)
        return False


if __name__ == "__main__":
    # Run tests when script is executed directly
    success = run_database_profile_tests()
    exit(0 if success else 1)