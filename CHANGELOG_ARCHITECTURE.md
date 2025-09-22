# Architecture & System Development Changelog

System architecture, workflow improvements, and infrastructure changes for the Career Advisor Bot project.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## Architecture Development - September 2025

### Added

#### Company Artifact System Implementation (2025-09-17)
- **New CompanyArtifact Component**: Interactive artifact display for search results
  - **Intent-Based Visibility**: Artifacts only shown for search intents (`search_companies`, `get_more_results`, `context_filter`)
  - **Rich Company Data Display**: Shows company count, preview, search query, industries, and timestamp
  - **Click-to-Panel Integration**: Seamless connection with companies panel for detailed view
  - **Responsive Design**: Mobile-friendly layout with hover states and visual feedback

- **Enhanced Chat Interface**: Artifact integration with message flow
  - **Artifact Creation Logic**: Automatic artifact generation based on intent detection
  - **SessionStorage Persistence**: Artifacts persist across browser sessions and page refreshes
  - **Message Artifact Association**: Each artifact linked to originating message with intent tracking
  - **Conditional Rendering**: Smart visibility logic prevents artifacts on information-only responses

- **Updated Message Components**: Support for artifact display and interaction
  - **MessageBubble Enhancements**: Intent-based artifact visibility with comprehensive logging
  - **ActionBar Integration**: Export and share functionality for messages with artifacts
  - **TypeScript Safety**: Strong typing for artifact interfaces and message structures

- **Frontend State Management**: Improved artifact and panel coordination
  - **useChat Hook Updates**: Enhanced intent extraction with multiple fallback sources
  - **Panel State Sync**: Artifact clicks automatically open companies panel with data
  - **Context Preservation**: Search context maintained across artifact interactions

#### User Interaction Storage System (2025-09-16)
- **Complete User Interactions System Implementation**: Built comprehensive interaction tracking system matching modern LLM app patterns (Perplexity, ChatGPT)
  - **Three New Database Tables**: Created secure user interaction storage with Row Level Security
    - `user_feedback`: Thumbs up/down ratings with message content and user intent tracking
    - `user_bookmarks`: Saved messages with titles, notes, tags, categories, and soft delete
    - `user_reports`: Content reporting with severity levels, review workflow, and priority tracking
  - **Extended interaction_logs Table**: Added `feedback_given`, `bookmark_created`, `report_submitted`, `interaction_type`, `ui_interaction_data` columns
  - **Secure RLS Policies**: Implemented proper security policies using `current_setting()` approach instead of `auth.uid()` to avoid UUID casting errors
  - **Anonymous User Support**: Full functionality works for both anonymous and authenticated users

- **9 New API Endpoints for User Interactions**: Complete REST API for interaction management
  - **Feedback APIs**: `POST /api/feedback` (submit ratings), `GET /api/feedback/analytics` (user analytics)
  - **Bookmark APIs**: `POST /api/bookmarks` (save messages), `GET /api/bookmarks` (retrieve with pagination/filtering), `PUT /api/bookmarks/{id}` (update), `DELETE /api/bookmarks/{id}` (soft delete)
  - **Report APIs**: `POST /api/reports` (submit reports), `GET /api/reports` (user reports), `GET /api/reports/{id}/status` (check status)
  - **Analytics API**: `GET /api/interactions/analytics` (comprehensive user interaction analytics)

- **Comprehensive Pydantic Models**: Type-safe request/response handling for all interactions
  - **Request Models**: `FeedbackRequest`, `BookmarkRequest`, `BookmarkUpdateRequest`, `ReportRequest`
  - **Response Models**: `FeedbackResponse`, `BookmarkResponse`, `ReportResponse` with proper validation
  - **Analytics Models**: `InteractionAnalytics` with engagement scoring and satisfaction metrics
  - **Enum Types**: `FeedbackType`, `MessageType`, `ReportType`, `ReportStatus`, `ReportSeverity`

