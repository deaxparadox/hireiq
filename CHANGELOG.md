# Changelog

All notable changes to the Career Advisor Bot project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Fixed

#### Profile Saving Database Error Fix
- **Profile saving database error** (2025-08-15 14:36 PST): Fixed critical issue where profile updates were failing with `'APIResponse[TypeVar]' object has no attribute 'status_code'` error
  - **Problem**: Supabase Python client v2.16.0 changed response object structure, removing `status_code` attribute
  - **Root cause**: Code in `backend/utils/db_auth.py` was attempting to access non-existent `status_code` attribute on Supabase API responses
  - **Solution**: Removed problematic error handling code that tried to access `result.status_code`, replaced with proper data validation using `result.data`
  - **Impact**: Profile saving now works correctly, pending suggestions can be accepted and saved to database
  - **Testing**: Verified with direct database function test - profile sync successful for user `rrsn2006@gmail.com`
  - **Note**: No authentication bypass was implemented - authentication middleware remains intact and functional

---

#### JSON Unicode Encoding Error Fix
- **JSON Unicode "no low surrogate" error** (2025-08-15 22:00 PST): Fixed critical 400 error that was preventing chat functionality with malformed Unicode characters
  - **Problem**: API was returning `400 {"type":"error","error":{"type":"invalid_request_error","message":"The request body is not valid JSON: no low surrogate in string: line 1 column 688561 (char 688560)"}}`
  - **Root cause**: Large JSON payloads (~700KB) with invalid UTF-16 surrogate pairs were causing JSON parsing failures at character position 688560
  - **Solution**: Implemented comprehensive Unicode validation and request size limits:
    - Added request size middleware with 50MB limit to prevent oversized payloads
    - Added Unicode character validation in chat endpoints to catch malformed encoding
    - Created JSON sanitization utility to clean problematic characters from responses
    - Enhanced error handling for UnicodeDecodeError and surrogate pair issues
  - **Files modified**: 
    - `backend/main.py` - Added middleware and validation functions
    - **Impact**: Chat API now handles large profiles and special characters gracefully, preventing JSON parsing crashes
  - **Testing**: Verified with various Unicode scenarios:
    - ✅ Normal messages work correctly (Status 200)
    - ✅ Oversized messages properly rejected (Status 422 via Pydantic 5000 char limit)
    - ✅ Invalid Unicode characters handled gracefully (Status 400 with clear error message)
    - ✅ Server stability maintained under problematic input conditions
  - **Note**: Existing ChatMessage model 5000-character limit was already providing first line of defense

---

#### Frontend Portfolio Template Array Validation Fix
- **React Runtime Error "profileData.skills.map is not a function"** (2025-08-15 22:10 PST): Fixed critical frontend error preventing portfolio component rendering
  - **Problem**: ManagerTemplate component was crashing with runtime error when `profileData.skills`, `profileData.certifications`, or `profileData.languages` were not arrays
  - **Root cause**: Code was calling `.map()` method on properties that could be undefined, null, or non-array values without proper type checking
  - **Solution**: Added comprehensive array validation before calling `.map()` methods:
    - `profileData.skills` → `Array.isArray(profileData.skills) && profileData.skills.length > 0`
    - `profileData.certifications` → `Array.isArray(profileData.certifications) && profileData.certifications.length > 0`
    - `profileData.languages` → `Array.isArray(profileData.languages)` with fallback display
  - **Files modified**: 
    - `frontend/components/portfolio/templates/ManagerTemplate.tsx` - Added array validation checks
  - **Impact**: Portfolio template rendering now handles missing or malformed profile data gracefully without crashing
  - **Testing**: Verified frontend starts successfully on `http://localhost:3000` without runtime errors
  - **Note**: Other templates (EngineerTemplate, DynamicTemplate) already had proper array handling and were not affected

---

