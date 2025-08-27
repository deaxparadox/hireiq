# backend/graph/nodes/context_filter.py
"""
Context-aware filtering system for applying filters to shown companies
Enables filtering without re-searching when user refines criteria
"""

from graph.state import ConversationState, add_filter_to_stack, update_active_context
from core.metrics import track_node_execution
from middleware.error_handler import get_error_handler
import logging
from typing import Dict, List, Any, Tuple, Optional, Callable
from datetime import datetime
import re

logger = logging.getLogger(__name__)
error_handler = get_error_handler("context_filter")

# Filter extraction patterns
FILTER_PATTERNS = {
    "location": [
        r'\b(?:in|located|based)\s+(?:in|at)\s+([A-Za-z\s,]+)\b',
        r'\b([A-Za-z\s]+)\s+(?:companies|firms|startups)\b',
        r'\b(?:from|around)\s+([A-Za-z\s,]+)\b'
    ],
    
    "company_size": [
        r'\b(?:with|having)\s+(?:(\d+)[-–](\d+))\s+(?:employees|people|staff)\b',
        r'\b(?:(\d+)\+|over\s+(\d+))\s+(?:employees|people|staff)\b',
        r'\b(?:under|less\s+than)\s+(\d+)\s+(?:employees|people|staff)\b',
        r'\b(small|medium|large|big|startup|enterprise)\s+(?:companies|firms|startups)?\b'
    ],
    
    "industry": [
        r'\b(?:in|from)\s+(?:the\s+)?([A-Za-z\s]+)\s+(?:industry|sector|space)\b',
        r'\b([A-Za-z\s]+)\s+(?:companies|firms|startups)\b',
        r'\b(?:focus|focused)\s+on\s+([A-Za-z\s]+)\b'
    ],
    
    "company_type": [
        r'\b(startup|startups|public\s+companies?|private\s+companies?|unicorn|unicorns)\b',
        r'\b(b2b|b2c|saas|enterprise|consumer)\s+(?:companies|firms|startups)?\b',
        r'\b(early\s+stage|late\s+stage|growth\s+stage)\s+(?:companies|firms|startups)?\b'
    ],
    
    "funding": [
        r'\b(?:raised|funding|funded)\s+(?:over\s+)?\$?([0-9.]+)([MmBb]?)\b',
        r'\b(?:series\s+[A-Z]|seed|pre-seed|ipo)\s+(?:funded|stage)?\b',
        r'\bvaluation\s+(?:over\s+)?\$?([0-9.]+)([MmBb]?)\b'
    ],
    
    "skills": [
        r'\b(?:uses?|using|with|having)\s+([A-Za-z\s,]+)\s+(?:skills?|technologies?|tech|stack)\b',
        r'\b(?:looking\s+for|needs?|requires?)\s+([A-Za-z\s,]+)\s+(?:skills?|experience)\b'
    ]
}

# Company size mapping
SIZE_MAPPING = {
    "small": {"min": 1, "max": 50},
    "medium": {"min": 51, "max": 200},
    "large": {"min": 201, "max": 1000},
    "big": {"min": 201, "max": 5000},
    "startup": {"min": 1, "max": 100},
    "enterprise": {"min": 1001, "max": None}
}

# Filter functions for different criteria
FILTER_FUNCTIONS = {}

def register_filter(filter_name: str):
    """Decorator to register filter functions"""
    def decorator(func):
        FILTER_FUNCTIONS[filter_name] = func
        return func
    return decorator

@register_filter("location")
def filter_by_location(companies: List[Dict], filter_value: str) -> List[Dict]:
    """Filter companies by location"""
    if not filter_value:
        return companies
    
    filter_lower = filter_value.lower().strip()
    filtered = []
    
    for company in companies:
        company_location = company.get("location", "").lower()
        
        # Direct match
        if filter_lower in company_location or company_location in filter_lower:
            filtered.append(company)
            continue
        
        # Check headquarters/office locations in description
        description = company.get("description", "").lower()
        if filter_lower in description:
            # Additional check to ensure it's actually about location
            location_indicators = ["based", "located", "headquarters", "office", "from"]
            context_window = description.find(filter_lower)
            
            if context_window != -1:
                context = description[max(0, context_window-50):context_window+50]
                if any(indicator in context for indicator in location_indicators):
                    filtered.append(company)
    
    return filtered

