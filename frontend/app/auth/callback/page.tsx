'use client';

import { useEffect } from 'react';
import { useRouter, useSearchParams } from 'next/navigation';
import { supabase } from '@/lib/supabase';
import { debugLog, debugError } from '@/lib/debugLog';
import { Suspense } from 'react';

/**
 * Auth callback handler for PKCE flow.
 *
 * Supabase redirects here with ?code=... after:
 *   - Password reset (user clicks reset link in email)
 *   - OAuth login (Google, LinkedIn, etc.)
 *
 * Email confirmation does NOT come here — it redirects to /auth/login
 * with ?email_confirmed=true, and the code is intentionally not exchanged
 * so the user must log in manually.
 */
function CallbackContent() {
  const router = useRouter();
  const searchParams = useSearchParams();

  useEffect(() => {
    const code = searchParams?.get('code');

    if (!code) {
      debugError('Auth callback: no code param, redirecting to login');
      router.replace('/auth/login');
      return;
    }

    const exchangeCode = async () => {
      try {
        debugLog('Auth callback: exchanging code for session');
        const { error } = await supabase.auth.exchangeCodeForSession(code);
        if (error) {
          debugError('Auth callback: code exchange failed:', error.message);
          router.replace('/auth/login');
          return;
        }
        debugLog('Auth callback: session established, redirecting');
        const next = searchParams?.get('next');
        if (next === 'update-password') {
          router.replace('/?auth=update-password');
        } else {
          router.replace('/app');
        }
      } catch (err) {
        debugError('Auth callback: unexpected error:', err);
        router.replace('/auth/login');
      }
    };

    void exchangeCode();
  }, [router, searchParams]);

  return (
    <div className="auth-bg min-h-screen flex items-center justify-center">
      <div className="flex flex-col items-center gap-4">
        <div className="w-8 h-8 border-2 border-t-transparent rounded-full animate-spin" style={{ borderColor: 'var(--color-accent)', borderTopColor: 'transparent' }} />
        <p className="text-sm text-gray-500">Completing authentication...</p>
      </div>
    </div>
  );
}

export default function AuthCallbackPage() {
  return (
    <Suspense fallback={<div className="auth-bg min-h-screen flex items-center justify-center"><div className="w-8 h-8 border-2 border-t-transparent rounded-full animate-spin" style={{ borderColor: 'var(--color-accent)', borderTopColor: 'transparent' }} /></div>}>
      <CallbackContent />
    </Suspense>
  );
}
