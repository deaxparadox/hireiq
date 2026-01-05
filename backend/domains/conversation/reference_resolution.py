# backend/domains/conversation/reference_resolution.py
"""
Reference resolution node for handling user references to shown companies and results.
Resolves queries like "this company", "the second one", "companies like that", etc.

MIGRATION STATUS: ✅ MIGRATED
- Logic delegated to: services/reference_resolution_service.py
- This file: wrapper that extracts state, calls service, applies results

Pattern: Node handles state mutation, service handles pure logic.
"""

from graph.state import ConversationState, update_active_context
from core.metrics import track_node_execution
from middleware.error_handler import get_error_handler
from services.reference_resolution_service import (
    get_reference_resolution_service,
    ReferenceResolutionResult,
)
import logging
from typing import Dict, List, Any, Optional
from datetime import datetime

logger = logging.getLogger(__name__)
error_handler = get_error_handler("reference_resolver")

@track_node_execution("reference_resolver")
async def resolve_references(state: ConversationState) -> ConversationState:
    """
    Resolve user references to previously shown companies and results.

    MIGRATED: Delegates to ReferenceResolutionService for logic.
    This wrapper:
    1. Extracts inputs from state
    2. Calls stateless service
    3. Applies service result to state (state mutation happens here, not in service)
    """
    thread_id = state.get("thread_id", "unknown")

    logger.info(f"\n{'='*80}")
    logger.info(f"REFERENCE RESOLVER - DELEGATING TO SERVICE")
    logger.info(f"Thread ID: {thread_id}")
    logger.info(f"{'='*80}")

    try:
        # Extract inputs from state
        current_message = state.get("current_message", "")
        conversation_context = state.get("conversation_context") or {}
        shown_companies = conversation_context.get("shown_companies", [])

        # Call stateless service
        service = get_reference_resolution_service()
        result: ReferenceResolutionResult = await service.resolve_references(
            current_message=current_message,
            shown_companies=shown_companies,
            thread_id=thread_id
        )

        # Apply service result to state (state mutation happens in wrapper, not service)
        if not result.success:
            logger.error(f"[{thread_id}] Reference resolution service failed: {result.error_id}")
            state["reference_resolution"] = {
                "error": result.error_id,
                "has_references": False,
                "resolved_companies": [],
                "fallback": True
            }
            return state

        if not result.has_references:
            logger.info(f"[{thread_id}] No references detected or resolved")
            return state

        # Build resolution results dict for state
        resolution_results = {
            "has_references": result.has_references,
            "resolved_companies": result.resolved_companies,
            "resolution_methods": result.resolution_methods,
            "overall_confidence": result.overall_confidence,
            "total_resolved": result.total_resolved,
            "reference_analysis": result.reference_analysis,
            "resolution_timestamp": result.resolution_timestamp
        }

        # Update active context with resolved references
        active_context = state.get("active_context") or {}
        updated_context = _update_reference_context(
            active_context, resolution_results, thread_id
        )

        # Apply state updates
        state["active_context"] = updated_context
        state["reference_resolution"] = resolution_results

        # Log resolution results
        _log_resolution_results(resolution_results, thread_id)

        return state

    except Exception as e:
        current_message = state.get("current_message", "")
        error_id = error_handler.capture_error(
            e,
            thread_id=thread_id,
            context={"stage": "reference_resolver", "message": current_message}
        )

        logger.error(f"[{thread_id}] Reference resolution error: {error_id}")

        # Fallback - no references resolved
        state["reference_resolution"] = {
            "error": error_id,
            "has_references": False,
            "resolved_companies": [],
            "fallback": True
        }

        return state


# =============================================================================
# STATE MUTATION HELPERS (kept here, not in service)
# =============================================================================

def _update_reference_context(active_context: Dict[str, Any], 
                            resolution_results: Dict[str, Any], 
                            thread_id: str) -> Dict[str, Any]:
    """Update active context with resolved reference information"""
    
    if not resolution_results.get("has_references", False):
        return active_context
    
    resolved_companies = resolution_results.get("resolved_companies", [])
    
    # Update reference context
    reference_context = {
        "resolved_companies": resolved_companies,
        "resolution_confidence": resolution_results.get("overall_confidence", 0.0),
        "resolution_methods": resolution_results.get("resolution_methods", []),
        "resolved_at": datetime.now().isoformat(),
        "total_resolved": len(resolved_companies)
    }
    
    # Extract unique companies (avoid duplicates from different resolution methods)
    unique_companies = []
    seen_names = set()
    
    for resolved in resolved_companies:
        company = resolved["company"]
        company_name = company.get("name", "").lower()
        
        if company_name and company_name not in seen_names:
            unique_companies.append(company)
            seen_names.add(company_name)
    
    # Update active context
    updated_context = update_active_context(
        active_context,
        reference_context=reference_context,
        referenced_companies=unique_companies
    )
    
    logger.info(f"[{thread_id}] Updated reference context with {len(unique_companies)} unique companies")
    
    return updated_context

def _log_resolution_results(results: Dict[str, Any], thread_id: str):
    """Log reference resolution results"""
    
    if not results.get("has_references", False):
        logger.info(f"[{thread_id}] No references resolved")
        return
    
    resolved_companies = results.get("resolved_companies", [])
    methods = results.get("resolution_methods", [])
    confidence = results.get("overall_confidence", 0.0)
    
    logger.info(f"[{thread_id}] REFERENCE RESOLUTION COMPLETE:")
    logger.info(f"  Resolved Companies: {len(resolved_companies)}")
    logger.info(f"  Resolution Methods: {', '.join(methods)}")
    logger.info(f"  Overall Confidence: {confidence:.3f}")
    
    # Log specific resolutions
    for i, resolved in enumerate(resolved_companies[:3]):  # Show first 3
        company = resolved["company"]
        method = resolved["method"]
        conf = resolved["confidence"]
        
        logger.info(f"    {i+1}. {company.get('name', 'Unknown')} "
                   f"(method: {method}, confidence: {conf:.2f})")
    
    if len(resolved_companies) > 3:
        logger.info(f"    ... and {len(resolved_companies) - 3} more")

# Utility functions for other nodes to use

def get_referenced_companies(state: ConversationState) -> List[Dict]:
    """Get companies that were referenced in the current interaction"""
    
    resolution = state.get("reference_resolution", {})
    
    if not resolution.get("has_references", False):
        return []
    
    companies = []
    for resolved in resolution.get("resolved_companies", []):
        companies.append(resolved["company"])
    
    return companies

def has_company_references(state: ConversationState) -> bool:
    """Check if the current message has resolved company references"""
    
    resolution = state.get("reference_resolution", {})
    return resolution.get("has_references", False) and len(resolution.get("resolved_companies", [])) > 0

def get_reference_confidence(state: ConversationState) -> float:
    """Get overall confidence in reference resolution"""
    
    resolution = state.get("reference_resolution", {})
    return resolution.get("overall_confidence", 0.0)