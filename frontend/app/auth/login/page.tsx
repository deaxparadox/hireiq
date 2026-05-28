'use client';

import React, { useRef, useState, useEffect, Suspense } from 'react';
import { useRouter, useSearchParams } from 'next/navigation';
import Link from 'next/link';
import Image from 'next/image';
import { useAuth } from '@/hooks/useAuth';
import { apiClient, isApiAbortError } from '@/lib/apiClient';
import { syncBackendSessionCookie, detectUserPortal } from '@/lib/authSession';
import { debugError, debugLog } from '@/lib/debugLog';
import { Spinner } from '@/components/custom-ui/ios-spinner';
import ForgotPasswordModal from '@/components/shared/auth/ForgotPasswordModal';
import AuthPageShell from '@/components/shared/auth/AuthPageShell';
import AuthPortalSwitch from '@/components/shared/auth/AuthPortalSwitch';
import { LoginForm } from '@/components/shared/auth/LoginForm';

function LoginContent() {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [isForgotPasswordOpen, setIsForgotPasswordOpen] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const { signIn, user, session, loading: authLoading, error, clearError } = useAuth();
  const router = useRouter();
  const searchParams = useSearchParams();
  const rawReturnUrl = searchParams?.get('returnUrl') ?? '';
  const returnUrl =
    rawReturnUrl.startsWith('/') && !rawReturnUrl.startsWith('//')
      ? rawReturnUrl
      : '';
  const isEmailConfirmed = searchParams?.get('email_confirmed') === 'true';
  const routeControllerRef = useRef<AbortController | null>(null);

  const routeAfterLogin = async () => {
    if (returnUrl) {
      router.replace(returnUrl);
      return;
    }
    const portal = await detectUserPortal();
    if (portal === 'employer') {
      router.replace('/employer/dashboard');
      return;
    }
    try {
      routeControllerRef.current?.abort();
      const controller = new AbortController();
      routeControllerRef.current = controller;
      const data = await apiClient<{
        missing_required?: string[];
        can_proceed_to_matches?: boolean;
      }>('/user/profile-completeness', {
        signal: controller.signal,
      });
      const missingRequired: string[] = data.missing_required || [];
      const totalRequired = 9;

      if (missingRequired.length >= totalRequired - 1) {
        debugLog('Post-login: new user → /app/onboarding');
        router.replace('/app/onboarding');
      } else if (data.can_proceed_to_matches) {
        debugLog('Post-login: profile complete → /app/matches');
        router.replace('/app/matches');
      } else {
        debugLog(
          'Post-login: profile incomplete → /app/profile?incomplete=true'
        );
        router.replace('/app/profile?incomplete=true');
      }
    } catch (err) {
      if (isApiAbortError(err)) return;
      router.replace('/app');
    } finally {
      routeControllerRef.current = null;
    }
  };

  useEffect(() => {
    return () => {
      routeControllerRef.current?.abort();
    };
  }, []);

  useEffect(() => {
    // Gate on !authLoading: onAuthStateChange sets loading=true while syncing
    // the backend cookie. Only route after loading=false confirms the cookie
    // is ready, preventing profile-completeness from firing before it exists.
    if (user && session?.access_token && !authLoading) {
      routeAfterLogin();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [user, session?.access_token, authLoading]);

  const handleSubmit = async (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    setFormError(null);
    const trimmedEmail = email.trim();
    const emailLooksValid = /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(trimmedEmail);
    if (!trimmedEmail || !password) {
      setFormError('Please enter your email and password.');
      return;
    }
    if (!emailLooksValid) {
      setFormError('Please enter a valid email address.');
      return;
    }

    setIsSubmitting(true);
    clearError();

    try {
      const { error: loginErr, session: nextSession } = await signIn(
        email,
        password,
      );
      if (!loginErr && nextSession) {
        await syncBackendSessionCookie(nextSession.access_token);
        await routeAfterLogin();
      }
    } catch (err) {
      debugError('Login error:', err);
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <AuthPageShell>
      <div className="w-full max-w-[460px] flex flex-col items-center gap-5 animate-in fade-in slide-in-from-bottom-4 duration-700">
        <div className="text-center space-y-4 px-4">
          <div className="flex justify-center">
            <div className="h-16 w-16 rounded-full overflow-hidden border border-primary/15 shadow-[0_8px_24px_rgba(15,23,42,0.08)] bg-card ring-2 ring-white/80">
              <Image
                src="/akira.png"
                alt="Akira"
                width={64}
                height={64}
                className="object-cover"
              />
            </div>
          </div>
        </div>

        <LoginForm
          email={email}
          password={password}
          showPassword={showPassword}
          onEmailChange={setEmail}
          onPasswordChange={setPassword}
          onToggleShowPassword={() => setShowPassword((v) => !v)}
          onSubmit={handleSubmit}
          onOpenForgotPassword={() => setIsForgotPasswordOpen(true)}
          isSubmitting={isSubmitting}
          formError={formError}
          authError={error}
          isEmailConfirmed={isEmailConfirmed}
        />

        <div className="text-center px-4">
          <p className="text-[12px] text-muted-foreground">
            By continuing, you agree to our{' '}
            <Link
              href="/privacy"
              className="underline hover:text-secondary-foreground"
            >
              Privacy Policy
            </Link>
          </p>
        </div>

        <AuthPortalSwitch
          prompt="Hiring?"
          href="/employer/auth/login"
          label="Go to employer side"
        />
      </div>

      <ForgotPasswordModal
        isOpen={isForgotPasswordOpen}
        onClose={() => setIsForgotPasswordOpen(false)}
        onBackToLogin={() => setIsForgotPasswordOpen(false)}
      />
    </AuthPageShell>
  );
}

export default function LoginPage() {
  return (
    <Suspense
      fallback={
        <div className="auth-bg min-h-screen flex items-center justify-center">
          <Spinner />
        </div>
      }
    >
      <LoginContent />
    </Suspense>
  );
}