#### Multi-Dimensional Search Engine with Intelligent Company Scoring (2025-09-11)
- **Completely rewrote search.py with sophisticated multi-dimensional scoring system for personalized company matching**
  - **14-Dimension Scoring System**: Comprehensive scoring across all career preference dimensions with weighted importance
    - Industry Alignment (18%), Compensation Package (12%), Work-Life Balance (10%), Location Flexibility (9%)
    - Career Growth (8%), Company Stability (8%), Tech Stack (7%), Purpose Culture (7%)
    - Diversity/Inclusion (6%), Leadership Management (5%), Client Projects (5%), Reputation (4%), Role Fit (4%), Team Dynamics (2%)
  - **Intelligent Ranking Algorithm**: Combines multi-dimensional scores with profile alignment and legacy compatibility
    - 80% multi-dimensional scoring + 20% legacy compatibility for smooth transition
    - Profile alignment bonuses for industry/location matches and strong dimension alignment
    - Multi-dimension bonus system rewarding comprehensive preference alignment
  - **Company-Dimension Alignment Logic**: Sophisticated matching algorithms for each dimension
    - Industry alignment with profile matching and tech sector bonuses
    - Compensation alignment detecting high-pay indicators (unicorn, well-funded, series funding)  
    - Work-life balance scoring based on company policies and size factors
    - Location flexibility detecting remote-friendly companies and geographic diversity
    - Career growth opportunities in fast-growing and established companies
  - **Match Quality Classification**: Automatic categorization of company matches
    - Excellent (0.85+), Good (0.70+), Decent (0.55+), Poor (0.40+), Minimal (0.25+)
    - User-facing match explanations showing strongest alignments and bonuses
  - **Enhanced Company Data**: Enriches each company result with comprehensive scoring metadata
    - Multi-dimensional breakdown, active dimensions count, explanation text
    - Technical metadata for debugging and performance analysis
  - **Fallback System**: Graceful degradation with legacy scoring when multi-dimensional scoring fails

#### Multi-Dimensional Pattern Detection with Explainability and Semantic Fallback (2025-09-11)
- **Implemented comprehensive explainability metadata system for dimension detection with semantic fallback layer achieving 33.3% semantic impact**
  - **Explainability System**: Added user-facing explanations for why each dimension was detected to build trust and transparency
    - **Rationale Generation**: For each detected dimension, generate clear explanations of what patterns triggered detection
    - **Pattern-Based Explanations**: Show users which specific words/phrases triggered each career preference
    - **User-Friendly Language**: Convert technical patterns into natural explanations ("detected interest in remote work from 'work from anywhere'")
    - **Implementation**: Added `_generate_explainability_metadata()`, `_generate_dimension_rationale()`, and `_format_explanation_patterns()` functions
    - **Data Structure**: Each dimension includes `rationale`, `trigger_patterns`, `matched_phrases`, and `confidence_explanation` fields
  - **Semantic Fallback Layer**: Implemented embedding-based detection for patterns missed by regex matching
    - **Phrase Bank System**: Created comprehensive 190+ phrase bank with 10-15 canonical phrases per dimension for semantic similarity matching
    - **Embedding Similarity**: Uses sentence-transformers with 0.55 similarity threshold to catch edge cases missed by patterns
    - **Hybrid Detection**: Combines pattern matching (primary) with semantic fallback (secondary) for comprehensive coverage
    - **Performance Optimization**: Only applies semantic fallback for dimensions not already detected by patterns (efficiency)
    - **Semantic Impact**: Achieved 33.3% semantic impact (1 out of 3 test cases improved by semantic fallback)
  - **Enhanced Testing Coverage**: Comprehensive testing on edge cases including varied phrasings, synonyms, and indirect references

#### Contextual Routing Architecture - Multi-Factor Decision Making System
- **Enhanced Contextual Routing Implementation**: Built sophisticated multi-factor routing system replacing simple intent-based routing
  - **Multi-Factor Decision Matrix**: Combines intent classification, semantic analysis, action inference, and reference resolution
  - **Weighted Scoring System**: Each routing factor contributes weighted scores to final routing decision
  - **Confidence Calibration**: Multi-layered confidence scoring across semantic, intent, and trajectory factors
  - **Dynamic Route Preferences**: Routes adapt based on conversation context and user interaction patterns

