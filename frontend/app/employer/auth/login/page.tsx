'use client';

import React, { useState, useEffect } from 'react';
import Link from 'next/link';
import Image from 'next/image';
import { useRouter } from 'next/navigation';
import { Eye, EyeOff } from 'lucide-react';
import { useAuth } from '@/hooks/useAuth';
import { syncBackendSessionCookie, detectUserPortal } from '@/lib/authSession';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';

export default function EmployerLoginPage() {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);

  const { signIn, user, session, loading, error, clearError } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (user && session?.access_token && !loading) {
      detectUserPortal().then((portal) => {
        if (portal === 'employer') {
          router.replace('/employer/dashboard');
        } else {
          router.replace('/auth/login');
        }
      });
    }
  }, [user, session?.access_token, loading, router]);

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
        const portal = await detectUserPortal();
        if (portal === 'employer') {
          router.replace('/employer/dashboard');
        } else {
          router.replace('/auth/login');
        }
      }
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen bg-auth-bg flex items-center justify-center p-4">
      <div className="w-full max-w-sm flex flex-col gap-6">
        <div className="flex flex-col items-center gap-3">
          <Image src="/Trajectry1.png" alt="Trajectry" width={120} height={40} className="h-10 w-auto" />
          <p className="text-auth-muted text-sm">Employer portal</p>
        </div>

        <div className="bg-card rounded-2xl border border-border p-6 shadow-sm flex flex-col gap-4">
          <h1 className="text-auth-heading text-lg font-semibold text-center">Sign in to your account</h1>

          {(formError || error) && (
            <p className="text-sm text-destructive text-center">{formError ?? error}</p>
          )}

          <form onSubmit={handleSubmit} className="flex flex-col gap-4" noValidate>
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="email">Work email</Label>
              <Input
                id="email"
                type="email"
                autoComplete="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="you@company.com"
                disabled={isSubmitting}
              />
            </div>

            <div className="flex flex-col gap-1.5">
              <Label htmlFor="password">Password</Label>
              <div className="relative">
                <Input
                  id="password"
                  type={showPassword ? 'text' : 'password'}
                  autoComplete="current-password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="••••••••"
                  disabled={isSubmitting}
                  className="pr-10"
                />
                <button
                  type="button"
                  onClick={() => setShowPassword((v) => !v)}
                  className="absolute right-3 top-1/2 -translate-y-1/2 text-muted-foreground hover:text-foreground"
                  tabIndex={-1}
                  aria-label={showPassword ? 'Hide password' : 'Show password'}
                >
                  {showPassword ? <EyeOff size={16} /> : <Eye size={16} />}
                </button>
              </div>
            </div>

            <Button type="submit" className="w-full" disabled={isSubmitting}>
              {isSubmitting ? 'Signing in…' : 'Sign in'}
            </Button>
          </form>
        </div>

        <p className="text-center text-sm text-auth-muted">
          No account?{' '}
          <Link href="/employer/auth/signup" className="text-primary hover:underline font-medium">
            Create one
          </Link>
        </p>
      </div>
    </div>
  );
}