@register_filter("company_size")
def filter_by_size(companies: List[Dict], filter_value: Any) -> List[Dict]:
    """Filter companies by size"""
    if not filter_value:
        return companies
    
    # Handle different filter value formats
    size_range = None
    
    if isinstance(filter_value, str):
        if filter_value.lower() in SIZE_MAPPING:
            size_range = SIZE_MAPPING[filter_value.lower()]
        else:
            # Try to parse numeric range
            numbers = re.findall(r'\d+', filter_value)
            if len(numbers) >= 2:
                size_range = {"min": int(numbers[0]), "max": int(numbers[1])}
            elif len(numbers) == 1:
                if "+" in filter_value or "over" in filter_value.lower():
                    size_range = {"min": int(numbers[0]), "max": None}
                elif "under" in filter_value.lower() or "less" in filter_value.lower():
                    size_range = {"min": 0, "max": int(numbers[0])}
    
    elif isinstance(filter_value, dict):
        size_range = filter_value
    
    if not size_range:
        return companies
    
    filtered = []
    
    for company in companies:
        company_size = company.get("size") or company.get("employee_count")
        
        if company_size is None:
            # Try to extract from description
            description = company.get("description", "")
            size_match = re.search(r'(\d+)[-–](\d+)\s+(?:employees|people|staff)', description)
            if size_match:
                company_size = int(size_match.group(1))  # Use lower bound
            else:
                size_match = re.search(r'(\d+)\+?\s+(?:employees|people|staff)', description)
                if size_match:
                    company_size = int(size_match.group(1))
        
        if company_size is not None:
            size_min = size_range.get("min", 0)
            size_max = size_range.get("max")
            
            if size_max is None:  # No upper bound
                if company_size >= size_min:
                    filtered.append(company)
            else:
                if size_min <= company_size <= size_max:
                    filtered.append(company)
        else:
            # If size is unknown and filter is not strict, include company
            # This can be made configurable
            pass
    
    return filtered

@register_filter("industry")
def filter_by_industry(companies: List[Dict], filter_value: str) -> List[Dict]:
    """Filter companies by industry"""
    if not filter_value:
        return companies
    
    filter_lower = filter_value.lower().strip()
    filtered = []
    
    for company in companies:
        company_industry = company.get("industry", "").lower()
        
        # Direct match
        if filter_lower in company_industry or company_industry in filter_lower:
            filtered.append(company)
            continue
        
        # Check in description and tags
        description = company.get("description", "").lower()
        tags = company.get("tags", [])
        
        if filter_lower in description:
            filtered.append(company)
            continue
        
        # Check tags
        for tag in tags:
            if isinstance(tag, str) and filter_lower in tag.lower():
                filtered.append(company)
                break
    
    return filtered

@register_filter("company_type")
def filter_by_type(companies: List[Dict], filter_value: str) -> List[Dict]:
    """Filter companies by type (startup, public, etc.)"""
    if not filter_value:
        return companies
    
    filter_lower = filter_value.lower().strip()
    filtered = []
    
    # Type matching rules
    type_indicators = {
        "startup": ["startup", "early stage", "seed", "founded", "new"],
        "public": ["public", "listed", "nasdaq", "nyse", "traded"],
        "private": ["private", "privately held"],
        "unicorn": ["unicorn", "billion", "$1b", "valuation"],
        "b2b": ["b2b", "business to business", "enterprise"],
        "b2c": ["b2c", "consumer", "retail", "customer"],
        "saas": ["saas", "software as a service", "cloud", "platform"]
    }
    
    indicators = type_indicators.get(filter_lower, [filter_lower])
    
    for company in companies:
        description = company.get("description", "").lower()
        company_type = company.get("type", "").lower()
        tags = company.get("tags", [])
        
        # Check in company type field
        if any(indicator in company_type for indicator in indicators):
            filtered.append(company)
            continue
        
        # Check in description
        if any(indicator in description for indicator in indicators):
            filtered.append(company)
            continue
        
        # Check in tags
        for tag in tags:
            if isinstance(tag, str) and any(indicator in tag.lower() for indicator in indicators):
                filtered.append(company)
                break
    
    return filtered

