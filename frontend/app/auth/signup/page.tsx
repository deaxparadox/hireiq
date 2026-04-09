'use client';

import React, { useState, Suspense } from 'react';
import { useRouter, useSearchParams } from 'next/navigation';
import Link from 'next/link';
import Image from 'next/image';
import { useAuth } from '@/hooks/useAuth';
import { debugError } from '@/lib/debugLog';
import { Mail, Lock, Eye, EyeOff, ShieldCheck, LockIcon, CheckCircle2, ArrowLeft } from 'lucide-react';
import { Spinner } from '@/components/ui/ios-spinner';

function SignupContent() {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [successMessage, setSuccessMessage] = useState('');
  const [showEmailForm, setShowEmailForm] = useState(false);

  const { signUp, error, clearError } = useAuth();
  const router = useRouter();
  const searchParams = useSearchParams();
  const returnUrl = searchParams.get('returnUrl') || '/app';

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
    <div className="min-h-screen w-full flex flex-col items-center justify-center p-4 relative" style={{ backgroundColor: '#FAFAFA' }}>
      {/* Header element - Logo */}
      <div className="absolute top-8 left-1/2 -translate-x-1/2 md:left-8 md:translate-x-0">
        <Link href="/">
           <Image src="/Trajectry.png" alt="Trajectry" width={110} height={32} className="h-8 md:h-10 w-auto transition-all hover:opacity-80 active:scale-95 cursor-pointer" />
        </Link>
      </div>
      
      <main className="w-full max-w-[500px] flex flex-col items-center animate-in fade-in slide-in-from-bottom-4 duration-700 mt-16 md:mt-0">
        {/* Title and Subheading */}
        {/* Title - Only on Sign up main page (Step 2) */}
        {showEmailForm && !successMessage && (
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
          
          {/* Subheading moved inside card head - Info Step only */}
          {!showEmailForm && !successMessage && (
            <div className="text-center mb-8">
              <p className="text-[13.5px] leading-relaxed text-[#444444] font-medium max-w-[340px] mx-auto">
                Connect directly with hiring teams at exceptional companies. Fewer roles, fewer candidates. Only the best opportunities.
              </p>
            </div>
          )}
          
          {/* Confidentiality Box - Only on Info Step */}
          {!showEmailForm && !successMessage && (
            <div className="mb-8 p-4 rounded-2xl bg-[#F4FBFF] border border-[#E5F6FF] flex items-start gap-3">
              <div className="mt-0.5 p-1.5 rounded-lg bg-white shadow-sm border border-[#E5F6FF]">
                 <LockIcon size={16} className="text-[#2589C9]" />
              </div>
              <p className="text-[13px] leading-relaxed text-[#1E2C3B]">
                <span className="font-bold">100% confidential.</span> Your current employer will never know. We start the matching process by verifying your LinkedIn profile.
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
                  <div className="absolute left-4 top-8 bottom-0 w-[1px] bg-[#E5F6FF] -translate-y-8 h-8"></div>
                  <div className="w-8 h-8 rounded-full border border-[#2589C9]/30 bg-[#F4FBFF] flex items-center justify-center shrink-0 text-[#2589C9] font-bold text-[14px]">2</div>
                  <div className="pt-1">
                    <p className="text-[15px] text-[#444444] font-medium">Set your role preferences with Trajectry</p>
                  </div>
                </div>
                <div className="flex items-start gap-5 relative">
                  <div className="absolute left-4 top-8 bottom-0 w-[1px] bg-[#E5F6FF] -translate-y-8 h-8"></div>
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
                <input
                  type="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="Email address"
                  className="w-full px-5 py-3.5 bg-white border border-[#E5E5E5] rounded-xl focus:ring-2 focus:ring-[#2589C9]/20 focus:border-[#2589C9] transition-all text-[15px] font-medium"
                  required
                />
                
                <div className="relative">
                  <input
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

                <input
                  type={showPassword ? "text" : "password"}
                  value={confirmPassword}
                  onChange={(e) => setConfirmPassword(e.target.value)}
                  placeholder="Confirm password"
                  className={`w-full px-5 py-3.5 bg-white border ${!passwordsMatch ? 'border-red-300' : 'border-[#E5E5E5]'} rounded-xl transition-all text-[15px] font-medium`}
                  required
                />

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

          {successMessage && (
            <div className="text-center py-6 animate-in zoom-in-95 duration-300">
               <div className="w-16 h-16 bg-emerald-100 rounded-full flex items-center justify-center mx-auto mb-6">
                 <CheckCircle2 className="w-8 h-8 text-emerald-600" />
               </div>
               <h3 className="text-[20px] font-bold text-[#1a1a1a] mb-3">Check your email</h3>
               <p className="text-[15px] text-[#444444] leading-relaxed mb-8">
                 {successMessage}
               </p>
               <Link href="/auth/login" className="text-[#2589C9] font-bold hover:underline">
                 Return to Sign In
               </Link>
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
        <div className="mt-8 text-center">
           <p className="text-[12px] text-gray-400">
             By continuing, you agree to our <Link href="/privacy" className="underline hover:text-gray-600">Privacy Policy</Link>
           </p>
        </div>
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
