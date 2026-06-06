# CLAUDE.md — Trajectry Career Advisor Bot

## Critical Rules

**PYTHON VIRTUAL ENVIRONMENT — MANDATORY:**
```bash
source /Users/amritabhui/Desktop/career-advisor-bot/venv/bin/activate
# Venv is in the PROJECT ROOT (not backend/). No exceptions.
# THEN run any Python command.
```

**GEMINI — NEVER call `genai.configure()` in endpoints:**
```python
# WRONG: genai.configure(api_key=os.getenv("GOOGLE_API_KEY"))
# CORRECT:
from core.llm import llm, structured_llm, grounded_search_model
```
Root cause: duplicate `genai.configure()` creates global state pollution between endpoints.

**SPEC-FIRST WORKFLOW — MANDATORY. NO EXCEPTIONS.**

Strict order — never reversed, never skipped:
1. Write the full SPEC section INTO THE SPEC FILE: root cause, fix plan, exact files, DoD
2. Only after the spec section exists in the file → write the code
3. Writing the spec in chat/terminal does NOT count — it must be in the file
4. Never write code and spec simultaneously
5. Retroactive specs (written after code) are violations — log them under "What Was Done Out of Order" in the SPEC file

SPEC file location: `/home/lap-68/Documents/gt-deepanshu/careet-advisor-bot-analysis/specs/`
Naming: `SPEC_0NN_short_description.md` — current next number: **SPEC-063**

**Every SPEC must contain:**
- Root cause (WHY, not just where)
- Fix plan (exact code changes)
- Files table: `| File | Change | Bug/IMP | Committed Y/N |`
- Definition of done (verifiable)
- "What Was Done Out of Order" section if any violations occurred

**Applies to:** bugs, improvements, features, refactors — anything touching >1 file or
with a non-obvious root cause.

**ONE SPEC PER BUG — MANDATORY:**
Never batch multiple bugs or changes into a single SPEC. Each bug, each change, each
improvement gets its own SPEC. Reasons:
1. Full flow must be traced independently for each bug before writing any fix
2. Batching hides what was actually fixed and what wasn't
3. One SPEC per commit — clean audit trail, clean revert if needed
4. Do not rush to fix everything at once — deep analysis of one thing beats
   shallow analysis of five things

Order bugs by priority, write one SPEC, implement, commit, then move to the next.

**ENGINEERING RULES — NON-NEGOTIABLE:**

1. **No patch fixes. Find the root cause.**
   Before writing any fix, identify WHY the problem happens, not just WHERE it happens.
   A patch moves the failure threshold (e.g. `max_connections=2→10`) without fixing the
   underlying design (e.g. Redis called on every request). Patches compound into technical
   debt and create new failure modes at higher load.
   Ask: "If traffic doubles, does this fix still hold?" If no → it's a patch.

2. **Do not assume. Verify first.**
   Read the actual code, read the actual logs, check the actual schema before writing anything.
   If you're unsure what a function does or what a value contains — READ IT, don't guess.
   Wrong assumptions cause fixes that look correct but break in production.

3. **Push back when a proposed fix is wrong.**
   If the user proposes a patch fix or a direction you believe is architecturally incorrect,
   say so explicitly with your reasoning before implementing. Propose the better solution.
   "I disagree because X, the better approach is Y" is the expected response, not silent compliance.

4. **Research before acting on unfamiliar territory.**
   If you don't know the correct solution to a problem (e.g. Redis connection pooling strategy,
   React state initialization patterns, JWT revocation best practices), use WebSearch/WebFetch
   to find authoritative guidance before writing code. Never invent solutions for known problems.

5. **Define "done" before starting.**
   For any non-trivial fix: state the root cause, the permanent solution, and what "fixed"
   looks like in production logs/metrics before touching code.

