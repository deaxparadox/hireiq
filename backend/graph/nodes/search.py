# backend/graph/nodes/search.py
"""
Enhanced multi-strategy search with comprehensive fallback and observability
Implements intelligent search strategies with full audit trail and performance tracking
"""

from graph.state import ConversationState
from core.llm import llm
from core.metrics import metrics_collector, track_node_execution
from middleware.error_handler import get_error_handler
from typing import Dict, Any, List, Optional, Tuple
import json
import logging
import os
import time
from supabase import create_client, Client
from datetime import datetime
import asyncio

# Configure detailed logging
logger = logging.getLogger(__name__)

def _safe_lower(value):
    """Safely convert value to lowercase string"""
    if value is None:
        return ""
    return str(value).lower() if value else ""

def _safe_str(value, default=""):
    """Safely convert value to string"""
    if value is None:
        return default
    return str(value)

error_handler = get_error_handler("search")

# Search strategy configuration
SEARCH_STRATEGIES = {
    "exact_match": {"weight": 1.0, "timeout": 5.0},
    "fuzzy_match": {"weight": 0.8, "timeout": 7.0},
    "semantic_search": {"weight": 0.9, "timeout": 10.0},
    "broad_search": {"weight": 0.6, "timeout": 5.0}
}

# Performance thresholds
PERFORMANCE_THRESHOLDS = {
    "fast_response": 2.0,
    "acceptable_response": 5.0,
    "slow_response": 10.0
}

# Global client management
_supabase_client = None
_client_initialized = False
_initialization_error = None

def get_supabase_client() -> Tuple[Optional[Client], Optional[str]]:
    """Get or create Supabase client with comprehensive error handling"""
    global _supabase_client, _client_initialized, _initialization_error
    
    if _client_initialized:
        return _supabase_client, _initialization_error
    
    try:
        url = os.getenv("SUPABASE_URL", "").strip()
        key = os.getenv("SUPABASE_ANON_KEY", "").strip()
        
        if not url or not key:
            _initialization_error = "Supabase credentials not configured"
            logger.warning("Supabase not configured - using local fallback")
            _client_initialized = True
            return None, _initialization_error
        
        _supabase_client = create_client(url, key)
        logger.info("Supabase client initialized successfully")
        _client_initialized = True
        return _supabase_client, None
        
    except Exception as e:
        _initialization_error = f"Failed to initialize Supabase: {str(e)}"
        logger.error(_initialization_error)
        _client_initialized = True
        return None, _initialization_error

@track_node_execution("search")
async def search_companies_supabase(state: ConversationState) -> ConversationState:
    """
    Enhanced multi-strategy search with comprehensive observability
    
    Features:
    - Multiple search strategies with fallbacks
    - Performance tracking and optimization
    - Intelligent query building
    - Context-aware filtering
    - Comprehensive error handling
    - Search result ranking and deduplication
    """
    thread_id = state.get("thread_id", "unknown")
    
    logger.info(f"\n{'='*80}")
    logger.info(f"SEARCH NODE - MULTI-STRATEGY SEARCH ENGINE")
    logger.info(f"Thread ID: {thread_id}")
    logger.info(f"{'='*80}")
    
    search_start_time = time.time()
    
    try:
        # Gather search context
        search_context = _gather_search_context(state)
        
        # Log search context
        _log_search_context(search_context, thread_id)
        
        # Build search parameters
        search_params = _build_search_parameters(search_context, thread_id)
        
        # Execute multi-strategy search
        search_results = await _execute_multi_strategy_search(search_params, thread_id)
        
        # Post-process and rank results
        processed_results = _post_process_search_results(
            search_results, search_params, search_context, thread_id
        )
        
        # Update state with results
        _update_state_with_search_results(state, processed_results, search_params, thread_id)
        
        # Track search metrics
        search_time = time.time() - search_start_time
        metrics_collector.track_search_success(
            thread_id, 
            processed_results["success"], 
            len(processed_results.get("companies", []))
        )
        
        # Log search completion
        _log_search_completion(processed_results, search_time, thread_id)
        
        return state
        
    except Exception as e:
        error_id = error_handler.capture_error(
            e, 
            thread_id=thread_id,
            context={"stage": "search_node"}
        )
        
        logger.error(f"[{thread_id}] Search node error: {error_id}")
        
        # Set error state
        state["query_results"] = {
            "companies": [],
            "error": str(e),
            "error_id": error_id,
            "search_params": {},
            "source": "error"
        }
        
        return state

