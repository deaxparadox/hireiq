# Code Integrity Rules

**Version:** 2.0
**Last Updated:** 2026-02-03
**Applies To:** Full Stack (Backend, Frontend, AI/LLM, Processes)

These rules encode the architectural contracts for the Career Advisor Bot backend. Violations should be caught by invariant tests in `backend/tests/invariants/`.

---

## Rule 1: Turn Classification Single Source of Truth

**Location:** `domains/conversation/turn_classification.py`

**Rule:** All turn classification logic lives in this single module. Routing and nodes must not implement their own ad-hoc turn classification.

**Rationale:** Turn classification determines whether a query is a new search, refinement, continuation, clarification, etc. Having multiple implementations leads to inconsistent behavior and bugs.

**What This Means:**
- `nodes_v3/` wrappers call turn classification functions, they don't implement classification logic
- `domains/conversation/routing.py` reads classification results, it doesn't re-classify
- No pattern matching for turn types in `workflow_v3.py` or other nodes

**Enforced By:** `tests/invariants/test_turn_classification_regression.py`

---

## Rule 2: State Schema Centralization

**Location:** `graph/state.py`

**Rule:** All conversation state fields must be defined in `ConversationState`. No node or domain may stash extra data in state that isn't declared there.

**Rationale:** Undeclared fields lead to:
- Silent data loss during checkpointing
- Debugging nightmares (where did this field come from?)
- State schema drift between nodes

**What This Means:**
- Adding a new state field requires updating `graph/state.py`
- Nodes cannot add ad-hoc keys to the state dict
- State fields have documented ownership (which node writes them)

**Enforced By:** `tests/invariants/test_state_schema_contract.py`

---

## Rule 3: JSON-Safe State

**Location:** `graph/state.py`

**Rule:** `ConversationState` must remain JSON-serializable using only builtin types. No Enums, custom objects, or non-serializable types.

**Rationale:** LangGraph's checkpointer serializes state to SQLite/Postgres. Non-JSON types cause:
- Checkpoint failures
- State corruption
- Difficult-to-debug runtime errors

**What This Means:**
- Use `str` instead of `Enum` for categorical values
- Use `dict` instead of custom dataclasses in state
- Use `list` instead of custom collection types
- `SearchContext` is a dataclass but is stored as dict in state

**Enforced By:** `tests/invariants/test_state_json_safety.py`

---

## Rule 4: SearchContext as Canonical Search Parameter Store

**Location:** `core/search_context.py`

**Rule:** All search-relevant filters must live in `SearchContext`. `nodes_v3` and `domains` must not keep parallel search parameter copies.

**Rationale:** Before this rule, search parameters were scattered across:
- `extracted_fields`
- `normalized_fields`
- `conversation_context`
- `profile`
- Various node-local dicts

This caused context loss bugs in multi-turn conversations.

**What This Means:**
- Search parameters flow: extraction → normalization → `SearchContext`
- Refinement queries update `SearchContext`, not create new parallel structures
- All search strategies read from `SearchContext`

**Enforced By:** `tests/invariants/test_multiturn_regression.py`

---

## Rule 5: Workflow Changes Require Tests

**Rule:** Any modification to `workflow_v3.py` or `nodes_v3/*` must add or update an invariant, regression, or e2e golden smoke test.

**Rationale:** The workflow is the critical path for all user interactions. Untested changes risk:
- Breaking multi-turn flows
- Introducing routing bugs
- Corrupting state

**What This Means:**
- New nodes require at least one test covering their execution path
- Routing changes require tests showing correct path selection
- State mutations require tests verifying correct field updates

**Enforced By:** Code review process (not automated)

---

## Rule 6: Import Boundaries

**Rule:** Strict layering of imports between architectural layers.

### Allowed Imports