**SUPABASE — NEVER use sync .execute() inside async handlers:**
```python
# WRONG: blocks the entire uvicorn event loop
async def get_user_profile(self, user_id):
    result = self.supabase.table('user_profiles').select('*').eq('user_id', user_id).execute()

# CORRECT: wrap sync calls in to_thread
async def get_user_profile(self, user_id):
    result = await asyncio.to_thread(
        lambda: self.supabase.table('user_profiles').select('*').eq('user_id', user_id).execute()
    )
```
Root cause: `create_client` (supabase==2.16.0) is synchronous. `.execute()` makes a blocking HTTP call. Inside `async def`, this freezes the event loop — no other request can process until Supabase responds. Works locally (1 user), breaks in prod (concurrent users). See `product-vision/incomplete/DEPLOYMENT_SYNC_ISSUES.txt` for full audit.

**DOCKERFILE — NEVER bypass the app's worker config:**
```dockerfile
# WRONG: hardcodes single worker, ignores main.py --workers logic
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]

# CORRECT: let the app manage workers
CMD ["python", "main.py"]
```
Root cause: single-worker prod means one blocked request (sync DB call, slow LLM) stalls every other user. The app's entrypoint already handles `--workers` via env var.

**HTTPX — ALWAYS set explicit timeout on external calls:**
```python
# WRONG: default timeout is infinite — hangs forever if upstream is down
async with httpx.AsyncClient() as client:
    resp = await client.get(url)

# CORRECT: always set timeout (10s default, adjust per use case)
async with httpx.AsyncClient(timeout=10) as client:
    resp = await client.get(url)
```
Root cause: one hung external call (API down, DNS timeout) holds a worker indefinitely. With single/few workers this cascades into full outage.

**CODE REVIEW RULES:**
1. Do not delete or shorten functions unless explicitly requested
2. Never make structural changes without explaining why first
3. Make only the specific, targeted changes requested — do not refactor unrelated code
4. If uncertain, ask for clarification before changing

## Code Standards (non-negotiable)

**Styling rules:**
- Never use inline styles (`style=` or `style={{`) except for CSS vars with no Tailwind mapping (e.g. `--landing-header-height`, `--landing-pad`)
- Use Tailwind theme classes first (`bg-primary`, `text-muted-foreground`, `bg-card`, `text-auth-heading`, `bg-auth-info-bg`)
- Bracket syntax is valid only for landing-specific tokens (`text-[var(--landing-text)]`, `bg-[var(--landing-bg-card)]`)
- All 95+ design tokens: `styles/tokens.css` -> mapped in `globals.css` `@theme inline`
- Auth pages use auth-specific classes: `text-auth-heading`, `text-auth-body`, `text-auth-muted`, `bg-auth-info-bg`, `border-auth-info-border`
- Never hardcode hex colors, pixel spacing, or shadow values in component files
- Never use Tailwind arbitrary values for things that have a token (write `text-muted-foreground` not `text-[#6B7280]`)

**Component rules:**
- Never duplicate a component that already exists — check `/components/ui` and `/components/custom-ui` first
- Never put data fetching or business logic in visual components
- Every new shared pattern gets its own component in `/components`

**Before completing any task:**
- Search for `style=` and `style={{` in all files you touched
- Search for raw hex codes (`#`) in component files you touched
- If you introduced any, fix them before reporting completion

**Architecture guardrails:**
- Do not change API calls, data flow, or business logic during visual tasks
- Do not add dependencies without explaining why
- Do not suppress linting or type-check warnings

## Build & Test Commands

```bash
# Backend (venv is in project root, NOT backend/)
source venv/bin/activate && cd backend
python main.py                                    # Dev server (port 8000)
make test                                         # All tests
pytest tests/unit/ -v                             # Unit tests
pytest tests/ -v --cov=backend --cov-report=html  # With coverage
make lint && make format && make type-check        # Code quality

# Frontend
cd frontend
npm run dev       # Dev server (port 3000)
npm run build     # Production build
npm run lint      # Linting

# Kill ports before starting
lsof -ti:8000 | xargs kill -9 2>/dev/null || true
lsof -ti:8001 | xargs kill -9 2>/dev/null || true
```

## Architecture

- **Backend**: FastAPI + LangGraph workflow v3 + Google Gemini 2.5 Flash
- **Frontend**: Next.js 15 + React 19 + TypeScript + Tailwind CSS v4
- **Database**: Supabase PostgreSQL (prod) + SQLite (dev checkpointing)
- **Voice**: LiveKit + Akira voice agent
- **APIs**: Apollo, Prospeo (contacts), PredictLeads (companies), Resend (email)