def _gather_search_context(state: ConversationState) -> Dict[str, Any]:
    """Gather comprehensive search context"""
    
    normalized = state.get("normalized_fields", {})
    extracted = state.get("extracted_fields", {})
    context = state.get("conversation_context", {})  # This contains current_search
    metadata = state.get("extraction_metadata", {})
    
    thread_id = state.get("thread_id", "unknown")
    
    # CRITICAL FIX: Get current_search from conversation_context
    current_search = context.get("current_search")
    shown_companies = context.get("shown_companies", [])
    shown_company_names = context.get("shown_company_names", set())
    
    # Debug what we have
    print(f"🔍 GATHER DEBUG [{thread_id}]: conversation_context keys: {list(context.keys())}")
    print(f"🔍 GATHER DEBUG [{thread_id}]: current_search from context: {current_search}")
    print(f"🔍 GATHER DEBUG [{thread_id}]: shown_companies count: {len(shown_companies)}")
    
    return {
        # Intent and confidence
        "intent": metadata.get("intent", "search_companies"),
        "confidence": metadata.get("confidence", 0.5),
        
        # Search criteria
        "target_industry": normalized.get("target_industry") or extracted.get("target_industry"),
        "location": normalized.get("location") or extracted.get("location"),
        "company_type": normalized.get("target_company_type") or extracted.get("target_company_type"),
        "specific_company": normalized.get("specific_company") or extracted.get("specific_company"),
        "skills": normalized.get("skills") or extracted.get("skills"),
        
        # CRITICAL FIX: Pass current_search correctly
        "current_search": current_search,  # This was missing!
        "shown_companies": shown_companies,
        "shown_company_names": shown_company_names,
        "conversation_phase": context.get("conversation_phase"),
        "turn_count": context.get("turn_count", 0),
        
        # Search behavior
        "is_continuation": metadata.get("intent") == "get_more_results",
        "is_refinement": metadata.get("intent") == "refine_search",
        "is_specific_company": metadata.get("intent") == "explore_company",
        
        # User profile for relevance
        "user_profile": state.get("profile", {}),
        
        # System context
        "thread_id": state.get("thread_id"),
        "timestamp": datetime.now().isoformat()
    }

def _build_search_parameters(context: Dict[str, Any], thread_id: str) -> Dict[str, Any]:
    """Build comprehensive search parameters based on context"""
    
    logger.info(f"[{thread_id}] Building search parameters")
    
    intent = context["intent"]
    
    # CRITICAL DEBUG: Check what we actually have
    current_search_exists = bool(context.get("current_search"))
    print(f"🔍 SEARCH DEBUG [{thread_id}]: Intent={intent}, current_search_exists={current_search_exists}")
    if current_search_exists:
        print(f"🔍 SEARCH DEBUG [{thread_id}]: current_search content={context.get('current_search')}")
    
    # Base parameters
    params = {
        "limit": 10,
        "offset": 0,
        "filters": {},
        "search_strategies": ["exact_match", "fuzzy_match"],
        "ranking_factors": {},
        "exclusions": []
    }
    
    # Build filters based on intent
    if intent == "search_companies" or intent == "explore_company":
        # New search or specific company
        filters = {}
        
        if context["target_industry"]:
            filters["industry"] = context["target_industry"]
            params["search_strategies"].append("semantic_search")
        
        if context["location"]:
            filters["location"] = context["location"]
        
        if context["company_type"]:
            filters["company_type"] = context["company_type"]
        
        if context["specific_company"]:
            filters["company_name"] = context["specific_company"]
            params["limit"] = 5
            params["search_strategies"] = ["exact_match"]
        
        params["filters"] = filters
        
    elif intent == "get_more_results":
        # CRITICAL FIX: Use the correct field name that we know exists
        current_search = context.get("current_search")
        
        if current_search:
            print(f"🔍 SEARCH DEBUG [{thread_id}]: Found current_search for continuation: {current_search}")
            
            # Use the current search criteria
            params["filters"] = current_search.copy()
            
            # Remove metadata fields that shouldn't be filters
            metadata_fields = ["created_at", "search_type", "last_updated"]
            for meta_key in metadata_fields:
                params["filters"].pop(meta_key, None)
            
            params["offset"] = len(context.get("shown_companies", []))
            
            # Handle exclusions
            shown_names = context.get("shown_company_names", [])
            if isinstance(shown_names, set):
                params["exclusions"] = list(shown_names)
            elif isinstance(shown_names, list):
                params["exclusions"] = shown_names
            else:
                params["exclusions"] = []
            
            logger.info(f"[{thread_id}] Continuing search with criteria: {params['filters']}")
            logger.info(f"[{thread_id}] Excluding {len(params['exclusions'])} previously shown companies")
        else:
            # This should not happen based on our debug logs, but keep as fallback
            logger.error(f"[{thread_id}] UNEXPECTED: No current search found despite debug showing it exists!")
            print(f"🔍 SEARCH ERROR [{thread_id}]: current_search missing - context keys: {list(context.keys())}")
            params["filters"] = {"industry": "Technology"}
    
    elif intent == "refine_search":
        # Refinement - merge with current search
        current_search = context.get("current_search")
        
        if current_search:
            print(f"🔍 SEARCH DEBUG [{thread_id}]: Found current_search for refinement: {current_search}")
            
            params["filters"] = current_search.copy()
            
            # Remove metadata fields
            metadata_fields = ["created_at", "search_type", "last_updated"]
            for meta_key in metadata_fields:
                params["filters"].pop(meta_key, None)
            
            # Override with new criteria
            if context["target_industry"]:
                params["filters"]["industry"] = context["target_industry"]
            if context["location"]:
                params["filters"]["location"] = context["location"]
            if context["company_type"]:
                params["filters"]["company_type"] = context["company_type"]
            
            # Reset offset for refined search
            params["offset"] = 0
            logger.info(f"[{thread_id}] Refining search with updated criteria: {params['filters']}")
        else:
            # No existing search - treat as new search
            logger.info(f"[{thread_id}] No current search to refine, treating as new search")
            params = _build_search_parameters({**context, "intent": "search_companies"}, thread_id)
    
    # Adjust parameters based on confidence
    if context["confidence"] < 0.6:
        params["search_strategies"].append("broad_search")
        params["limit"] = min(params["limit"], 7)
    
    # Add ranking factors
    params["ranking_factors"] = {
        "relevance_weight": 0.4,
        "recency_weight": 0.2,
        "completeness_weight": 0.2,
        "user_preference_weight": 0.2
    }
    
    # Clean empty filters
    params["filters"] = {k: v for k, v in params["filters"].items() if v}
    
    logger.info(f"[{thread_id}] Search parameters built: {json.dumps(params, indent=2)}")
    
    return params

