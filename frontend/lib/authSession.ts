import type { AuthError } from '@supabase/supabase-js';

import { BACKEND_URL } from './config';

type SignOutScope = 'global' | 'local' | 'others';

type SignOutClient = {
  signOut: (options?: { scope?: SignOutScope }) => Promise<{ error: AuthError | null }>;
};

export async function syncBackendSessionCookie(
  token?: string | null,
  backendUrl: string = BACKEND_URL
): Promise<void> {
  const endpoint = `${backendUrl}/apiv1/auth/session`;

  if (token && typeof token === 'string' && token.trim()) {
    const response = await fetch(endpoint, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      credentials: 'include',
      body: JSON.stringify({ supabase_jwt: token }),
    });

    if (!response.ok) {
      throw new Error(await response.text());
    }

    return;
  }

  const response = await fetch(endpoint, {
    method: 'DELETE',
    credentials: 'include',
  });

  if (!response.ok) {
    throw new Error(await response.text());
  }
}

export async function signOutCurrentSession(
  authClient: SignOutClient,
  backendUrl: string = BACKEND_URL
): Promise<{ error: AuthError | null }> {
  const { error } = await authClient.signOut({ scope: 'local' });

  await syncBackendSessionCookie(null, backendUrl);

  return { error };
}