## File Organization

```
backend/
  main.py                      # FastAPI entry point, all routes registered here
  core/llm.py                  # Centralized Gemini config (ALWAYS use this)
  core/ontology_cache.py       # 9,200+ synonyms (377 industries, 1,015 skills)
  graph/workflow_v3.py          # LangGraph StateGraph with 7 nodes
  graph/nodes/                  # Individual workflow nodes
  models/                       # Pydantic models (profile.py, tracking.py, etc.)
  routes/                       # FastAPI routers (contacts, companies, etc.)
  services/                     # Business logic (contacts/, enrichment/, etc.)
  services/contacts/            # Provider waterfall: Apollo -> Prospeo -> fallback
  middleware/                   # Auth (JWT), error handling, performance
  config/settings.py            # Pydantic Settings with env vars
  utils/db_auth.py              # Supabase operations

frontend/
  app/                          # Next.js App Router (pages, layouts)
  components/                   # React components
  components/ui/                # shadcn primitives (Button, Card, Dialog, etc.)
  components/custom-ui/         # Custom non-shadcn UI (ConfirmModal, ios-spinner, etc.)
  components/chat/              # ChatInterface, ChatInput, MessageBubble
  components/profile/           # ProfileModal, profile forms
  components/opportunities/     # Pipeline tracking, StatusDropdown
  components/companies/         # CompaniesPanel, company cards
  hooks/                        # useChat, useAuth custom hooks
  lib/utils.ts                  # cn() helper (clsx + tailwind-merge)
  lib/debugLog.ts               # Dev-only logging (debugLog, debugError)
  styles/tokens.css             # Design tokens (accent: #2589C9)
```

## Chat Pipeline (Gemini tool calling)

- User message -> Gemini tool calling -> search/clarify/respond
- Tools: search_companies, get_company_details, clarify
- Search uses shared pipeline: L1 normalize -> L2 retrieve -> L3 rank
- State: 10 fields in ChatState (LangGraph checkpointed via SQLite)
- Files:
  - services/chat/chat_agent.py — handle_chat_message(), tool dispatch
  - services/chat/tools.py — Gemini tool schemas (CHAT_TOOLS)
  - services/chat/response_builder.py — panel_data formatting
  - routes/chat_routes.py — POST /api/chat endpoint
  - graph/workflow/graph.py — 1-node LangGraph (state persistence)
  - graph/state.py — ChatState TypedDict (10 fields)

## Key Patterns

- **Contact waterfall**: Apollo -> Prospeo -> fallback (services/contacts/)
- **Provider pattern**: BaseContactProvider ABC with search_people/enrich_contact
- **Services**: async, asyncio.gather for parallel, graceful degradation, singleton getter
- **Models**: Pydantic BaseModel with Field(description=...), validators
- **Frontend**: 'use client', custom hooks, debugLog not console.log, API_URL from env
- **Tests**: pytest, test classes, helper factories prefixed `_`, parametrized tests

## Environment Variables (backend/.env)

```
GOOGLE_API_KEY=            # Required — Gemini
SUPABASE_URL=              # Required — Database
SUPABASE_ANON_KEY=         # Required — Auth
LANGSMITH_API_KEY=         # Optional — Observability
APOLLO_API_KEY=            # Contacts
PROSPEO_API_KEY=           # Contacts
RESEND_API_KEY=            # Email
PREDICTLEADS_API_KEY=      # Company data
LIVEKIT_API_KEY=           # Voice agent
LIVEKIT_API_SECRET=        # Voice agent
```

## shadcn/ui Rules

- All UI primitives must use shadcn from `/components/ui` — installed components:
  Button, Card, Input, Badge, Tabs, Dialog, Select, Separator, Tooltip,
  Accordion, Dropdown Menu, Textarea, Label
- Never build a custom version of any installed shadcn component
- shadcn components use Tailwind theme classes (`bg-primary`,
  `text-muted-foreground`, etc.) — not bracket syntax
- Extend shadcn with wrapper components when needed — don't bypass
- Custom non-shadcn UI lives in `/components/custom-ui` (ConfirmModal, ios-spinner,
  SignupNudgeModal, MatchesEmptyState, MatchesOnboarding, vertical-steps, etc.)
