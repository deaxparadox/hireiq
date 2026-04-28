# Issue: Rate Limit Internal Error Returns 500 Instead of 429, Causing Auth Cascade

**Severity:** Critical — intermittent under concurrent load; when triggered, all APIs return 500 or 401 until
the server is restarted or traffic subsides  
**Owner:** Backend  
**Related frontend issue:** `ISSUE_RATE_LIMIT_500_CASCADE_FRONTEND.md`

---

## Observed Symptom

Under concurrent load on Railway dev:

1. `POST /api/auth/session`, `GET /api/role`, `GET /api/profile` all return **500**
2. Once the first 500 appears, every subsequent API call also fails (500 or 401)
3. Reloading the page doesn't help — the session appears broken
4. Log message: `slowapi internal crash caught in GlobalRateLimitMiddleware: 'RuntimeError' object has no attribute 'detail'`

---

## Root Cause — Full Call Chain

### Step 1: RuntimeError inside slowapi's limits library

`SlowAPIMiddleware.dispatch` calls `sync_check_limits()` before running the route handler. Internally,
`sync_check_limits` → `_check_limits` → `limiter._check_request_limit` → `limiter.__evaluate_limits`.

`__evaluate_limits` uses the `limits` library's in-memory storage backend. Under concurrent requests,
the backend raises a `RuntimeError` (asyncio or memory-safety issue in the limits library).

### Step 2: slowapi swallows the RuntimeError and misroutes it

`_check_request_limit` has this block:

```python
except Exception as e:
    if isinstance(e, RateLimitExceeded):
        raise
    if self._in_memory_fallback_enabled and not self._storage_dead:
        self._storage_dead = True
        self._check_request_limit(...)   # recursive retry
    else:
        if self._swallow_errors:
            self.logger.exception("Failed to rate limit. Swallowing error")
        else:
            raise   # <-- RuntimeError re-raised here because swallow_errors=False
```

Since `Limiter` was created WITHOUT `swallow_errors=True`, the RuntimeError is re-raised and propagates
up to `_check_limits`:

```python
# in _check_limits:
try:
    limiter._check_request_limit(request, handler, True)
except Exception as e:
    exception_handler = app.exception_handlers.get(type(e), _rate_limit_exceeded_handler)
    # type(e) == RuntimeError — no handler registered for RuntimeError
    # falls back to _rate_limit_exceeded_handler
    return exception_handler, False, e
```

### Step 3: Default handler crashes on RuntimeError

`_rate_limit_exceeded_handler` is designed only for `RateLimitExceeded`:

```python
def _rate_limit_exceeded_handler(request: Request, exc: RateLimitExceeded) -> Response:
    response = JSONResponse(
        {"error": f"Rate limit exceeded: {exc.detail}"},  # <-- AttributeError: RuntimeError has no .detail
        status_code=429
    )
```

`exc.detail` on a `RuntimeError` raises `AttributeError: 'RuntimeError' object has no attribute 'detail'`.

### Step 4: AttributeError propagates → 500

The `AttributeError` propagates up through `sync_check_limits` → `SlowAPIMiddleware.dispatch` →
uncaught → Starlette's `ExceptionMiddleware` returns **500 Internal Server Error**.

Our `GlobalRateLimitMiddleware.dispatch` wraps `call_next` (which runs through SlowAPIMiddleware), so
it catches the `AttributeError` and also returns 500:

```python
# backend/middleware/rate_limit.py (commit ae719a7 — band-aid, not a real fix)
except AttributeError as e:
    logger.error("slowapi internal crash caught in GlobalRateLimitMiddleware: %s", e)
    return JSONResponse(status_code=500, content={"detail": "Internal server error"})
```

### Step 5: Auth cascade

`POST /auth/session` is the endpoint the frontend calls to sync the Supabase JWT into the backend's
httpOnly session cookie. When it returns 500:

- `syncBackendSessionCookie()` throws → caught in `AuthContext.onAuthStateChange` but the cookie is not updated
- The backend's `AuthenticationMiddleware` reads the old (now expired) cookie
- All subsequent requests use the expired JWT → **401 Unauthorized** on every API call
- Frontend can't recover automatically; the user appears logged out

---

## Middleware Stack Order

Middleware is registered LIFO — last added runs outermost:

