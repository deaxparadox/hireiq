# backend/utils/profile_sanitizer.py
"""
Sanitize profile data before sending to frontend
Removes internal fields and cleans up data structure
"""

from typing import Dict, Any

def prepare_profile_for_frontend(profile: Dict[str, Any]) -> Dict[str, Any]:
    """
    Prepare profile for frontend display
    Removes internal fields and ensures clean structure
    """
    if not profile:
        return {}
    
    # Fields to exclude from frontend
    internal_fields = {
        "extraction_metadata",
        "normalized_fields",
        "raw_extraction",
        "_internal",
        "thread_id",
        "session_id"
    }
    
    # Create clean copy
    sanitized = {}
    
    for key, value in profile.items():
        # Skip internal fields
        if key in internal_fields:
            continue
        
        # Skip empty values
        if value is None or value == "" or value == []:
            continue
        
        # Clean nested structures
        if isinstance(value, dict):
            cleaned = prepare_profile_for_frontend(value)
            if cleaned:  # Only include if not empty
                sanitized[key] = cleaned
        elif isinstance(value, list):
            # Clean list items
            cleaned_list = []
            for item in value:
                if isinstance(item, dict):
                    cleaned_item = prepare_profile_for_frontend(item)
                    if cleaned_item:
                        cleaned_list.append(cleaned_item)
                elif item:  # Skip None/empty strings
                    cleaned_list.append(item)
            if cleaned_list:
                sanitized[key] = cleaned_list
        else:
            sanitized[key] = value
    
    return sanitized

def prepare_extracted_for_profile(extracted: Dict[str, Any]) -> Dict[str, Any]:
    """
    Prepare extracted fields for profile storage
    Cleans and validates extracted data
    """
    if not extracted:
        return {}
    
    # Fields that should not be stored in profile
    transient_fields = {
        "exclude_companies",
        "reference_target",
        "continuation",
        "refinement",
        "search_query"
    }
    
    cleaned = {}
    
    for key, value in extracted.items():
        # Skip transient fields
        if key in transient_fields:
            continue
        
        # Validate and clean values
        if isinstance(value, str):
            value = value.strip()
            if value:  # Only include non-empty strings
                cleaned[key] = value
        elif isinstance(value, (int, float, bool)):
            cleaned[key] = value
        elif isinstance(value, list):
            # Remove empty items from lists
            cleaned_list = [item for item in value if item]
            if cleaned_list:
                cleaned[key] = cleaned_list
        elif isinstance(value, dict) and value:
            cleaned[key] = value

    # FIX: Add company_type alias for frontend compatibility
    # Frontend expects "company_type" but backend uses "target_company_type"
    if 'target_company_type' in cleaned:
        cleaned['company_type'] = cleaned['target_company_type']

    return cleaned