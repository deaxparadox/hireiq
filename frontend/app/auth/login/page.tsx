'use client';

import React, { useState, useEffect, Suspense } from 'react';
import { useRouter, useSearchParams } from 'next/navigation';
import Link from 'next/link';
// next/image is used elsewhere on the page (Akira avatar), keep import.
import Image from 'next/image';
import { useAuth } from '@/hooks/useAuth';
import { apiClient } from '@/lib/apiClient';
import { debugError, debugLog } from '@/lib/debugLog';
import { Eye, EyeOff } from 'lucide-react';
import { Spinner } from '@/components/ui/ios-spinner';
import ForgotPasswordModal from '@/components/auth/ForgotPasswordModal';

function LoginContent() {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [isForgotPasswordOpen, setIsForgotPasswordOpen] = useState(false);
  const { signIn, user, error, clearError } = useAuth();
  const router = useRouter();
  const searchParams = useSearchParams();
  const returnUrl = searchParams?.get('returnUrl') ?? '';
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
      const data: any = await apiClient('/user/profile-completeness');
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
  useEffect(() => {
    if (user) {
      void routeAfterLogin();
    }
  }, [user]); // eslint-disable-line react-hooks/exhaustive-deps

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!email || !password) return;

    setIsSubmitting(true);
    clearError();

    try {
      const { error: loginErr } = await signIn(email, password);
      if (!loginErr) {
        await routeAfterLogin();
      }
    } catch (err) {
      debugError('Login error:', err);
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen w-full flex flex-col" style={{ backgroundColor: '#FAFAFA' }}>
      <header
        className="sticky top-0 z-50 flex items-center justify-between"
        style={{
          height: 'var(--landing-header-height)',
          borderColor: 'var(--landing-border)',
          paddingLeft: 'var(--landing-pad)',
          paddingRight: 'var(--landing-pad)',
        }}
      >
        <Link href="/" className="no-underline inline-flex items-center pt-4" aria-label="Trajectry">
          {/* Use plain img here to avoid prerender preload edge-cases on auth pages */}
          <img
            src="/newlogo.png"
            alt="Trajectry"
            width={140}
            height={48}
            className="h-36 w-auto cursor-pointer"
          />
        </Link>
        <div className="w-10" aria-hidden />
      </header>
      
      <main className="w-full flex-1 flex flex-col items-center justify-center p-4">
        <div className="w-full max-w-[500px] flex flex-col items-center animate-in fade-in slide-in-from-bottom-4 duration-700">
        
        {/* Title and Subheading */}
        <div className="text-center mb-10">
          <div className="flex justify-center mb-4">
             <div className="w-16 h-16 rounded-full overflow-hidden border-2 border-white shadow-sm bg-white">
                <Image 
                  src="/akira.png" 
                  alt="Akira" 
                  width={64} 
                  height={64}
                  className="object-cover"
                />
             </div>
          </div>
          <h1 className="text-[32px] font-bold text-[#1a1a1a] mb-3 tracking-tight">
            Welcome back
          </h1>
          <p className="text-[15px] text-[#444444] font-medium max-w-[400px] mx-auto leading-relaxed px-4">
            Sign in to view your latest matches and continue your conversations with Trajectry.
          </p>
        </div>

        {/* Login Card */}
        <div className="w-full bg-white rounded-[32px] p-6 md:p-10 shadow-[0_8px_40px_rgba(0,0,0,0.08)] border border-[#f0f0f0]">
          
          {isEmailConfirmed && (
            <div className="mb-6 p-4 rounded-xl bg-emerald-50 border border-emerald-100 text-emerald-700 text-sm font-semibold text-center">
              Email confirmed! Please sign in to continue.
            </div>
          )}

          {error && (
            <div className="mb-6 p-4 rounded-xl bg-red-50 border border-red-100 text-red-600 text-sm font-semibold text-center">
              {error}
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4">
            <div className="space-y-4">
              {/* Email */}
              <div className="relative group">
                <label htmlFor="login-email" className="sr-only">Email address</label>
                <input
                  id="login-email"
                  type="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="Email address"
                  className="w-full px-5 py-3.5 bg-white border border-[#E5E5E5] rounded-xl focus:ring-2 focus:ring-[#0A66C2]/20 focus:border-[#0A66C2] transition-all text-[15px] font-medium placeholder:text-gray-400"
                  required
                />
              </div>

              {/* Password */}
              <div className="relative group">
                <label htmlFor="login-password" className="sr-only">Password</label>
                <input
                  id="login-password"
                  type={showPassword ? "text" : "password"}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Password"
                  className="w-full px-5 py-3.5 bg-white border border-[#E5E5E5] rounded-xl focus:ring-2 focus:ring-[#2589C9]/20 focus:border-[#2589C9] transition-all text-[15px] font-medium placeholder:text-gray-400"
                  required
                />
                <button
                  type="button"
                  onClick={() => setShowPassword(!showPassword)}
                  className="absolute right-4 top-1/2 -translate-y-1/2 text-gray-400 hover:text-gray-600 p-2 cursor-pointer transition-colors"
                >
                  {showPassword ? <EyeOff size={18} /> : <Eye size={18} />}
                </button>
              </div>

              {/* Forgot Password Link */}
              <div className="flex justify-end pr-1">
                <button
                  type="button"
                  onClick={() => setIsForgotPasswordOpen(true)}
                  className="text-[13px] font-bold text-[#2589C9] hover:underline underline-offset-4"
                >
                  Forgot password?
                </button>
              </div>
            </div>

            <button
              type="submit"
              disabled={isSubmitting || !email || !password}
              className="w-full py-4 bg-[#2589C9] hover:bg-[#063E5F] text-white rounded-xl font-bold text-[16px] transition-all shadow-sm active:scale-[0.98] disabled:opacity-50 flex items-center justify-center gap-2 mt-2"
            >
              {isSubmitting ? <Spinner size="sm" /> : "Sign in"}
            </button>
          </form>

          <div className="mt-8 pt-8 border-t border-[#f0f0f0] text-center">
             <p className="text-[14px] text-[#444444]">
               Don't have an account?{' '}
               <Link href="/auth/signup" className="text-[#2589C9] font-bold hover:underline">
                 Create profile
               </Link>
             </p>
          </div>
        </div>

        {/* Footer */}
        <div className="mt-8 text-center">
           <p className="text-[12px] text-gray-400">
             By continuing, you agree to our <Link href="/privacy" className="underline hover:text-gray-600">Privacy Policy</Link>
           </p>
        </div>
        </div>
      </main>

      {/* Forgot Password Modal */}
      <ForgotPasswordModal
        isOpen={isForgotPasswordOpen}
        onClose={() => setIsForgotPasswordOpen(false)}
        onBackToLogin={() => setIsForgotPasswordOpen(false)}
      />
    </div>
  );
}

export default function LoginPage() {
  return (
    <Suspense fallback={<div className="min-h-screen bg-[#FAFAFA] flex items-center justify-center"><Spinner /></div>}>
      <LoginContent />
    </Suspense>
  );
}