async def _execute_multi_strategy_search(params: Dict[str, Any], thread_id: str) -> Dict[str, Any]:
    """Execute search using multiple strategies with fallbacks"""
    
    search_start = time.time()  # ✅ ADD TIMING
    logger.info(f"[{thread_id}] Executing multi-strategy search")
    
    search_results = {
        "companies": [],
        "strategy_results": {},
        "performance_metrics": {},
        "errors": [],
        "source": "unknown"
    }
    
    # Try Supabase first
    supabase_client, supabase_error = get_supabase_client()
    
    if supabase_client:
        logger.info(f"[{thread_id}] Using Supabase for search")
        try:
            supabase_results = await _search_supabase_multi_strategy(
                supabase_client, params, thread_id
            )
            search_results.update(supabase_results)
            search_results["source"] = "supabase"
            
            if search_results["companies"]:
                logger.info(f"[{thread_id}] Supabase search successful: {len(search_results['companies'])} results")
                search_time = time.time() - search_start  # ✅ ADD TIMING
                print(f"🔍 SEARCH TIMING: Total search took {search_time:.2f}s")  # ✅ ADD TIMING
                return search_results
            
        except Exception as e:
            error_msg = f"Supabase search failed: {str(e)}"
            logger.error(f"[{thread_id}] {error_msg}")
            search_results["errors"].append(error_msg)
    
    # Fallback to local search
    logger.info(f"[{thread_id}] Falling back to local search")
    try:
        local_results = await _search_local_multi_strategy(params, thread_id)
        search_results.update(local_results)
        search_results["source"] = "local_fallback"
        
        logger.info(f"[{thread_id}] Local search completed: {len(search_results['companies'])} results")
        
    except Exception as e:
        error_msg = f"Local search failed: {str(e)}"
        logger.error(f"[{thread_id}] {error_msg}")
        search_results["errors"].append(error_msg)
    
    search_time = time.time() - search_start  # ✅ ADD TIMING
    print(f"🔍 SEARCH TIMING: Total search took {search_time:.2f}s")  # ✅ ADD TIMING
    
    return search_results

