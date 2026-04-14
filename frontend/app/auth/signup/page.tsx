'use client';

import React, { useState, Suspense } from 'react';
import Link from 'next/link';
import Image from 'next/image';
import { useAuth } from '@/hooks/useAuth';
import { debugError } from '@/lib/debugLog';
import { Eye, EyeOff, LockIcon, CheckCircle2 } from 'lucide-react';
import { Spinner } from '@/components/ui/ios-spinner';

function SignupSuccessIllustration() {
  return (
    <svg viewBox="0 0 400 300" className="w-full h-auto">
      <defs>
        <linearGradient id="blob" x1="0" x2="1" y1="0" y2="1">
          <stop offset="0%" stopColor="#F7D08A" />
          <stop offset="100%" stopColor="#F5B76B" />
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
        <rect x="0" y="20" width="160" height="100" rx="14" fill="#ffffff" />

        {/* Flap */}
        <path d="M10 40 L80 85 L150 40" />
        <path d="M10 120 L60 80" opacity="0.7" />
        <path d="M150 120 L100 80" opacity="0.7" />

        {/* Check badge */}
        <g transform="translate(110 -5)">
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
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [successMessage, setSuccessMessage] = useState('');
  const [showEmailForm, setShowEmailForm] = useState(false);

  const { signUp, error, clearError } = useAuth();

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!email || !password || !confirmPassword) return;
    if (password !== confirmPassword) return;

    setIsSubmitting(true);
    clearError();
    setSuccessMessage('');

    try {
      const { error: signUpErr } = await signUp(email, password);
      if (!signUpErr) {
        setSuccessMessage('Welcome! Please check your email for a verification link to activate your account.');
      }
    } catch (err) {
      debugError('Signup error:', err);
    } finally {
      setIsSubmitting(false);
    }
  };

  const passwordsMatch = !confirmPassword || password === confirmPassword;
  const canSubmit = email && password && confirmPassword && passwordsMatch && !isSubmitting;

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
        {successMessage ? (
          <div className="w-full max-w-5xl mx-auto animate-in fade-in slide-in-from-bottom-4 duration-700">
            <div className="w-full rounded-[32px] p-6 md:p-12">
              <div className="grid grid-cols-1 md:grid-cols-2 gap-10 md:gap-14 items-center">
                <div className="text-left">
                  <h1 className="text-[34px] md:text-[44px] font-extrabold text-[#0f172a] tracking-tight leading-[1.05]">
                    Thank You For <br />
                    Signing Up!
                  </h1>
                  <p className="mt-4 text-[15px] md:text-[16px] text-[#334155] leading-relaxed">
                    Check the confirmation email at{' '}
                    <span className="font-semibold text-[#0f172a]">{email || 'your inbox'}</span>
                  </p>

                  <div className="mt-7">
                    <p className="text-[12px] font-semibold text-[#64748b]">
                      Note: If you do not receive the email in few minutes:
                    </p>
                    <ul className="mt-4 space-y-2.5 text-[13px] text-[#334155]">
                      <li className="flex gap-2.5">
                        <span className="mt-[7px] h-1.5 w-1.5 rounded-full bg-[#94a3b8]" aria-hidden />
                        <span>check spam folder</span>
                      </li>
                      <li className="flex gap-2.5">
                        <span className="mt-[7px] h-1.5 w-1.5 rounded-full bg-[#94a3b8]" aria-hidden />
                        <span>verify if you typed your email correctly</span>
                      </li>
                      <li className="flex gap-2.5">
                        <span className="mt-[7px] h-1.5 w-1.5 rounded-full bg-[#94a3b8]" aria-hidden />
                        <span>
                          if you can&apos;t resolve the issue, please contact{' '}
                          <a href="mailto:support@trajectry.com" className="text-[#2589C9] font-semibold hover:underline">
                            support@trajectry.com
                          </a>
                          .
                        </span>
                      </li>
                    </ul>
                  </div>

                  <div className="mt-8 flex items-center gap-4">
                    <Link
                      href="/auth/login"
                      className="inline-flex items-center justify-center px-6 py-3 rounded-xl bg-[#2589C9] hover:bg-[#063E5F] text-white font-bold text-[14px] transition-all shadow-sm active:scale-[0.98]"
                    >
                      Go to sign in
                    </Link>
                    <div className="flex items-center gap-2 text-[12px] text-[#64748b]">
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
          <div className="w-full max-w-[500px] flex flex-col items-center animate-in fade-in slide-in-from-bottom-4 duration-700">
        {/* Title and Subheading */}
        {/* Title - Akira Intro (Step 1 and Step 2) */}
        {!successMessage && (
          <div className="text-center mb-5">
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
            <h1 className="text-[32px] md:text-[38px] font-bold text-[#1a1a1a] tracking-tight leading-tight">
              Meet Akira
            </h1>
          </div>
        )}

        {/* Signup Card */}
        <div className={`w-full bg-white rounded-[32px] p-6 md:p-10 shadow-[0_8px_40px_rgba(0,0,0,0.08)] border border-[#f0f0f0] ${showEmailForm ? 'mt-8' : ''}`}>
          
          
          {/* Confidentiality Box - Only on Info Step */}
          {!showEmailForm && !successMessage && (
            <div className="mb-8 p-4 rounded-2xl bg-[#F4FBFF] border border-[#E5F6FF] flex items-start gap-3">
              <div className="mt-0.5 p-1.5 rounded-lg bg-white shadow-sm border border-[#E5F6FF]">
                 <LockIcon size={16} className="text-[#2589C9]" />
              </div>
              <p className="text-[13px] leading-relaxed text-[#1E2C3B]">
                <span className="font-bold">100% confidential.</span> Find companies, roles with the best odds and connect directly with hiring teams
              </p>
            </div>
          )}

          {!showEmailForm && !successMessage && (
            <>
              {/* Steps */}
              <div className="space-y-6 mb-10 pl-2">
                <div className="flex items-start gap-5">
                  <div className="w-8 h-8 rounded-full border border-[#2589C9]/30 bg-[#F4FBFF] flex items-center justify-center shrink-0 text-[#2589C9] font-bold text-[14px]">1</div>
                  <div className="pt-1">
                    <p className="text-[15px] text-[#444444] font-medium">Sign up securely with your email</p>
                  </div>
                </div>
                <div className="flex items-start gap-5 relative">
                  <div className="w-8 h-8 rounded-full border border-[#2589C9]/30 bg-[#F4FBFF] flex items-center justify-center shrink-0 text-[#2589C9] font-bold text-[14px]">2</div>
                  <div className="pt-1">
                    <p className="text-[15px] text-[#444444] font-medium">Set your role preferences with Trajectry</p>
                  </div>
                </div>
                <div className="flex items-start gap-5 relative">
                  <div className="w-8 h-8 rounded-full border border-[#2589C9]/30 bg-[#F4FBFF] flex items-center justify-center shrink-0 text-[#2589C9] font-bold text-[14px]">3</div>
                  <div className="pt-1">
                    <p className="text-[15px] text-[#444444] font-medium">Review your opportunities and apply</p>
                  </div>
                </div>
              </div>

              <button
                onClick={() => setShowEmailForm(true)}
                className="w-full py-4 bg-[#2589C9] hover:bg-[#063E5F] text-white rounded-xl font-bold text-[16px] transition-all shadow-sm hover:shadow-md flex items-center justify-center gap-3 active:scale-[0.98] cursor-pointer"
              >
                Sign up
              </button>
            </>
          )}

          {showEmailForm && !successMessage && (
            <div className="animate-in fade-in duration-300">           
               <h2 className="text-[18px] font-bold text-[#1a1a1a] mb-6">Create your account</h2>

               {error && (
                <div className="mb-6 p-4 rounded-xl bg-red-50 border border-red-100 text-red-600 text-sm font-semibold">
                  {error}
                </div>
              )}

              <form onSubmit={handleSubmit} className="space-y-4">
                <div className="space-y-2">
                  <label htmlFor="signup-email" className="sr-only">Email address</label>
                  <input
                    id="signup-email"
                    type="email"
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    placeholder="Email address"
                    className="w-full px-5 py-3.5 bg-white border border-[#E5E5E5] rounded-xl focus:ring-2 focus:ring-[#2589C9]/20 focus:border-[#2589C9] transition-all text-[15px] font-medium"
                    required
                  />
                </div>
                
                <div className="relative">
                  <label htmlFor="signup-password" className="sr-only">Create password</label>
                  <input
                    id="signup-password"
                    type={showPassword ? "text" : "password"}
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    placeholder="Create password"
                    className="w-full px-5 py-3.5 bg-white border border-[#E5E5E5] rounded-xl focus:ring-2 focus:ring-[#2589C9]/20 focus:border-[#2589C9] transition-all text-[15px] font-medium"
                    required
                    minLength={6}
                  />
                  <button
                    type="button"
                    onClick={() => setShowPassword(!showPassword)}
                    className="absolute right-4 top-1/2 -translate-y-1/2 text-gray-400 p-2 cursor-pointer hover:text-gray-600 transition-colors"
                  >
                    {showPassword ? <EyeOff size={18} /> : <Eye size={18} />}
                  </button>
                </div>

                <div className="space-y-2">
                  <label htmlFor="signup-confirm-password" className="sr-only">Confirm password</label>
                  <input
                    id="signup-confirm-password"
                    type={showPassword ? "text" : "password"}
                    value={confirmPassword}
                    onChange={(e) => setConfirmPassword(e.target.value)}
                    placeholder="Confirm password"
                    className={`w-full px-5 py-3.5 bg-white border ${!passwordsMatch ? 'border-red-300' : 'border-[#E5E5E5]'} rounded-xl transition-all text-[15px] font-medium`}
                    required
                  />
                </div>

                <button
                  type="submit"
                  disabled={!canSubmit}
                  className="w-full py-4 bg-[#2589C9] hover:bg-[#063E5F] text-white rounded-xl font-bold text-[16px] transition-all shadow-sm disabled:opacity-50 mt-2"
                >
                  {isSubmitting ? <Spinner size="sm" /> : "Continue"}
                </button>
              </form>
            </div>
          )}

          <div className="mt-8 pt-8 border-t border-[#f0f0f0] text-center">
             <p className="text-[14px] text-[#444444]">
               Already have an account?{' '}
               <Link href="/auth/login" className="text-[#2589C9] font-bold hover:underline">
                 Log In
               </Link>
             </p>
          </div>
        </div>

        {/* Footer */}
        <div className="mt-8 text-center px-4">
           <p className="text-[12px] text-gray-400 leading-relaxed">
             By continuing, you agree to our <Link href="/terms" className="underline hover:text-gray-600">Terms of Service</Link> and <Link href="/privacy" className="underline hover:text-gray-600">Privacy Policy</Link>
           </p>
        </div>
        </div>
        )}
      </main>
    </div>
  );
}

export default function SignupPage() {
  return (
    <Suspense fallback={<div className="min-h-screen bg-[#FAFAFA] flex items-center justify-center"><Spinner /></div>}>
      <SignupContent />
    </Suspense>
  );
}
