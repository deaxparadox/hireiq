# Current Architecture Overview

## LangGraph Workflow - 10 Nodes

```
Entry → check_user → extraction → normalization → context_memory → routing → [search|clarification|response_generation] → response_generation → feedback → END
```

## Node Summaries

### **Node 1: check_user**
- **Purpose**: Determines if user is new or returning
- **File**: `backend/graph/nodes/user_check.py`
- **Routes**: New users → `extraction`, Returning users → `response_generation`

### **Node 2: extraction**
- **Purpose**: Uses Gemini LLM to extract intent and entities from user message
- **File**: `backend/graph/nodes/extraction.py`
- **Process**: Extracts 27 different profile fields, performs intent classification, assigns confidence scores
- **LLM Used**: Google Gemini 2.5 Flash-Lite
- **Routes to**: → `normalization`

### **Node 3: normalization**
- **Purpose**: Normalizes extracted fields using comprehensive taxonomy system
- **File**: `backend/graph/nodes/normalization.py`
- **Process**: Maps raw values to standardized forms using international standards
- **Ontology Files Used**:
  - **Core Schema Manager**: `backend/ontologies/schema_manager.py`
  - **Education Taxonomy**: `backend/ontologies/education_taxonomy_comprehensive.json` (180+ fields, ISCED-F 2013)
  - **Industry Taxonomy**: `backend/ontologies/industry_taxonomy_comprehensive.json` (1200+ industries, NAICS 2022 & NACE Rev.2.1)
  - **Education-to-Profession Mapping**: `backend/ontologies/education_to_profession_comprehensive.json` (850+ pathways)
  - **Profession-to-Industry Mapping**: `backend/ontologies/profession_to_industry_comprehensive.json`
  - **Professional Domains**: `backend/ontologies/professional_domains.json`
- **Example**: "civil engineering" → "Civil Engineering", "fintech" → "Financial Technology"
- **Routes to**: → `context_memory`

### **Node 4: context_memory**
- **Purpose**: Updates conversation context and manages state
- **Process**: Increments turn count, manages search context, stores extracted fields for search use only
- **File**: `backend/graph/nodes/context_memory.py`
- **Routes to**: → `routing`

### **Node 5: routing**
- **Purpose**: Makes intelligent routing decisions based on intent and context
- **File**: `backend/graph/nodes/routing.py`
- **Routes**:
  - **High confidence + search intent** → `search`
  - **Low confidence or missing info** → `clarification`
  - **Non-search intents** → `response_generation`

### **Node 6: search** (Primary Route)
- **Purpose**: Multi-strategy company search with ontology-enhanced matching
- **File**: `backend/graph/nodes/search.py`
- **Process**: Supabase database search → LLM fallback → Local JSON fallback
- **Ontology Files Used**:
  - **Professional Context Service**: `backend/services/professional_context_service.py`
  - **Industry Schema**: `backend/ontologies/industry_schema.json` (legacy compatibility)
  - **Comprehensive taxonomies** for enhanced matching and fallback
- **Output**: Up to 10 companies with search metadata and relevance scores
- **Routes to**: → `post_search_context`

### **Node 7: post_search_context**
- **Purpose**: Updates context after search completion
- **File**: `backend/graph/nodes/post_search_context.py`
- **Key Fix**: Prevents "show me more" from repeating same companies
- **Routes to**: → `enrichment` (FORCED)

### **Node 8: enrichment**
- **Purpose**: Enhances search results with personalized match reasons and insights
- **File**: `backend/graph/nodes/enrichment.py`
- **Process**: Uses professional context to generate match reasons, calculates relevance scores, sorts by relevance
- **Services Used**:
  - **Professional Context Service**: `backend/services/professional_context_service.py`
  - Leverages comprehensive taxonomies for personalized matching explanations
- **Routes to**: → `response_generation`

### **Node 9: response_generation**
- **Purpose**: Generates contextual natural language responses
- **File**: `backend/graph/nodes/response.py`
- **Process**: Uses LLM to generate personalized responses, creates panel_data for frontend
- **LLM Used**: Google Gemini 2.5 Flash-Lite
- **Routes to**: → `feedback`

### **Node 10: feedback**
- **Purpose**: Processes interaction completion and learning
- **File**: `backend/graph/nodes/feedback.py`
- **Process**: Adds AI response to messages, cleans up temporary state, tracks metrics
- **Routes to**: → **END**

## Example Processing Flow

**User Input**: "I have studied civil engineering and wanted to work for the government sector in the netherlands. Where can I find jobs for me?"

1. **check_user**: Routes to extraction (new user)
2. **extraction**: Gemini extracts education="civil engineering", industry="government", location="netherlands"
3. **normalization**: Uses comprehensive taxonomies:
   - education="civil engineering" → normalized using education_taxonomy_comprehensive.json
   - industry="government" → "Government & Public Administration" (NAICS/NACE standards)
   - location="netherlands" → "Netherlands" (standardized)