@register_filter("skills")
def filter_by_skills(companies: List[Dict], filter_value: Any) -> List[Dict]:
    """Filter companies by required skills/technologies"""
    if not filter_value:
        return companies
    
    # Handle different input formats
    if isinstance(filter_value, str):
        skills = [s.strip() for s in filter_value.split(",")]
    elif isinstance(filter_value, list):
        skills = filter_value
    else:
        return companies
    
    skills_lower = [skill.lower() for skill in skills]
    filtered = []
    
    for company in companies:
        description = company.get("description", "").lower()
        requirements = company.get("requirements", [])
        technologies = company.get("technologies", [])
        
        # Check if any required skill matches
        found_match = False
        
        # Check in description
        for skill in skills_lower:
            if skill in description:
                found_match = True
                break
        
        # Check in explicit requirements/technologies
        if not found_match:
            all_reqs = []
            if isinstance(requirements, list):
                all_reqs.extend([r.lower() for r in requirements if isinstance(r, str)])
            if isinstance(technologies, list):
                all_reqs.extend([t.lower() for t in technologies if isinstance(t, str)])
            
            for skill in skills_lower:
                if any(skill in req for req in all_reqs):
                    found_match = True
                    break
        
        if found_match:
            filtered.append(company)
    
    return filtered

@track_node_execution("context_filter")
async def apply_context_filters(state: ConversationState) -> ConversationState:
    """
    Apply context-aware filters to shown companies without re-searching
    
    This node:
    1. Detects filter criteria in user message
    2. Applies filters to currently shown companies
    3. Updates active context with filtered results
    4. Maintains filter stack for undo/modification
    """
    thread_id = state.get("thread_id", "unknown")
    
    logger.info(f"\n{'='*80}")
    logger.info(f"CONTEXT FILTER - INTELLIGENT FILTERING")
    logger.info(f"Thread ID: {thread_id}")
    logger.info(f"{'='*80}")
    
    try:
        current_message = state.get("current_message", "")
        active_context = state.get("active_context", {})
        shown_companies = active_context.get("shown_companies", [])
        
        # Skip if no companies to filter
        if not shown_companies:
            logger.info(f"[{thread_id}] No companies to filter")
            return state
        
        # Extract filter criteria from message
        extracted_filters = _extract_filter_criteria(current_message, thread_id)
        
        # Also check extracted/normalized fields for filter criteria
        extracted_fields = state.get("extracted_fields", {})
        normalized_fields = state.get("normalized_fields", {})
        
        additional_filters = _extract_from_fields(extracted_fields, normalized_fields, thread_id)
        
        # Merge filter criteria
        all_filters = _merge_filter_criteria(extracted_filters, additional_filters, thread_id)
        
        if not all_filters:
            logger.info(f"[{thread_id}] No filter criteria detected")
            return state
        
        # Apply filters to shown companies
        filtering_results = _apply_filters(shown_companies, all_filters, thread_id)
        
        # Update active context with filtered results
        updated_context = _update_filter_context(
            active_context, filtering_results, all_filters, thread_id
        )
        
        # Update state
        state["active_context"] = updated_context
        state["filter_results"] = filtering_results
        
        # Log filtering results
        _log_filtering_results(filtering_results, thread_id)
        
        return state
        
    except Exception as e:
        error_id = error_handler.capture_error(
            e, 
            thread_id=thread_id,
            context={"stage": "context_filter", "message": current_message}
        )
        
        logger.error(f"[{thread_id}] Context filtering error: {error_id}")
        
        # Fallback - no filtering applied
        state["filter_results"] = {
            "error": error_id,
            "filters_applied": [],
            "filtered_companies": active_context.get("shown_companies", []),
            "fallback": True
        }
        
        return state

