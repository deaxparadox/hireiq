import { API_URL } from '@/lib/config';
import { getAuthHeaders } from '@/lib/authHeaders';
import { debugError } from '@/lib/debugLog';
import { emitApiTransientEvent } from '@/lib/apiNotifier';

export class ApiError extends Error {
  status: number;
  body: unknown;
  retryAfter?: number;

  constructor(message: string, status: number, body?: unknown, retryAfter?: number) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.body = body;
    this.retryAfter = retryAfter;
  }
}

export type ApiClientOptions = Omit<RequestInit, 'headers'> & {
  headers?: Record<string, string>;
  /**
   * Number of retries for transient failures. Defaults to 2 for GET/HEAD and 0
   * for mutating requests to avoid replaying non-idempotent writes.
   */
  retries?: number;
  /**
   * Base delay for exponential backoff when Retry-After is not provided.
   */
  retryDelayMs?: number;
  /**
   * Optional request timeout. Uses AbortController and composes with a caller signal.
   */
  timeoutMs?: number;
  /**
   * If true, suppress throwing on non-2xx and return `{ ok: false }` instead.
   * Defaults to false (throw).
   */
  noThrow?: boolean;
};

export type ApiResult<T> =
  | { ok: true; status: number; data: T }
  | { ok: false; status: number; error: ApiError };

// TD1-7: Standard list response wrapper from backend.
export type ApiListResponse<T> = {
  data: T[];
  count: number;
  error?: string | null;
};

function stripAuthorizationHeader(headers: Record<string, string>): Record<string, string> {
  const sanitized = { ...headers };
  for (const key of Object.keys(sanitized)) {
    if (key.toLowerCase() === 'authorization') {
      delete sanitized[key];
    }
  }
  return sanitized;
}

function buildUrl(path: string): string {
  if (!path) return API_URL;
  if (path.startsWith('http://') || path.startsWith('https://')) return path;
  if (path.startsWith('/')) return `${API_URL}${path}`;
  return `${API_URL}/${path}`;
}

async function readResponseBody(response: Response): Promise<unknown> {
  const contentType = response.headers.get('content-type') || '';
  try {
    if (contentType.includes('application/json')) return await response.json();
  } catch {
    // fallthrough to text
  }
  try {
    return await response.text();
  } catch {
    return null;
  }
}

function extractErrorMessage(body: unknown, fallback: string): string {
  if (!body) return fallback;
  if (typeof body === 'string') return body || fallback;
  if (typeof body === 'object') {
    const obj = body as Record<string, unknown>;
    if (typeof obj.detail === 'string') return obj.detail;
    if (typeof obj.error === 'string') return obj.error;
    if (typeof obj.message === 'string') return obj.message;
  }
  return fallback;
}

export function isApiAbortError(error: unknown): boolean {
  return error instanceof DOMException && error.name === 'AbortError'
    || error instanceof Error && error.name === 'AbortError';
}

function isRetryableStatus(status: number): boolean {
  return status === 429 || status === 502 || status === 503 || status === 504;
}

function isRetryableMethod(method?: string): boolean {
  const normalized = (method || 'GET').toUpperCase();
  return normalized === 'GET' || normalized === 'HEAD';
}

const SUBSCRIPTION_UNAVAILABLE_MAX_RETRIES = 2;
const SUBSCRIPTION_RECOVERY_FALLBACK_MESSAGE =
  "We're having trouble connecting. Please try again in a few minutes.";

// Backend signals a transient subscription-lookup outage with a 503 + this
// error code. It is NOT the same as a 402 paywall — the user's status is
// unknown, not expired — so we must retry instead of routing to "Subscribe".
function isSubscriptionStatusUnavailable(status: number, body: unknown): boolean {
  if (status !== 503) return false;
  if (!body || typeof body !== 'object') return false;
  return (body as Record<string, unknown>).error === 'subscription_status_unavailable';
}

function getSubscriptionUnavailableMessage(body: unknown): string {
  if (body && typeof body === 'object') {
    const message = (body as Record<string, unknown>).message;
    if (typeof message === 'string' && message.trim()) return message;
  }
  return "We can't verify your subscription right now. Please try again in a moment.";
}

function getRetryDelayMs(attempt: number, retryAfter?: number, baseDelayMs = 400): number {
  if (retryAfter && Number.isFinite(retryAfter) && retryAfter > 0) {
    return retryAfter * 1000;
  }

  return Math.min(baseDelayMs * 2 ** attempt, 5000);
}