async def _search_supabase_multi_strategy(client: Client, params: Dict[str, Any], thread_id: str) -> Dict[str, Any]:
    """Execute Supabase search with multiple strategies"""
    
    strategies = params["search_strategies"]
    filters = params["filters"]
    
    strategy_results = {}
    all_companies = []
    
    for strategy in strategies:
        strategy_start = time.time()
        
        try:
            logger.debug(f"[{thread_id}] Executing strategy: {strategy}")
            
            if strategy == "exact_match":
                companies = await _supabase_exact_match(client, filters, params)
            elif strategy == "fuzzy_match":
                companies = await _supabase_fuzzy_match(client, filters, params)
            elif strategy == "semantic_search":
                companies = await _supabase_semantic_search(client, filters, params)
            elif strategy == "broad_search":
                companies = await _supabase_broad_search(client, filters, params)
            else:
                companies = []
            
            strategy_time = time.time() - strategy_start
            
            strategy_results[strategy] = {
                "count": len(companies),
                "execution_time": strategy_time,
                "success": True
            }
            
            # Add strategy weight to companies
            for company in companies:
                company["search_strategy"] = strategy
                company["strategy_weight"] = SEARCH_STRATEGIES[strategy]["weight"]
            
            all_companies.extend(companies)
            
            logger.debug(f"[{thread_id}] Strategy {strategy}: {len(companies)} results in {strategy_time:.3f}s")
            
        except Exception as e:
            strategy_time = time.time() - strategy_start
            strategy_results[strategy] = {
                "count": 0,
                "execution_time": strategy_time,
                "success": False,
                "error": str(e)
            }
            
            logger.warning(f"[{thread_id}] Strategy {strategy} failed: {e}")
    
    return {
        "companies": all_companies,
        "strategy_results": strategy_results,
        "performance_metrics": _calculate_performance_metrics(strategy_results)
    }

async def _supabase_exact_match(client: Client, filters: Dict, params: Dict) -> List[Dict]:
    """Exact match search in Supabase"""
    
    query = client.table("companies").select("*")
    
    # Apply exclusions FIRST - FIX: Corrected syntax for exclusion logic
    exclusions = params.get("exclusions", [])
    if exclusions:
        logger.info(f"Applying Supabase exclusions: {exclusions}")
        # Use simple approach - apply multiple NOT LIKE filters
        for name in exclusions:
            if name and name.strip():
                # Clean the name and apply exclusion
                clean_name = name.strip().replace("'", "''")  # Escape single quotes
                query = query.filter("name", "not.ilike", f"%{clean_name}%")
    
    # Apply exact filters
    if filters.get("company_name"):
        query = query.ilike("name", f"%{filters['company_name']}%")
    
    if filters.get("location"):
        query = query.ilike("location", f"%{filters['location']}%")
    
    if filters.get("company_type"):
        query = query.eq("company_type", filters["company_type"])
    
    if filters.get("industry"):
        # Exact industry match
        query = query.or_(f"industry.ilike.%{filters['industry']}%,product_or_technology_area.ilike.%{filters['industry']}%")
    
    # Apply limit and offset
    limit = params.get("limit", 10)
    offset = params.get("offset", 0)
    query = query.limit(limit).offset(offset)
    
    try:
        result = query.execute()
        companies = result.data or []
        logger.info(f"Supabase exact match returned {len(companies)} companies")
        return companies
    except Exception as e:
        logger.error(f"Supabase exact match query failed: {e}")
        # Fallback: try without complex exclusions
        simple_query = client.table("companies").select("*").limit(limit)
        try:
            fallback_result = simple_query.execute()
            companies = fallback_result.data or []
            # Apply exclusions manually as a safety net
            if exclusions:
                companies = _apply_exclusions_safely(companies, exclusions, "supabase_fallback")
            return companies
        except:
            return []

async def _supabase_fuzzy_match(client: Client, filters: Dict, params: Dict) -> List[Dict]:
    """Fuzzy match search with variations"""
    
    companies = []
    exclusions = params.get("exclusions", [])
    
    if filters.get("industry"):
        # Generate industry variations using Gemini
        variations = await _get_industry_variations(filters["industry"])
        
        for variation in variations[:3]:  # Limit variations to avoid too many queries
            query = client.table("companies").select("*")
            
            # Apply exclusions FIRST - FIX: Corrected syntax
            if exclusions:
                for name in exclusions:
                    if name and name.strip():
                        clean_name = name.strip().replace("'", "''")
                        query = query.filter("name", "not.ilike", f"%{clean_name}%")
            
            query = query.or_(f"industry.ilike.%{variation}%,product_or_technology_area.ilike.%{variation}%")
            
            # Apply other filters
            if filters.get("location"):
                query = query.ilike("location", f"%{filters['location']}%")
            
            if filters.get("company_type"):
                query = query.eq("company_type", filters["company_type"])
            
            limit = params.get("limit", 10)
            query = query.limit(limit)
            
            result = query.execute()
            companies.extend(result.data or [])
    
    return companies

