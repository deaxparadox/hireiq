'use client';

import React, { useState, useEffect } from 'react';
import Link from 'next/link';
import Image from 'next/image';
import { useRouter } from 'next/navigation';
import { useAuth } from '@/hooks/useAuth';
import { syncBackendSessionCookie, detectUserPortal } from '@/lib/authSession';
import { debugError } from '@/lib/debugLog';
import AuthPageShell from '@/components/shared/auth/AuthPageShell';
import AuthPortalSwitch from '@/components/shared/auth/AuthPortalSwitch';
import { LoginForm } from '@/components/shared/auth/LoginForm';
import ForgotPasswordModal from '@/components/shared/auth/ForgotPasswordModal';

export default function EmployerLoginPage() {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [isForgotPasswordOpen, setIsForgotPasswordOpen] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);

  const { signIn, user, session, loading, error, clearError } = useAuth();
  const router = useRouter();

  const routeAfterLogin = async () => {
    const portal = await detectUserPortal();
    if (portal === 'employer') {
      router.replace('/employer/dashboard');
    } else {
      router.replace('/auth/login');
    }
  };

  useEffect(() => {
    if (user && session?.access_token && !loading) {
      routeAfterLogin();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [user, session?.access_token, loading]);

  const handleSubmit = async (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    setFormError(null);
    clearError();

    const trimmed = email.trim();
    if (!trimmed || !password) {
      setFormError('Please enter your email and password.');
      return;
    }
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(trimmed)) {
      setFormError('Please enter a valid email address.');
      return;
    }

    setIsSubmitting(true);
    try {
      const { error: loginErr, session: nextSession } = await signIn(email, password);
      if (!loginErr && nextSession) {
        await syncBackendSessionCookie(nextSession.access_token);
        await routeAfterLogin();
      }
    } catch (err) {
      debugError('Employer login error:', err);
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <AuthPageShell logoHref="/for-employers">
      <div className="w-full max-w-[460px] flex flex-col items-center gap-5 animate-in fade-in slide-in-from-bottom-4 duration-700">
        <div className="text-center space-y-4 px-4">
          <div className="flex justify-center">
            <div className="h-16 w-16 rounded-full overflow-hidden border border-primary/15 shadow-[0_8px_24px_rgba(15,23,42,0.08)] bg-card ring-2 ring-white/80">
              <Image
                src="/akira.png"
                alt="Arika"
                width={64}
                height={64}
                className="object-cover"
              />
            </div>
          </div>
        </div>

        <LoginForm
          badge="Employer portal"
          subheading="Use your work email and password."
          emailLabel="Work email"
          signupPrompt="Don't have an employer account?"
          signupHref="/employer/auth/signup"
          signupLabel="Create account"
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
          isEmailConfirmed={false}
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
          prompt="Looking for a job?"
          href="/auth/login"
          label="Go to candidate side"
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