#### Backend Company Search Duplicate Results Fix
- **Company search returning duplicate results in panel** (2025-08-15 22:20 PST): Fixed backend search logic that was showing duplicate companies when only unique companies exist in database
  - **Problem**: When searching for "AI companies", system reported finding "4 AI companies" but only 2 unique companies (DeepMind, OpenAI) existed in database - each company appeared twice in the results panel
  - **Root cause**: Multiple search strategies (`exact_match` and `fuzzy_match`) were both finding the same companies and combining results without proper deduplication
    - `exact_match` strategy found: DeepMind, OpenAI
    - `fuzzy_match` strategy found: DeepMind, OpenAI (same companies)
    - `all_companies.extend(companies)` combined both results = 4 duplicates
    - Original deduplication logic was too simple and missed subtle data differences between strategies
  - **Solution**: Enhanced search deduplication and strategy optimization:
    - Improved `_deduplicate_companies()` function with aggressive company name normalization (removes "Inc.", "Corp.", "Ltd.", etc.)
    - Changed default search strategies from `["exact_match", "fuzzy_match"]` to `["exact_match"]` only to prevent redundant searches
    - Added debug logging for duplicate detection
  - **Files modified**: 
    - `backend/graph/nodes/search.py` - Enhanced deduplication logic and reduced default strategies
  - **Impact**: Search results now correctly show actual number of unique companies, eliminating confusion between reported count and displayed results
  - **Testing**: Verified "Show me AI companies" query now returns exactly 2 companies instead of 4, with correct response text saying "couple of exciting AI companies"
  - **Note**: Advanced users can still specify multiple strategies explicitly if needed for broader search coverage

---

#### Search Logic DB-First Priority Enhancement
- **Inconsistent database vs LLM company ordering** (2025-08-15 23:50 PST): Enhanced search logic to guarantee database companies always appear before LLM-generated companies
  - **Problem**: Different search phrases ("Show me AI companies" vs "List me all AI companies") could potentially show inconsistent ordering between database and LLM companies
  - **Root cause**: While existing logic was correct, it lacked explicit validation and could be susceptible to edge cases in complex search scenarios
  - **Solution**: Enhanced the search combination logic with explicit guarantees and validation:
    - Added explicit `db_companies + llm_companies` ordering (database companies positions 0 through db_count-1)
    - Implemented runtime validation to detect any DB-first ordering violations
    - Enhanced logging to show exact company ordering in search results
    - Verified search behavior: DB companies → LLM supplementation → total 10 companies
  - **Files modified**: 
    - `backend/graph/nodes/search.py` - Enhanced DB-first combination logic with validation
  - **Impact**: Search results now guaranteed to show database companies first, followed by LLM-generated companies for consistent user experience
  - **Testing**: Verified behavior for different scenarios:
    - ✅ 2 AI companies in DB: DeepMind, OpenAI (positions 0-1) + 8 LLM companies (positions 2-9)
    - ✅ 7 tech companies in DB: Database companies (positions 0-6) + 3 LLM companies (positions 7-9)
    - ✅ 0 companies in DB: 10 LLM companies (fallback mode)
    - ✅ Show more with 17 companies: First 10 from DB, then continuation shows remaining 7 DB + 3 LLM
  - **Note**: System now provides consistent search behavior regardless of search phrase variations

---

