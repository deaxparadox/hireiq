# Issue: Frontend Has No Rate Limit (429) Handling — Treats It the Same as 500

**Severity:** Medium — users get cryptic errors or silently broken sessions; no guidance to retry  
**Owner:** Frontend  
**Related backend issue:** `ISSUE_RATE_LIMIT_500_CASCADE_BACKEND.md`

---

## Background

The backend enforces rate limits at two levels:
- **Global:** 200 requests/min per IP (`GlobalRateLimitMiddleware`)
- **Per-route:** stricter limits on CPU-intensive routes (5/min on resume parse, portfolio, LiveKit; 10/min on chat/contacts)

When a limit is exceeded, the backend returns:
```
HTTP 429 Too Many Requests
Retry-After: <seconds>
{"detail": "Too many requests. Please slow down."}
```

Currently the frontend treats 429 identically to 500 — both throw `ApiError` and surface as a generic
error message or silently fail.

---

## Issue 1: `apiClient` throws on 429, no Retry-After awareness

**File:** `frontend/lib/apiClient.ts:108-114`

```typescript
if (!response.ok) {
  const message = extractErrorMessage(body, `HTTP ${response.status}`);
  const err = new ApiError(message, response.status, body);
  debugError('apiClient error', { url, status: response.status, body });
  throw err;  // 429 and 500 are treated identically
}
```

The `Retry-After` header from the backend is ignored. The caller gets an `ApiError` with `status: 429`
but no information about when to retry. There is no UI feedback that this is a rate limit (as opposed
to a server error or auth failure).

### Fix

Read and expose `Retry-After` in `apiClient`:

```typescript
if (!response.ok) {
  const message = extractErrorMessage(body, `HTTP ${response.status}`);
  const retryAfter = response.status === 429
    ? parseInt(response.headers.get('retry-after') || '60', 10)
    : undefined;
  const err = new ApiError(message, response.status, body, retryAfter);
  throw err;
}
```

Add `retryAfter?: number` to `ApiError`:

```typescript
export class ApiError extends Error {
  status: number;
  body: unknown;
  retryAfter?: number;  // seconds until retry is allowed, only set for 429

  constructor(message: string, status: number, body?: unknown, retryAfter?: number) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.body = body;
    this.retryAfter = retryAfter;
  }
}
```

---

## Issue 2: No user-facing feedback for rate limits

When the chat endpoint (`POST /api/chat/message`) hits its 10/min limit, the error falls into this
catch block in `useChat.ts`:

```typescript
} catch (error) {
  const errorMessage: Message = {
    content: `Sorry, I'm having trouble connecting to the server. Error: ${error instanceof Error ? error.message : 'Unknown error'}`
  };