```
Request →
  AuthenticationMiddleware          (innermost, runs last)
  SubscriptionMiddleware
  ErrorHandlerMiddleware
  GlobalRateLimitMiddleware         (wraps everything below via call_next)
  SlowAPIMiddleware                 ← crashes here
  RequestSizeMiddleware
  SecurityHeadersMiddleware
→ Route handler
```

When `SlowAPIMiddleware` throws `AttributeError`, it propagates up through `GlobalRateLimitMiddleware`
(where we catch it and return 500) and never reaches `AuthenticationMiddleware`.

---

## Fix

### Fix 1 — Root cause (one line change in `middleware/rate_limit.py`)

Add `swallow_errors=True` to the `Limiter` constructor:

```python
# BEFORE
limiter = Limiter(key_func=get_user_or_ip, default_limits=["300/minute"])

# AFTER
limiter = Limiter(key_func=get_user_or_ip, default_limits=["300/minute"], swallow_errors=True)
```

**What this does:**  
When slowapi's internal storage raises any non-`RateLimitExceeded` exception, it logs the error and
swallows it instead of re-raising. The request is processed without rate limiting for that check.
No `RuntimeError` reaches `_check_limits`, so `_rate_limit_exceeded_handler` is never called with
a wrong type. No `AttributeError`, no 500.

### Fix 2 — Defense in depth: safe fallback handler

Register a handler for `RuntimeError` on the app so that if the RuntimeError does escape, it returns
`None` (causing `SlowAPIMiddleware` to fail open and call the route normally) instead of calling the
broken default handler:

```python
# In main.py, after app.state.limiter = limiter
from slowapi.errors import RateLimitExceeded

def _slowapi_internal_error_passthrough(request, exc):
    """If slowapi raises a non-RateLimitExceeded internally, fail open — let the request through."""
    logger.error("slowapi internal error for %s (failing open): %s: %s",
                 request.url.path, type(exc).__name__, exc)
    return None  # sync_check_limits returns (None, False) → SlowAPIMiddleware calls call_next normally

app.add_exception_handler(RuntimeError, _slowapi_internal_error_passthrough)
```

**Why None works:** `SlowAPIMiddleware.dispatch` does:
```python
error_response, should_inject_headers = sync_check_limits(...)
if error_response is not None:   # None → skips this
    return error_response
response = await call_next(request)  # runs normally
```

### Fix 3 — Remove the band-aid in GlobalRateLimitMiddleware

After Fix 1 + Fix 2, the `try/except AttributeError` in `GlobalRateLimitMiddleware.dispatch` is no
longer needed. Remove it to avoid masking real `AttributeError`s from route handlers:

```python
# REMOVE this block from middleware/rate_limit.py:
try:
    return await call_next(request)
except AttributeError as e:
    logger.error("slowapi internal crash caught in GlobalRateLimitMiddleware: %s", e)
    return JSONResponse(status_code=500, content={"detail": "Internal server error"})

# REPLACE with:
return await call_next(request)
```

---

## Why the current patch (ae719a7) is insufficient

The band-aid catches `AttributeError` and returns **500**. A 500 on `/auth/session` breaks the JWT
cookie sync → cascade 401s on everything else. The patch converts "AttributeError crash" into
"silent 500" but doesn't change the user-visible outcome.

The correct fix is Fix 1 (swallow_errors=True) which prevents the RuntimeError from ever reaching
the broken handler. The request proceeds normally with no rate limit applied for that check.

---

## Files to Change

| File | Change |
|------|--------|
| `backend/middleware/rate_limit.py` | Add `swallow_errors=True` to `Limiter(...)` constructor |
| `backend/middleware/rate_limit.py` | Remove `try/except AttributeError` band-aid in `GlobalRateLimitMiddleware.dispatch` |
| `backend/main.py` | Add `_slowapi_internal_error_passthrough` RuntimeError handler (defense in depth) |

---

## Testing

After applying Fix 1:

1. Confirm `swallow_errors=True` is in the Limiter constructor
2. Under concurrent load (or simulated by sending many rapid requests), verify no 500s appear
3. Verify that `/auth/session` continues to return 200 even when other requests are hitting limits
4. Verify actual rate limit violations still return **429** (not 500)
5. Verify log shows `"Failed to rate limit. Swallowing error"` rather than the AttributeError crash