4. **context_memory**: Updates conversation context, stores normalized fields for search context
5. **routing**: High confidence + search intent → routes to search  
6. **search**: Multi-strategy search with ontology enhancement:
   - Uses professional_context_service.py to map civil engineering + government sector
   - Searches Supabase database for relevant companies in Netherlands
   - Finds 15 government infrastructure companies
7. **post_search_context**: Updates shown companies list to prevent duplicates in future searches
8. **enrichment**: Uses professional context to generate match reasons:
   - "Infrastructure expertise matches government sector needs"
   - "Civil engineering background aligns with public works projects"
9. **response_generation**: Creates personalized response highlighting relevant companies
10. **feedback**: Logs interaction metrics and completes workflow

## Comprehensive Ontology System

### **Core Files and Their Usage:**

#### **1. Schema Manager** (`backend/ontologies/schema_manager.py`)
- **Used in**: Node 3 (normalization)
- **Purpose**: Central orchestrator for all taxonomy operations
- **Features**: 4-level fallback system, confidence scoring, field validation
- **Integration**: Called by normalization node to process all extracted fields

#### **2. Education Taxonomy** (`backend/ontologies/education_taxonomy_comprehensive.json`)
- **Standard**: ISCED-F 2013 (International Standard Classification of Education - Fields)
- **Contains**: 180+ education fields with detailed classifications
- **Used in**: Normalization node when processing education-related fields
- **Example**: "civil engineering" → "Engineering and engineering trades > Civil engineering"

#### **3. Industry Taxonomy** (`backend/ontologies/industry_taxonomy_comprehensive.json`)
- **Standards**: NAICS 2022 (North American) & NACE Rev.2.1 (European)
- **Contains**: 1200+ industries with hierarchical classifications
- **Used in**: Normalization and search nodes for industry matching
- **Example**: "fintech" → "Financial Technology" with NAICS code 541511

#### **4. Education-to-Profession Mapping** (`backend/ontologies/education_to_profession_comprehensive.json`)
- **Contains**: 850+ pathways linking education fields to career paths
- **Used in**: Search and enrichment nodes for contextual matching
- **Example**: "Civil Engineering" → ["Infrastructure Engineer", "Project Manager", "Structural Engineer"]

#### **5. Profession-to-Industry Mapping** (`backend/ontologies/profession_to_industry_comprehensive.json`)
- **Purpose**: Maps specific professions to relevant industries
- **Used in**: Search node to expand search scope intelligently
- **Example**: "Civil Engineer" → ["Construction", "Government & Public Administration", "Utilities"]

#### **6. Professional Domains** (`backend/ontologies/professional_domains.json`)
- **Purpose**: High-level domain categorizations for broad matching
- **Used in**: Enrichment node for generating contextual insights
- **Contains**: Cross-cutting professional themes and specializations

#### **7. Professional Context Service** (`backend/services/professional_context_service.py`)
- **Used in**: Search and enrichment nodes
- **Purpose**: Leverages all taxonomies to provide intelligent context
- **Features**: Career pathway analysis, skill gap identification, industry transition recommendations

### **Ontology Usage Flow:**
1. **Extraction** → Raw user input parsed
2. **Normalization** → Schema manager + taxonomies clean and standardize fields  
3. **Search** → Professional context service uses mappings to find relevant companies
4. **Enrichment** → Context service generates personalized match explanations

## Key Strengths of Current System

1. **Mature Framework**: Uses battle-tested LangGraph with 10-node pipeline
2. **Comprehensive Ontologies**: International standards (NAICS, NACE, ISCED-F) eliminate tech bias
3. **State Persistence**: LangGraph handles checkpointing automatically
4. **Error Resilience**: Each node has error handling and graceful fallbacks
5. **Intelligent Normalization**: 4-level fallback system ensures field standardization
6. **Multi-Strategy Search**: Database + LLM + local fallbacks with ontology enhancement
7. **Context-Aware Routing**: Intelligent routing based on intent and confidence
8. **Personalized Enrichment**: Professional context service provides relevant match explanations
9. **Simplified UX**: Immediate search results without complex approval workflows
10. **Rich Context**: Full conversation history and context tracking

## Technical Architecture Highlights

### **Data Flow:**
- **Input**: Natural language queries
- **Processing**: LLM extraction → Ontology normalization → Context-aware search
- **Output**: Ranked companies with personalized match reasons

### **Ontology Integration:**
- **Normalization Layer**: Standardizes all extracted fields using comprehensive taxonomies
- **Search Enhancement**: Professional context service maps education → profession → industry
- **Personalization**: Context-aware matching explanations based on user background

### **Profile Management:**
- **Search Context**: Extracted fields used for immediate search personalization
- **Manual Entry**: Users control profile data through 27-field organized modal
- **Database Persistence**: Direct save via PUT `/user/profile` endpoint