'use client';

import React, { useEffect, useRef, useState, Suspense } from 'react';
import { useRouter, useSearchParams } from 'next/navigation';
import Image from 'next/image';
import { useAuth } from '@/hooks/useAuth';
import { API_URL } from '@/lib/config';

type Stage =
  | 'waiting'
  | 'checking_role'
  | 'checking_profile'
  | 'routing'
  | 'slow'
  | 'error';

const ROLE_CHECK_TIMEOUT_MS  = 10_000;
const PROFILE_CHECK_TIMEOUT_MS = 10_000;
const SLOW_THRESHOLD_MS      = 8_000;
const TOTAL_TIMEOUT_MS       = 30_000;
const RETRY_DELAY_MS         = 1_000;
const MAX_PROFILE_RETRIES    = 3;

async function fetchWithTimeout(url: string, ms: number): Promise<Response> {
  const controller = new AbortController();
  const id = setTimeout(() => controller.abort(), ms);
  try {
    return await fetch(url, { credentials: 'include', signal: controller.signal });
  } finally {
    clearTimeout(id);
  }
}

function sleep(ms: number) {
  return new Promise<void>((resolve) => setTimeout(resolve, ms));
}

function ResolvingContent() {
  const { user, session, loading: authLoading } = useAuth();
  const router = useRouter();
  const searchParams = useSearchParams();
  const returnUrl = searchParams?.get('returnUrl') ?? '';

  const [stage, setStage] = useState<Stage>('waiting');
  const [attempt, setAttempt] = useState(0);
  const startedRef = useRef(false);
  const mountedRef = useRef(true);

  // Track unmount so async work doesn't setState on dead component
  useEffect(() => {
    mountedRef.current = true;
    return () => { mountedRef.current = false; };
  }, []);

  useEffect(() => {
    if (authLoading || !user || !session?.access_token) return;
    if (startedRef.current) return;
    startedRef.current = true;

    resolve();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [authLoading, user, session?.access_token]);

  async function resolve() {
    const safeSetStage = (s: Stage) => { if (mountedRef.current) setStage(s); };
    const safeSetAttempt = (n: number) => { if (mountedRef.current) setAttempt(n); };

    const slowTimer = setTimeout(() => safeSetStage('slow'), SLOW_THRESHOLD_MS);
    const hardTimer = setTimeout(() => safeSetStage('error'), TOTAL_TIMEOUT_MS);

    try {
      // 0. returnUrl shortcut — skip detection entirely
      if (returnUrl && returnUrl.startsWith('/') && !returnUrl.startsWith('//')) {
        safeSetStage('routing');
        router.replace(returnUrl);
        return;
      }

      // 1. Employer check — never hard-errors, failure = candidate
      safeSetStage('checking_role');
      let isEmployer = false;
      try {
        const resp = await fetchWithTimeout(`${API_URL}/api/employer/me`, ROLE_CHECK_TIMEOUT_MS);
        isEmployer = resp.ok;
      } catch {
        // network error or timeout → treat as candidate
        isEmployer = false;
      }

      if (isEmployer) {
        safeSetStage('routing');
        router.replace('/employer/dashboard');
        return;
      }

      // 2. Profile check — retry up to MAX_PROFILE_RETRIES times
      safeSetStage('checking_profile');
      let profileData: { missing_required?: string[]; can_proceed_to_matches?: boolean } | null = null;

      for (let i = 0; i < MAX_PROFILE_RETRIES; i++) {
        safeSetAttempt(i + 1);
        try {
          const resp = await fetchWithTimeout(`${API_URL}/user/profile-completeness`, PROFILE_CHECK_TIMEOUT_MS);
          if (resp.ok) {
            profileData = await resp.json();
            break;
          }
        } catch {
          // timeout or network error
        }
        if (i < MAX_PROFILE_RETRIES - 1) await sleep(RETRY_DELAY_MS);
      }

      safeSetStage('routing');

      if (!profileData) {
        // All retries failed — safe fallback
        router.replace('/app');
        return;
      }

      const missing = profileData.missing_required?.length ?? 0;
      const totalRequired = 9;

      if (missing >= totalRequired - 1) {
        router.replace('/app/onboarding');
      } else if (profileData.can_proceed_to_matches) {
        router.replace('/app/matches');
      } else {
        router.replace('/app/profile?incomplete=true');
      }
    } finally {
      clearTimeout(slowTimer);
      clearTimeout(hardTimer);
    }
  }

  function handleRetry() {
    startedRef.current = false;
    setStage('waiting');
    setAttempt(0);
    // Re-trigger by re-running resolve if auth is ready
    if (!authLoading && user && session?.access_token) {
      startedRef.current = true;
      resolve();
    }
  }

  const statusText =
    stage === 'waiting'          ? 'Signing you in…' :
    stage === 'checking_role'    ? 'Setting up your workspace…' :
    stage === 'checking_profile' ? `Loading your profile${attempt > 1 ? ` (attempt ${attempt})` : ''}…` :
    stage === 'routing'          ? 'Almost there…' :
    stage === 'slow'             ? 'Still working, this can take a moment…' :
    '';

  return (
    <div className="min-h-screen flex flex-col items-center justify-center gap-8 bg-background px-4">
      <div className="flex flex-col items-center gap-6 text-center">
        {/* Logo */}
        <div className="h-14 w-14 rounded-full overflow-hidden border border-primary/15 shadow-md bg-card ring-2 ring-white/60">
          <Image src="/akira.png" alt="Trajectry" width={56} height={56} className="object-cover" />
        </div>

        {stage !== 'error' ? (
          <>
            {/* Spinner */}
            <div className="auth-spinner w-7 h-7" />
            {/* Status text */}
            <p className="text-sm text-muted-foreground animate-pulse">
              {statusText}
            </p>
          </>
        ) : (
          <>
            <div className="flex flex-col items-center gap-3">
              <p className="text-base font-semibold text-foreground">Something went wrong</p>
              <p className="text-sm text-muted-foreground max-w-xs">
                We couldn&apos;t set up your session. Please try again.
              </p>
              <button
                onClick={handleRetry}
                className="mt-2 px-6 py-2 bg-primary text-primary-foreground text-sm font-medium rounded-lg hover:bg-primary/90 transition-colors"
              >
                Try again
              </button>
            </div>
          </>
        )}
      </div>
    </div>
  );
}

export default function ResolvingPage() {
  return (
    <Suspense
      fallback={
        <div className="min-h-screen flex items-center justify-center bg-background">
          <div className="auth-spinner w-7 h-7" />
        </div>
      }
    >
      <ResolvingContent />
    </Suspense>
  );
}