| Layer | Can Import From |
|-------|-----------------|
| `workflow_v3.py` | `nodes_v3/`, `core/`, `graph/state.py` |
| `nodes_v3/` | `domains/`, `core/`, `services/`, `graph/state.py` |
| `domains/` | `core/`, `services/`, `utils/` |
| `core/` | Standard library, external packages only |

### Forbidden Imports

| Layer | Cannot Import From |
|-------|-------------------|
| `workflow_v3.py` | `domains/` directly, `graph/nodes/` (old structure) |
| `nodes_v3/` | `graph/nodes/` (old structure) |
| `domains/` | `graph/` anything, LangGraph |

**Rationale:** Clean architecture requires dependencies to point inward. Violations lead to:
- Circular dependencies
- Tight coupling to LangGraph framework
- Untestable domain logic

**What This Means:**
- New code should use `domains.nlu` and `domains.search` facades
- Legacy `graph/nodes/` imports are for backward compatibility only
- Domain functions must be framework-agnostic

**Enforced By:** `tests/invariants/test_import_boundaries.py`

---

## Quick Reference

| Rule | One-Liner | Test File |
|------|-----------|-----------|
| 1 | Turn classification only in `domains/conversation/turn_classification.py` | `test_turn_classification_regression.py` |
| 2 | All state fields declared in `graph/state.py` | `test_state_schema_contract.py` |
| 3 | State must be JSON-serializable | `test_state_json_safety.py` |
| 4 | Search params only in `SearchContext` | `test_multiturn_regression.py` |
| 5 | Workflow changes need tests | Code review |
| 6 | Strict import boundaries | `test_import_boundaries.py` |

---

## Adding New Rules

When adding a new architectural rule:

1. Document it in this file with:
   - Location (which files/modules it applies to)
   - Rule statement (what must/must not happen)
   - Rationale (why this rule exists)
   - What it means in practice
   - How it's enforced

2. Create or update an invariant test in `tests/invariants/`

3. Update the test's docstring to reference this rule:
   ```python
   """
   Enforces Rule X from CODE_INTEGRITY_RULES.md: [rule description]
   """
   ```

4. Link the rule from `CLAUDE.md` if it affects daily development

---

## Violation Handling

When an invariant test fails:

1. **Do not bypass the test** - The rule exists for a reason
2. **Understand why** - Read the rule's rationale
3. **Fix at the source** - Don't work around, fix the violation
4. **If the rule is wrong** - Discuss and update the rule + test together

---

## Part II: Frontend Integrity Rules

---

## Rule 7: Component Boundary Enforcement

**Location:** `frontend/components/`

**Rule:** Components must have clear boundaries between Server and Client Components. Client Components must be explicitly marked with `"use client"` directive.

**Rationale:** Next.js 14+ uses Server Components by default. Mixing server/client logic causes:
- Hydration mismatches
- Larger bundle sizes
- State management bugs
- Difficult-to-debug rendering issues

**What This Means:**
- Server Components: Data fetching, static rendering, no hooks/state
- Client Components: Interactivity, hooks, browser APIs, event handlers
- Never import Client Components into Server Components without dynamic imports
- Props passed from Server to Client must be serializable

**Enforced By:** Code review + TypeScript errors for hook usage in Server Components

---

## Rule 8: Frontend State Management Hierarchy

**Location:** `frontend/` (global state) and `frontend/components/` (component state)

**Rule:** State must live at the appropriate level. No prop drilling more than 2 levels. No global state for component-specific data.

**State Hierarchy:**
| Level | Tool | Examples |
|-------|------|----------|
| **App Global** | React Context / Zustand | Auth state, theme, user profile |
| **Feature** | Custom hooks | Chat session, company panel state |
| **Component** | useState/useReducer | Form inputs, UI toggles |
| **Server** | React Query / SWR | API responses, cached data |

**Rationale:** Incorrect state placement causes:
- Unnecessary re-renders
- Stale data bugs
- Memory leaks from unmounted components
- Difficult testing

**What This Means:**
- Use Context for auth/theme only
- Use React Query for server state
- Local state for ephemeral UI state
- Never store derived state (compute it)

