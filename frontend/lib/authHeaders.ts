/**
 * Bearer token for backend calls. Matches userInteractionsApi: avoid credentials: 'include'
 * with cross-origin API (FastAPI uses Allow-Origin: * + allow_credentials=False).
 */
export function getAuthHeaders(extra: Record<string, string> = {}): HeadersInit {
  const headers: Record<string, string> = { ...extra };
  if (typeof window !== 'undefined') {
    const token = localStorage.getItem('auth_token');
    if (token) headers.Authorization = `Bearer ${token}`;
  }
  return headers;
}
