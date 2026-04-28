'use client';

import React, { useState, useEffect, Suspense } from 'react';
import { useRouter, useSearchParams } from 'next/navigation';
import Link from 'next/link';
import Image from 'next/image';
import { useAuth } from '@/hooks/useAuth';
import { apiClient } from '@/lib/apiClient';
import { syncBackendSessionCookie } from '@/lib/authSession';
import { debugError, debugLog } from '@/lib/debugLog';
import { Eye, EyeOff } from 'lucide-react';
import { Spinner } from '@/components/custom-ui/ios-spinner';
import { Input } from '@/components/ui/input';
import { Button } from '@/components/ui/button';
import { Label } from '@/components/ui/label';
import ForgotPasswordModal from '@/components/auth/ForgotPasswordModal';
import AuthPageShell from '@/components/auth/AuthPageShell';

function LoginContent() {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [isForgotPasswordOpen, setIsForgotPasswordOpen] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const { signIn, user, session, error, clearError } = useAuth();
  const router = useRouter();
  const searchParams = useSearchParams();
  const rawReturnUrl = searchParams?.get('returnUrl') ?? '';
  // Only allow relative paths to prevent open-redirect attacks
  const returnUrl = rawReturnUrl.startsWith('/') && !rawReturnUrl.startsWith('//') ? rawReturnUrl : '';
  // PKCE flow: email confirmation redirects here with ?email_confirmed=true
  // but does NOT auto-create a session (code is not exchanged). User must sign in manually.
  const isEmailConfirmed = searchParams?.get('email_confirmed') === 'true';

  // Smart post-login routing: check profile completeness to decide destination.
  //  - Explicit returnUrl → honor it (e.g. user was redirected from a protected page)
  //  - Brand-new user (all required fields missing) → /app/onboarding
  //  - Incomplete (some data but gate fails) → /app/profile?incomplete=true
  //  - Complete → /app/matches
  const routeAfterLogin = async () => {
    if (returnUrl) {
      router.replace(returnUrl);
      return;
    }
    try {
      const data = await apiClient<{ missing_required?: string[]; can_proceed_to_matches?: boolean }>('/user/profile-completeness');
      const missingRequired: string[] = data.missing_required || [];
      const totalRequired = 9; // REQUIRED_FOR_FULL_PROFILE has 9 fields

      if (missingRequired.length >= totalRequired - 1) {
        debugLog('Post-login: new user → /app/onboarding');
        router.replace('/app/onboarding');
      } else if (data.can_proceed_to_matches) {
        debugLog('Post-login: profile complete → /app/matches');
        router.replace('/app/matches');
      } else {
        debugLog('Post-login: profile incomplete → /app/profile?incomplete=true');
        router.replace('/app/profile?incomplete=true');
      }
    } catch {
      router.replace('/app');
    }
  };

  // Redirect if already authenticated
  // Session cookie sync is handled by AuthProvider — just route.
  useEffect(() => {
    if (user && session?.access_token) {
      routeAfterLogin();
    }
  }, [user, session?.access_token]); // eslint-disable-line react-hooks/exhaustive-deps

  const handleSubmit = async (e: React.FormEvent) => {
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
      const { error: loginErr, session } = await signIn(email, password);
      if (!loginErr && session) {
        // Ensure backend session cookie exists before making authenticated API calls.
        // onAuthStateChange also syncs it, but that's fire-and-forget and may not
        // finish before routeAfterLogin calls /user/profile-completeness.
        await syncBackendSessionCookie(session.access_token);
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

        {/* Title and Subheading */}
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
          <h1 className="text-[32px] font-bold tracking-tight text-auth-heading">
            Welcome back
          </h1>
          <p className="text-[15px] font-medium max-w-[400px] mx-auto leading-relaxed text-auth-body">
            Sign in to view your latest matches and continue your conversations with Trajectry.
          </p>
        </div>

        {/* Login Card */}
        <div className="auth-card w-full p-7 md:p-9">

          {isEmailConfirmed && (
            <div className="mb-6 p-4 rounded-xl bg-emerald-50 border border-emerald-100 text-emerald-700 text-sm font-semibold text-center">
              Email confirmed! Please sign in to continue.
            </div>
          )}

          {error && (
            <div className="auth-error mb-6 text-center">
              {error}
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4">
            <div className="space-y-4">
              {/* Email */}
              <div className="relative group">
                <Label htmlFor="login-email" className="sr-only">Email address</Label>
                <Input
                  id="login-email"
                  type="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="Email address"
                  className="auth-input placeholder:text-muted-foreground"
                  required
                />
              </div>

              {/* Password */}
              <div className="relative group">
                <Label htmlFor="login-password" className="sr-only">Password</Label>
                <Input
                  id="login-password"
                  type={showPassword ? "text" : "password"}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Password"
                  className="auth-input placeholder:text-muted-foreground"
                  required
                />
                <Button
                  type="button"
                  variant="ghost"
                  size="icon"
                  onClick={() => setShowPassword(!showPassword)}
                  className="absolute right-4 top-1/2 -translate-y-1/2 text-muted-foreground hover:text-secondary-foreground hover:bg-transparent p-2 cursor-pointer h-auto w-auto [&_svg]:size-auto"
                >
                  {showPassword ? <EyeOff size={16} /> : <Eye size={16} />}
                </Button>
              </div>

              {/* Forgot Password Link */}
              <div className="flex justify-end pr-1">
                <Button
                  type="button"
                  variant="link"
                  onClick={() => setIsForgotPasswordOpen(true)}
                  className="text-[13px] font-bold h-auto p-0 text-primary"
                >
                  Forgot password?
                </Button>
              </div>
            </div>

            {formError && (
              <div className="auth-error text-center">
                {formError}
              </div>
            )}

            <Button
              type="submit"
              disabled={isSubmitting || !email || !password}
              className="auth-btn-primary w-full flex items-center justify-center gap-2 mt-2"
            >
              {isSubmitting ? <Spinner size="sm" /> : "Sign in"}
            </Button>
          </form>

          <div className="auth-footer-divider mt-8 pt-8 text-center">
             <p className="text-[14px] text-auth-body">
               Don't have an account?{' '}
               <Link href="/auth/signup" className="font-bold hover:underline text-primary">
                 Create profile
               </Link>
             </p>
          </div>
        </div>

        {/* Footer */}
        <div className="text-center px-4">
           <p className="text-[12px] text-muted-foreground">
             By continuing, you agree to our <Link href="/privacy" className="underline hover:text-secondary-foreground">Privacy Policy</Link>
           </p>
        </div>
        </div>

      {/* Forgot Password Modal */}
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
    <Suspense fallback={<div className="auth-bg min-h-screen flex items-center justify-center"><Spinner /></div>}>
      <LoginContent />
    </Suspense>
  );
}
