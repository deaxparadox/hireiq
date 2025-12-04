# Profile-Based Search Implementation - Simple Explanation

## The Big Picture

**Goal:** When a user searches for companies but doesn't mention certain preferences (visa, salary, language, priorities), the system should automatically use their saved profile preferences.

**Example:**
- User's profile says: "Needs visa, wants €80k+, speaks English, values culture"
- User queries: "Show me fintech companies in Amsterdam"
- System should: Show ONLY fintech companies in Amsterdam that offer visa, pay €80k+, are English-speaking, and have strong culture

---

## How Data Flows Through The System

### 1. User Sends Message
"Show me fintech companies in Amsterdam"

### 2. Extraction Node
**What it does:** Uses AI (Google Gemini) to understand what the user wants

**Extracts:**
- Industry: "fintech" → gets normalized to "Financial Technology"
- Location: "Amsterdam"
- Missing: visa needs, salary, language, priorities (user didn't mention them)

**Writes to State:**
- `raw_extractions`: The raw terms ("fintech", "Amsterdam")
- `extracted_fields`: Partially filled (has industry, location, but NO visa, salary, etc.)

**State Storage:**
Think of "state" like a shared notebook that all nodes can read and write to. It persists across the whole conversation.

---

### 3. Normalization Node
**What it does:** Cleans up and standardizes the extracted terms

**Example:**
- "fintech" → "Financial Technology" (canonical form)
- "Amsterdam" → "Amsterdam, Netherlands" (full location)

**Writes to State:**
- `normalized_fields`: Clean, standardized versions
- `normalization_metadata`: How we normalized them (for debugging)

**NEW FEATURE:**
We'll add handling for 6 new fields:
- `visa_sponsorship` (yes/no)
- `min_salary` (number)
- `working_language` (text like "English")
- 3 priority fields (text like "Important", "Very important")

---

### 4. Search Node - THE KEY CHANGE
**What it does:** Builds search filters and queries the database

**Current Problem:**
Only `target_industry` checks the profile if user doesn't mention it. All other fields DON'T check profile.

**Example Bug:**
- User profile: `target_role = "Senior Engineer"`
- User query: "Show me companies in Amsterdam"
- Current behavior: Shows ALL roles in Amsterdam (ignores profile role)
- Fixed behavior: Shows ONLY Senior Engineer roles in Amsterdam

**What We're Adding:**

#### Step A: Check Extracted Fields First
```
Did user mention industry in query?
YES → Use "fintech" from query
NO → Check profile for target_industry
```

#### Step B: Fill Gaps from Profile
For EVERY search parameter:
1. Check if user mentioned it in query
2. If NO, check their saved profile
3. If profile has it, use that value
4. If profile is also empty, skip that filter

**Fields Getting Profile Fallback:**

**Already Extracted (Bug Fix):**
- `location` → profile's `target_location`
- `role` → profile's `target_role`
- `company_type` → profile's `target_company_type`
- `skills` → profile's `resume_skills`

**NEW Fields:**
- `visa_sponsorship` → profile's `visa_sponsorship_required`
- `min_salary` → profile's `min_salary_fulltime`
- `working_language` → profile's `working_language_pref`

#### Step C: Priority Fields (Special Handling)

**Problem:** Priority fields are text ("Important", "Very important") but companies have actual attributes (like "culture_keywords", "diversity_inclusion")

**Solution:** Map priorities to company fields

**Example:**
- User profile: `purpose_culture_priority = "Important"`
- System checks: Does company have `culture_keywords` populated?
- Result: Companies WITH culture data rank higher

**Mapping Table:**
| User Priority Field | Company Field | What We Check |
|---------------------|---------------|---------------|
| `purpose_culture_priority` | `culture_keywords` | Is field populated? |
| `diversity_inclusion_priority` | `diversity_inclusion` | Has diversity data? |
| `work_life_balance_priority` | `work_life_balance_score` | Has score? |
| `career_growth_priority` | `learning_development_programs` | Has programs? |
| `tech_stack_priority` | `tech_stack` | Has tech stack? |
| `location_flexibility_priority` | `remote_friendly` | Is remote? |

**Note:** These are NOT hard filters (we don't exclude companies). They're metadata for the final ranking step.

---

### 5. Job Verification Node
**What it does:** Final check that companies match user intent

**What changes:**
- Receives `priority_context` from search node
- For each company, checks if it matches user's high priorities
- Companies that match priorities get higher relevance scores
- Returns ranked list to user

---

### 6. Response Generation Node
**What it does:** Formats results into natural language

**Example:**
"I found 15 fintech companies in Amsterdam that offer visa sponsorship, pay €80k+, and are English-speaking. Based on your profile, I've prioritized companies with strong cultures."

---

## State Management (The Shared Notebook)

**What is State?**
State is like a shared Google Doc that all nodes can read and write to. It persists for the entire conversation.

**Current State Fields:**
- `messages`: Chat history
- `profile`: User's saved profile (27 fields)
- `raw_extractions`: Raw terms from extraction
- `extracted_fields`: Structured extraction output
- `normalized_fields`: Cleaned terms from normalization
- `conversation_context`: What we're talking about
- `active_context`: Sticky parameters that persist across turns

**NEW State Fields We're Adding:**
1. `extracted_preferences`: Stores visa, salary, language extracted from query
2. `priority_context`: Stores user's high priorities for job verification
3. `SearchContext.visa_sponsorship`: Hard filter
4. `SearchContext.min_salary`: Hard filter
5. `SearchContext.working_language`: Hard filter
6. `SearchContext.user_priorities`: Metadata for ranking

---

## Memory vs Context vs State

**Memory:**
Long-term storage of conversation history. Like your brain remembering past conversations.

**Context:**
What we're currently talking about. Like your working memory - what's relevant RIGHT NOW.

**State:**
The full snapshot of the current conversation turn. Like a save file in a video game - contains EVERYTHING about the current state.

**Relationship:**
```
State (everything about this turn)
  ├── Memory (past conversations)
  ├── Context (what's active now)
  ├── Profile (user's saved data)
  └── Extracted Data (from current message)
```

---

## The Complete Flow (Step by Step)

### Turn 1: User Fills Profile
1. User fills ProfileModal with 27 fields
2. Clicks "Save"
3. Profile saved to database
4. Profile stored in `state["profile"]`

### Turn 2: User Searches
1. User: "Show me fintech companies in Amsterdam"
2. **Extraction:** AI extracts `{"target_industry": "fintech", "location": "Amsterdam"}`
3. **Normalization:** Cleans to `{"target_industry": "Financial Technology", "location": "Amsterdam, Netherlands"}`
4. **Search Node:**
   - Reads normalized fields
   - Checks: User mentioned industry? ✅ Use "Financial Technology"
   - Checks: User mentioned location? ✅ Use "Amsterdam"
   - Checks: User mentioned visa? ❌ Check profile → profile has `visa_required = "yes"` → Add to filters
   - Checks: User mentioned salary? ❌ Check profile → profile has `min_salary = 80000` → Add to filters
   - Checks: User mentioned language? ❌ Check profile → profile has `working_language = "English"` → Add to filters
   - Checks: User priorities? ❌ Check profile → profile has `purpose_culture_priority = "Important"` → Add to priority_context
   - **Final Filters:** `{industry: "Financial Technology", location: "Amsterdam", visa: "yes", min_salary: 80000, language: "English"}`
   - **Priority Context:** `{purpose_culture_priority: {value: "Important", target_field: "culture_keywords"}}`
5. **Database Query:** Search companies matching ALL filters
6. **Job Verification:** Rank companies, boost those with culture_keywords populated
7. **Response:** "Found 15 fintech companies in Amsterdam with visa, €80k+, English-speaking"

### Turn 3: User Refines
1. User: "Only remote-friendly ones"
2. **Extraction:** Extracts `{"remote_friendly": true}`
3. **Search Node:**
   - Keeps previous filters (industry, location, visa, salary, language from profile)
   - Adds new filter: `remote_friendly = true`
   - **Final Filters:** `{industry: "Financial Technology", location: "Amsterdam", visa: "yes", min_salary: 80000, language: "English", remote_friendly: true}`
4. **Database Query:** Filtered to 8 companies
5. **Response:** "Narrowed down to 8 remote-friendly companies"

---

## Why This Approach Works

### 1. Validated by 2025 Research
- **Three-tier memory:** ✅ We use conversation_context + active_context + profile
- **Hybrid search:** ✅ We use multi-strategy search + metadata filtering
- **Graceful fallback:** ✅ Query → profile → default
- **State management:** ✅ LangGraph StateGraph with typed state

### 2. Simple Implementation
- No complex ranking algorithms
- No database schema changes
- Just check: "Did user mention X? No? Check profile."

### 3. Respects User Intent
- Explicit query ALWAYS overrides profile
- Profile is only used when user DOESN'T mention something
- User can always override by being explicit

---

## Files Being Modified

### 1. `backend/graph/state.py`
**Change:** Add 2 new state fields
- `extracted_preferences` (visa, salary, language)
- `priority_context` (high priorities for ranking)

### 2. `backend/core/search_context.py`
**Change:** Add 4 new fields to SearchContext dataclass
- `visa_sponsorship`, `min_salary`, `working_language`, `user_priorities`

### 3. `backend/graph/nodes/extraction/extraction.py`
**Change:** Add 6 new fields to AI extraction schema
- visa, salary, language, 3 priorities

### 4. `backend/graph/nodes/normalization.py`
**Change:** Add handling for new preference fields
- Validate visa (yes/no), salary (number), language (text)

### 5. `backend/graph/nodes/search/legacy.py`
**Change:** Add profile fallback logic in `_build_search_parameters()`
- For existing fields: location, role, company_type, skills
- For new fields: visa, salary, language
- For priorities: build priority_context metadata

---

## Summary in One Sentence

**We're making the search node check the user's profile for missing search parameters (visa, salary, language, priorities) when the user doesn't explicitly mention them in their query, so their preferences are automatically applied without them having to repeat themselves every time.**

---

## Testing Examples

### Example 1: Profile Fallback
**Setup:**
- Profile: `{visa_required: "yes", min_salary: 80000}`
- Query: "Show me fintech companies"

**Expected:**
- Filters: `{industry: "fintech", visa: "yes", min_salary: 80000}`
- Result: Only companies with visa and €80k+ salary

### Example 2: Query Override
**Setup:**
- Profile: `{visa_required: "yes"}`
- Query: "Show me companies without visa requirements"

**Expected:**
- Filters: `{visa: "no"}` (query overrides profile)
- Result: Companies WITHOUT visa

### Example 3: Priority Boosting
**Setup:**
- Profile: `{purpose_culture_priority: "Important"}`
- Query: "Show me tech companies"

**Expected:**
- Filters: `{industry: "tech"}`
- Priority context: `{purpose_culture_priority: "Important" → check culture_keywords}`
- Result: Tech companies, but those WITH culture data ranked higher

---

## No Changes Needed

- ❌ Database schema (no new tables/columns)
- ❌ Frontend (ProfileModal already has all 27 fields)
- ❌ API endpoints (existing endpoints work fine)
- ❌ Job verification logic (already handles semantic scoring)
- ❌ Ranking algorithms (priorities just add metadata)

---

## Estimated Implementation Time

- **Step 0:** Add state fields (5 min)
- **Step 1:** Fix existing fields (15 min)
- **Step 2:** Add extraction fields (20 min)
- **Step 3:** Update SearchContext (10 min)
- **Step 4:** Add priority mapping (30 min)
- **Step 5:** Add profile fallback (30 min)
- **Step 6:** Update normalization (20 min)

**Total:** ~2 hours of focused work