function sleep(ms: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

function createRequestSignal(
  callerSignal: AbortSignal | null | undefined,
  timeoutMs: number | undefined
): { signal?: AbortSignal; cleanup: () => void } {
  if (!timeoutMs || timeoutMs <= 0) {
    return { signal: callerSignal ?? undefined, cleanup: () => undefined };
  }

  const controller = new AbortController();
  const timeoutId = globalThis.setTimeout(() => controller.abort(), timeoutMs);

  if (callerSignal) {
    if (callerSignal.aborted) {
      controller.abort();
    } else {
      callerSignal.addEventListener('abort', () => controller.abort(), { once: true });
    }
  }

  return {
    signal: controller.signal,
    cleanup: () => globalThis.clearTimeout(timeoutId),
  };
}

/**
 * Centralized backend API client for the frontend (TD1-5).
 * - Uses `API_URL` (includes `/apiv1`)
 * - Sends backend session cookies with `credentials: 'include'`
 * - Ignores caller-supplied bearer headers so shared requests stay cookie-first
 * - Parses JSON when possible; falls back to text
 * - Throws `ApiError` on non-2xx by default
 */
export async function apiClient<T = unknown>(
  path: string,
  options: ApiClientOptions = {}
): Promise<T> {
  const { headers: extraHeaders, noThrow, retries, retryDelayMs, timeoutMs: callerTimeout, ...fetchOptions } = options;
  const url = buildUrl(path);
  const sanitizedHeaders = stripAuthorizationHeader(extraHeaders ?? {});
  const effectiveTimeout = callerTimeout ?? 15_000;
  const baseMaxRetries = retries ?? (isRetryableMethod(fetchOptions.method) ? 2 : 0);
  const effectiveTimeout = timeoutMs ?? 30_000;
  // The subscription-unavailable case may force extra retries on non-idempotent
  // requests since the request was rejected before processing.
  let maxRetries = baseMaxRetries;
  let subscriptionRetryNotified = false;

  for (let attempt = 0; attempt <= maxRetries; attempt += 1) {
    const { signal, cleanup } = createRequestSignal(fetchOptions.signal, effectiveTimeout);

    try {
      const response = await fetch(url, {
        ...fetchOptions,
        signal,
        credentials: fetchOptions.credentials ?? 'include',
        headers: {
          ...getAuthHeaders(sanitizedHeaders),
          // Don't set Content-Type for FormData — browser must set it with the multipart boundary
          ...(fetchOptions.body && !(fetchOptions.body instanceof FormData) ? { 'Content-Type': 'application/json' } : {}),
        },
      });

      const body = await readResponseBody(response);

      if (!response.ok) {
        // TD1-5: Centralize error parsing + debug logging.
        const message = extractErrorMessage(body, `HTTP ${response.status}`);
        const retryAfter =
          response.status === 429 || response.status === 503
            ? Number.parseInt(response.headers.get('retry-after') || '', 10)
            : undefined;
        const normalizedRetryAfter = Number.isFinite(retryAfter as number) ? (retryAfter as number) : undefined;

        const isSubscriptionUnavailable = isSubscriptionStatusUnavailable(response.status, body);

        if (isSubscriptionUnavailable) {
          // Force enough retries on this case even for non-idempotent methods —
          // the request was rejected before processing, so replays are safe.
          maxRetries = Math.max(maxRetries, SUBSCRIPTION_UNAVAILABLE_MAX_RETRIES);
        }

        const canRetry = attempt < maxRetries && (isRetryableStatus(response.status) || isSubscriptionUnavailable);

        if (canRetry) {
          if (isSubscriptionUnavailable && !subscriptionRetryNotified) {
            subscriptionRetryNotified = true;
            emitApiTransientEvent({
              kind: 'subscription_check_retrying',
              message: getSubscriptionUnavailableMessage(body),
            });
          }
          await sleep(getRetryDelayMs(attempt, normalizedRetryAfter, retryDelayMs));
          continue;
        }

        if (isSubscriptionUnavailable) {
          emitApiTransientEvent({
            kind: 'subscription_check_failed',
            message: SUBSCRIPTION_RECOVERY_FALLBACK_MESSAGE,
          });
          const recoveryErr = new ApiError(
            SUBSCRIPTION_RECOVERY_FALLBACK_MESSAGE,
            response.status,
            body,
            normalizedRetryAfter,
          );
          debugError('apiClient subscription_status_unavailable exhausted', { url, body });
          throw recoveryErr;
        }

        const err = new ApiError(message, response.status, body, normalizedRetryAfter);
        debugError('apiClient error', { url, status: response.status, body });

        throw err;
      }

      if (subscriptionRetryNotified) {
        emitApiTransientEvent({ kind: 'subscription_check_recovered' });
      }

      return body as T;
    } catch (error) {
      if (isApiAbortError(error) || attempt >= maxRetries) {
        throw error;
      }

      await sleep(getRetryDelayMs(attempt, undefined, retryDelayMs));
    } finally {
      cleanup();
    }
  }

  throw new ApiError('Network error', 0);
}

export async function apiClientResult<T = unknown>(
  path: string,
  options: Omit<ApiClientOptions, 'noThrow'> = {}
): Promise<ApiResult<T>> {
  try {
    const data = await apiClient<T>(path, options);
    // If apiClient succeeds, we don't have Response status here; assume 200.
    return { ok: true, status: 200, data };
  } catch (e) {
    if (e instanceof ApiError) {
      return { ok: false, status: e.status, error: e };
    }
    const err = new ApiError(e instanceof Error ? e.message : 'Network error', 0, e);
    return { ok: false, status: 0, error: err };
  }
}

// TD1-7: Convenience helper for list endpoints returning {data, count}.
export async function apiClientList<T = unknown>(
  path: string,
  options: ApiClientOptions = {}
): Promise<ApiListResponse<T>> {
  return await apiClient<ApiListResponse<T>>(path, options);
}