def _extract_filter_criteria(message: str, thread_id: str) -> Dict[str, Any]:
    """Extract filter criteria from user message using patterns"""
    
    extracted_filters = {}
    
    for filter_type, patterns in FILTER_PATTERNS.items():
        for pattern in patterns:
            matches = re.finditer(pattern, message, re.IGNORECASE)
            
            for match in matches:
                if filter_type == "company_size":
                    # Special handling for size filters
                    if match.groups():
                        if len(match.groups()) >= 2 and match.group(1) and match.group(2):
                            # Range: "50-200 employees"
                            extracted_filters[filter_type] = {
                                "min": int(match.group(1)),
                                "max": int(match.group(2))
                            }
                        elif match.group(1):
                            # Single number: "100+ employees" or "over 100"
                            num = int(match.group(1))
                            if "+" in match.group(0) or "over" in match.group(0).lower():
                                extracted_filters[filter_type] = {"min": num, "max": None}
                            elif "under" in match.group(0).lower() or "less" in match.group(0).lower():
                                extracted_filters[filter_type] = {"min": 0, "max": num}
                        else:
                            # Named size: "small companies"
                            size_name = match.group(0).split()[0].lower()
                            if size_name in SIZE_MAPPING:
                                extracted_filters[filter_type] = size_name
                
                elif filter_type in ["location", "industry", "company_type"]:
                    if match.group(1):
                        value = match.group(1).strip()
                        if value:
                            extracted_filters[filter_type] = value
                
                elif filter_type == "skills":
                    if match.group(1):
                        skills = [s.strip() for s in match.group(1).split(",")]
                        extracted_filters[filter_type] = skills
    
    logger.debug(f"[{thread_id}] Extracted filters from message: {extracted_filters}")
    return extracted_filters

def _extract_from_fields(extracted_fields: Dict[str, Any], 
                       normalized_fields: Dict[str, Any], 
                       thread_id: str) -> Dict[str, Any]:
    """Extract filter criteria from extracted/normalized fields"""
    
    additional_filters = {}
    
    # Map field names to filter types
    field_mapping = {
        "location": "location",
        "target_company_type": "company_type",
        "company_size": "company_size",
        "target_industry": "industry",
        "skills": "skills"
    }
    
    # Check normalized fields first (higher priority)
    for field_name, filter_type in field_mapping.items():
        value = normalized_fields.get(field_name) or extracted_fields.get(field_name)
        
        if value:
            additional_filters[filter_type] = value
    
    logger.debug(f"[{thread_id}] Additional filters from fields: {additional_filters}")
    return additional_filters

def _merge_filter_criteria(extracted_filters: Dict[str, Any], 
                          additional_filters: Dict[str, Any], 
                          thread_id: str) -> Dict[str, Any]:
    """Merge filter criteria from different sources"""
    
    # Start with extracted filters (from message patterns)
    merged = extracted_filters.copy()
    
    # Add additional filters, but don't override existing ones
    for filter_type, value in additional_filters.items():
        if filter_type not in merged:
            merged[filter_type] = value
    
    logger.debug(f"[{thread_id}] Merged filter criteria: {merged}")
    return merged

def _apply_filters(companies: List[Dict], filters: Dict[str, Any], 
                  thread_id: str) -> Dict[str, Any]:
    """Apply all filters to the company list"""
    
    original_count = len(companies)
    filtered_companies = companies.copy()
    filters_applied = []
    filter_details = []
    
    # Apply each filter sequentially
    for filter_type, filter_value in filters.items():
        if filter_type in FILTER_FUNCTIONS:
            before_count = len(filtered_companies)
            
            try:
                filter_func = FILTER_FUNCTIONS[filter_type]
                filtered_companies = filter_func(filtered_companies, filter_value)
                
                after_count = len(filtered_companies)
                reduction = before_count - after_count
                
                filters_applied.append(filter_type)
                filter_details.append({
                    "type": filter_type,
                    "value": filter_value,
                    "before_count": before_count,
                    "after_count": after_count,
                    "reduction": reduction,
                    "success": True
                })
                
                logger.debug(f"[{thread_id}] Applied {filter_type} filter: "
                           f"{before_count} -> {after_count} companies")
                
            except Exception as e:
                logger.warning(f"[{thread_id}] Filter {filter_type} failed: {e}")
                filter_details.append({
                    "type": filter_type,
                    "value": filter_value,
                    "error": str(e),
                    "success": False
                })
        else:
            logger.warning(f"[{thread_id}] Unknown filter type: {filter_type}")
    
    final_count = len(filtered_companies)
    total_reduction = original_count - final_count
    
    return {
        "original_count": original_count,
        "filtered_count": final_count,
        "total_reduction": total_reduction,
        "reduction_percentage": (total_reduction / original_count * 100) if original_count > 0 else 0,
        "filtered_companies": filtered_companies,
        "filters_applied": filters_applied,
        "filter_details": filter_details,
        "all_filters": filters,
        "filter_timestamp": datetime.now().isoformat()
    }

