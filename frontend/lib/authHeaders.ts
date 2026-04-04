/**
 * SEC-4: Auth headers for backend calls.
 * 
 * Security model:
 * - Primary: httpOnly session cookie (set by POST /auth/session)
 * - Fallback: Authorization header with localStorage token (backward compatibility)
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
  const headers: Record<string, string> = { ...extra };
  
  // SEC-4: Include Authorization header as fallback
  // The backend will prefer the httpOnly cookie if present
  if (typeof window !== 'undefined') {
    const token = localStorage.getItem('auth_token');
    if (token) {
      headers.Authorization = `Bearer ${token}`;
    }
  }
  
  return headers;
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
