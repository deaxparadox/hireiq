# PRD: Production Readiness — Career Advisor Bot

**Version:** 2.0
**Date:** 2026-02-25
**Author:** Product (from code audit)
**Audience:** Developer(s) implementing production readiness
**Priority Legend:** P0 = blocks launch, P1 = should fix before launch, P2 = post-launch
**Update v2.0:** Added LiveKit/Voicebot integration production hardening (Sections 2.9-2.14, 3.9-3.12)

---

## 1. Overview

The Career Advisor Bot is feature-complete for MVP but has critical infrastructure gaps blocking production deployment. This PRD covers the minimum viable production (MVP-Prod) work needed to safely serve real users, organized into three phases:

- **Phase 1 (P0):** Must fix before any real user touches it
- **Phase 2 (P1):** Should fix before public launch
- **Phase 3 (P2):** Nice-to-have improvements

**Current state:** Backend is ~65% production-ready. Frontend is ~35% production-ready. Voice agent is ~30% production-ready.

> **Note:** The LiveKit voicebot integration (merged via PR #1) introduces a new real-time voice agent with OpenAI Realtime API, Supabase service-role access, and WebRTC connections. This adds new attack surface and cost vectors that require dedicated hardening before production.

---

## 2. Phase 1: Critical Blockers (P0)

These items MUST be completed before any real user accesses the app. Estimated: 5-7 days for an experienced developer (includes voicebot items).

---

### 2.1 Backend: Rate Limiting

**Problem:** No rate limiting exists. Anyone can spam the API and run up Gemini costs.

**Requirements:**
- Install `slowapi` (or equivalent FastAPI-compatible rate limiter)
- Apply global rate limit: **100 requests/minute per IP**
- Apply per-endpoint limits:
  - `POST /chat`: **20 requests/minute per user** (most expensive — triggers 3-4 Gemini calls)
  - `POST /chat/initialize`: **10 requests/minute per user**
  - `POST /api/portfolio/*`: **5 requests/minute per user** (triggers 8 Gemini calls)
  - `POST /livekit/token`: **5 requests/minute per user** (creates LiveKit sessions + OpenAI Realtime connections)
  - `GET` endpoints: **60 requests/minute per user**
- Return `429 Too Many Requests` with `Retry-After` header
- Log rate limit hits for monitoring

**Files to modify:**
- `backend/main.py` — add middleware
- Create `backend/middleware/rate_limit.py` if needed

**Acceptance criteria:**
- [ ] Rate limiting middleware active on all endpoints
- [ ] Chat and portfolio endpoints have stricter limits
- [ ] 429 responses include `Retry-After` header
- [ ] Rate limit events are logged

---

### 2.2 Backend: Enable JWT Signature Verification

**Problem:** `backend/middleware/auth.py:83` has `verify_signature: False`. Anyone can craft a fake JWT and impersonate any user.

**Requirements:**
- Fetch Supabase JWKS (JSON Web Key Set) from `{SUPABASE_URL}/auth/v1/.well-known/jwks.json`
- Cache the public key (refresh every 24h or on verification failure)
- Enable signature verification: `jwt.decode(token, public_key, algorithms=["RS256"], audience="authenticated")`
- Keep the current behavior as a fallback ONLY when `DEBUG=true`

**Files to modify:**
- `backend/middleware/auth.py` — lines 80-90

**Acceptance criteria:**
- [ ] JWT signature verified against Supabase public key in production
- [ ] Invalid/forged tokens return 401
- [ ] Key is cached and refreshed gracefully
- [ ] `DEBUG=true` mode still works for local development

---

### 2.3 Backend: Security Headers

**Problem:** No CSP, HSTS, X-Frame-Options, or X-Content-Type-Options headers.

**Requirements:**
Create security headers middleware that adds to all responses:
```
X-Content-Type-Options: nosniff
X-Frame-Options: DENY
X-XSS-Protection: 1; mode=block
Referrer-Policy: strict-origin-when-cross-origin
Strict-Transport-Security: max-age=31536000; includeSubDomains (HTTPS only)
Content-Security-Policy: default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'
Permissions-Policy: camera=(), microphone=(self), geolocation=()
```

> **Note (v2.0):** `microphone` must be set to `(self)` not `()` because the voice agent (AkiraOnboarding) requires microphone access via `navigator.mediaDevices.getUserMedia()`. The CSP must also allow WebSocket connections to your LiveKit server URL (e.g., `connect-src 'self' wss://your-livekit-url`).

**Files to create/modify:**
- Create `backend/middleware/security_headers.py`
- `backend/main.py` — register middleware before CORS

**Acceptance criteria:**
- [ ] All responses include security headers
- [ ] Headers don't break frontend functionality (test CSP carefully)
- [ ] HSTS only applied when running over HTTPS
- [ ] Voice agent microphone access works with Permissions-Policy
- [ ] LiveKit WebSocket connections not blocked by CSP

---

### 2.4 Backend: Request Size Limits

**Problem:** No body size limit. A malicious user could send a 100MB payload.

**Requirements:**
- Set max request body size to **1MB** globally
- Chat message max already validated at 5,000 chars (Pydantic) — keep this
- Add Uvicorn `--limit-max-requests` and `--limit-concurrency` flags for production

**Files to modify:**
- `backend/main.py` — add middleware or Uvicorn config
- Production startup command

**Acceptance criteria:**
- [ ] Requests >1MB return 413 Payload Too Large
- [ ] Normal chat/profile operations unaffected

---

### 2.5 Frontend: Error & Loading Pages

**Problem:** Crashes show white screen. Navigation feels frozen.

**Requirements:**

**Error page (`frontend/app/error.tsx`):**
- Must be a Client Component (`'use client'`)
- Show branded error UI matching app design
- Include "Try again" button that calls `reset()`
- Include "Go home" link
- Log error to console (will be replaced by Sentry in Phase 2)

**404 page (`frontend/app/not-found.tsx`):**
- Show branded 404 UI
- Include "Go home" link
- Match app design system (use CSS variables from tokens.css)

**Loading page (`frontend/app/loading.tsx`):**
- Show app-branded loading spinner/skeleton
- Use existing LoadingSpinner component (fix the broken CSS class first — `loading-spinner-border` in `components/ui/LoadingSpinner.tsx:23` is undefined)

**Files to create:**
- `frontend/app/error.tsx`
- `frontend/app/not-found.tsx`
- `frontend/app/loading.tsx`

**Files to fix:**
- `frontend/components/ui/LoadingSpinner.tsx` — define or fix `loading-spinner-border` class
- `frontend/styles/components.css` — add spinner class if missing

**Acceptance criteria:**
- [ ] Unhandled errors show branded error page with retry
- [ ] Invalid URLs show branded 404 page
- [ ] Route transitions show loading indicator
- [ ] LoadingSpinner renders correctly

---

### 2.6 Frontend: Fix Hardcoded URLs

**Problem:** 9 component files have hardcoded `localhost:8000` that will break in production.

**Requirements:**
- Replace ALL instances of `http://localhost:8000` or `localhost:8000` with:
  ```typescript
  const API_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';
  ```
- OR create a shared constant: `frontend/lib/config.ts` exporting `API_URL`

**Files to fix (all instances):**
- `components/sidebar/Sidebar.tsx` (3 instances)
- `components/tracking/TrackingModal.tsx`
- `components/settings/SettingsModal.tsx`
- `components/settings/DiscoverModal.tsx`
- `components/profile/ProfileModal.tsx`
- `components/dashboard/SavedCompaniesKanban.tsx`
- `components/dashboard/ActivityTimeline.tsx`
- `components/dashboard/ReminderWidget.tsx`
- `components/dashboard/SuggestedContacts.tsx`
- `components/dashboard/EmailDraftPanel.tsx`
- `lib/livekitApi.ts` (v2.0 — has `localhost:8000` fallback that already uses env var pattern, but verify)

**Acceptance criteria:**
- [ ] Zero hardcoded localhost URLs remain in any component
- [ ] `grep -r "localhost:8000" frontend/components/` returns nothing
- [ ] App works when `NEXT_PUBLIC_API_URL` is set to a remote server

---

### 2.7 Frontend: Remove alert() Calls

**Problem:** 6 files use browser `alert()` — unprofessional for a production app.

**Requirements:**
- Replace all `alert()` calls with a toast notification system
- Use a lightweight toast library (e.g., `react-hot-toast` or `sonner`) OR build a simple one using the existing z-index system (`z-[9999]` for toasts per CLAUDE.md)
- Toast types: success (green), error (red), warning (amber)

**Acceptance criteria:**
- [ ] Zero `alert()` calls remain in codebase
- [ ] `grep -r "alert(" frontend/components/` returns nothing
- [ ] User-facing messages show as styled toasts

---

### 2.8 Frontend: Remove console.log Pollution

**Problem:** 35+ `console.log`/`console.error` statements in production components. The voicebot integration added ~15 more.

**Requirements:**
- Remove all direct `console.*` calls from components
- Use the existing `debugLog`/`debugError`/`debugWarn` from `lib/debugLog.ts` (already gated behind `NODE_ENV === 'development'`)
- OR simply remove the log statements if they're not needed

**Voice module files with console.log/error (v2.0):**
- `hooks/useLiveKit.ts` — 9 instances (lines 79, 86, 89, 93, 99, 103, 114, 135, 148) — includes PII (participant.identity = user ID)
- `components/voice/AkiraOnboarding.tsx` — line 66
- `components/voice/VoiceCall.tsx` — line 218
- `components/voice/AudioVisualizer.tsx` — lines 228, 267

**Acceptance criteria:**
- [ ] Zero `console.log`, `console.error`, `console.warn` calls in component files
- [ ] Debug logging uses `debugLog`/`debugError`/`debugWarn` only
- [ ] No user IDs or PII logged in voice module console statements

---

### 2.9 Voice Agent: Missing Environment Variables (P0)

**Problem:** The LiveKit voice agent requires 4-5 environment variables that are NOT in `.env.example` or documented anywhere except `LIVEKIT_INTEGRATION.md`. Deployment will fail silently.

**Requirements:**
- Add to `backend/.env` and `.env.example`:
  ```env
  # LiveKit Voice Agent
  LIVEKIT_URL=wss://your-livekit-server.livekit.cloud
  LIVEKIT_API_KEY=your-api-key
  LIVEKIT_API_SECRET=your-api-secret
  OPENAI_API_KEY=your-openai-key              # Required for voice agent Realtime API
  SUPABASE_SERVICE_ROLE_KEY=your-service-key   # Required for voice agent DB writes (bypasses RLS)
  ```
- Add to `frontend/.env.example`:
  ```env
  NEXT_PUBLIC_LIVEKIT_URL=wss://your-livekit-server.livekit.cloud
  ```
- Add startup validation in `backend/config/settings.py` — warn if LiveKit vars are empty when voice feature is expected

**Files to modify:**
- `.env.example` (root)
- `backend/config/settings.py` — add validation
- `frontend/.env.example` — add NEXT_PUBLIC_LIVEKIT_URL

**Acceptance criteria:**
- [ ] All LiveKit/OpenAI env vars documented in `.env.example`
- [ ] Backend logs warning at startup if LiveKit vars are missing
- [ ] Frontend shows "Voice unavailable" if NEXT_PUBLIC_LIVEKIT_URL is not set (not a cryptic error)

---

### 2.10 Voice Agent: PII in stdout Logs (P0)

**Problem:** `backend/agents/voice_agent.py` uses `print()` statements that output email addresses and assessment scores to stdout in production.

**Specific locations:**
- Lines 846-852: Prints email + assessment scores when `user_id` is None
  ```python
  print(f"Email: {resume_email}")
  for k, v in payload.items():
      if k != "resume_email" and isinstance(v, (int, float)):
          print(f"{k}: {v:.2f}")
  ```
- Lines 893-896: Prints participant identity (user ID)

**Requirements:**
- Replace ALL `print()` calls in `voice_agent.py` with proper `logging.getLogger()` calls
- NEVER log raw email addresses — use the `mask_email()` utility from PRD 3.3
- Log user IDs as truncated: `user_id[:8]...`
- Remove assessment score printing entirely (or log at DEBUG level only)

**Files to modify:**
- `backend/agents/voice_agent.py` — all `print()` statements

**Acceptance criteria:**
- [ ] Zero `print()` statements in voice_agent.py
- [ ] No raw email addresses in any log output
- [ ] Assessment scores not visible in INFO-level logs

---

### 2.11 Voice Agent: Input Validation on Profile Data (P0)

**Problem:** `voice_agent.py:insert_user_information()` accepts raw user data from the LLM conversation with zero validation before inserting into Supabase. Combined with the service role key (which bypasses RLS), this is a direct path to database corruption.

**Requirements:**
- Validate email format (RFC 5322) before insert
- Max length checks: name (100 chars), email (254 chars), target_role (200 chars), all text fields (1000 chars)
- Sanitize strings — strip HTML/script tags
- Validate numeric fields (assessment scores) are within expected ranges (0-1 or 0-100)
- Return clear error if validation fails (don't silently skip)

**Files to modify:**
- `backend/agents/voice_agent.py` — `insert_user_information()` function (~line 671)
- Consider creating `backend/agents/validators.py` for reusable validation

**Acceptance criteria:**
- [ ] Invalid email formats rejected
- [ ] Oversized strings truncated or rejected
- [ ] No HTML/script injection possible through voice agent
- [ ] Assessment scores validated to numeric ranges

---

### 2.12 Voice Agent: LiveKit Token Scope (P0)

**Problem:** `backend/routes/livekit_routes.py` grants overly permissive token grants including `can_update_own_metadata=True`, `can_publish=True`, `can_subscribe=True`. This allows a user to potentially spoof their identity via metadata or abuse publishing.

**Requirements:**
- Restrict token grants to minimum necessary:
  ```python
  api.VideoGrants(
      room_join=True,
      room=room,
      can_update_own_metadata=False,   # Changed: prevent identity spoofing
      can_publish=True,                 # Needed for mic audio
      can_subscribe=True,               # Needed to hear agent
      can_publish_data=False,           # Not needed
  )
  ```
- Add token expiration: **15 minutes** max (currently unknown)
- Log token generation with: user_id (truncated), room name, timestamp, expiration

**Files to modify:**
- `backend/routes/livekit_routes.py` — lines 79-93

**Acceptance criteria:**
- [ ] `can_update_own_metadata` set to False
- [ ] Token has explicit expiration (15 min)
- [ ] Token generation logged for audit trail

---

### 2.13 Voice Agent: Error Handling & Session Timeout (P0)

**Problem:** The voice agent entry point (`my_agent()` in voice_agent.py) has no try/catch and no session timeout. A hung session ties up LiveKit resources and OpenAI Realtime API indefinitely.

**Requirements:**
- Wrap `session.start()` in try/except with graceful error logging
- Add session timeout: **30 minutes max** — disconnect after this duration
- Handle common failure modes:
  - OpenAI API connection failure → log + close session gracefully
  - Supabase write failure → retry once, then log + continue conversation (don't crash)
  - Participant disconnect → clean up resources
- Add basic metrics: session duration, sessions started, sessions errored

**Files to modify:**
- `backend/agents/voice_agent.py` — `my_agent()` function (~line 888)

**Acceptance criteria:**
- [ ] Session has 30-minute max timeout
- [ ] Errors in session.start() don't crash the agent process
- [ ] Failed DB writes don't kill the voice conversation
- [ ] Clean resource cleanup on all exit paths

---

### 2.14 Voice Agent: Fix Import Path & Move Test File (P0)

**Problem:** Two deployment-breaking issues:
1. `voice_agent.py` line 1: `from database import supabase_client` uses a relative import that will fail in containerized/production environments
2. `backend/test_voice_agent_save.py` is a test file sitting in the production directory — it has hardcoded test data and should be in `tests/`

**Requirements:**
- Change import to absolute: `from agents.database import supabase_client`
- Move `backend/test_voice_agent_save.py` → `backend/tests/integration/test_voice_agent_save.py`
- Add cleanup logic to the test (currently orphans test data in DB)

**Files to modify:**
- `backend/agents/voice_agent.py` — line 1
- `backend/test_voice_agent_save.py` — move to tests/

**Acceptance criteria:**
- [ ] `from agents.database import supabase_client` works in Docker environment
- [ ] No test files in `backend/` root directory
- [ ] Test cleans up after itself

---

### 2.15 Frontend: Voice Module Resource Cleanup (P0)

**Problem:** `useLiveKit.ts` line 158 has `room.disconnect()` **commented out**. When users leave the voice call, WebRTC connections, media tracks, and LiveKit sessions are NOT cleaned up. This causes resource leaks on both client and server.

**Requirements:**
- Uncomment `room.disconnect()` in the useEffect cleanup (line 158)
- Add audio stream cleanup in `AudioVisualizer.tsx` error paths (lines 236-270 — currently no cleanup on error)
- Add connection timeout: if LiveKit connection takes >15 seconds, show error toast and cancel

**Files to modify:**
- `frontend/hooks/useLiveKit.ts` — line 158
- `frontend/components/voice/AudioVisualizer.tsx` — error handling paths
- `frontend/components/voice/AkiraOnboarding.tsx` — add connection timeout

**Acceptance criteria:**
- [ ] `room.disconnect()` called on component unmount
- [ ] Audio streams released on error
- [ ] Connection attempt times out after 15 seconds with user feedback
- [ ] No WebRTC connection leaks when switching between pages

---

## 3. Phase 2: Pre-Launch (P1)

These should be completed before public launch but won't block a private beta. Estimated: 7-10 days (includes voicebot items).

---

### 3.1 Error Tracking (Sentry)

**Problem:** No visibility into production errors.

**Requirements:**
- Integrate Sentry SDK for both backend (Python) and frontend (Next.js)
- Backend: `pip install sentry-sdk[fastapi]`
- Frontend: `@sentry/nextjs`
- Configure source maps upload for readable stack traces
- Set up alerts for: error rate spike, new error types
- Wire into existing `GlobalErrorHandler` (the `to_langsmith_format()` method at `backend/middleware/error_handler.py` suggests this was planned)

**Environment variables to add:**
```env
SENTRY_DSN_BACKEND=https://...
SENTRY_DSN_FRONTEND=https://...
SENTRY_ENVIRONMENT=production
```

**Acceptance criteria:**
- [ ] Errors in both backend and frontend appear in Sentry dashboard
- [ ] Source maps work (readable stack traces)
- [ ] Alert rules configured for error spikes

---

### 3.2 Docker Configuration

**Problem:** No Dockerfile or docker-compose. Can't deploy reproducibly.

**Requirements:**

**Create `backend/Dockerfile`:**
```dockerfile
FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
EXPOSE 8000
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "2"]
```

**Create `frontend/Dockerfile`:**
```dockerfile
FROM node:20-alpine AS builder
WORKDIR /app
COPY package*.json ./
RUN npm ci
COPY . .
RUN npm run build

FROM node:20-alpine AS runner
WORKDIR /app
COPY --from=builder /app/.next/standalone ./
COPY --from=builder /app/.next/static ./.next/static
COPY --from=builder /app/public ./public
EXPOSE 3000
CMD ["node", "server.js"]
```

**Create `docker-compose.yml` (root):**
- Backend API service (port 8000)
- Frontend service (port 3000)
- **Voice agent worker service** (no port — connects outbound to LiveKit Cloud)
- Environment variable files
- Health check configuration

**Create `.dockerignore` files** for both backend and frontend.

**Acceptance criteria:**
- [ ] `docker compose up` starts both services
- [ ] Health checks pass in Docker
- [ ] Environment variables configurable via `.env` file or Docker env

---

### 3.3 PII Sanitization in Logs

**Problem:** Email addresses logged in `auth.py`. Query params logged in error handler. Compliance risk.

**Requirements:**
- `backend/middleware/auth.py:102` — log user ID instead of email: `logger.info(f"Validated token for user_id: {user.id[:8]}...")`
- `backend/middleware/auth.py:161` — same: use user ID, not email
- `backend/middleware/auth.py:105` — mask email in token dump: `{**user.to_dict(), 'email': mask_email(user.email)}`
- `backend/middleware/error_handler.py:163` — remove `query_params` from error context or sanitize known PII fields
- `backend/agents/voice_agent.py` — all `print()` statements that log emails/scores (see 2.10)
- Create a `mask_email()` utility: `"am***@gmail.com"`

**Acceptance criteria:**
- [ ] `grep -r "user.email" backend/middleware/` shows no raw email logging
- [ ] Error context does not contain raw PII
- [ ] Auth logs use masked identifiers
- [ ] Voice agent logs contain no raw emails or assessment scores

---

### 3.4 Gemini API Rate Limiter

**Problem:** No global rate limiter for outbound Gemini calls. Under load, will hit Google's rate limits.

**Requirements:**
- Implement a token bucket or sliding window rate limiter in `backend/core/llm.py`
- Limit: **60 requests/minute** (adjust based on your Gemini quota)
- Queue excess requests with configurable timeout (e.g., wait up to 10s before returning 503)
- Add metrics: total calls, cache hits, rate limit waits, failures
- Log when rate limit is being approached (>80% capacity)

**Acceptance criteria:**
- [ ] Gemini calls throttled to configured rate
- [ ] Excess requests queued, not dropped
- [ ] Metrics available via health/admin endpoint

---

### 3.5 SEO Basics

**Problem:** No OG tags, sitemap, or robots.txt. Links look bad when shared.

**Requirements:**

**Open Graph tags in `frontend/app/layout.tsx`:**
```typescript
export const metadata: Metadata = {
  title: "Career Advisor — AI Career Discovery",
  description: "AI-powered career discovery platform...",
  openGraph: {
    title: "Career Advisor",
    description: "...",
    type: "website",
    url: "https://yourdomain.com",
    images: [{ url: "/og-image.png", width: 1200, height: 630 }],
  },
  twitter: {
    card: "summary_large_image",
    title: "Career Advisor",
    description: "...",
    images: ["/og-image.png"],
  },
};
```

**Create `frontend/app/robots.ts`** — dynamic robots.txt generation
**Create `frontend/app/sitemap.ts`** — dynamic sitemap generation
**Create OG image** — `frontend/public/og-image.png` (1200x630px)

**Acceptance criteria:**
- [ ] Shared link on LinkedIn/Twitter shows rich preview
- [ ] robots.txt accessible at /robots.txt
- [ ] sitemap.xml accessible at /sitemap.xml

---

### 3.6 Analytics

**Problem:** No usage tracking. Can't measure what users do.

**Requirements:**
- Integrate PostHog (recommended — open source, self-hostable, generous free tier) OR Google Analytics 4
- Track events:
  - Page views
  - Chat messages sent
  - Profile completed
  - Companies viewed/saved
  - Portfolio generated
  - Session duration
- Respect user privacy: no PII in events

**Environment variable:** `NEXT_PUBLIC_POSTHOG_KEY` or `NEXT_PUBLIC_GA_ID`

**Acceptance criteria:**
- [ ] Page views tracked
- [ ] Key user actions tracked
- [ ] Analytics dashboard shows real data

---

### 3.7 Landing Page Footer

**Problem:** No footer on landing page.

**Requirements:**
- Add footer component below FinalCTASection
- Include: copyright, privacy policy link (can be placeholder), terms link, contact email
- Match design system (use CSS variables)
- Responsive (stack on mobile)

**Acceptance criteria:**
- [ ] Footer visible on landing page
- [ ] Links functional (even if pointing to placeholder pages)

---

### 3.8 Frontend ESLint Configuration

**Problem:** No `.eslintrc.json`. Code quality will drift.

**Requirements:**
- Create `frontend/.eslintrc.json` extending `next/core-web-vitals`
- Add rules for: no-console (warn), no-unused-vars (error), explicit-function-return-type (warn)
- Ensure `npm run lint` passes with zero errors

**Acceptance criteria:**
- [ ] ESLint config exists and is enforced
- [ ] `npm run lint` passes

---

### 3.9 Voice Agent: Pin LiveKit Dependency Versions

**Problem:** `requirements.txt` has unpinned LiveKit packages: `livekit`, `livekit-agents`, `livekit-api`, `livekit-plugins-openai`, `livekit-plugins-noise-cancellation`. Versions may drift between environments.

**Requirements:**
- Pin all LiveKit packages to current working versions (e.g., `livekit==0.12.0`)
- Pin `livekit-client` in `frontend/package.json` to exact version
- Run `npm audit` and `pip audit` to check for known vulnerabilities

**Acceptance criteria:**
- [ ] All LiveKit packages have pinned versions in requirements.txt
- [ ] `npm audit` shows no high/critical vulnerabilities

---

### 3.10 Voice Agent: Microphone Permission UX

**Problem:** `AudioVisualizer.tsx` calls `navigator.mediaDevices.getUserMedia()` but if the user denies microphone permission, the error is only logged to console. No user-facing feedback.

**Requirements:**
- Check `navigator.permissions.query({name: 'microphone'})` before attempting getUserMedia
- If denied: show toast "Microphone access required for voice calls"
- If prompt: proceed normally
- If error: show toast with retry option
- Graceful degradation: if mic is denied, voice call should still work (user can hear agent, just can't speak)

**Files to modify:**
- `frontend/components/voice/AudioVisualizer.tsx` — lines 213-229

**Acceptance criteria:**
- [ ] User gets clear feedback when mic permission is denied
- [ ] Voice call doesn't crash on mic denial

---

### 3.11 Voice Agent: Extract System Prompt to Config File

**Problem:** `voice_agent.py` has a 632-line system prompt hardcoded in the Python file. This makes it impossible to iterate on agent behavior without code deployment, wastes tokens, and blocks A/B testing.

**Requirements:**
- Extract prompt to `backend/agents/prompts/akira_onboarding.yaml` (or `.txt`)
- Load prompt at agent startup, not per-session
- Cache in memory after first load
- Allows prompt changes without Python code changes

**Files to create/modify:**
- Create `backend/agents/prompts/akira_onboarding.yaml`
- `backend/agents/voice_agent.py` — load prompt from file

**Acceptance criteria:**
- [ ] System prompt lives in a separate file
- [ ] Prompt changes don't require Python code changes
- [ ] Prompt is loaded once and cached

---

### 3.12 Voice Agent: Supabase Service Role Key Security

**Problem:** `backend/agents/database.py` uses `SUPABASE_SERVICE_ROLE_KEY` which bypasses ALL Row Level Security (RLS). The voice agent can read/write any user's data. Combined with no rate limiting, this is a significant data exposure risk.

**Requirements:**
- Evaluate if service role key is truly needed — can the voice agent use the user's JWT token instead?
- If service role key must be used:
  - Add application-level access control: voice agent should ONLY be able to write to the authenticated user's own row
  - Add `user_id` verification: compare `participant.identity` against the profile being written
  - Log all service-role writes with user context for audit
- Add UUID validation on `participant.identity` before using as `user_id`

**Files to modify:**
- `backend/agents/database.py`
- `backend/agents/voice_agent.py` — `insert_user_information()` and `store_assessment()`

**Acceptance criteria:**
- [ ] Voice agent can only write to the authenticated user's own data
- [ ] participant.identity validated as UUID before use
- [ ] All service-role DB writes logged with user context

---

## 4. Phase 3: Post-Launch (P2)

These improve the product but aren't blocking. Estimated: ongoing.

---

### 4.1 LLM Cost Optimization

**Current state:** 36 Gemini call locations. Per chat message: 3-4 calls. Portfolio: 8 calls.

**Opportunities (in priority order):**

1. **Cache match reasons per company-profile pair** — same user asking about same company shouldn't regenerate. Key: `hash(user_profile + company_id)`. TTL: 7 days. Impact: ~30% reduction in enrichment calls.

2. **Batch portfolio generation** — currently 8 sequential calls. Merge into 1-2 calls using structured output with all sections. Impact: ~75% reduction for portfolio.

3. **Cache extraction for identical/similar queries** — "show me AI companies in SF" asked by 100 users doesn't need 100 extraction calls. Key: normalized query string. TTL: 1 hour. Impact: ~20% reduction.

4. **Use cheaper model for extraction** — extraction is structured data parsing, doesn't need the smartest model. Use Flash for extraction, keep Pro for response generation only if quality difference is noticeable.

5. **Skip feedback processing** — `feedback.py` LLM call may not be needed for every message. Only run on explicit user feedback.

**Target:** Reduce from ~4 calls/message to ~2 calls/message average.

6. **Voice agent cost control (v2.0):**
   - OpenAI Realtime API is billed per minute — enforce max call duration (10 min recommended)
   - Limit voice calls per user per day (e.g., 3 calls/day for free tier)
   - Consider making voice a premium feature if costs exceed budget
   - Track per-user voice minutes for billing/analytics

---

### 4.2 CI/CD Pipeline

**Requirements:**
- GitHub Actions workflow for:
  - On PR: lint + type check + unit tests (backend & frontend)
  - On merge to main: build Docker images + deploy to staging
  - On release tag: deploy to production
- Environment secrets managed via GitHub Secrets

---

### 4.3 Environments (Staging + Production)

**Requirements:**
- Two deployment URLs:
  - `staging.yourdomain.com` — auto-deploys from `main` branch
  - `app.yourdomain.com` — deploys from release tags
- Separate Supabase projects for staging vs production
- Separate Gemini API keys with different quotas

---

### 4.4 Monitoring & Alerting

**Requirements:**
- APM: response time p50/p95/p99 tracking
- Cost monitoring: Gemini API usage + Supabase usage
- Uptime monitoring: external ping every 5 minutes
- Alerts: error rate > 5%, response time p95 > 5s, Gemini spend > daily threshold

---

### 4.5 Database Improvements

- Connection pooling via PgBouncer or Supabase connection pooler
- Database migration system (Alembic for Python)
- Automated backups verification
- Read replica evaluation (only if needed at scale)

---

### 4.6 Frontend Testing

**Current:** Only 2 component test files vs 63 components.

**Priority test targets:**
1. ChatInterface — core user interaction
2. ProfileModal — data input validation
3. CompaniesPanel — data display correctness
4. Auth flows — login/signup/session management
5. Voice agent — profile save flow, input validation, session lifecycle (v2.0)
6. useLiveKit hook — connect/disconnect/cleanup (v2.0)

---

### 4.7 Other Nice-to-Haves

- PWA support (manifest.json, service worker)
- Bundle size analysis (`@next/bundle-analyzer`)
- Accessibility audit (automated + manual)
- Dark mode
- `next/image` optimization for any images
- Dynamic imports for heavy components

---

## 5. Cost Estimation at Scale

### At 1,000 users (10 msgs/day each, 20% use voice):

| Service | Estimated Monthly Cost | Notes |
|---------|----------------------|-------|
| Gemini API | $150-400 | ~40k calls/day for chat, depends on model mix |
| **OpenAI Realtime API** | **$200-800** | **Voice agent: ~200 users/day x 5min avg = ~1,000 min/day. Realtime API pricing is per-minute.** |
| **LiveKit Cloud** | **$0-50** | **Free tier: 1,000 participant-minutes/month. Paid: ~$0.004/min** |
| Supabase | $25 (Pro plan) | DB + Auth + Storage |
| Hosting (backend) | $20-50 | Railway/Render/Fly.io |
| Hosting (frontend) | $0-20 | Vercel free tier may suffice |
| Sentry | $0 | Free tier: 5k errors/month |
| PostHog | $0 | Free tier: 1M events/month |
| Domain + DNS | $12/year | |
| **Total** | **~$400-1,350/month** | **Voice feature adds $200-850/mo** |

### At 5,000 users (20% use voice):
- Gemini: $500-1,500/month (caching becomes critical)
- **OpenAI Realtime: $1,000-4,000/month** (most expensive line item)
- **LiveKit Cloud: $50-200/month**
- Supabase: $25-75/month
- Hosting: $50-150/month
- **Total: ~$1,650-6,000/month**

> **Cost warning (v2.0):** The OpenAI Realtime API is by far the most expensive addition. At 5,000 users, voice could cost more than everything else combined. Consider: (1) limiting voice call duration to 10 minutes max, (2) limiting voice calls per user per day, (3) making voice a premium feature.

---

## 6. Recommended Hosting Stack

| Component | Recommendation | Why |
|-----------|---------------|-----|
| Backend | **Railway** or **Render** | Easy Docker deploy, auto-scaling, good free tier |
| Frontend | **Vercel** | Built for Next.js, free tier generous, edge CDN |
| Database | **Supabase** (already using) | Stay on current stack |
| **Voice/WebRTC** | **LiveKit Cloud** | **Already integrated, managed infrastructure, free tier** |
| DNS | **Cloudflare** | Free, fast, DDoS protection |
| Error tracking | **Sentry** | Industry standard, generous free tier |
| Analytics | **PostHog** | Open source, generous free tier, no sampling |
| Monitoring | **Better Uptime** or **UptimeRobot** | Free tier for basics |

> **Note (v2.0):** The voice agent process (`voice_agent.py`) runs as a **separate worker** from the main FastAPI server. It connects to LiveKit Cloud as an "agent" and needs its own process/container. In Docker, this means a third service in docker-compose. On Railway/Render, this is a separate "worker" service.

---

## 7. Developer Handoff Checklist

### Before starting, developer should:
- [ ] Read `CLAUDE.md` (project conventions)
- [ ] Read relevant module `CLAUDE.md` files
- [ ] Read `LIVEKIT_INTEGRATION.md` (voice agent architecture)
- [ ] Understand the LangGraph workflow (see `backend/graph/CLAUDE.md`)
- [ ] Have access to: Supabase dashboard, Google Cloud Console (Gemini API), LiveKit Cloud dashboard, OpenAI dashboard, GitHub repo

### Definition of Done for each item:
- [ ] Code reviewed (or self-reviewed against CLAUDE.md conventions)
- [ ] No new `console.log`, `alert()`, or hardcoded URLs introduced
- [ ] Existing tests still pass (`make test` in backend)
- [ ] CHANGELOG.md updated
- [ ] Relevant CLAUDE.md updated if new patterns introduced

---

## 8. Execution Order (Suggested)

**Week 1 (P0 — Critical, Core Platform):**
1. Fix hardcoded URLs (2.6) — 1 hour
2. Remove alert() calls (2.7) — 2 hours
3. Remove console.log pollution (2.8) — 2 hours (now includes voice module)
4. Create error/404/loading pages (2.5) — 3 hours
5. Add rate limiting (2.1) — 4 hours (includes LiveKit endpoint limits)
6. Enable JWT verification (2.2) — 3 hours
7. Add security headers (2.3) — 2 hours (update CSP for WebSocket + mic)
8. Add request size limits (2.4) — 1 hour

**Week 2 (P0 — Critical, Voice Agent Hardening):**
1. Add missing env vars + documentation (2.9) — 1 hour
2. Fix PII in voice agent logs (2.10) — 2 hours
3. Add input validation to voice agent (2.11) — 3 hours
4. Restrict LiveKit token scope + add expiration (2.12) — 2 hours
5. Add error handling + session timeout to voice agent (2.13) — 4 hours
6. Fix import path + move test file (2.14) — 30 min
7. Fix frontend resource cleanup (2.15) — 2 hours

**Week 3 (P1 — Pre-Launch):**
1. Docker configuration (3.2) — 5 hours (now includes voice agent worker)
2. Sentry integration (3.1) — 3 hours
3. PII sanitization (3.3) — 2 hours
4. Gemini rate limiter (3.4) — 4 hours
5. SEO basics (3.5) — 3 hours
6. Analytics (3.6) — 2 hours
7. Footer + ESLint (3.7, 3.8) — 2 hours
8. Pin LiveKit versions (3.9) — 1 hour
9. Microphone permission UX (3.10) — 2 hours
10. Extract voice agent prompt to config (3.11) — 2 hours
11. Service role key security (3.12) — 3 hours

**Week 4+ (P2 — Post-Launch):**
- LLM cost optimization (including OpenAI Realtime cost control)
- CI/CD pipeline
- Staging environment
- Monitoring
- Testing expansion
- Voice call duration limits + per-user quotas