#### "Show More" Intent Detection and Context Memory Fix
- **"Show more" functionality not working for continuation requests** (2025-08-15 23:15 PST): Fixed critical issue where "show me more companies" was being treated as a new search instead of a continuation
  - **Problem**: When users requested "show me more companies", the system was detecting intent as `search_companies` instead of `get_more_results`, causing context memory to reset shown companies and generate duplicate results
  - **Root cause**: LLM-based intent extraction was overriding pattern-based intent detection for continuation phrases
  - **Solution**: Implemented pattern-based intent override in extraction node to prioritize continuation detection:
    - Added pre-LLM pattern detection for continuation phrases like "show me more", "more companies", "continue"
    - Override LLM intent with pattern-based intent when confidence > 0.8 for `get_more_results`
    - Fixed response generation to read shown companies from correct context location (`context.shown_companies` not `context.search_context.shown_companies`)
    - Enhanced context memory to properly preserve shown companies for continuation requests
  - **Files modified**: 
    - `backend/graph/nodes/extraction.py` - Added pattern-based intent override logic
    - `backend/graph/nodes/response.py` - Fixed shown companies context location
  - **Impact**: "Show more" functionality now works correctly, properly detecting continuations and generating additional companies without resetting context
  - **Testing**: Verified with single-session test:
    - ✅ Initial search: Returns 10 companies with `intent: search_companies, continuation: false`
    - ✅ Show more: Returns 10 additional companies with `intent: get_more_results, continuation: true`
    - ✅ Context preserved: Total shown companies tracked correctly
    - ✅ No duplicate companies: Each request generates unique companies
  - **Note**: Fix resolves the conversation flow issue where users could request additional companies in a natural way

---

#### LLM Supplementation Logic Fix for Initial Search
- **LLM supplementation not working on first search** (2025-08-15 22:55 PST): Fixed critical issue where LLM supplementation was not triggering on initial searches when database returned fewer than 10 companies
  - **Problem**: When users searched for "AI companies", system only showed 2 database results instead of supplementing with LLM-generated companies to reach 10 total
  - **Root cause**: Flawed logic in `backend/graph/nodes/search.py` where partial database results were cleared from the companies array, preventing LLM supplementation detection
  - **Solution**: Fixed search result handling to properly detect when <10 companies found and trigger LLM supplementation:
    - Keep partial database results in companies array instead of clearing it
    - Correctly calculate needed_count for LLM generation (10 - current_count)
    - Enhanced exclusion logic to prevent LLM from generating duplicate company names
    - Proper combination of database + LLM results with "hybrid_db_llm" source attribution
  - **Files modified**: 
    - `backend/graph/nodes/search.py` - Fixed search result flow and LLM supplementation logic
  - **Impact**: Initial searches now properly supplement database results with LLM-generated companies to always show 10 companies when possible
  - **Testing**: Verified with "Show me AI companies" search:
    - ✅ Database returns 2 companies (DeepMind, OpenAI) 
    - ✅ LLM supplements with 8 additional AI companies
    - ✅ Total result: 10 companies with proper source attribution
    - ✅ Response text: "Great! I've found 10 exciting AI companies..."
    - ✅ No duplicate company names between database and LLM results
  - **Note**: System now works as originally intended - database provides real companies when available, LLM fills gaps to reach target of 10 companies per search

### Added
- CHANGELOG.md file for tracking project changes
- Comprehensive CLAUDE.md files for all major subfolders:
  - `backend/graph/CLAUDE.md` - LangGraph workflow orchestration documentation
  - `backend/services/CLAUDE.md` - Business logic services documentation
  - `backend/utils/CLAUDE.md` - Utility functions and helpers documentation
  - `backend/middleware/CLAUDE.md` - FastAPI middleware documentation
  - `backend/models/CLAUDE.md` - Pydantic data models documentation
  - `backend/routes/CLAUDE.md` - FastAPI router definitions documentation
  - `frontend/components/CLAUDE.md` - React components documentation
  - `frontend/app/CLAUDE.md` - Next.js App Router documentation
- Updated root `CLAUDE.md` with comprehensive entry points analysis

### Removed
- `frontend/styles/CompaniesPanel.css` - Unused CSS file (CompaniesPanel component uses only Tailwind classes)

### Changed
- Enhanced documentation structure for better Claude Code integration
- Improved codebase understanding with detailed module-specific guidance

---

## How to Use This Changelog

### For Developers
When making changes to the codebase, please update this file with:
- **Added**: New features, files, or functionality
- **Changed**: Modifications to existing functionality
- **Deprecated**: Features that will be removed in future versions
- **Removed**: Deleted features, files, or functionality
- **Fixed**: Bug fixes
- **Security**: Security-related changes

