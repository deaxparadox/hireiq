'use client';

import React, { useState, useEffect, Suspense } from 'react';
import { useRouter, useSearchParams } from 'next/navigation';
import Link from 'next/link';
import Image from 'next/image';
import { useAuth } from '@/hooks/useAuth';
import { debugError } from '@/lib/debugLog';
import { Mail, Lock, Eye, EyeOff, ShieldCheck, LockIcon, ArrowLeft } from 'lucide-react';
import { Spinner } from '@/components/ui/ios-spinner';

function LoginContent() {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);

  const { signIn, user, error, clearError } = useAuth();
  const router = useRouter();
  const searchParams = useSearchParams();
  const returnUrl = searchParams.get('returnUrl') || '/app';

  // Redirect if already authenticated
  useEffect(() => {
    if (user) {
      router.replace(returnUrl);
    }
  }, [user, returnUrl, router]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!email || !password) return;

    setIsSubmitting(true);
    clearError();

    try {
      const { error: loginErr } = await signIn(email, password);
      if (!loginErr) {
        router.replace(returnUrl);
      }
    } catch (err) {
      debugError('Login error:', err);
    } finally {
      setIsSubmitting(false);
    }
  };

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
        <div className="mb-12">
          {/* Logo or small indicator could go here if needed, but for now we'll just use spacing */}
        </div>

        {/* Login Card */}
        <div className="w-full bg-white rounded-[32px] p-8 shadow-[0_8px_40px_rgb(0,0,0,0.20)]">
          <h2 className="text-[20px] font-bold text-[#1a1a1a] mb-8 text-center uppercase tracking-[0.15em] text-[12px]" style={{ fontFamily: 'var(--font-family-system)' }}>
             Sign in
          </h2>

          {error && (
            <div className="mb-6 p-4 rounded-xl bg-red-50 border border-red-100 text-red-600 text-sm font-semibold text-center">
              {error}
            </div>
          )}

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

              {/* Password */}
              <div className="relative group">
                <input
                  type={showPassword ? "text" : "password"}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Password"
                  className="w-full px-5 py-4 bg-white border border-[#E5E5E5] rounded-xl focus:ring-2 focus:ring-[#2589C9]/20 focus:border-[#2589C9] transition-all text-[15px] font-medium placeholder:text-gray-400"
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

            <button
              type="submit"
              disabled={isSubmitting || !email || !password}
              className="w-full py-4 bg-black hover:bg-[#2589C9] text-white rounded-xl font-bold text-[16px] transition-all shadow-sm hover:shadow-md disabled:opacity-50 flex items-center justify-center gap-2 mt-2"
            >
              {isSubmitting ? <Spinner size="sm" /> : "Continue with email"}
            </button>
          </form>
        </div>

        <div className="mt-10 text-center space-y-4">
           <p className="text-[14px] text-gray-500">
             Don't have an account?{' '}
             <Link href="/auth/signup" className="text-[#2589C9] font-bold hover:underline underline-offset-4">
               Create profile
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

export default function LoginPage() {
  return (
    <Suspense fallback={<div className="min-h-screen bg-[#FFFFFF] flex items-center justify-center"><Spinner /></div>}>
      <LoginContent />
    </Suspense>
  );
}