def _update_filter_context(active_context: Dict[str, Any], 
                         filtering_results: Dict[str, Any], 
                         applied_filters: Dict[str, Any], 
                         thread_id: str) -> Dict[str, Any]:
    """Update active context with filtering results"""
    
    filtered_companies = filtering_results.get("filtered_companies", [])
    
    # Update shown companies with filtered results
    updated_context = update_active_context(
        active_context,
        shown_companies=filtered_companies
    )
    
    # Add filters to filter stack
    for filter_type, filter_value in applied_filters.items():
        updated_context = add_filter_to_stack(
            updated_context,
            filter_name=filter_type,
            filter_value=filter_value,
            applied_at=datetime.now().isoformat()
        )
    
    # Update filtering metadata
    updated_context["last_filter_results"] = {
        "original_count": filtering_results.get("original_count", 0),
        "filtered_count": filtering_results.get("filtered_count", 0),
        "reduction": filtering_results.get("total_reduction", 0),
        "filters_applied": filtering_results.get("filters_applied", []),
        "applied_at": datetime.now().isoformat()
    }
    
    logger.info(f"[{thread_id}] Updated context with {len(filtered_companies)} filtered companies")
    
    return updated_context

def _log_filtering_results(results: Dict[str, Any], thread_id: str):
    """Log filtering results"""
    
    original_count = results.get("original_count", 0)
    filtered_count = results.get("filtered_count", 0)
    reduction = results.get("total_reduction", 0)
    reduction_pct = results.get("reduction_percentage", 0)
    filters_applied = results.get("filters_applied", [])
    
    logger.info(f"[{thread_id}] CONTEXT FILTERING COMPLETE:")
    logger.info(f"  Original Companies: {original_count}")
    logger.info(f"  Filtered Companies: {filtered_count}")
    logger.info(f"  Reduction: {reduction} ({reduction_pct:.1f}%)")
    logger.info(f"  Filters Applied: {', '.join(filters_applied)}")
    
    # Log filter details
    filter_details = results.get("filter_details", [])
    for detail in filter_details[:3]:  # Show first 3 filters
        if detail.get("success", False):
            logger.info(f"    {detail['type']}: {detail['before_count']} -> {detail['after_count']} "
                       f"(value: {detail['value']})")
        else:
            logger.warning(f"    {detail['type']}: FAILED - {detail.get('error', 'unknown error')}")

# Utility functions for other nodes

def has_filtered_companies(state: ConversationState) -> bool:
    """Check if companies have been filtered in active context"""
    
    active_context = state.get("active_context", {})
    filter_stack = active_context.get("filter_stack", [])
    
    return len(filter_stack) > 0

def get_active_filters(state: ConversationState) -> Dict[str, Any]:
    """Get currently active filters"""
    
    active_context = state.get("active_context", {})
    return active_context.get("active_filters", {})

def clear_filters(state: ConversationState) -> ConversationState:
    """Clear all active filters and restore original companies"""
    
    # This would need to be implemented based on how original companies are stored
    # For now, we'll clear the filter stack
    active_context = state.get("active_context", {})
    if active_context:
        active_context["active_filters"] = {}
        active_context["filter_stack"] = []
        state["active_context"] = active_context
    
    return state