'use client';

import React, { useState } from 'react';
import Link from 'next/link';
import Image from 'next/image';
import { useRouter } from 'next/navigation';
import { Eye, EyeOff } from 'lucide-react';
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
      const data = await apiClient<{ access_token: string; user_id: string; org_id: string }>(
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

      if (data.access_token) {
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

  if (done) {
    return (
      <div className="min-h-screen bg-auth-bg flex items-center justify-center p-4">
        <div className="w-full max-w-sm flex flex-col items-center gap-4 text-center">
          <Image src="/Trajectry1.png" alt="Trajectry" width={120} height={40} className="h-10 w-auto" />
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
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-auth-bg flex items-center justify-center p-4">
      <div className="w-full max-w-sm flex flex-col gap-6">
        <div className="flex flex-col items-center gap-3">
          <Image src="/Trajectry1.png" alt="Trajectry" width={120} height={40} className="h-10 w-auto" />
          <p className="text-auth-muted text-sm">Employer portal</p>
        </div>

        <div className="bg-card rounded-2xl border border-border p-6 shadow-sm flex flex-col gap-4">
          <h1 className="text-auth-heading text-lg font-semibold text-center">Create employer account</h1>

          {formError && (
            <p className="text-sm text-destructive text-center">{formError}</p>
          )}

          <form onSubmit={handleSubmit} className="flex flex-col gap-4" noValidate>
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="org_name">Company name</Label>
              <Input
                id="org_name"
                value={orgName}
                onChange={(e) => setOrgName(e.target.value)}
                placeholder="Acme Inc."
                disabled={isSubmitting}
              />
            </div>

            <div className="flex flex-col gap-1.5">
              <Label htmlFor="industry">Industry</Label>
              <Select value={industry} onValueChange={setIndustry} disabled={isSubmitting}>
                <SelectTrigger id="industry">
                  <SelectValue placeholder="Select industry" />
                </SelectTrigger>
                <SelectContent>
                  {INDUSTRIES.map((i) => (
                    <SelectItem key={i} value={i}>{i}</SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>

            <div className="flex flex-col gap-1.5">
              <Label htmlFor="company_size">Company size</Label>
              <Select value={companySize} onValueChange={setCompanySize} disabled={isSubmitting}>
                <SelectTrigger id="company_size">
                  <SelectValue placeholder="Select size" />
                </SelectTrigger>
                <SelectContent>
                  {COMPANY_SIZES.map((s) => (
                    <SelectItem key={s} value={s}>{s}</SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>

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
                  autoComplete="new-password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Min. 8 characters"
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
              {isSubmitting ? 'Creating account…' : 'Create account'}
            </Button>
          </form>
        </div>

        <p className="text-center text-sm text-auth-muted">
          Already have an account?{' '}
          <Link href="/employer/auth/login" className="text-primary hover:underline font-medium">
            Sign in
          </Link>
        </p>
      </div>
    </div>
  );
}
