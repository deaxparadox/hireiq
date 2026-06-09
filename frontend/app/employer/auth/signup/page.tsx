'use client';

import React, { useState } from 'react';
import Link from 'next/link';
import Image from 'next/image';
import { useRouter } from 'next/navigation';
import AuthPageShell from '@/components/shared/auth/AuthPageShell';
import AuthPortalSwitch from '@/components/shared/auth/AuthPortalSwitch';
import { Eye, EyeOff, LockIcon } from 'lucide-react';
import { apiClient } from '@/lib/apiClient';
import { syncBackendSessionCookie } from '@/lib/authSession';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';

const COMPANY_SIZES = ['1–10', '11–50', '51–200', '201–500', '500+'];

const INDUSTRIES = [
  'Technology', 'Finance', 'Healthcare', 'Retail', 'Manufacturing',
  'Education', 'Media', 'Consulting', 'Real Estate', 'Other',
];

export default function EmployerSignupPage() {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [orgName, setOrgName] = useState('');
  const [industry, setIndustry] = useState('');
  const [companySize, setCompanySize] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [done, setDone] = useState(false);
  const [showIntro, setShowIntro] = useState(true);
  const [domainCollision, setDomainCollision] = useState<{
    orgName: string; orgId: string; userId: string;
  } | null>(null);
  const [joinDone, setJoinDone] = useState(false);

  const router = useRouter();

  const handleSubmit = async (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    setFormError(null);

    const trimmedEmail = email.trim();
    if (!trimmedEmail || !password || !orgName.trim() || !industry || !companySize) {
      setFormError('Please fill in all fields.');
      return;
    }
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(trimmedEmail)) {
      setFormError('Please enter a valid email address.');
      return;
    }
    if (password.length < 8) {
      setFormError('Password must be at least 8 characters.');
      return;
    }

    setIsSubmitting(true);
    try {
      const data = await apiClient<{
        access_token?: string; user_id: string; org_id: string;
        domain_collision?: boolean; existing_org_name?: string; existing_org_id?: string;
      }>(
        '/api/employer/signup',
        {
          method: 'POST',
          body: JSON.stringify({
            email: trimmedEmail,
            password,
            org_name: orgName.trim(),
            industry,
            company_size: companySize,
          }),
        }
      );

      if (data.domain_collision && data.existing_org_id && data.existing_org_name) {
        setDomainCollision({
          orgName: data.existing_org_name,
          orgId: data.existing_org_id,
          userId: data.user_id,
        });
      } else if (data.access_token) {
        await syncBackendSessionCookie(data.access_token);
        router.replace('/employer/dashboard');
      } else {
        setDone(true);
      }
    } catch (err: unknown) {
      const msg =
        err instanceof Error ? err.message : 'Signup failed. Please try again.';
      // 409 = duplicate email
      if (typeof err === 'object' && err !== null && 'status' in err && (err as { status: number }).status === 409) {
        setFormError('An account with this email already exists.');
      } else {
        setFormError(msg);
      }
    } finally {
      setIsSubmitting(false);
    }
  };

  if (joinDone) {
    return (
      <AuthPageShell logoHref="/for-employers">
        <div className="w-full max-w-sm flex flex-col items-center gap-4 text-center">
          <div className="bg-card rounded-2xl border border-border p-6 shadow-sm flex flex-col gap-3">
            <h1 className="text-auth-heading text-lg font-semibold">Request sent</h1>
            <p className="text-auth-body text-sm">
              Your request to join <strong>{domainCollision?.orgName}</strong> has been sent. The org owner will review it shortly.
            </p>
          </div>
          <Link href="/employer/auth/login" className="text-sm text-primary hover:underline">Back to sign in</Link>
        </div>
      </AuthPageShell>
    );
  }

  if (domainCollision) {
    const handleJoin = async () => {
      setIsSubmitting(true);
      try {
        await apiClient(`/api/employer/org/${domainCollision.orgId}/join-request`, {
          method: 'POST',
          body: JSON.stringify({ email: email.trim(), user_id: domainCollision.userId }),
        });
        setJoinDone(true);
      } catch {
        setFormError('Could not submit join request. Please try again.');
      } finally {
        setIsSubmitting(false);
      }
    };

    const handleForceCreate = async () => {
      setIsSubmitting(true);
      try {
        const data = await apiClient<{ access_token?: string; user_id: string }>(
          '/api/employer/signup',
          {
            method: 'POST',
            body: JSON.stringify({
              email: email.trim(), password, org_name: orgName.trim(),
              industry, company_size: companySize, force_create: true,
            }),
          }
        );
        if (data.access_token) {
          await syncBackendSessionCookie(data.access_token);
          router.replace('/employer/dashboard');
        } else {
          setDone(true);
        }
      } catch {
        setFormError('Could not create account. Please try again.');
      } finally {
        setIsSubmitting(false);
      }
    };

    return (
      <AuthPageShell logoHref="/for-employers">
        <div className="w-full max-w-sm flex flex-col gap-4">
          <div className="bg-card rounded-2xl border border-border p-6 shadow-sm flex flex-col gap-4">
            <h1 className="text-auth-heading text-base font-semibold">
              {domainCollision.orgName} is already on Trajectry
            </h1>
            <p className="text-auth-body text-sm">
              Someone from your company has already created an account. Would you like to join their org or create your own?
            </p>
            {formError && <p className="text-sm text-destructive">{formError}</p>}
            <Button onClick={handleJoin} disabled={isSubmitting} className="w-full">
              {isSubmitting ? 'Submitting…' : `Join ${domainCollision.orgName} →`}
            </Button>
            <button
              onClick={handleForceCreate}
              disabled={isSubmitting}
              className="text-sm text-muted-foreground hover:text-foreground transition-colors text-center"
            >
              Create my own org instead
            </button>
          </div>
        </div>
      </AuthPageShell>
    );
  }

  if (done) {
    return (
      <AuthPageShell logoHref="/for-employers">
        <div className="w-full max-w-sm flex flex-col items-center gap-4 text-center">
          <div className="bg-card rounded-2xl border border-border p-6 shadow-sm flex flex-col gap-3">
            <h1 className="text-auth-heading text-lg font-semibold">Check your email</h1>
            <p className="text-auth-body text-sm">
              We sent a confirmation link to <strong>{email}</strong>. Click it to activate your account.
            </p>
          </div>
          <Link href="/employer/auth/login" className="text-sm text-primary hover:underline">
            Back to sign in
          </Link>
        </div>
      </AuthPageShell>
    );
  }

  if (showIntro) {
    return (
      <AuthPageShell logoHref="/for-employers">
        <div className="w-full max-w-[460px] flex flex-col items-center gap-5 animate-in fade-in slide-in-from-bottom-4 duration-700">
          <div className="text-center space-y-4 px-4">
            <div className="flex justify-center">
              <div className="h-16 w-16 rounded-full border border-primary/15 overflow-hidden shadow-[0_8px_24px_rgba(15,23,42,0.08)] bg-card ring-2 ring-white/80">
                <Image src="/akira.png" alt="Arika" width={64} height={64} className="object-cover" />
              </div>
            </div>
            <h1 className="text-[32px] md:text-[38px] font-bold tracking-tight leading-tight text-auth-heading">
              Meet Arika
            </h1>
          </div>

          <div className="auth-card w-full p-7 md:p-9">
            <div className="auth-info-box mb-8 flex items-start gap-3">
              <div className="mt-0.5 p-1.5 rounded-lg bg-card shadow-sm border border-auth-info-border">
                <LockIcon size={16} className="text-rose-600" />
              </div>
              <p className="text-[13px] leading-relaxed text-rose-700">
                <span className="font-bold">100% confidential.</span> Source top candidates, define role requirements and connect directly with talent.
              </p>
            </div>

            <div className="mx-auto mb-10 flex w-full max-w-[340px] flex-col gap-6">
              <div className="relative grid grid-cols-[48px_minmax(0,1fr)] items-center gap-3">
                <div className="flex h-10 w-10 items-center justify-center rounded-full border-2 border-border bg-card text-[15px] font-semibold text-auth-heading shadow-[0_2px_10px_rgba(15,23,42,0.04)]">1</div>
                <p className="text-[14px] font-medium leading-snug text-auth-body">Sign up securely with your work email</p>
                <span aria-hidden className="absolute left-5 top-[40px] h-12 w-px -translate-x-1/2 bg-border" />
              </div>
              <div className="relative grid grid-cols-[48px_minmax(0,1fr)] items-center gap-3">
                <div className="flex h-10 w-10 items-center justify-center rounded-full border-2 border-border bg-card text-[15px] font-semibold text-auth-heading shadow-[0_2px_10px_rgba(15,23,42,0.04)]">2</div>
                <p className="text-[14px] font-medium leading-snug text-auth-body">Define your hiring requirements with Arika</p>
                <span aria-hidden className="absolute left-5 top-[40px] h-6 w-px -translate-x-1/2 bg-border" />
              </div>
              <div className="grid grid-cols-[48px_minmax(0,1fr)] items-center gap-3">
                <div className="flex h-10 w-10 items-center justify-center rounded-full border-2 border-border bg-card text-[15px] font-semibold text-auth-heading shadow-[0_2px_10px_rgba(15,23,42,0.04)]">3</div>
                <p className="text-[14px] font-medium leading-snug text-auth-body">Review matched candidates and start hiring</p>
              </div>
            </div>

            <Button
              onClick={() => setShowIntro(false)}
              className="auth-btn-primary w-full flex items-center justify-center gap-3 hover:shadow-md cursor-pointer"
            >
              Sign up
            </Button>
            <p className="mt-5 text-center text-[13px] text-auth-body">
              Already have an account?{' '}
              <Link href="/employer/auth/login" className="font-bold hover:underline text-primary">Login</Link>
            </p>
          </div>

          <div className="text-center px-4">
            <p className="text-[12px] text-muted-foreground leading-relaxed">
              By continuing, you agree to our{' '}
              <Link href="/terms" className="underline hover:text-secondary-foreground">Terms of Service</Link>{' '}
              and{' '}
              <Link href="/privacy" className="underline hover:text-secondary-foreground">Privacy Policy</Link>
            </p>
          </div>

          <AuthPortalSwitch
            prompt="Looking for a job?"
            href="/auth/signup"
            label="Go to candidate side"
          />
        </div>
      </AuthPageShell>
    );
  }

  return (
    <AuthPageShell logoHref="/for-employers">
      <div className="w-full max-w-[460px] flex flex-col items-center gap-5 animate-in fade-in slide-in-from-bottom-4 duration-700">
        <div className="text-center space-y-4 px-4">
          <div className="flex justify-center">
            <div className="h-16 w-16 rounded-full border border-primary/15 overflow-hidden shadow-[0_8px_24px_rgba(15,23,42,0.08)] bg-card ring-2 ring-white/80">
              <Image src="/akira.png" alt="Arika" width={64} height={64} className="object-cover" />
            </div>
          </div>
          <h1 className="text-[32px] md:text-[38px] font-bold tracking-tight leading-tight text-auth-heading">
            Meet Arika
          </h1>
        </div>

        <div className="auth-card w-full p-7 md:p-9">
          <div className="mb-6 flex flex-col items-center gap-2 text-center">
            <span className="inline-flex items-center rounded-full border border-auth-info-border bg-auth-info-bg px-3 py-1 text-[11px] font-semibold uppercase tracking-wide text-primary">
              Employer portal
            </span>
            <h2 className="text-[18px] font-bold text-auth-heading">Create your employer account</h2>
          </div>

          {formError && (
            <div className="auth-error mb-6">{formError}</div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4" noValidate>
            <div className="space-y-2">
              <Label htmlFor="org_name" className="auth-field-label">Company name</Label>
              <Input
                id="org_name"
                value={orgName}
                onChange={(e) => setOrgName(e.target.value)}
                placeholder="Acme Inc."
                className="auth-input"
                disabled={isSubmitting}
              />
            </div>

            <div className="space-y-2">
              <Label htmlFor="industry" className="auth-field-label">Industry</Label>
              <Select value={industry} onValueChange={setIndustry} disabled={isSubmitting}>
                <SelectTrigger id="industry" className="auth-input">
                  <SelectValue placeholder="Select industry" />
                </SelectTrigger>
                <SelectContent>
                  {INDUSTRIES.map((i) => (
                    <SelectItem key={i} value={i}>{i}</SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>

            <div className="space-y-2">
              <Label htmlFor="company_size" className="auth-field-label">Company size</Label>
              <Select value={companySize} onValueChange={setCompanySize} disabled={isSubmitting}>
                <SelectTrigger id="company_size" className="auth-input">
                  <SelectValue placeholder="Select size" />
                </SelectTrigger>
                <SelectContent>
                  {COMPANY_SIZES.map((s) => (
                    <SelectItem key={s} value={s}>{s}</SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>

            <div className="space-y-2">
              <Label htmlFor="email" className="auth-field-label">Work email</Label>
              <Input
                id="email"
                type="email"
                autoComplete="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="you@company.com"
                className="auth-input"
                disabled={isSubmitting}
              />
            </div>

            <div className="space-y-2">
              <Label htmlFor="password" className="auth-field-label">Password</Label>
              <div className="relative">
                <Input
                  id="password"
                  type={showPassword ? 'text' : 'password'}
                  autoComplete="new-password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Min. 8 characters"
                  disabled={isSubmitting}
                  className="auth-input pr-12"
                />
                <Button
                  type="button"
                  variant="ghost"
                  size="icon"
                  onClick={() => setShowPassword((v) => !v)}
                  className="absolute right-3 top-1/2 -translate-y-1/2 text-muted-foreground hover:text-foreground hover:bg-transparent h-auto w-auto p-0 cursor-pointer [&_svg]:size-auto"
                  tabIndex={-1}
                  aria-label={showPassword ? 'Hide password' : 'Show password'}
                >
                  {showPassword ? <EyeOff size={16} /> : <Eye size={16} />}
                </Button>
              </div>
            </div>

            <Button
              type="submit"
              disabled={isSubmitting}
              className="auth-btn-primary w-full flex items-center justify-center mt-2"
            >
              {isSubmitting ? 'Creating account…' : 'Create account'}
            </Button>

            <p className="text-center text-[13px] text-auth-body">
              Already have an account?{' '}
              <Link href="/employer/auth/login" className="font-bold hover:underline text-primary">
                Login
              </Link>
            </p>
          </form>
        </div>

        <AuthPortalSwitch
          prompt="Looking for a job?"
          href="/auth/signup"
          label="Go to candidate side"
        />
      </div>
    </AuthPageShell>
  );
}