**Enforced By:** Code review

---

## Rule 9: API Contract Consistency

**Location:** Frontend API calls ↔ Backend route handlers

**Rule:** Frontend and backend must share the same type definitions for API requests and responses. No inline type definitions in API calls.

**Rationale:** Type drift between frontend and backend causes:
- Runtime errors from mismatched fields
- Silent data loss
- Difficult debugging ("it works in Postman but not in the app")

**What This Means:**
- Define shared types in `frontend/types/api.ts`
- Backend Pydantic models are the source of truth
- Use zod for runtime validation on frontend
- API response shapes must match exactly

**Pattern:**
```typescript
// frontend/types/api.ts
export interface ChatResponse {
  response: string;
  companies?: Company[];
  thread_id: string;
}

// Usage - matches backend ChatResponse model
const response = await fetch('/chat', { ... });
const data: ChatResponse = await response.json();
```

**Enforced By:** TypeScript compilation + API integration tests

---

## Part III: AI/LLM Integrity Rules

---

## Rule 10: LLM Configuration Single Source of Truth

**Location:** `backend/core/llm.py`

**Rule:** All LLM/Gemini configuration MUST happen in `core/llm.py`. No endpoint or function may call `genai.configure()` or create new model instances directly.

**Rationale:** Duplicate LLM configuration caused a critical production bug where:
- "Show me semiconductor companies" returned mechanical engineering results
- Search context from previous queries bled into new queries
- Global state pollution from multiple `genai.configure()` calls

**What This Means:**
```python
# ❌ FORBIDDEN - Never do this in endpoints
import google.generativeai as genai
genai.configure(api_key=os.getenv("GOOGLE_API_KEY"))
model = GenerativeModel('gemini-2.5-flash')

# ✅ REQUIRED - Use centralized instances
from core.llm import llm, structured_llm, grounded_search_model
response = await llm.ainvoke("Your prompt here")
```

**Available Instances:**
| Instance | Use Case |
|----------|----------|
| `llm` | Normal chat/generation tasks |
| `structured_llm` | Structured extraction (lower temperature) |
| `grounded_search_model` | Web search capabilities |

**Enforced By:** Code review + `tests/invariants/test_llm_single_source.py`

---

## Rule 11: Prompt Template Centralization

**Location:** `backend/graph/nodes/*/prompts/` or `backend/prompts/`

**Rule:** All prompts must be stored as templates, not inline strings. Prompts must be versioned and testable.

**Rationale:** Inline prompts cause:
- Inconsistent behavior across similar features
- Difficulty tracking prompt changes
- No A/B testing capability
- Scattered prompt logic across codebase

**What This Means:**
```python
# ❌ FORBIDDEN - Inline prompts
response = llm.invoke(f"Extract entities from: {user_input}")

# ✅ REQUIRED - Template-based prompts
from prompts.extraction import ENTITY_EXTRACTION_PROMPT
response = llm.invoke(ENTITY_EXTRACTION_PROMPT.format(user_input=user_input))
```

**Prompt File Structure:**
```
backend/prompts/
├── extraction/
│   ├── entity_extraction.py
│   └── intent_classification.py
├── response/
│   ├── company_response.py
│   └── clarification.py
└── __init__.py
```

**Enforced By:** Code review

---

## Rule 12: LLM Response Validation

**Location:** All code that processes LLM responses

**Rule:** All LLM responses must be validated before use. Never trust raw LLM output for critical operations.

**Rationale:** LLMs can return:
- Malformed JSON
- Hallucinated data
- Unexpected formats
- Empty or null responses

**What This Means:**
```python
# ❌ FORBIDDEN - Trusting raw output
entities = json.loads(llm_response)
company_name = entities["company"]

# ✅ REQUIRED - Validated output
try:
    entities = json.loads(llm_response)
    validated = EntityExtractionSchema.model_validate(entities)
    company_name = validated.company
except (json.JSONDecodeError, ValidationError) as e:
    logger.warning(f"LLM response validation failed: {e}")
    return fallback_response()
```

