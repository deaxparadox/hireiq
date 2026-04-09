'use client';

import React, { useState, useEffect, Suspense } from 'react';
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
    <div className="min-h-screen w-full flex flex-col items-center justify-center p-4 relative" style={{ backgroundColor: '#FFFFFF' }}>
      {/* Header elements */}
      <div className="absolute top-8 left-8 flex items-center gap-3">
        <Link 
          href="/" 
          className="flex items-center justify-center w-10 h-10 rounded-full bg-gradient-to-br from-[#2589C9]/10 to-[#2589C9]/30 backdrop-blur-xl border border-[#2589C9]/20 shadow-sm hover:scale-100 cursor-pointer active:scale-95 transition-all group"
          aria-label="Go to home"
        >
          <ArrowLeft size={14} className="text-[#1a1a1a] transition-transform group-hover:-translate-x-0.5" />
        </Link>
        <Link href="/">
           <Image src="/Trajectry.png" alt="Trajectry" width={90} height={28} className="h-12 w-auto transition-all" />
        </Link>
      </div>
      
      <main className="w-full max-w-[480px] flex flex-col items-center animate-in fade-in slide-in-from-bottom-4 duration-700">
        {/* Avatar/Icon Section */}
        <div className="mb-8 relative">
           <div className="w-28 h-28 rounded-full overflow-hidden border-4 border-white shadow-sm bg-white">
              <Image 
                src="/akira.png" 
                alt="AI Assistant" 
                width={112} 
                height={112}
                className="object-cover"
              />
           </div>
        </div>

        <h1 className="text-[42px] font-bold text-[#1a1a1a] mb-2 tracking-tight" style={{ fontFamily: 'var(--font-family-serif)' }}>
          Meet Akira
        </h1>
        <p className="text-[16px] text-gray-500 mb-10 font-medium text-center">
          Land the perfect role for your future
        </p>

        {/* Signup Card */}
        <div className="w-full bg-white rounded-[32px] p-8 shadow-[0_8px_40px_rgb(0,0,0,0.20)]">
          <h2 className="text-[20px] font-bold text-[#1a1a1a] mb-8 text-center uppercase tracking-[0.15em] text-[12px]" style={{ fontFamily: 'var(--font-family-system)' }}>
             Join Trajectry
          </h2>

          {successMessage && (
            <div className="mb-6 p-4 rounded-xl bg-emerald-50 border border-emerald-100 text-emerald-700 text-sm font-semibold flex items-start gap-3">
              <CheckCircle2 className="w-5 h-5 shrink-0 mt-0.5" />
              <span>{successMessage}</span>
            </div>
          )}

          {error && (
            <div className="mb-6 p-4 rounded-xl bg-red-50 border border-red-100 text-red-600 text-sm font-semibold text-center">
              {error}
            </div>
          )}

          {!successMessage && (
            <form onSubmit={handleSubmit} className="space-y-6">
              <div className="space-y-4">
                {/* Email */}
                <div className="relative group">
                  <input
                    type="email"
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    placeholder="Email address"
                    className="w-full px-5 py-4 bg-white border border-[#E5E5E5] rounded-xl focus:ring-2 focus:ring-[#2589C9]/20 focus:border-[#2589C9] transition-all text-[15px] font-medium placeholder:text-gray-400"
                    required
                  />
                </div>

                {/* Password Fields Row */}
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                   <div className="relative group">
                      <input
                        type={showPassword ? "text" : "password"}
                        value={password}
                        onChange={(e) => setPassword(e.target.value)}
                        placeholder="Password"
                        className="w-full px-5 py-4 bg-white border border-[#E5E5E5] rounded-xl focus:ring-2 focus:ring-[#2589C9]/20 focus:border-[#2589C9] transition-all text-[15px] font-medium placeholder:text-gray-400"
                        required
                        minLength={6}
                      />
                   </div>
                   <div className="relative group">
                      <input
                        type={showPassword ? "text" : "password"}
                        value={confirmPassword}
                        onChange={(e) => setConfirmPassword(e.target.value)}
                        placeholder="Confirm"
                        className={`w-full px-5 py-4 bg-white border ${!passwordsMatch ? 'border-red-300 focus:ring-red-100 focus:border-red-400' : 'border-[#E5E5E5] focus:ring-[#2589C9]/20 focus:border-[#2589C9]'} rounded-xl transition-all text-[15px] font-medium placeholder:text-gray-400`}
                        required
                      />
                      <button
                        type="button"
                        onClick={() => setShowPassword(!showPassword)}
                        className="absolute right-4 top-1/2 -translate-y-1/2 text-gray-400 hover:text-gray-600 p-2"
                      >
                        {showPassword ? <EyeOff size={18} /> : <Eye size={18} />}
                      </button>
                   </div>
                </div>
              </div>

              <button
                type="submit"
                disabled={!canSubmit}
                className="w-full py-4 bg-black hover:bg-[#2589C9] text-white rounded-xl font-bold text-[16px] transition-all shadow-sm hover:shadow-md disabled:opacity-50 flex items-center justify-center gap-2 mt-2"
              >
                {isSubmitting ? <Spinner size="sm" /> : "Continue with email"}
              </button>
            </form>
          )}
        </div>

        <div className="mt-10 text-center space-y-4">
           <p className="text-[14px] text-gray-500">
             Already have an account?{' '}
             <Link href="/auth/login" className="text-[#2589C9] font-bold hover:underline underline-offset-4">
               Sign in
             </Link>
           </p>
           
           <div className="flex items-center justify-center gap-4 text-[12px] text-gray-400">
             <Link href="/terms" className="hover:text-gray-600">Terms</Link>
             <span>and</span>
             <Link href="/privacy" className="hover:text-gray-600">Privacy Policy</Link>
           </div>
        </div>
      </main>
    </div>
  );
}

export default function SignupPage() {
  return (
    <Suspense fallback={<div className="min-h-screen bg-[#FFFFFF] flex items-center justify-center"><Spinner /></div>}>
      <SignupContent />
    </Suspense>
  );
}