async def _supabase_semantic_search(client: Client, filters: Dict, params: Dict) -> List[Dict]:
    """Semantic search using enhanced keywords"""
    
    if not filters.get("industry"):
        return []
    
    # Generate semantic keywords
    semantic_keywords = await _generate_semantic_keywords(filters["industry"])
    exclusions = params.get("exclusions", [])
    
    query = client.table("companies").select("*")
    
    # Apply exclusions FIRST - FIX: Corrected syntax
    if exclusions:
        for name in exclusions:
            if name and name.strip():
                clean_name = name.strip().replace("'", "''")
                query = query.filter("name", "not.ilike", f"%{clean_name}%")
    
    # Build OR condition with semantic keywords
    or_conditions = []
    for keyword in semantic_keywords[:5]:  # Limit keywords
        or_conditions.append(f"industry.ilike.%{keyword}%")
        or_conditions.append(f"product_or_technology_area.ilike.%{keyword}%")
        or_conditions.append(f"description.ilike.%{keyword}%")
    
    if or_conditions:
        query = query.or_(",".join(or_conditions))
    
    # Apply other filters
    if filters.get("location"):
        query = query.ilike("location", f"%{filters['location']}%")
    
    if filters.get("company_type"):
        query = query.eq("company_type", filters["company_type"])
    
    limit = params.get("limit", 10)
    query = query.limit(limit)
    
    result = query.execute()
    
    return result.data or []

async def _supabase_broad_search(client: Client, filters: Dict, params: Dict) -> List[Dict]:
    """Broad search when specific criteria don't yield results"""
    
    query = client.table("companies").select("*")
    exclusions = params.get("exclusions", [])
    
    # Apply exclusions FIRST - FIX: Corrected syntax
    if exclusions:
        for name in exclusions:
            if name and name.strip():
                clean_name = name.strip().replace("'", "''")
                query = query.filter("name", "not.ilike", f"%{clean_name}%")
    
    # Very broad criteria
    if filters.get("location"):
        query = query.ilike("location", f"%{filters['location']}%")
    elif filters.get("company_type"):
        query = query.eq("company_type", filters["company_type"])
    else:
        # Default to technology companies
        query = query.or_("industry.ilike.%Technology%,industry.ilike.%Software%")
    
    limit = params.get("limit", 15)  # Slightly more for broad search
    query = query.limit(limit)
    
    result = query.execute()
    
    return result.data or []

async def _search_local_multi_strategy(params: Dict[str, Any], thread_id: str) -> Dict[str, Any]:
    """Enhanced fallback search with LLM-powered company generation"""
    
    logger.info(f"[{thread_id}] Executing local search strategies with LLM fallback")
    
    try:
        filters = params.get("filters", {})
        exclusions = params.get("exclusions", [])
        limit = params.get("limit", 10)
        
        companies = []
        
        # First try: Use existing ontology if available
        try:
            from ontologies.global_sme_ontology import GlobalSMEOntology
            ontology = GlobalSMEOntology()
            
            if filters.get("company_name"):
                # Specific company search
                companies = ontology.search_companies(
                    query=filters["company_name"],
                    fuzzy_match=True,
                    exclude_companies=exclusions
                )
            else:
                # General search
                companies = ontology.find_matching_companies(
                    industry=filters.get("industry", ""),
                    location=filters.get("location"),
                    company_type=filters.get("company_type"),
                    exclude_companies=exclusions,
                    limit=limit
                )
            
            logger.info(f"[{thread_id}] Ontology search returned {len(companies)} companies")
            
            # If ontology returned good results, use them
            if len(companies) >= limit // 2:  # If we got at least half of what we wanted
                return {
                    "companies": companies,
                    "strategy_results": {"ontology_search": {"count": len(companies), "success": True}},
                    "performance_metrics": {"overall_score": 0.7}
                }
                
        except Exception as e:
            logger.info(f"[{thread_id}] Ontology search failed or unavailable: {e}")
        
        # Second try: LLM-powered generation for better results
        industry = filters.get("industry", "Technology")
        location = filters.get("location")
        
        logger.info(f"[{thread_id}] Using LLM to generate companies for {industry}")
        llm_companies = await _llm_generate_companies(
            industry=industry,
            location=location, 
            limit=limit,
            exclusions=exclusions,
            thread_id=thread_id
        )
        
        if llm_companies:
            companies.extend(llm_companies)
            
        # Apply exclusions manually as final safety check
        if exclusions and companies:
            exclusion_names_lower = [name.lower() for name in exclusions]
            companies = [
                company for company in companies 
                if company.get("name", "").lower() not in exclusion_names_lower
            ]
            logger.info(f"[{thread_id}] Applied exclusions: {len(exclusions)} excluded, {len(companies)} remaining")
        
        # Limit results
        companies = companies[:limit]
        
        return {
            "companies": companies,
            "strategy_results": {
                "local_search": {"count": len(companies), "success": True},
                "llm_generation": {"used": bool(llm_companies), "count": len(llm_companies)}
            },
            "performance_metrics": {"overall_score": 0.8}  # LLM search gets good score
        }
        
    except Exception as e:
        logger.error(f"[{thread_id}] Local search with LLM fallback failed: {e}")
        return {
            "companies": [],
            "strategy_results": {"local_search": {"count": 0, "success": False, "error": str(e)}},
            "performance_metrics": {"overall_score": 0.0}
        }

