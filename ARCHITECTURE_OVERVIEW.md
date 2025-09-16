🔄 Complete System Architecture Flow

  Let me trace through a realistic multi-turn conversation to show every component in action:

  Example: Multi-Turn Fintech Career Search

  User: "Show me fintech companies" → "With good work-life balance" → "And high salaries"

  ---
  🚀 Turn 1: "Show me fintech companies"

  1. Request Processing (main.py)

  POST /chat
  {
    "message": "Show me fintech companies",
    "thread_id": "user-123-conv"
  }
  - FastAPI receives request
  - Initializes/resumes conversation with LangGraph checkpointing
  - Thread-based state persistence activated

  2. Workflow Orchestration (workflow_refactored.py)

  check_user → extraction → normalization → context_memory →
  semantic_parser → action_inference → reference_resolver → 
  hybrid_routing → search → post_search_context → enrichment →
  response_generation → feedback → END

  3. User Check Node (nodes/user_check.py)

  # Detects returning vs new user
  state = {
    "thread_id": "user-123-conv",
    "is_returning_user": True,  # Found in database
    "user_greeting": "Welcome back!"
  }

  4. Extraction Node (nodes/extraction.py)

  🧠 Google Gemini LLM Call:
  # LLM prompt to Gemini 2.5 Flash-Lite
  message = "Show me fintech companies"
  entities = await extract_with_gemini(message)

  # Result:
  extracted_fields = {
    "target_industry": "fintech",
    "intent": "search_companies",
    "confidence": 0.89
  }

  # ✨ DIMENSION MAPPING - This is where 14 dimensions are created
  dimensions = map_to_10_dimensions(extracted_fields, message)
  # Uses pattern matching + semantic analysis
  dimensions = {
    "industry_alignment": {
      "score": 0.85,
      "confidence": 0.9,
      "triggers": ["fintech", "financial technology"],
      "field_triggers": ["target_industry"]
    },
    "reputation": {
      "score": 0.7,
      "confidence": 0.8,
      "triggers": ["companies", "established"],
      "field_triggers": ["company_search"]
    }
  }

  5. Normalization Node (nodes/normalization.py)

  🗃️ Ontology Cache Integration:
  # Uses cached ontology data from core/ontology_cache.py
  normalized_fields = normalize_fields(extracted_fields)

  # Ontology lookup:
  # "fintech" → NAICS 2022 mapping → "Financial Technology"
  # Uses industry_schema.json for standardization

  normalized_fields = {
    "target_industry": "Financial Technology",  # Standardized
    "search_type": "industry_based"
  }

  🔧 Fuzzy Correction Integration (if needed):
  # From core/fuzzy_correction.py - called during normalization
  if typos_detected:
    fuzzy_matcher = get_fuzzy_matcher()
    corrected = fuzzy_matcher.correct_text("fintech", "industry")
    # Uses ontology-based correction, not hardcoded typos

  6. Context Memory Node (nodes/context_memory.py)

  💾 The Heart of Multi-Turn State Management:
  # Get existing persistent dimensions (empty on turn 1)
  existing_dimensions = context.get("persistent_dimensions", {})

  # Merge new dimensions with existing (additive accumulation)
  merged_dimensions = _update_dimensions(
      existing_dimensions,  # {}
      {"new_dimensions": dimensions},  # From extraction
      context,
      thread_id
  )

  # Save persistent dimensions to conversation context
  context["persistent_dimensions"] = merged_dimensions

  # Update state for next nodes
  state["dimensions"] = merged_dimensions
  state["conversation_context"] = context

  7. Semantic Parser Node (nodes/semantic_parser.py)

  🧮 Embeddings Integration:
  # Uses core/embeddings.py for semantic analysis
  from sentence_transformers import SentenceTransformer

  message_embedding = get_embedding("Show me fintech companies")
  similarity_scores = calculate_semantic_similarity(
      message_embedding,
      previous_context_embeddings
  )

  semantic_analysis = {
    "action_signals": ["search", "browse"],
    "reference_patterns": [],
    "confidence_factors": {
      "semantic_clarity": 0.85,
      "intent_confidence": 0.89
    }
  }

  8. Action Inference Node (nodes/action_inference.py)

  # Analyzes conversation trajectory for intelligent routing
  trajectory_analysis = {
    "suggested_action": "search",
    "confidence": 0.92,
    "reasoning": "Clear industry specification, no previous context"
  }

  9. Hybrid Routing Node (nodes/hybrid_routing.py)

  # Multi-factor decision making
  routing_factors = {
    "intent_confidence": 0.89,    # 30% weight
    "semantic_analysis": 0.85,    # 25% weight  
    "action_inference": 0.92,     # 25% weight
    "context_state": 0.8          # 20% weight
  }

  # Decision: Route to SEARCH
  next_action = "search"

  10. Search Node (nodes/search.py)

  🔍 Multi-Strategy Company Search with 58-Column Comparison:
  # Search parameters from normalized fields + dimensions
  search_params = {
    "industry": "Financial Technology",
    "dimensions": merged_dimensions,  # Used for ranking
    "limit": 10
  }

  # 🗄️ Supabase Query with 58-Column Schema
  query = """
  SELECT companies.*, 
         industry_mappings.normalized_industry,
         company_metrics.*
  FROM companies 
  JOIN industry_mappings ON companies.industry_id = industry_mappings.id
  LEFT JOIN company_metrics ON companies.id = company_metrics.company_id
  WHERE industry_mappings.normalized_industry ILIKE '%Financial Technology%'
  """

  raw_companies = await supabase.rpc('search_companies_advanced', search_params)

  # 📊 DIMENSION-BASED SCORING (Key Innovation!)
  for company in raw_companies:
    # Score against each dimension using 58 company columns
    dimension_scores = {}

    for dim_name, dim_data in dimensions.items():
      if dim_name == "industry_alignment":
        # Use columns: industry, sub_industry, tags, description
        industry_score = calculate_industry_match(
          company['industry'],
          company['sub_industry'],
          company['tags'],
          dim_data['triggers']
        )
      elif dim_name == "reputation":
        # Use columns: funding_stage, employee_count, founded_year
        reputation_score = calculate_reputation_score(
          company['funding_stage'],
          company['employee_count'],
          company['founded_year']
        )

      dimension_scores[dim_name] = {
        "company_alignment": industry_score,
        "dimension_weight": dim_data['score']
      }

    # Final company score = weighted sum of dimension scores
    company['match_score'] = calculate_weighted_score(dimension_scores)

  # Sort by match_score and return top results
  companies = sorted(raw_companies, key=lambda x: x['match_score'], reverse=True)[:10]

  11. Response Generation (nodes/response.py)

  response = f"""
  I found {len(companies)} fintech companies that match your interests:

  🏢 **Top Matches:**
  1. Stripe - Payment processing leader (Match: 94%)
  2. Revolut - Digital banking platform (Match: 91%) 
  3. Plaid - Financial data connectivity (Match: 88%)

  These companies align well with financial technology and show strong market reputation. Would you like to refine your search or 
  learn more about any of these companies?
  """

  Turn 1 Final State:
  state = {
    "dimensions": {
      "industry_alignment": {"score": 0.85, "accumulated_turns": 1},
      "reputation": {"score": 0.7, "accumulated_turns": 1}
    },
    "query_results": {"companies": [10 companies]},
    "conversation_context": {
      "persistent_dimensions": {...},  # Saved for next turn
      "shown_companies": [10 companies],
      "search_history": [...]
    }
  }

  ---
  🔄 Turn 2: "With good work-life balance"

  LangGraph State Persistence

  - Automatic: Previous state loaded from SQLite checkpointer
  - Key: persistent_dimensions from context_memory preserved

  Extraction → New Dimensions

  extracted_fields = {
    "work_arrangement": "flexible",
    "company_culture": "work-life balance"
  }

  # NEW dimensions created
  new_dimensions = {
    "work_life_balance": {
      "score": 0.8,
      "confidence": 0.85,
      "triggers": ["work-life balance", "flexible", "balance"]
    }
  }

  Context Memory - CRITICAL ACCUMULATION

  # Load existing persistent dimensions
  existing_dimensions = {
    "industry_alignment": {"score": 0.85, "accumulated_turns": 1},
    "reputation": {"score": 0.7, "accumulated_turns": 1}
  }

  # ✨ ADDITIVE MERGING (The Fix!)
  merged_dimensions = _update_dimensions(existing_dimensions, new_dimensions)

  # Result: ACCUMULATED dimensions
  merged_dimensions = {
    "industry_alignment": {
      "score": 0.85,
      "accumulated_turns": 1  # Preserved from Turn 1
    },
    "reputation": {
      "score": 0.7,
      "accumulated_turns": 1  # Preserved from Turn 1  
    },
    "work_life_balance": {
      "score": 0.8,
      "accumulated_turns": 1  # New from Turn 2
    }
  }

  Search with Accumulated Dimensions

  # Now searches with ALL 3 dimensions
  search_params = {
    "industry": "Financial Technology",  # From turn 1
    "dimensions": merged_dimensions,     # All 3 dimensions!
    "refinement": "work_life_balance"
  }

  # Multi-dimensional scoring against 58 columns
  for company in companies:
    scores = {}

    # Industry alignment (from Turn 1)
    scores["industry_alignment"] = score_industry_match(company)

    # Reputation (from Turn 1)  
    scores["reputation"] = score_reputation(company)

    # Work-life balance (from Turn 2) - NEW!
    scores["work_life_balance"] = score_work_life_balance(
      company['benefits'],           # Column 23
      company['remote_policy'],      # Column 31
      company['culture_tags'],       # Column 44
      company['glassdoor_rating']    # Column 52
    )

    # Weighted final score using ALL dimensions
    company['match_score'] = calculate_multi_dimensional_score(scores)

  ---
  🔄 Turn 3: "And high salaries"

  Full Accumulation - All 3 Turns Combined

  # Final accumulated dimensions after all turns
  final_dimensions = {
    "industry_alignment": {"score": 0.85, "accumulated_turns": 1},
    "reputation": {"score": 0.7, "accumulated_turns": 1},
    "work_life_balance": {"score": 0.8, "accumulated_turns": 1},
    "compensation": {"score": 0.9, "accumulated_turns": 1}  # New from Turn 3
  }

  # Search uses ALL 4 dimensions for comprehensive matching

  ---
  🗃️ 58-Column Company Schema Integration

  The search node scores companies against accumulated dimensions using all available data:

  -- Sample of the 58 columns used for dimension scoring
  SELECT
    -- Basic Info (Columns 1-8)
    name, industry, sub_industry, description, founded_year, headquarters, website, logo_url,

    -- Size & Stage (Columns 9-16)
    employee_count, funding_stage, total_funding, valuation, revenue, growth_rate, market_cap, public_status,

    -- Culture & Benefits (Columns 17-24)  
    remote_policy, work_life_rating, benefits_rating, diversity_rating, culture_tags, glassdoor_rating, indeed_rating,
  benefits_list,

    -- Compensation (Columns 25-32)
    salary_min, salary_max, equity_offered, bonus_structure, compensation_rating, stock_options, pension_plan, insurance_coverage,

    -- Location & Flexibility (Columns 33-40)
    office_locations, remote_first, hybrid_policy, relocation_assistance, visa_sponsorship, international_presence, time_zones,
  travel_requirements,

    -- Technical & Innovation (Columns 41-48)
    tech_stack, innovation_score, rd_investment, patent_count, technology_focus, ai_usage, cloud_infrastructure,
  security_certifications,

    -- Market & Performance (Columns 49-56)
    market_position, competitive_advantage, customer_satisfaction, retention_rate, expansion_plans, partnership_network,
  acquisition_history, ipo_plans,

    -- Meta Information (Columns 57-58)
    last_updated, data_quality_score

  FROM companies;

  🎯 Key System Innovations

  1. Multi-Turn Dimension Accumulation: Dimensions persist and combine across turns
  2. Ontology-Based Normalization: Uses international standards (NAICS, ISCED-F)
  3. Fuzzy Correction: Ontology-aware typo correction, not hardcoded dictionaries
  4. 58-Column Comprehensive Scoring: Full company profile evaluation
  5. Embedding-Based Semantic Analysis: Context understanding beyond keywords
  6. LangGraph State Persistence: Automatic conversation state management
  7. Multi-Factor Routing: Intelligent decision making across multiple signals

  🚀 Result

  The user gets progressively refined results that satisfy ALL accumulated criteria:
  - ✅ Fintech companies (Turn 1)
  - ✅ With good work-life balance (Turn 2)
  - ✅ And high salaries (Turn 3)

  Each company is scored against all 4 dimensions using the comprehensive 58-column dataset, providing highly relevant,
  personalized career recommendations that evolve with the conversation!