- Source of truth for colors: `styles/tokens.css` -> mapped in `globals.css` `@theme inline`
- `lib/utils.ts` has `cn()` (clsx + tailwind-merge) — use it for all class merging
- CSS files: `tokens.css` (vars), `base.css` (resets), `animations.css` (keyframes),
  `components.css` (chat/auth/landing), `utilities.css` (layout/auth/error), `landing.css` (landing page)

## Icons

- Use `lucide-react` for all icons — no other icon library
- Never add `@heroicons/react`, `react-icons`, or other icon packages
- shadcn config: `frontend/components.json`

## Icon standards
- Default icon size: size={16} for inline/buttons, size={20} for standalone, size={24} for hero/empty states
- Icon color: always use currentColor (inherits from parent text color) — never hardcode icon colors
- Icon stroke width: use default (2) — never mix stroke widths

## Module-Specific Docs

Read the relevant CLAUDE.md before working on a module:
- `backend/graph/CLAUDE.md` — Workflow nodes, state
- `backend/services/CLAUDE.md` — Business logic
- `backend/routes/CLAUDE.md` — API endpoints
- `backend/models/CLAUDE.md` — Data models
- `backend/middleware/CLAUDE.md` — Auth, errors
- `frontend/components/CLAUDE.md` — React components
- `frontend/app/CLAUDE.md` — Next.js pages

## Sprint Plans

Candidate journey (Sprints 1-3i): `docs/candidate-sprints/`
Employer side (Sprints 4-17): `docs/employer-sprints/`
Platform & extra features (P1-P12): `docs/platform-sprints/`

When implementing a sprint, read the full sprint plan first — they contain
exact file paths, class names, method signatures, test cases, and dependencies.

## Supabase Column Truth (verified live 2026-04-14)

**CRITICAL — Always use these exact `.get()` keys when reading from user_profiles:**
```
working_language_pref   ← CORRECT (NOT "working_languages", NOT "languages")
resume_education        ← CORRECT (NOT "education")
target_industry         ← CORRECT (NOT "current_industry")
resume_skills           ← CORRECT (NOT "skills")
resume_work_experience  ← CORRECT (NOT "work_experience")
years_experience        ← CORRECT (INTEGER 0-50, added 2026-04-14)
experience_level        ← CORRECT (exists in live schema as of 2026-04-14 check)
```

**Columns that DO NOT EXIST in user_profiles:**
```
career_level       — derived at runtime by LLM extraction, NOT a DB column
current_industry   — does not exist (use target_industry)
education          — does not exist (use resume_education)
working_languages  — does not exist (use working_language_pref)
preferred_location — does not exist (use target_location)
technical_background — does not exist
```

**Never trust migration files for schema. Query Supabase directly.**

## Database Tables (live Supabase — 20+ tables)

Core tables:
- `companies` (31 cols) — PredictLeads + LinkedIn enrichment data
- `jobs` (29 cols) — PredictLeads job openings, FK to companies
- `user_profiles` (36 cols) — Candidate profiles (voicebot + CV upload)
- `user_assessments` (13 cols) — 8 assessment dimensions (0.0-1.0)

CRM / Pipeline:
- `saved_companies` — User's saved companies with kanban status
- `shortlisted_jobs` — User's shortlisted individual jobs
- `activities` — Activity tracking (status changes, emails, etc.)
- `company_contacts` — Contact lookup results (Apollo/Prospeo)

Outreach:
- `sent_emails` — Emails sent via Resend
- `email_events` — Delivery webhooks (opened, clicked, bounced)
- `outreach_log` — Rate limiting and audit trail
- `suppression_list` — Unsubscribed/bounced contacts
- `company_blacklist` — Companies blocked from outreach

Session / Analytics:
- `conversation_sessions` — Chat session tracking
- `interaction_logs` — Usage analytics
- `user_bookmarks` — Saved items
- `user_feedback` — User feedback
- `user_behavior_summary` — Aggregated behavior
- `user_industry_patterns` — Industry preference patterns
- `user_reports` — Generated reports
- `reminders` — User reminders