async def _get_industry_variations(industry: str) -> List[str]:
    """Generate industry variations using Gemini"""
    
    try:
        prompt = f"""Generate 5 search variations for this industry: "{industry}"

For example:
- "EV industry" → ["Electric Vehicle", "EV", "E-mobility", "Electric Cars"]
- "AI" → ["Artificial Intelligence", "Machine Learning", "Deep Learning"]

Return ONLY a JSON array: ["variation1", "variation2", ...]"""

        response = await llm.ainvoke(prompt)
        content = response.content
        
        # Extract JSON array
        import re
        json_match = re.search(r'\[.*\]', content, re.DOTALL)
        if json_match:
            variations = json.loads(json_match.group())
            return variations[:6]  # Limit variations
            
    except Exception as e:
        logger.warning(f"Failed to get industry variations: {e}")
    
    # Fallback to simple variations
    return [industry, industry.lower(), industry.upper()]

async def _generate_semantic_keywords(industry: str) -> List[str]:
    """Generate semantic keywords for enhanced search"""
    
    try:
        prompt = f"""Generate semantic keywords related to "{industry}" for company search.

Include:
1. Related technologies
2. Common business models
3. Key applications
4. Similar industries

Return ONLY a JSON array of 8-10 keywords: ["keyword1", "keyword2", ...]"""

        response = await llm.ainvoke(prompt)
        content = response.content
        
        import re
        json_match = re.search(r'\[.*\]', content, re.DOTALL)
        if json_match:
            keywords = json.loads(json_match.group())
            return keywords[:10]
            
    except Exception as e:
        logger.warning(f"Failed to generate semantic keywords: {e}")
    
    # Simple fallback
    return [industry, f"{industry} technology", f"{industry} solutions"]

def _apply_exclusions_safely(companies: List[Dict], exclusions: List[str], thread_id: str) -> List[Dict]:
    """Apply exclusions with robust name matching"""
    
    if not exclusions or not companies:
        return companies
    
    # Normalize exclusion names for better matching
    normalized_exclusions = set()
    for name in exclusions:
        if name:  # Skip empty names
            # Add multiple variations for robust matching
            normalized_exclusions.add(name.lower().strip())
            # Also add version without common suffixes
            clean_name = name.lower().strip().replace(" inc", "").replace(" ltd", "").replace(" b.v.", "")
            normalized_exclusions.add(clean_name)
    
    logger.info(f"[{thread_id}] Applying exclusions: {list(normalized_exclusions)}")
    
    filtered_companies = []
    excluded_count = 0
    
    for company in companies:
        company_name = company.get("name", "").lower().strip()
        if not company_name:
            continue
            
        # Check if this company should be excluded
        should_exclude = False
        for exclusion in normalized_exclusions:
            if exclusion in company_name or company_name in exclusion:
                should_exclude = True
                excluded_count += 1
                logger.debug(f"[{thread_id}] Excluding {company_name} (matches {exclusion})")
                break
        
        if not should_exclude:
            filtered_companies.append(company)
    
    logger.info(f"[{thread_id}] Exclusion filter: {excluded_count} excluded, {len(filtered_companies)} remaining")
    
    return filtered_companies