**Enforced By:** Pydantic validation in response handlers

---

## Part IV: Full-Stack Coordination Rules

---

## Rule 13: Error Response Format Consistency

**Location:** Backend routes + Frontend error handling

**Rule:** All API errors must follow a consistent format. Frontend error handling must expect this format.

**Standard Error Format:**
```json
{
  "error": true,
  "code": "VALIDATION_ERROR",
  "message": "Human-readable error message",
  "details": { "field": "industry", "reason": "Invalid industry code" }
}
```

**Error Code Categories:**
| Prefix | Meaning |
|--------|---------|
| `AUTH_*` | Authentication/authorization errors |
| `VALIDATION_*` | Input validation failures |
| `NOT_FOUND_*` | Resource not found |
| `INTERNAL_*` | Server-side errors |
| `LLM_*` | LLM/AI processing errors |

**Rationale:** Inconsistent error formats cause:
- Frontend crashes from unexpected shapes
- Poor error messages to users
- Difficult error tracking

**Enforced By:** `backend/middleware/error_handler.py` + frontend error boundary

---

## Rule 14: Authentication Token Flow

**Location:** Frontend Supabase client ↔ Backend auth middleware

**Rule:** Authentication tokens must flow through a single, documented path. No ad-hoc token handling.

**Token Flow:**
```
Frontend: Supabase auth → access_token → Authorization header
Backend: Auth middleware → extract token → validate → user context
```

**What This Means:**
- Frontend: Always use Supabase client, never store tokens manually
- Backend: Always extract user from `request.state.user`
- Never pass user_id as request body parameter
- Token refresh is handled by Supabase client automatically

**Enforced By:** `backend/middleware/auth.py`

---

## Part V: Feature Development Rules

---

## Rule 15: Feature Development Gate

**Rule:** Before implementing any new feature, the following checklist must be completed.

### Pre-Implementation Checklist
- [ ] Read relevant CLAUDE.md files for the modules involved
- [ ] Check CHANGELOG.md for recent related changes
- [ ] Identify all files that will be modified
- [ ] Confirm no existing functionality already solves this
- [ ] Identify potential side effects on existing features
- [ ] Define acceptance criteria

### Implementation Checklist
- [ ] Follow single responsibility principle
- [ ] Add appropriate error handling
- [ ] Add logging at key decision points
- [ ] Create or update types/models as needed
- [ ] No inline magic numbers or strings

### Post-Implementation Checklist
- [ ] Add unit tests for new functions
- [ ] Add integration tests for new flows
- [ ] Update relevant CLAUDE.md documentation
- [ ] Update CHANGELOG.md
- [ ] Run full test suite
- [ ] Manual smoke test

**Rationale:** Features implemented without this checklist have historically caused:
- Duplicate functionality
- Broken existing features
- Missing test coverage
- Documentation drift

---

## Rule 16: Debugging Protocol

**Rule:** When debugging issues, follow this systematic protocol rather than making random changes.

### Debugging Decision Tree

```
1. REPRODUCE
   └─ Can you reproduce the issue?
      ├─ YES → Go to step 2
      └─ NO → Gather more information (logs, user reports)

2. ISOLATE
   └─ Is this frontend, backend, or both?
      ├─ Frontend → Check console, network tab, React DevTools
      ├─ Backend → Check logs, test endpoint with curl/Postman
      └─ Both → Start with backend, then frontend

3. IDENTIFY LAYER
   └─ Which layer is the bug in?
      ├─ API Route → Check request parsing, auth
      ├─ Service → Check business logic, external calls
      ├─ Database → Check queries, constraints
      ├─ LLM → Check prompts, response parsing
      └─ State → Check state mutations, checkpointing

4. HYPOTHESIS
   └─ Form a hypothesis about the cause
      ├─ Write it down
      └─ Design a test to confirm/deny

5. FIX
   └─ Apply minimal fix
      ├─ Add regression test FIRST
      └─ Then fix the code

6. VERIFY
   └─ Does the fix work?
      ├─ YES → Check for side effects, merge
      └─ NO → Return to step 3
```

