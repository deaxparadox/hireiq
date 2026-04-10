/**
 * Auth headers for backend calls.
 *
 * Security model:
 * - Primary: httpOnly backend session cookie
 * - Shared helpers intentionally do not attach bearer tokens
 *
 * IMPORTANT: Always use credentials: 'include' with fetch() to send cookies.
 *
 * Usage:
 *   fetch(url, {
 *     headers: getAuthHeaders(),
 *     credentials: 'include', // Required for httpOnly cookies
 *   })
 */
export function getAuthHeaders(extra: Record<string, string> = {}): HeadersInit {
  return { ...extra };
}

/**
 * SEC-4: Get fetch options with authentication.
 * 
 * This is a convenience function that combines getAuthHeaders() with
 * the required credentials: 'include' option.
 * 
 * Usage:
 *   fetch(url, getAuthFetchOptions())
 *   fetch(url, getAuthFetchOptions({ method: 'POST', body: JSON.stringify(data) }))
 */
export function getAuthFetchOptions(options: RequestInit = {}): RequestInit {
  return {
    ...options,
    headers: {
      ...getAuthHeaders(),
      ...(options.headers || {}),
    },
    credentials: 'include', // SEC-4: Required for httpOnly cookies
  };
}
