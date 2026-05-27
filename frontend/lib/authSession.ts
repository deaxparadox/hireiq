import type { AuthError } from '@supabase/supabase-js';

import { BACKEND_URL } from './config';
import { apiClient } from './apiClient';

type SignOutScope = 'global' | 'local' | 'others';

type SignOutClient = {
  signOut: (options?: { scope?: SignOutScope }) => Promise<{ error: AuthError | null }>;
};

export async function syncBackendSessionCookie(
  token?: string | null,
  backendUrl: string = BACKEND_URL,
  maxAttempts = 3
): Promise<void> {
  const endpoint = `${backendUrl}/apiv1/auth/session`;
  const method = token && typeof token === 'string' && token.trim() ? 'POST' : 'DELETE';
  const body = method === 'POST' ? JSON.stringify({ supabase_jwt: token }) : undefined;
  const headers: HeadersInit | undefined = method === 'POST' ? { 'Content-Type': 'application/json' } : undefined;

  for (let attempt = 1; attempt <= maxAttempts; attempt++) {
    const response = await fetch(endpoint, {
      method,
      headers,
      credentials: 'include',
      body,
    });

    if (response.ok) return;

    const retryAfter = Number.parseInt(response.headers.get('retry-after') || '', 10);
    const isTransient = response.status === 429 || response.status === 503;
    const canRetry = isTransient && attempt < maxAttempts;

    if (canRetry) {
      const waitMs = Number.isFinite(retryAfter) && retryAfter > 0 ? retryAfter * 1000 : attempt * 1000;
      await new Promise((resolve) => setTimeout(resolve, waitMs));
      continue;
    }

    throw new Error(`Session sync failed (${response.status}): ${await response.text()}`);
  }
}

export async function detectUserPortal(): Promise<'employer' | 'candidate'> {
  try {
    await apiClient('/api/employer/me');
    return 'employer';
  } catch {
    return 'candidate';
  }
}

export async function signOutCurrentSession(
  authClient: SignOutClient,
  backendUrl: string = BACKEND_URL
): Promise<{ error: AuthError | null }> {
  const { error } = await authClient.signOut({ scope: 'local' });

  // Best-effort: signing out locally should succeed even if the backend
  // is temporarily unreachable (network error, deploy restart, rate limit).
  // Failing to clear the backend cookie is not worth blocking sign-out UX.
  try {
    await syncBackendSessionCookie(null, backendUrl);
  } catch {
    // Intentionally swallow — callers may log if desired.
  }

  return { error };
}
