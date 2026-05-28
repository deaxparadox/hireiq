'use client';

import React, { useState, Suspense } from 'react';
import Link from 'next/link';
import Image from 'next/image';
import { useAuth } from '@/hooks/useAuth';
import { debugError } from '@/lib/debugLog';
import { Eye, EyeOff, LockIcon, CheckCircle2 } from 'lucide-react';
import { Spinner } from '@/components/custom-ui/ios-spinner';
import { Input } from '@/components/ui/input';
import { Button } from '@/components/ui/button';
import { Label } from '@/components/ui/label';
import AuthPageShell from '@/components/shared/auth/AuthPageShell';
import AuthPortalSwitch from '@/components/shared/auth/AuthPortalSwitch';
import { getPasswordStrength, isPasswordAcceptable, PASSWORD_MIN_LENGTH } from '@/lib/passwordStrength';

function SignupSuccessIllustration() {
  return (
    <svg viewBox="0 0 400 300" className="w-full h-auto">
      <defs>
        <linearGradient id="blob" x1="0" x2="1" y1="0" y2="1">
          <stop offset="0%" stopColor="var(--color-accent-light)" />
          <stop offset="100%" stopColor="var(--color-accent)" />
        </linearGradient>
      </defs>

      {/* Centered circle */}
      <circle cx="200" cy="150" r="90" fill="url(#blob)" />

      {/* Envelope (perfectly centered) */}
      <g
        transform="translate(120 100)"
        fill="none"
        stroke="#111827"
        strokeWidth="4"
        strokeLinecap="round"
        strokeLinejoin="round"
      >
        {/* Body */}
        <rect x="20" y="20" width="130" height="80" rx="14" fill="#ffffff" />

        {/* Flap */}
        <path d="M20 30 L85 60 L140 30" />
        <path d="M30 96 L70 54" opacity="0.65" />
        <path d="M140 96 L100 54" opacity="0.65" />

        {/* Check badge */}
        <g transform="translate(112 -2)">
          <circle cx="25" cy="25" r="18" fill="#22C55E" stroke="#111827" />
          <path d="M16 25 l5 5 l10 -12" stroke="#ffffff" strokeWidth="3" />
        </g>
      </g>
    </svg>
  );
}