- **Semantic Parser Integration**: Deep semantic understanding of user queries beyond simple intent classification
  - **Embedding-Based Analysis**: Uses sentence transformers for semantic similarity matching
  - **Context-Aware Parsing**: Considers conversation history and user profile for semantic understanding
  - **Pattern Recognition**: Advanced pattern detection for implicit user needs and preferences

- **Action Inference System**: Trajectory-based decision making from conversation history
  - **Behavioral Pattern Analysis**: Analyzes user interaction patterns to predict next actions
  - **Context Trajectory Tracking**: Maintains conversation trajectory for informed routing decisions
  - **Adaptive Learning**: System learns from user interactions to improve routing accuracy

- **Reference Resolution Engine**: Handles complex user references to previously shown content
  - **Company Reference Detection**: Identifies when users reference previously shown companies
  - **Context Linkage**: Links current queries to previous search results and conversations
  - **Disambiguation Logic**: Resolves ambiguous references using conversation context

#### Professional Domain Intelligence System
- **Comprehensive Ontology System**: Built extensive professional domain knowledge base
  - **Industry Classification**: 200+ industries with detailed subcategories and relationships
  - **Skill Taxonomy**: Technical and soft skills organized by domain and proficiency levels
  - **Role Definitions**: Job roles with required skills, experience levels, and career progressions
  - **Company Types**: Startup stages, corporate structures, and organizational types

- **Semantic Normalization**: Intelligent field normalization using ontology knowledge
  - **Industry Normalization**: Maps user terms to standard industry classifications
  - **Skill Extraction**: Identifies technical skills, frameworks, and competencies from user input
  - **Location Processing**: Standardizes geographic terms and location preferences
  - **Experience Level Mapping**: Converts experience descriptions to standardized levels

- **Cross-Sector Intelligence**: Professional domain understanding across different sectors
  - **Domain-Specific Patterns**: Understands terminology and patterns specific to each industry
  - **Cross-Domain Mapping**: Identifies transferable skills and knowledge across industries
  - **Career Transition Logic**: Provides insights for career changes and domain switching

#### High-Performance Ontology Caching System
- **Advanced Caching Architecture**: Built high-performance caching system for ontology operations
  - **Multi-Level Cache Hierarchy**: Memory, disk, and distributed caching for optimal performance
  - **Intelligent Cache Invalidation**: Smart invalidation based on ontology updates and usage patterns
  - **Preloading Strategies**: Predictive preloading of frequently accessed ontology data
  - **Performance Monitoring**: Real-time monitoring of cache hit rates and performance metrics

- **Cache Optimization**: Optimized caching strategies for different ontology access patterns
  - **Industry Cache**: Specialized caching for industry classification operations
  - **Skill Cache**: Optimized caching for skill extraction and normalization
  - **Semantic Cache**: Caching for embedding-based semantic operations
  - **Context Cache**: Conversation context caching for improved response times

### Fixed

#### Application Experience Scores & UI Improvements (2025-09-16)
- **Restored and Enhanced Application Experience Scoring System**
  - **8-Dimension Application Scoring**: Re-implemented comprehensive application experience tracking
    - Application seen score, Response quality, Process ease, Candidate respect
    - Fair treatment, Communication quality, Interview experience, Response time
  - **Industry-Based Score Estimation**: Intelligent score generation for LLM companies using industry baselines
    - Technology companies: Higher application visibility and process ease scores
    - Finance companies: Higher response quality but lower process ease (formal processes)
    - Healthcare companies: Higher candidate respect and fair treatment scores
  - **Company Characteristic Modifiers**: Scores adjusted based on company type and size
    - Startups: +0.4 response time, +0.3 ease, -0.2 communication (less formal but faster)
    - Large enterprises: -0.3 ease, -0.4 response time, +0.3 fair treatment (more formal but professional)
  - **Realistic Variance Algorithm**: ±0.3 random variance added to make estimated scores feel authentic
  - **Weighted Overall Scoring**: Combined score using dimension-specific weights for overall application experience