### Common Issue Patterns

| Symptom | Likely Cause | First Check |
|---------|--------------|-------------|
| 500 error | Unhandled exception | Backend logs |
| Empty response | LLM parsing failure | Response validation |
| Stale data | Caching/state issue | SearchContext flow |
| Wrong results | Context bleed | LLM configuration |
| Auth failure | Token expiry | Network tab, token validity |
| Slow response | LLM/DB latency | Timing logs |

**Enforced By:** Team discipline

---

## Part VI: Quick Reference Tables

---

## Quick Reference (Backend Rules 1-6)

| Rule | One-Liner | Test File |
|------|-----------|-----------|
| 1 | Turn classification only in `domains/conversation/turn_classification.py` | `test_turn_classification_regression.py` |
| 2 | All state fields declared in `graph/state.py` | `test_state_schema_contract.py` |
| 3 | State must be JSON-serializable | `test_state_json_safety.py` |
| 4 | Search params only in `SearchContext` | `test_multiturn_regression.py` |
| 5 | Workflow changes need tests | Code review |
| 6 | Strict import boundaries | `test_import_boundaries.py` |

## Quick Reference (Frontend Rules 7-9)

| Rule | One-Liner | Enforcement |
|------|-----------|-------------|
| 7 | Server/Client Component boundaries explicit | TypeScript + Code review |
| 8 | State at appropriate level, no prop drilling | Code review |
| 9 | Shared types for API contracts | TypeScript + Integration tests |

## Quick Reference (AI/LLM Rules 10-12)

| Rule | One-Liner | Enforcement |
|------|-----------|-------------|
| 10 | LLM config only in `core/llm.py` | Code review + Invariant test |
| 11 | Prompts in templates, not inline | Code review |
| 12 | Validate all LLM responses | Pydantic validation |

## Quick Reference (Full-Stack Rules 13-14)

| Rule | One-Liner | Enforcement |
|------|-----------|-------------|
| 13 | Consistent error response format | Error handler middleware |
| 14 | Token flow through documented path | Auth middleware |

## Quick Reference (Process Rules 15-16)

| Rule | One-Liner | Enforcement |
|------|-----------|-------------|
| 15 | Feature development checklist required | Team discipline |
| 16 | Systematic debugging protocol | Team discipline |

---

## Adding New Rules

When adding a new architectural rule:

1. Document it in this file with:
   - Location (which files/modules it applies to)
   - Rule statement (what must/must not happen)
   - Rationale (why this rule exists)
   - What it means in practice
   - How it's enforced

2. Create or update an invariant test in `tests/invariants/`

3. Update the test's docstring to reference this rule:
   ```python
   """
   Enforces Rule X from CODE_INTEGRITY_RULES.md: [rule description]
   """
   ```

4. Link the rule from `CLAUDE.md` if it affects daily development

---

## Violation Handling

When an invariant test fails:

1. **Do not bypass the test** - The rule exists for a reason
2. **Understand why** - Read the rule's rationale
3. **Fix at the source** - Don't work around, fix the violation
4. **If the rule is wrong** - Discuss and update the rule + test together

---

## Related Documentation

- **Duplicate File:** `docs/architecture-and-integrity/CODE_INTEGRITY_RULES.md` contains additional backend-specific rules (10 rules). Consider this file as the primary, holistic reference.
- **Coding Standards:** See `docs/CODING_STANDARDS.md` for implementation standards
- **Module Documentation:** See `backend/*/CLAUDE.md` for module-specific patterns

---

*These rules are enforced by automated tests and team discipline. See `backend/tests/invariants/` for implementations.*
