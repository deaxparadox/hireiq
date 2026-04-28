import { API_URL } from '@/lib/config';
import { getAuthHeaders } from '@/lib/authHeaders';
import { debugError } from '@/lib/debugLog';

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

type ApiClientOptions = Omit<RequestInit, 'headers'> & {
  headers?: Record<string, string>;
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
  const { headers: extraHeaders, noThrow, ...fetchOptions } = options;
  const url = buildUrl(path);
  const sanitizedHeaders = stripAuthorizationHeader(extraHeaders ?? {});

  const response = await fetch(url, {
    ...fetchOptions,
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
      response.status === 429
        ? Number.parseInt(response.headers.get('retry-after') || '', 10)
        : undefined;
    const err = new ApiError(
      message,
      response.status,
      body,
      Number.isFinite(retryAfter as number) ? (retryAfter as number) : undefined
    );
    debugError('apiClient error', { url, status: response.status, body });

    throw err;
  }

  return body as T;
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