function SignupContent() {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [isPasswordFocused, setIsPasswordFocused] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [successMessage, setSuccessMessage] = useState('');
  const [showEmailForm, setShowEmailForm] = useState(false);
  const [agreedToTerms, setAgreedToTerms] = useState(false);

  const { signUp, error, clearError } = useAuth();

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!email || !password || !confirmPassword) return;
    if (password !== confirmPassword) return;
    if (!agreedToTerms) return;

    setIsSubmitting(true);
    clearError();
    setSuccessMessage('');

    try {
      const { error: signUpErr } = await signUp(email, password);
      if (!signUpErr) {
        // GDPR Art 7(1): record the user's intent to accept ToS / Privacy
        // Policy. Server-side persistence happens on first authenticated
        // session (see AuthContext SIGNED_IN handler) because Supabase
        // email-confirmation flow means there's no JWT here yet.
        try {
          window.localStorage.setItem('trajectry_pending_terms_acceptance', '1');
        } catch {
          // localStorage unavailable (private browsing); user will be
          // prompted to accept on first authenticated visit instead.
        }
        setSuccessMessage('Welcome! Please check your email for a verification link to activate your account.');
      }
    } catch (err) {
      debugError('Signup error:', err);
    } finally {
      setIsSubmitting(false);
    }
  };

  const passwordsMatch = !confirmPassword || password === confirmPassword;
  const pwStrength = getPasswordStrength(password);
  const passwordAcceptable = !password ? false : isPasswordAcceptable(password);
  const canSubmit = email && password && confirmPassword && passwordsMatch && passwordAcceptable && agreedToTerms && !isSubmitting;

  return (
    <AuthPageShell variant="signup">
        {successMessage ? (
          <div className="w-full max-w-5xl mx-auto animate-in fade-in slide-in-from-bottom-4 duration-700">
            <div className="w-full rounded-[32px] p-6 md:p-12">
              <div className="grid grid-cols-1 md:grid-cols-2 gap-10 md:gap-14 items-center">
                <div className="text-left">
                  <h1 className="text-[34px] md:text-[44px] font-extrabold tracking-tight leading-[1.05] text-auth-heading">
                    Thank You For <br />
                    Signing Up!
                  </h1>
                  <p className="mt-4 text-[15px] md:text-[16px] leading-relaxed text-auth-body">
                    Check the confirmation email at{' '}
                    <span className="font-semibold text-auth-heading">{email || 'your inbox'}</span>
                  </p>

                  <div className="mt-7">
                    <p className="text-[12px] font-semibold text-auth-muted">
                      Note: If you do not receive the email in few minutes:
                    </p>
                    <ul className="mt-4 space-y-2.5 text-[13px] text-auth-body">
                      <li className="flex gap-2.5">
                        <span className="mt-[7px] h-1.5 w-1.5 rounded-full bg-muted-foreground" aria-hidden />
                        <span>check spam folder</span>
                      </li>
                      <li className="flex gap-2.5">
                        <span className="mt-[7px] h-1.5 w-1.5 rounded-full bg-muted-foreground" aria-hidden />
                        <span>verify if you typed your email correctly</span>
                      </li>
                      <li className="flex gap-2.5">
                        <span className="mt-[7px] h-1.5 w-1.5 rounded-full bg-muted-foreground" aria-hidden />
                        <span>
                          if you can&apos;t resolve the issue, please contact{' '}
                          <a href="mailto:support@trajectry.com" className="font-semibold hover:underline text-primary">
                            support@trajectry.ai
                          </a>
                        </span>
                      </li>
                    </ul>
                  </div>

                  <div className="mt-8 flex items-center gap-4">
                    <Link
                      href="/auth/login"
                      className="landing-nav-cta inline-flex items-center justify-center w-[140px]"
                    >
                      Go to sign in
                    </Link>
                    <div className="flex items-center gap-2 text-[12px] text-auth-muted">
                      <span className="inline-flex h-8 w-8 items-center justify-center rounded-full bg-emerald-100">
                        <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                      </span>
                      Email sent
                    </div>
                  </div>
                </div>

                <div className="flex items-center justify-center">
                  <div className="w-full max-w-[420px]">
                    <SignupSuccessIllustration />
                  </div>
                </div>
              </div>
            </div>
          </div>
        ) : (
          <div className="w-full max-w-[460px] flex flex-col items-center gap-5 animate-in fade-in slide-in-from-bottom-4 duration-700">
        {/* Title and Subheading */}
        {/* Title - Akira Intro (Step 1 and Step 2) */}
        {!successMessage && (
          <div className="text-center space-y-4 px-4">
            <div className="flex justify-center">
               <div className="h-16 w-16 rounded-full border border-primary/15 overflow-hidden shadow-[0_8px_24px_rgba(15,23,42,0.08)] bg-card ring-2 ring-white/80">
                  <Image
                    src="/akira.png"
                    alt="Akira"
                    width={64}
                    height={64}
                    className="object-cover"
                  />
               </div>
            </div>
            <h1 className="text-[32px] md:text-[38px] font-bold tracking-tight leading-tight text-auth-heading">
              Meet Akira
            </h1>
          </div>
        )}

        {/* Signup Card */}
        <div className={`auth-card w-full p-7 md:p-9 ${showEmailForm ? '' : ''}`}>


          {/* Confidentiality Box - Only on Info Step */}
          {!showEmailForm && !successMessage && (
            <div className="auth-info-box mb-8 flex items-start gap-3">
              <div className="mt-0.5 p-1.5 rounded-lg bg-card shadow-sm border border-auth-info-border">
                 <LockIcon size={16} className="text-rose-600" />
              </div>
              <p className="text-[13px] leading-relaxed text-rose-700">
                <span className="font-bold">100% confidential.</span> Find companies, roles with the best odds and connect directly with hiring teams
              </p>
            </div>
          )}

          {!showEmailForm && !successMessage && (
            <>
              {/* Steps */}
              <div className="mx-auto mb-10 flex w-full max-w-[340px] flex-col gap-6">
                <div className="relative grid grid-cols-[48px_minmax(0,1fr)] items-center gap-3">
                  <div className="flex h-10 w-10 items-center justify-center rounded-full border-2 border-border bg-card text-[15px] font-semibold text-auth-heading shadow-[0_2px_10px_rgba(15,23,42,0.04)]">
                    1
                  </div>
                  <p className="text-[14px] font-medium leading-snug text-auth-body">
                    Sign up securely with your email
                  </p>
                  <span
                    aria-hidden
                    className="absolute left-5 top-[40px] h-12 w-px -translate-x-1/2 bg-border"
                  />
                </div>
                <div className="relative grid grid-cols-[48px_minmax(0,1fr)] items-center gap-3">
                  <div className="flex h-10 w-10 items-center justify-center rounded-full border-2 border-border bg-card text-[15px] font-semibold text-auth-heading shadow-[0_2px_10px_rgba(15,23,42,0.04)]">
                    2
                  </div>
                  <p className="text-[14px] font-medium leading-snug text-auth-body">
                    Set your role preferences with Trajectry
                  </p>
                  <span
                    aria-hidden
                    className="absolute left-5 top-[40px] h-6 w-px -translate-x-1/2 bg-border"
                  />
                </div>
                <div className="grid grid-cols-[48px_minmax(0,1fr)] items-center gap-3">
                  <div className="flex h-10 w-10 items-center justify-center rounded-full border-2 border-border bg-card text-[15px] font-semibold text-auth-heading shadow-[0_2px_10px_rgba(15,23,42,0.04)]">
                    3
                  </div>
                  <p className="text-[14px] font-medium leading-snug text-auth-body">
                    Review your opportunities and apply
                  </p>
                </div>
              </div>

              <Button
                onClick={() => setShowEmailForm(true)}
                className="auth-btn-primary w-full flex items-center justify-center gap-3 hover:shadow-md cursor-pointer"
              >
                Sign up
              </Button>
              <p className="mt-5 text-center text-[13px] text-auth-body">
                Already have an account?{' '}
                <Link href="/auth/login" className="font-bold hover:underline text-primary">
                  Login
                </Link>
              </p>
            </>
          )}

          {showEmailForm && !successMessage && (
            <div className="animate-in fade-in duration-300">
               <h2 className="text-[18px] font-bold mb-6 text-auth-heading">Create your account</h2>

               {error && (
                <div className="auth-error mb-6">
                  {error}
                </div>
              )}

              <form onSubmit={handleSubmit} className="space-y-4">
                <div className="space-y-2">
                  <Label htmlFor="signup-email" className="auth-field-label">Email</Label>
                  <Input
                    id="signup-email"
                    type="email"
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    placeholder="Enter your email address"
                    className="auth-input"
                    required
                    autoComplete="email"
                  />
                </div>

                <div className="space-y-2">
                  <Label htmlFor="signup-password" className="auth-field-label">Password</Label>
                  <div className="relative">
                    <Input
                      id="signup-password"
                      type={showPassword ? "text" : "password"}
                      value={password}
                      onChange={(e) => setPassword(e.target.value)}
                      onFocus={() => setIsPasswordFocused(true)}
                      onBlur={() => setIsPasswordFocused(false)}
                      placeholder="Any password you like"
                      className="auth-input pr-12"
                      required
                      minLength={PASSWORD_MIN_LENGTH}
                      autoComplete="new-password"
                    />
                    <Button
                      type="button"
                      variant="ghost"
                      size="icon"
                      onClick={() => setShowPassword(!showPassword)}
                      className="absolute right-3 top-1/2 -translate-y-1/2 text-muted-foreground hover:text-secondary-foreground hover:bg-transparent p-2 cursor-pointer h-auto w-auto [&_svg]:size-auto"
                    >
                      {showPassword ? <EyeOff size={16} /> : <Eye size={16} />}
                    </Button>
                  </div>
                  <p className="text-[12px] text-auth-muted font-medium">
                    Minimum {PASSWORD_MIN_LENGTH} characters.
                  </p>
                </div>

                {/* Password strength + requirements (only while typing password) */}
                {isPasswordFocused && password && (
                  <div className="space-y-2">
                    <div className="flex items-center justify-between text-[12px] font-semibold">
                      <span className="text-auth-muted">Password strength</span>
                      <span
                        className={
                          pwStrength.score >= 4
                            ? 'text-emerald-700'
                            : pwStrength.score >= 3
                            ? 'text-emerald-700'
                            : pwStrength.score === 2
                            ? 'text-amber-700'
                            : 'text-rose-700'
                        }
                        aria-live="polite"
                      >
                        {pwStrength.label}
                      </span>
                    </div>
                    <div className="grid grid-cols-4 gap-1.5" aria-hidden>
                      {[1, 2, 3, 4].map((i) => (
                        <div
                          key={i}
                          className={
                            'h-1.5 rounded-full ' +
                            (pwStrength.score >= i
                              ? pwStrength.score >= 3
                                ? 'bg-emerald-500'
                                : pwStrength.score === 2
                                ? 'bg-amber-500'
                                : 'bg-rose-500'
                              : 'bg-muted')
                          }
                        />
                      ))}
                    </div>
                    {!passwordAcceptable && (
                      <ul className="mt-1 space-y-1 text-[12px] text-auth-muted">
                        {pwStrength.issues.slice(0, 3).map((issue) => (
                          <li key={issue} className="leading-snug">
                            {issue}
                          </li>
                        ))}
                      </ul>
                    )}
                  </div>
                )}

                <div className="space-y-2">
                  <Label htmlFor="signup-confirm-password" className="auth-field-label">Confirm Password</Label>
                  <Input
                    id="signup-confirm-password"
                    type={showPassword ? "text" : "password"}
                    value={confirmPassword}
                    onChange={(e) => setConfirmPassword(e.target.value)}
                    placeholder="Retype password"
                    className={`auth-input ${!passwordsMatch ? 'border-red-300' : ''}`}
                    required
                  />
                  {!passwordsMatch && (
                    <p className="text-[12px] font-semibold text-rose-700">Passwords don’t match.</p>
                  )}
                </div>

                <label
                  htmlFor="signup-terms"
                  className="flex cursor-pointer items-center gap-3 text-[14px] font-medium leading-snug text-auth-heading"
                >
                  <input
                    id="signup-terms"
                    type="checkbox"
                    checked={agreedToTerms}
                    onChange={(e) => setAgreedToTerms(e.target.checked)}
                    className="h-4 w-4 shrink-0 cursor-pointer rounded border border-border accent-primary"
                    required
                  />
                  <span>
                    I agree to the{' '}
                    <Link href="/terms" className="underline underline-offset-2 hover:text-primary">
                      Terms &amp; Conditions
                    </Link>
                  </span>
                </label>

                <Button
                  type="submit"
                  disabled={!canSubmit}
                  className="auth-btn-primary w-full flex items-center justify-center mt-2"
                >
                  {isSubmitting ? <Spinner size="sm" /> : "Continue"}
                </Button>

                <p className="text-center text-[13px] text-auth-body">
                  Already have an account?{' '}
                  <Link href="/auth/login" className="font-bold hover:underline text-primary">
                    Login
                  </Link>
                </p>
              </form>
            </div>
          )}
        </div>

        {!showEmailForm && !successMessage && (
          <div className="text-center px-4">
            <p className="text-[12px] text-muted-foreground leading-relaxed">
              By continuing, you agree to our{' '}
              <Link href="/terms" className="underline hover:text-secondary-foreground">
                Terms of Service
              </Link>{' '}
              and{' '}
              <Link href="/privacy" className="underline hover:text-secondary-foreground">
                Privacy Policy
              </Link>
            </p>
          </div>
        )}

        {!successMessage && (
          <AuthPortalSwitch
            prompt="Hiring?"
            href="/employer/auth/signup"
            label="Go to employer side"
          />
        )}
        </div>
        )}
    </AuthPageShell>
  );
}

export default function SignupPage() {
  return (
    <Suspense fallback={<div className="auth-bg min-h-screen flex items-center justify-center"><Spinner /></div>}>
      <SignupContent />
    </Suspense>
  );
}