```

The user sees: *"Sorry, I'm having trouble connecting to the server. Error: Too many requests."*

There is no indication of how long to wait, whether it will resolve on its own, or that this is a
rate limit (not a server outage).

### Fix

In `useChat.ts`, check for 429 specifically and show an actionable message:

```typescript
} catch (error) {
  const is429 = error instanceof ApiError && error.status === 429;
  const retryAfter = is429 ? error.retryAfter : undefined;

  const content = is429
    ? `You've sent too many messages too quickly. Please wait ${retryAfter ?? 60} seconds before trying again.`
    : `Sorry, I'm having trouble connecting to the server. ${error instanceof Error ? error.message : ''}`;

  setMessages(prev => [...prev, { role: 'assistant', content }]);
}
```

Similarly for resume upload, portfolio generation, and contact lookup — each should surface a
rate-limit-specific message when it hits 429.

---

## Issue 3: `syncBackendSessionCookie` throws on non-2xx, breaking auth on any backend error

**File:** `frontend/lib/authSession.ts:27-29`

```typescript
if (!response.ok) {
  throw new Error(await response.text());  // throws on 429, 500, 503, etc.
}
```

**File:** `frontend/contexts/AuthContext.tsx:60-68`

```typescript
try {
  await syncBackendSessionCookie(token, BACKEND_URL)
} catch (e) {
  debugError('Failed to sync backend session cookie:', e)
  // ← swallowed silently, no retry, no user feedback
}
```

When `POST /auth/session` returns 500 (due to the backend rate limit bug) or 429:
1. `syncBackendSessionCookie` throws
2. `AuthContext.onAuthStateChange` catches it silently
3. The backend httpOnly session cookie is not updated with the refreshed JWT
4. All subsequent API calls use the old expired JWT → 401 on every endpoint
5. The user appears logged out with no explanation

This is the **auth cascade**: one failing `/auth/session` call locks the user out of the entire app.

### Fix

In `syncBackendSessionCookie`, add retry on transient errors (429, 503) with backoff. Do not throw
for 429 — wait and retry instead:

```typescript
export async function syncBackendSessionCookie(
  token?: string | null,
  backendUrl: string = BACKEND_URL,
  maxAttempts = 3
): Promise<void> {
  const endpoint = `${backendUrl}/apiv1/auth/session`;
  const method = token ? 'POST' : 'DELETE';
  const body = token ? JSON.stringify({ supabase_jwt: token }) : undefined;

  for (let attempt = 1; attempt <= maxAttempts; attempt++) {
    const response = await fetch(endpoint, {
      method,
      headers: token ? { 'Content-Type': 'application/json' } : {},
      credentials: 'include',
      body,
    });

    if (response.ok) return;

    const retryAfter = parseInt(response.headers.get('retry-after') || '0', 10);
    const isTransient = response.status === 429 || response.status === 503;

    if (isTransient && attempt < maxAttempts) {
      const waitMs = retryAfter > 0 ? retryAfter * 1000 : attempt * 1000;
      await new Promise(resolve => setTimeout(resolve, waitMs));
      continue;
    }

    throw new Error(`Session sync failed (${response.status}): ${await response.text()}`);
  }
}
```

---

## Issue 4: No global 429 toast or notification

There is no centralized place where rate limit errors are surfaced to the user. Each hook catches
errors independently. Some swallow them silently, some show generic messages.

### Fix

Add a global handler in `apiClient` that fires a toast when `status === 429`:

```typescript
if (response.status === 429) {
  const retryAfter = parseInt(response.headers.get('retry-after') || '60', 10);
  // Fire a toast event — can use sonner or a global event bus
  window.dispatchEvent(new CustomEvent('api:rate-limited', {
    detail: { path: path, retryAfter }
  }));
}
```

In the app shell or root layout, listen for this event and show a non-blocking toast:
```
"You're sending requests too quickly. Please wait 30 seconds."
```

---

## Summary — Priority Order

| # | Issue | Impact | Fix |
|---|-------|--------|-----|
| 1 | `syncBackendSessionCookie` throws on non-2xx → silent auth cascade | Critical — user locked out | Add retry-with-backoff for transient errors (429/503) |
| 2 | `apiClient` ignores `Retry-After` header | High — no retry guidance | Expose `retryAfter` on `ApiError` |
| 3 | Chat / heavy routes show generic error on 429 | Medium — poor UX | Show rate-limit-specific message with wait time |
| 4 | No global 429 toast | Low — nice to have | Global event dispatch + toast in app shell |

---

## Files to Change

| File | Change |
|------|--------|
| `frontend/lib/apiClient.ts` | Add `retryAfter` to `ApiError`; read `Retry-After` header on 429 |
| `frontend/lib/authSession.ts` | Add retry-with-backoff for 429/503 in `syncBackendSessionCookie` |
| `frontend/hooks/useChat.ts` | Check `error.status === 429`; show specific wait message |
| `frontend/hooks/useResumeUpload.ts` | Same — surface 429 with wait message |
| `frontend/app/app/layout.tsx` or root | Listen for `api:rate-limited` event; show toast (Issue 4, optional) |

---

## Backend Dependency

Issues 1–4 above are frontend-side gaps that exist independently. However, the auth cascade (Issue 3)
is most commonly triggered by the backend returning 500 instead of 429 — see
`ISSUE_RATE_LIMIT_500_CASCADE_BACKEND.md`.

Once the backend fix lands (`swallow_errors=True`), the backend will no longer return 500 for internal
rate limit errors. But the frontend fixes are still needed because:
- Real 429s from legitimate rate limiting will still occur
- Other 5xx errors (deploy restarts, timeouts) can also affect `/auth/session`
- The retry logic in `syncBackendSessionCookie` is good defensive practice regardless