async def _llm_generate_companies(industry: str, location: str = None, limit: int = 5, exclusions: List[str] = None, thread_id: str = "unknown") -> List[Dict]:
    """Generate companies using LLM when database search fails"""
    
    logger.info(f"[{thread_id}] Generating companies via LLM for industry: {industry}")
    
    exclusions_text = ""
    if exclusions:
        exclusions_text = f"\n\nEXCLUDE these companies (already shown): {', '.join(exclusions)}"
    
    location_text = ""
    if location and location.lower() != "remote":
        location_text = f" based in or with significant presence in {location}"
    
    prompt = f"""Generate {limit} real, well-known companies in the {industry} industry{location_text}.

Focus on companies that are:
1. Actually operating in {industry}  
2. Well-established and legitimate
3. Currently active (not defunct)
4. Diverse in size (mix of startups, scale-ups, and established companies)
5. Geographically diverse unless location specified{exclusions_text}

For each company, provide accurate information:
- name: Exact company name
- industry: "{industry}" (use exactly this)
- location: "City, Country" format  
- description: 1-2 sentence description of what they do
- size: "startup", "scaleup", "mid-size", or "enterprise"

Return ONLY a JSON array:
[
  {{
    "name": "Company Name",
    "industry": "{industry}",
    "location": "City, Country", 
    "description": "Brief description of what the company does and their focus area.",
    "size": "startup|scaleup|mid-size|enterprise",
    "website": "https://company.com"
  }}
]

Generate companies that are genuinely in {industry}, not generic technology companies."""

    try:
        response = await llm.ainvoke(prompt)
        content = response.content
        
        # Extract JSON array
        import re
        json_match = re.search(r'\[.*\]', content, re.DOTALL)
        if json_match:
            companies = json.loads(json_match.group())
            
            # Add metadata for tracking and ensure industry consistency
            for company in companies:
                company["source"] = "llm_generated"
                company["generated_for"] = industry
                company["generated_at"] = datetime.now().isoformat()
                # Ensure industry field matches the search
                company["industry"] = industry
            
            logger.info(f"[{thread_id}] LLM generated {len(companies)} companies for {industry}")
            return companies
            
    except Exception as e:
        logger.error(f"[{thread_id}] LLM company generation failed: {e}")
    
    # Fallback to empty list
    return []

def _post_process_search_results(results: Dict, params: Dict, context: Dict, thread_id: str) -> Dict[str, Any]:
    """Post-process and rank search results"""
    
    logger.info(f"[{thread_id}] Post-processing {len(results.get('companies', []))} search results")
    
    companies = results.get("companies", [])
    
    if not companies:
        return {
            "success": False,
            "companies": [],
            "total_count": 0,
            "processing_info": {
                "deduplication": {"original": 0, "final": 0},
                "ranking": {"applied": False},
                "filtering": {"applied": False}
            }
        }
    
    # Deduplication
    original_count = len(companies)
    deduplicated_companies = _deduplicate_companies(companies, thread_id)
    
    # Apply exclusions
    exclusions = params.get("exclusions", [])
    if exclusions:
        deduplicated_companies = [
            c for c in deduplicated_companies 
            if c.get("name", "").lower() not in [e.lower() for e in exclusions]
        ]
    
    # Ranking
    ranked_companies = _rank_companies(deduplicated_companies, params, context, thread_id)
    
    # Apply limit
    limit = params.get("limit", 10)
    final_companies = ranked_companies[:limit]
    
    processing_info = {
        "deduplication": {
            "original": original_count,
            "after_dedup": len(deduplicated_companies),
            "final": len(final_companies)
        },
        "ranking": {"applied": True, "factors": list(params.get("ranking_factors", {}).keys())},
        "filtering": {"applied": bool(exclusions), "exclusions_count": len(exclusions)}
    }
    
    logger.info(f"[{thread_id}] Processing complete: {original_count} → {len(final_companies)} companies")
    
    return {
        "success": True,
        "companies": final_companies,
        "total_count": len(final_companies),
        "processing_info": processing_info,
        "performance_metrics": results.get("performance_metrics", {}),
        "strategy_results": results.get("strategy_results", {}),
        "source": results.get("source", "unknown")
    }

def _deduplicate_companies(companies: List[Dict], thread_id: str) -> List[Dict]:
    """Remove duplicate companies based on name similarity"""
    
    seen_names = set()
    deduplicated = []
    
    for company in companies:
        name = company.get("name", "").lower().strip()
        if not name:
            continue
        
        # Simple deduplication by normalized name
        if name not in seen_names:
            seen_names.add(name)
            deduplicated.append(company)
    
    logger.debug(f"[{thread_id}] Deduplication: {len(companies)} → {len(deduplicated)}")
    
    return deduplicated

def _rank_companies(companies: List[Dict], params: Dict, context: Dict, thread_id: str) -> List[Dict]:
    """Rank companies based on relevance and other factors"""
    
    ranking_factors = params.get("ranking_factors", {})
    
    for company in companies:
        score = 0.0
        
        # Strategy weight
        strategy_weight = company.get("strategy_weight", 0.5)
        score += strategy_weight * 0.3
        
        # Relevance score (basic implementation)
        relevance_score = _calculate_relevance_score(company, context)
        score += relevance_score * ranking_factors.get("relevance_weight", 0.4)
        
        # Completeness score
        completeness_score = _calculate_completeness_score(company)
        score += completeness_score * ranking_factors.get("completeness_weight", 0.2)
        
        # Add other ranking factors as needed
        
        company["relevance_score"] = score
    
    # Sort by relevance score
    ranked = sorted(companies, key=lambda x: x.get("relevance_score", 0), reverse=True)
    
    logger.debug(f"[{thread_id}] Companies ranked by relevance")
    
    return ranked

