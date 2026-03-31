# backend/utils/state_validation.py
"""
State validation utilities to detect and prevent conversation state corruption
Implements comprehensive validation for the career advisor bot's state management
"""

import logging
from typing import Dict, Any, List, Optional, Tuple
from datetime import datetime

logger = logging.getLogger(__name__)

def _safe_location_str(value):
    """Safely convert location field (string or list) to lowercase string for comparison"""
    if value is None:
        return ""
    if isinstance(value, list):
        # Convert list to string representation for comparison
        return " ".join(str(item) for item in value).lower().strip()
    return str(value).lower().strip()

def _safe_get_dict(container, key, default=None):
    """
    HARDENING: Safely get a value from a dict, ensuring None values don't cause errors.
    If container is None/not a dict, or the key's value is None, returns default.
    """
    # CRITICAL: Check if container is None or not a dict first
    if container is None or not isinstance(container, dict):
        return default if default is not None else {}
    value = container.get(key, default)
    # If value is None but we expect a dict, return empty dict
    if value is None and isinstance(default, dict):
        return {}
    return value if value is not None else default

class StateCorruptionError(Exception):
    """Raised when state corruption is detected"""
    pass

class StateValidator:
    """
    Comprehensive state validation to detect and prevent conversation state corruption
    
    Features:
    - Context consistency validation
    - Search state integrity checks  
    - Industry change pattern validation
    - Company result duplication detection
    - Force refresh flag consistency checks
    """
    
    def __init__(self):
        self.validation_history = []
        self.corruption_patterns = []
    
    def validate_conversation_state(
        self, 
        state: Dict[str, Any], 
        operation: str,
        thread_id: str = "unknown"
    ) -> Tuple[bool, List[str]]:
        """
        Comprehensive state validation
        
        Args:
            state: The conversation state to validate
            operation: The operation being performed (e.g., "search", "context_update")
            thread_id: Thread identifier for logging
            
        Returns:
            (is_valid, list_of_issues)
        """
        
        issues = []
        
        try:
            # Core state structure validation
            structure_issues = self._validate_state_structure(state, thread_id)
            issues.extend(structure_issues)
            
            # Search context consistency validation
            search_issues = self._validate_search_context_consistency(state, thread_id)
            issues.extend(search_issues)
            
            # Industry change validation
            industry_issues = self._validate_industry_change_patterns(state, thread_id)
            issues.extend(industry_issues)
            
            # Company result validation
            company_issues = self._validate_company_results(state, thread_id)
            issues.extend(company_issues)
            
            # Force refresh flag validation
            refresh_issues = self._validate_force_refresh_consistency(state, thread_id)
            issues.extend(refresh_issues)
            
            # Record validation result
            self._record_validation_result(state, operation, issues, thread_id)
            
            is_valid = len(issues) == 0
            
            if not is_valid:
                logger.warning(f"[{thread_id}] State validation failed for {operation}: {len(issues)} issues found")
                for issue in issues:
                    logger.warning(f"[{thread_id}] Validation issue: {issue}")
            else:
                logger.debug(f"[{thread_id}] State validation passed for {operation}")
                
            return is_valid, issues
            
        except (RuntimeError, ValueError, TypeError, KeyError) as e:
            # TD1-2: Avoid blind exception handling; validator should only degrade on expected runtime/shape errors.
            logger.error(f"[{thread_id}] State validation error: {e}")
            return False, [f"Validation error: {str(e)}"]
    
    def _validate_state_structure(self, state: Dict[str, Any], thread_id: str) -> List[str]:
        """Validate basic state structure"""
        issues = []
        
        # Check required top-level keys
        required_keys = ["thread_id", "conversation_context"]
        for key in required_keys:
            if key not in state:
                issues.append(f"Missing required state key: {key}")
        
        # Validate conversation context structure
        conversation_context = state.get("conversation_context", {})
        if not isinstance(conversation_context, dict):
            issues.append("conversation_context must be a dictionary")
        
        return issues
    
    def _validate_search_context_consistency(self, state: Dict[str, Any], thread_id: str) -> List[str]:
        """Validate search context consistency"""
        issues = []

        # HARDENING: Use safe getters to handle None values
        conversation_context = _safe_get_dict(state, "conversation_context", {})
        current_search = _safe_get_dict(conversation_context, "current_search", {})
        extracted_fields = _safe_get_dict(state, "extracted_fields", {})
        normalized_fields = _safe_get_dict(state, "normalized_fields", {})
        
        # Check for search context inconsistencies
        if current_search:
            # Validate that search context has core required fields
            search_industry = current_search.get("industry")
            extracted_industry = extracted_fields.get("target_industry")
            normalized_industry = normalized_fields.get("target_industry")
            
            # CRITICAL: Detect if search context and extracted fields are completely different
            # This is the main symptom of state corruption
            if (extracted_industry or normalized_industry):
                current_industry_norm = search_industry.lower().strip() if search_industry else ""
                new_industry_norm = (normalized_industry or extracted_industry or "").lower().strip()
                
                if (new_industry_norm and current_industry_norm and 
                    new_industry_norm != current_industry_norm):
                    
                    # Check if force_fresh_search flag is set appropriately
                    force_fresh_search = conversation_context.get("force_fresh_search", False)
                    
                    if not force_fresh_search:
                        issues.append(
                            f"CRITICAL: Industry mismatch detected without force_fresh_search flag. "
                            f"Current search: '{search_industry}', New extraction: '{normalized_industry or extracted_industry}'"
                        )
        
        return issues
    
    def _validate_industry_change_patterns(self, state: Dict[str, Any], thread_id: str) -> List[str]:
        """Validate industry change patterns for corruption detection"""
        issues = []

        # HARDENING: Use safe getters to handle None values
        conversation_context = _safe_get_dict(state, "conversation_context", {})
        search_history = conversation_context.get("search_history") or []
        current_search = _safe_get_dict(conversation_context, "current_search", {})
        
        if len(search_history) >= 2:
            # Get last two searches to detect pattern issues
            recent_searches = search_history[-2:]

            # HARDENING: Defensive guards - search_history items may not be dicts
            prev_item = recent_searches[0] if isinstance(recent_searches[0], dict) else {}
            curr_item = recent_searches[1] if isinstance(recent_searches[1], dict) else {}

            prev_search = prev_item.get("search_context", {}) if isinstance(prev_item.get("search_context"), dict) else {}
            curr_search = curr_item.get("search_context", {}) if isinstance(curr_item.get("search_context"), dict) else {}
            
            # Handle both string and list cases safely
            prev_industry_raw = prev_search.get("industry", "")
            if isinstance(prev_industry_raw, list):
                prev_industry = str(prev_industry_raw[0]).lower().strip() if prev_industry_raw else ""
            else:
                prev_industry = str(prev_industry_raw).lower().strip()
                
            curr_industry_raw = curr_search.get("industry", "")
            if isinstance(curr_industry_raw, list):
                curr_industry = str(curr_industry_raw[0]).lower().strip() if curr_industry_raw else ""
            else:
                curr_industry = str(curr_industry_raw).lower().strip()
            
            # Detect suspicious same-industry consecutive searches
            # This could indicate state corruption where context wasn't properly updated
            if (prev_industry and curr_industry and 
                prev_industry == curr_industry and
                prev_industry != "technology"):  # Technology is common default
                
                # Check if this represents a genuine refinement vs potential corruption
                # HARDENING: Use curr_item (already validated as dict) instead of raw recent_searches[1]
                context_change = curr_item.get("context_change", False)
                if context_change:
                    issues.append(
                        f"SUSPICIOUS: Consecutive searches with same industry '{curr_industry}' "
                        f"but context_change=True - possible state corruption"
                    )
        
        return issues
    
    def _validate_company_results(self, state: Dict[str, Any], thread_id: str) -> List[str]:
        """Validate company results for duplication and relevance"""
        issues = []

        # HARDENING: Use safe getters to handle None values
        query_results = _safe_get_dict(state, "query_results", {})
        companies = query_results.get("companies") or []
        
        if companies:
            # Check for company duplications
            company_names = [c.get("name", "").lower() for c in companies if c.get("name")]
            duplicates = []
            seen = set()
            
            for name in company_names:
                if name in seen:
                    duplicates.append(name)
                seen.add(name)
            
            if duplicates:
                issues.append(f"Duplicate companies found in results: {duplicates}")
            
            # Check for companies with missing essential fields
            for i, company in enumerate(companies):
                missing_fields = []
                essential_fields = ["name", "industry", "description"]
                
                for field in essential_fields:
                    if not company.get(field):
                        missing_fields.append(field)
                
                if missing_fields:
                    issues.append(f"Company {i} missing essential fields: {missing_fields}")
        
        return issues
    
    def _validate_force_refresh_consistency(self, state: Dict[str, Any], thread_id: str) -> List[str]:
        """Validate force_fresh_search flag consistency"""
        issues = []

        # HARDENING: Use safe getters to handle None values
        conversation_context = _safe_get_dict(state, "conversation_context", {})
        force_fresh_search = conversation_context.get("force_fresh_search", False)
        current_search = _safe_get_dict(conversation_context, "current_search", {})
        extracted_fields = _safe_get_dict(state, "extracted_fields", {})
        normalized_fields = _safe_get_dict(state, "normalized_fields", {})
        
        # If force_fresh_search is True, validate that there's a good reason
        if force_fresh_search:
            # Handle both string and list cases safely  
            search_industry_raw = current_search.get("industry", "")
            if isinstance(search_industry_raw, list):
                search_industry = str(search_industry_raw[0]).lower().strip() if search_industry_raw else ""
            else:
                search_industry = str(search_industry_raw).lower().strip()
                
            new_industry = str(normalized_fields.get("target_industry") or 
                          extracted_fields.get("target_industry") or "").lower().strip()
            
            # Check that there's actually a context change justifying the force refresh
            if search_industry and new_industry and search_industry == new_industry:
                # Same industry but force refresh - check for other changes
                search_location = _safe_location_str(current_search.get("location", ""))
                new_location = _safe_location_str(normalized_fields.get("location") or 
                              extracted_fields.get("location") or "")
                
                search_company_type = str(current_search.get("company_type", "")).lower().strip()
                new_company_type = str(normalized_fields.get("target_company_type") or 
                                  extracted_fields.get("target_company_type") or "").lower().strip()
                
                if (search_location == new_location and 
                    search_company_type == new_company_type):
                    issues.append(
                        f"WARNING: force_fresh_search=True but no significant context change detected. "
                        f"Industry: '{search_industry}' → '{new_industry}', "
                        f"Location: '{search_location}' → '{new_location}', "
                        f"Company type: '{search_company_type}' → '{new_company_type}'"
                    )
        
        return issues
    
    def _record_validation_result(
        self, 
        state: Dict[str, Any], 
        operation: str, 
        issues: List[str],
        thread_id: str
    ):
        """Record validation result for pattern analysis"""
        
        result = {
            "timestamp": datetime.now().isoformat(),
            "thread_id": thread_id,
            "operation": operation,
            "is_valid": len(issues) == 0,
            "issue_count": len(issues),
            "issues": issues,
            "state_summary": self._create_state_summary(state)
        }
        
        self.validation_history.append(result)
        
        # Keep only recent validation history
        if len(self.validation_history) > 100:
            self.validation_history = self.validation_history[-50:]
        
        # Track corruption patterns
        if issues:
            self.corruption_patterns.append({
                "timestamp": datetime.now().isoformat(),
                "thread_id": thread_id,
                "operation": operation,
                "issues": issues
            })
    
    def _create_state_summary(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """Create a summary of the state for logging"""

        # HARDENING: Use safe getters to handle None values
        conversation_context = _safe_get_dict(state, "conversation_context", {})
        current_search = _safe_get_dict(conversation_context, "current_search", {})
        
        return {
            "has_current_search": bool(current_search),
            "search_industry": current_search.get("industry"),
            "force_fresh_search": conversation_context.get("force_fresh_search", False),
            "extracted_industry": state.get("extracted_fields", {}).get("target_industry"),
            "normalized_industry": state.get("normalized_fields", {}).get("target_industry"),
            "query_results_count": len(state.get("query_results", {}).get("companies", [])),
            "shown_companies_count": len(conversation_context.get("shown_companies", []))
        }
    
    def get_corruption_report(self, thread_id: Optional[str] = None) -> Dict[str, Any]:
        """Generate a corruption analysis report"""
        
        if thread_id:
            patterns = [p for p in self.corruption_patterns if p["thread_id"] == thread_id]
            history = [h for h in self.validation_history if h["thread_id"] == thread_id]
        else:
            patterns = self.corruption_patterns
            history = self.validation_history
        
        total_validations = len(history)
        failed_validations = len([h for h in history if not h["is_valid"]])
        
        return {
            "total_validations": total_validations,
            "failed_validations": failed_validations,
            "corruption_rate": failed_validations / total_validations if total_validations > 0 else 0,
            "corruption_patterns": patterns,
            "recent_failures": [h for h in history if not h["is_valid"]][-10:],
            "common_issues": self._analyze_common_issues(patterns)
        }
    
    def _analyze_common_issues(self, patterns: List[Dict]) -> Dict[str, int]:
        """Analyze common corruption patterns"""
        
        issue_counts = {}
        
        for pattern in patterns:
            for issue in pattern["issues"]:
                # Extract issue type from the message
                if "Industry mismatch" in issue:
                    issue_type = "industry_mismatch"
                elif "force_fresh_search" in issue:
                    issue_type = "force_refresh_inconsistency"
                elif "Duplicate companies" in issue:
                    issue_type = "company_duplication"
                elif "missing essential fields" in issue:
                    issue_type = "missing_company_fields"
                else:
                    issue_type = "other"
                
                issue_counts[issue_type] = issue_counts.get(issue_type, 0) + 1
        
        return issue_counts

# Global validator instance
state_validator = StateValidator()

def validate_state(
    state: Dict[str, Any], 
    operation: str, 
    thread_id: str = "unknown",
    raise_on_corruption: bool = False
) -> Tuple[bool, List[str]]:
    """
    Validate conversation state and optionally raise on corruption
    
    Args:
        state: Conversation state to validate
        operation: Operation being performed
        thread_id: Thread identifier
        raise_on_corruption: Whether to raise StateCorruptionError on validation failure
        
    Returns:
        (is_valid, issues_list)
        
    Raises:
        StateCorruptionError: If raise_on_corruption=True and validation fails
    """
    
    is_valid, issues = state_validator.validate_conversation_state(state, operation, thread_id)
    
    if not is_valid and raise_on_corruption:
        critical_issues = [issue for issue in issues if "CRITICAL" in issue]
        if critical_issues:
            raise StateCorruptionError(f"Critical state corruption detected: {critical_issues[0]}")
    
    return is_valid, issues

def get_corruption_report(thread_id: Optional[str] = None) -> Dict[str, Any]:
    """Get corruption analysis report"""
    return state_validator.get_corruption_report(thread_id)