**Important Formatting Rule**: 
When adding any new entry to the changelog, ALWAYS add a separator line (`---`) between the previous entry and your new changes. This ensures each fix, addition, or change is clearly distinguishable and the changelog remains scannable and well-organized.

### For Claude Code
This file provides context about:
- Recent changes and their rationale
- Removed files and why they were deleted
- New features and how they integrate with existing systems
- Important architectural decisions and modifications

### Entry Format
```markdown
## [Version] - YYYY-MM-DD

### Added
- Description of what was added

### Changed
- Description of what was modified

### Removed
- Description of what was removed and why

### Fixed
- Description of bugs that were fixed

### Security
- Description of security improvements
```

### Example Entry
```markdown
## [1.2.0] - 2024-01-15

### Added
- New portfolio generation service for dynamic user portfolios
- Authentication middleware for secure API access
- Company search functionality with multiple filters

### Changed
- Updated profile management to use pending suggestions system
- Improved error handling across all workflow nodes
- Enhanced chat interface with real-time typing indicators

### Removed
- Legacy profile sync methods (replaced with new suggestion system)
- Unused CSS files that conflicted with Tailwind implementation

### Fixed
- Fixed memory leak in conversation state management
- Resolved race condition in search result processing
- Corrected validation errors in profile form submission

### Security
- Implemented JWT token validation in authentication middleware
- Added rate limiting to prevent API abuse
- Enhanced input sanitization for all user inputs
```

---

## Project Structure Context

### Backend Architecture
- **FastAPI application** with LangGraph workflow engine
- **Multi-node conversation processing** with intelligent routing
- **Supabase database** with local SQLite fallback
- **Google Gemini LLM** for entity extraction and understanding
- **Comprehensive middleware** for auth, error handling, and monitoring

### Frontend Architecture  
- **Next.js 15** with App Router and React Server Components
- **TypeScript** for type safety throughout
- **Tailwind CSS** for styling (no CSS modules)
- **Supabase client** for authentication and data
- **Component-based architecture** with reusable UI elements

### Key Features
- **Conversation state persistence** with checkpointing
- **Profile management** with pending suggestions system
- **Company search and display** with relevance scoring
- **Portfolio generation** with multiple templates
- **Real-time chat interface** with typing indicators
- **Authentication system** with JWT tokens

---

## Development Workflow

### Making Changes
1. Make your code changes
2. Test thoroughly
3. Update this CHANGELOG.md with your changes
4. Commit with descriptive commit messages
5. Document any new patterns in relevant CLAUDE.md files

### Documentation Updates
- Update relevant CLAUDE.md files when adding new patterns
- Include usage examples for new features
- Document breaking changes and migration steps
- Add new development tasks to appropriate CLAUDE.md files

---

## Notes for Future Development

### File Usage Verification (2024-01-15)
Verified that all files referenced in CLAUDE.md documentation are actively used:
- ✅ `core/metrics.py` - Used across 13+ workflow files
- ✅ `middleware/error_handler.py` - Used in main.py and 16+ files  
- ✅ Backend test files - Development utilities for testing
- ✅ CSS files (except CompaniesPanel.css) - Imported by components
- ❌ `frontend/styles/CompaniesPanel.css` - Not imported anywhere (removed)

### Architecture Decisions
- **Pending suggestions system**: Profile updates require user approval rather than auto-sync
- **Tailwind-only styling**: No CSS modules, all styling through Tailwind classes
- **LangGraph workflow**: Multi-node conversation processing with intelligent routing
- **TypeScript throughout**: Both frontend and backend use strong typing
- **Modular architecture**: Clear separation between services, utils, middleware, etc.

### Performance Considerations
- **Node execution tracking**: Comprehensive debugging and timing information
- **Error handling**: Multi-level error capture with graceful fallbacks  
- **Database optimization**: Queries optimized for <100ms response time
- **Memory management**: State size kept under 512MB per conversation
- **Response time targets**: <2 seconds for 95% of requests