def _calculate_relevance_score(company: Dict, context: Dict) -> float:
    """Calculate relevance score for a company"""
    
    score = 0.5  # Base score
    
    # Industry match
    target_industry = (context.get("target_industry") or "").lower()
    company_industry = (company.get("industry") or "").lower()
    
    if target_industry and target_industry in company_industry:
        score += 0.3
    
    # Location match
    target_location = (context.get("location") or "").lower()
    company_location = (company.get("location") or "").lower()
    
    if target_location and target_location in company_location:
        score += 0.2
    
    return min(score, 1.0)

def _calculate_completeness_score(company: Dict) -> float:
    """Calculate completeness score based on available data"""
    
    required_fields = ["name", "industry", "location", "description"]
    optional_fields = ["company_type", "size", "website", "founded"]
    
    required_score = sum(1 for field in required_fields if company.get(field))
    optional_score = sum(1 for field in optional_fields if company.get(field))
    
    completeness = (required_score / len(required_fields)) * 0.7 + (optional_score / len(optional_fields)) * 0.3
    
    return completeness

def _calculate_performance_metrics(strategy_results: Dict) -> Dict[str, Any]:
    """Calculate performance metrics from strategy results"""
    
    total_time = sum(r.get("execution_time", 0) for r in strategy_results.values())
    successful_strategies = sum(1 for r in strategy_results.values() if r.get("success", False))
    total_strategies = len(strategy_results)
    
    # Performance classification
    if total_time <= PERFORMANCE_THRESHOLDS["fast_response"]:
        performance_class = "fast"
    elif total_time <= PERFORMANCE_THRESHOLDS["acceptable_response"]:
        performance_class = "acceptable"
    else:
        performance_class = "slow"
    
    return {
        "total_execution_time": total_time,
        "successful_strategies": successful_strategies,
        "total_strategies": total_strategies,
        "success_rate": successful_strategies / total_strategies if total_strategies > 0 else 0,
        "performance_class": performance_class,
        "overall_score": (successful_strategies / total_strategies) * (1 if performance_class == "fast" else 0.8 if performance_class == "acceptable" else 0.6)
    }

def _update_state_with_search_results(state: ConversationState, results: Dict, params: Dict, thread_id: str):
    """Update state with comprehensive search results"""
    
    state["query_results"] = {
        "companies": results.get("companies", []),
        "search_params": params,
        "total_count": results.get("total_count", 0),
        "source": results.get("source", "unknown"),
        "success": results.get("success", False),
        "performance_metrics": results.get("performance_metrics", {}),
        "processing_info": results.get("processing_info", {}),
        "strategy_results": results.get("strategy_results", {})
    }
    
    # Add error information if present
    if "errors" in results:
        state["query_results"]["errors"] = results["errors"]

def _log_search_context(context: Dict[str, Any], thread_id: str):
    """Log comprehensive search context"""
    
    logger.info(f"[{thread_id}] SEARCH CONTEXT:")
    logger.info(f"  Intent: {context['intent']}")
    logger.info(f"  Confidence: {context['confidence']:.3f}")
    logger.info(f"  Industry: {context.get('target_industry', 'None')}")
    logger.info(f"  Location: {context.get('location', 'None')}")
    logger.info(f"  Company Type: {context.get('company_type', 'None')}")
    logger.info(f"  Specific Company: {context.get('specific_company', 'None')}")
    logger.info(f"  Is Continuation: {context['is_continuation']}")
    logger.info(f"  Is Refinement: {context['is_refinement']}")
    logger.info(f"  Shown Companies: {len(context['shown_companies'])}")

def _log_search_completion(results: Dict, search_time: float, thread_id: str):
    """Log search completion with performance metrics"""
    
    logger.info(f"\n{'='*60}")
    logger.info(f"SEARCH COMPLETION SUMMARY")
    logger.info(f"Thread ID: {thread_id}")
    logger.info(f"Success: {results.get('success', False)}")
    logger.info(f"Companies Found: {len(results.get('companies', []))}")
    logger.info(f"Total Search Time: {search_time:.3f}s")
    logger.info(f"Source: {results.get('source', 'unknown')}")
    
    performance = results.get("performance_metrics", {})
    if performance:
        logger.info(f"Performance Class: {performance.get('performance_class', 'unknown')}")
        logger.info(f"Success Rate: {performance.get('success_rate', 0):.2%}")
    
    processing = results.get("processing_info", {})
    if processing:
        dedup = processing.get("deduplication", {})
        logger.info(f"Deduplication: {dedup.get('original', 0)} → {dedup.get('final', 0)}")
    
    logger.info(f"{'='*60}\n")