# backend/services/transition_intelligence_service.py
"""
Transition Intelligence Service - Understanding career transition types and intent
Handles role vs industry vs company transitions with proper context
"""

from typing import Dict, Optional, Tuple, List
from enum import Enum
import logging

logger = logging.getLogger(__name__)

class TransitionType(Enum):
    """Types of career transitions"""
    ROLE = "role"
    INDUSTRY = "industry"
    COMPANY_TYPE = "company_type"
    COMPANY_SIZE = "company_size"
    LOCATION = "location"
    ROLE_AND_INDUSTRY = "role_and_industry"
    LATERAL = "lateral"  # Same role, same industry, different company
    UNKNOWN = "unknown"

class TransitionIntelligenceService:
    """
    Service for understanding and classifying career transitions.
    Provides context-aware interpretation of user intent.
    """
    
    def __init__(self):
        # Keywords that indicate role transitions
        self.role_transition_indicators = [
            "become", "transition to", "move up to", "promoted to",
            "advance to", "progress to", "shift to role"
        ]
        
        # Keywords that indicate industry/sector transitions
        self.industry_transition_indicators = [
            "move to", "switch to", "transition into", "move towards",
            "change to", "shift to industry", "enter", "break into"
        ]
        
        # Role keywords (to identify when talking about roles)
        self.role_keywords = [
            "director", "manager", "engineer", "developer", "vp", "president",
            "analyst", "consultant", "specialist", "coordinator", "lead",
            "head of", "chief", "officer", "executive"
        ]
    
    def analyze_transition(self, 
                          current_profile: Dict,
                          extracted_fields: Dict,
                          user_message: str) -> Dict[str, any]:
        """
        Analyze what type of career transition the user is describing.
        
        Returns:
            Dict containing:
            - transition_type: TransitionType enum
            - from_state: Current state (role/industry/company)
            - to_state: Target state
            - confidence: How confident we are
            - interpretation: Human-readable interpretation
        """
        
        # Normalize message for analysis
        message_lower = user_message.lower()
        
        # Current state
        current_role = current_profile.get('current_role') or extracted_fields.get('current_role')
        current_company = current_profile.get('company') or extracted_fields.get('company')
        current_industry = current_profile.get('industry') or extracted_fields.get('industry')
        
        # Target state from extraction
        target_role = extracted_fields.get('career_goal')
        target_industry = extracted_fields.get('target_industry')
        target_company_type = extracted_fields.get('target_company_type')
        
        # Determine transition type
        transition_type = self._classify_transition(
            message_lower, current_role, target_role, 
            current_industry, target_industry,
            current_company, target_company_type
        )
        
        # Build transition analysis
        analysis = {
            'transition_type': transition_type,
            'confidence': 0.9,
            'from_state': {
                'role': current_role,
                'company': current_company,
                'industry': current_industry
            },
            'to_state': {
                'role': target_role or current_role,  # Keep same role if not changing
                'industry': target_industry or current_industry,
                'company_type': target_company_type
            }
        }
        
        # Generate interpretation
        analysis['interpretation'] = self._generate_interpretation(analysis)
        
        # Special handling for ambiguous cases
        if self._is_ambiguous_transition(message_lower, target_industry):
            analysis['confidence'] = 0.7
            analysis['alternative_interpretation'] = self._get_alternative_interpretation(
                message_lower, current_role, target_industry
            )
        
        return analysis
    
    def _classify_transition(self, message: str, 
                           current_role: str, target_role: str,
                           current_industry: str, target_industry: str,
                           current_company: str, target_company_type: str) -> TransitionType:
        """Classify the type of transition based on all signals"""
        
        # Check if role is changing
        role_changing = False
        if target_role and current_role:
            role_changing = target_role.lower() != current_role.lower()
        
        # Check if explicitly talking about role change
        role_transition_signal = any(indicator in message for indicator in self.role_transition_indicators)
        
        # Check if industry is mentioned without role keywords
        industry_mentioned = target_industry and not self._contains_role_keyword(target_industry)
        
        # Industry transition signals
        industry_transition_signal = (
            any(indicator in message for indicator in self.industry_transition_indicators) or
            ("move towards" in message and industry_mentioned) or
            ("switch to" in message and industry_mentioned)
        )
        
        # Decision logic
        if role_changing and target_industry and current_industry != target_industry:
            return TransitionType.ROLE_AND_INDUSTRY
        
        elif industry_transition_signal and industry_mentioned and not role_changing:
            return TransitionType.INDUSTRY
        
        elif role_changing or role_transition_signal:
            return TransitionType.ROLE
        
        elif target_company_type and not role_changing:
            return TransitionType.COMPANY_TYPE
        
        elif target_industry and not role_changing:
            return TransitionType.INDUSTRY
        
        else:
            return TransitionType.LATERAL
    
    def _contains_role_keyword(self, text: str) -> bool:
        """Check if text contains role-related keywords"""
        if not text:
            return False
        text_lower = text.lower()
        return any(keyword in text_lower for keyword in self.role_keywords)
    
    def _is_ambiguous_transition(self, message: str, target_industry: str) -> bool:
        """Detect if the transition description is ambiguous"""
        if not target_industry:
            return False
        
        # Check if industry name could be confused with a role
        ambiguous_industries = ['management', 'consulting', 'advisory', 'leadership']
        return any(term in target_industry.lower() for term in ambiguous_industries)
    
    def _generate_interpretation(self, analysis: Dict) -> str:
        """Generate human-readable interpretation of the transition"""
        transition_type = analysis['transition_type']
        from_state = analysis['from_state']
        to_state = analysis['to_state']
        
        if transition_type == TransitionType.INDUSTRY:
            if from_state['company'] and to_state['industry']:
                # Infer current industry from company if needed
                from_industry = from_state['industry'] or self._infer_industry_from_company(from_state['company'])
                return (
                    f"Transitioning from {from_industry} industry to {to_state['industry']} industry "
                    f"while maintaining your role as {from_state['role']}"
                )
            else:
                return f"Looking to move into the {to_state['industry']} industry"
        
        elif transition_type == TransitionType.ROLE:
            return f"Advancing from {from_state['role']} to {to_state['role']}"
        
        elif transition_type == TransitionType.ROLE_AND_INDUSTRY:
            return (
                f"Making a dual transition: from {from_state['role']} to {to_state['role']} "
                f"and moving from {from_state['industry']} to {to_state['industry']} industry"
            )
        
        elif transition_type == TransitionType.COMPANY_TYPE:
            return f"Looking to move to a {to_state['company_type']} company"
        
        else:
            return "Exploring new opportunities"
    
    def _get_alternative_interpretation(self, message: str, role: str, target: str) -> str:
        """Provide alternative interpretation for ambiguous cases"""
        return (
            f"Note: If you meant transitioning to a '{target}' role rather than "
            f"the {target} industry, please clarify."
        )
    
    def _infer_industry_from_company(self, company: str) -> str:
        """Infer industry from well-known companies"""
        company_lower = company.lower()
        
        # Well-known company to industry mapping
        company_industries = {
            'booking.com': 'travel & hospitality',
            'booking': 'travel & hospitality',
            'expedia': 'travel & hospitality',
            'airbnb': 'travel & hospitality',
            'google': 'technology',
            'microsoft': 'technology',
            'amazon': 'e-commerce & cloud',
            'facebook': 'social media',
            'meta': 'technology',
            # Add more as needed
        }
        
        return company_industries.get(company_lower, 'your current')
    
    def generate_transition_response(self, analysis: Dict, companies: List[Dict]) -> str:
        """Generate appropriate response based on transition analysis"""
        transition_type = analysis['transition_type']
        interpretation = analysis['interpretation']
        
        response_parts = []
        
        # Add interpretation
        response_parts.append(f"I understand you're {interpretation}.")
        
        # Add encouragement based on transition type
        if transition_type == TransitionType.INDUSTRY:
            to_industry = analysis['to_state']['industry']
            response_parts.append(
                f"\nThe {to_industry} sector offers exciting opportunities for someone "
                f"with your {analysis['from_state']['role']} expertise. Your skills in "
                f"strategic planning and market development will transfer well."
            )
        
        elif transition_type == TransitionType.ROLE:
            response_parts.append(
                f"\nThis is a natural career progression that will leverage "
                f"your existing experience while expanding your responsibilities."
            )
        
        elif transition_type == TransitionType.ROLE_AND_INDUSTRY:
            response_parts.append(
                f"\nThis is an ambitious move that combines career advancement "
                f"with industry change. Your transferable skills will be valuable."
            )
        
        # Add company count
        if companies:
            response_parts.append(f"\nHere are {len(companies)} relevant companies:")
        
        return "\n".join(response_parts)

# Singleton instance
transition_intelligence = TransitionIntelligenceService()