- **Enhanced Company Explainability System**
  - **Sophisticated Match Reason Generation**: Restored explainability engine with fallback logic
  - **Personalized Match Explanations**: Multi-factor analysis considering user profile and company characteristics
    - Skills-based matching with domain alignment detection
    - Career progression analysis based on experience level and company stage
    - Company culture fit analysis using work preferences and company type
  - **Industry-Specific Insights**: Tailored explanations for different industry contexts
  - **Confidence Scoring**: Match reasons marked with generation method (explainability_engine vs fallback)

#### Enhanced Response Strategy System for Natural Content Handling
- **Advanced Content Strategy**: Developed sophisticated response generation strategies
  - **Context-Aware Responses**: Responses adapt based on conversation context and user needs
  - **Natural Language Generation**: Enhanced natural language capabilities for more human-like responses
  - **Content Personalization**: Personalized content based on user profile and preferences
  - **Multi-Modal Responses**: Support for text, structured data, and interactive content

#### Workflow Architecture Simplification - Context Filter Node Removal
- **Workflow Optimization**: Simplified workflow architecture by removing redundant context filter node
  - **Direct Context Integration**: Integrated context filtering directly into search operations
  - **Reduced Complexity**: Eliminated unnecessary workflow node reducing system complexity
  - **Performance Improvement**: Improved workflow execution speed by reducing node transitions
  - **Maintained Functionality**: Preserved all context filtering capabilities with simpler architecture

#### Complete Ontology System Restructuring with International Standards Integration
- **International Standards Integration**: Restructured ontology system to align with international classification standards
  - **NAICS Integration**: North American Industry Classification System integration
  - **ISCO Integration**: International Standard Classification of Occupations alignment
  - **Geographic Standards**: ISO country and region code integration
  - **Skill Frameworks**: Integration with O*NET and other professional skill frameworks

- **Ontology Architecture Redesign**: Complete restructuring for better performance and maintainability
  - **Hierarchical Structure**: Redesigned as hierarchical tree structure for efficient traversal
  - **Relationship Mapping**: Enhanced relationship mapping between industries, skills, and roles
  - **Standardized Naming**: Consistent naming conventions aligned with international standards
  - **Validation Framework**: Built-in validation for ontology data integrity and consistency

### Changed

#### Enhanced Structured Data Extraction with Robust Error Handling
- **Extraction Pipeline Enhancement**: Improved structured data extraction from user queries
  - **Multi-Stage Extraction**: Sequential extraction stages for different data types
  - **Error Recovery**: Robust error handling with graceful degradation
  - **Validation Logic**: Enhanced validation for extracted data quality
  - **Fallback Mechanisms**: Multiple fallback strategies for extraction failures

#### LLM Model Upgrade to Gemini 2.5 Flash-Lite
- **Model Performance**: Upgraded to Google's Gemini 2.5 Flash-Lite for improved performance
  - **Faster Response Times**: Significantly improved response generation speed
  - **Better Accuracy**: Enhanced accuracy for intent classification and entity extraction
  - **Cost Optimization**: Reduced API costs while maintaining quality
  - **Enhanced Capabilities**: Improved natural language understanding and generation

### Removed

#### Complete Content Filtering System Removal
- **Content Filter Removal**: Removed content filtering system to focus on core functionality
  - **Simplified Architecture**: Reduced system complexity by removing content filtering layer
  - **Performance Improvement**: Eliminated filtering overhead for better response times
  - **Focus Alignment**: Aligned system focus on career advisory functionality
  - **Maintained Safety**: Preserved essential safety measures while removing over-filtering

#### Project Cleanup - Remove Unused Services and Test Files
- **Codebase Cleanup**: Systematic removal of unused services and deprecated components
  - **Dead Code Removal**: Eliminated unused functions and deprecated APIs
  - **Test Cleanup**: Removed obsolete test files and updated test suites
  - **Service Consolidation**: Merged similar services to reduce redundancy
  - **Documentation Update**: Updated documentation to reflect architectural changes

---

## Related Changelogs

- [Current Development](./CHANGELOG_CURRENT.md) - Current development changes (September 2025)
- [Historical Development](./CHANGELOG_HISTORICAL.md) - Historical development entries and project structure documentation