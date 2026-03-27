import React, { useState, useEffect } from 'react';
import { useRouter } from 'next/navigation';
import { useAuth } from '@/hooks/useAuth';
import { debugError } from '@/lib/debugLog';
import { X, Mail, Lock, LogIn, Eye, EyeOff, Sparkles } from 'lucide-react';

interface LoginModalProps {
  isOpen: boolean;
  onClose: () => void;
  returnUrl?: string;
  onSwitchToSignup?: () => void;
  onSwitchToForgotPassword?: () => void;
}

export default function LoginModal({ isOpen, onClose, returnUrl = '/app', onSwitchToSignup, onSwitchToForgotPassword }: LoginModalProps) {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);

  const { signIn, user, error, clearError } = useAuth();
  const router = useRouter();

  // Lock body scroll
  useEffect(() => {
    if (isOpen) {
      const prev = document.body.style.overflow;
      document.body.style.overflow = 'hidden';
      return () => { document.body.style.overflow = prev; };
    }
  }, [isOpen]);

  // Redirect if already authenticated
  useEffect(() => {
    if (user && isOpen) {
      onClose();
      router.replace(returnUrl);
    }
  }, [user, isOpen, returnUrl, router, onClose]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!email || !password) return;

    setIsSubmitting(true);
    clearError();

    try {
      const { error: loginErr } = await signIn(email, password);
      if (!loginErr) {
        onClose();
        router.replace(returnUrl);
      }
    } catch (err) {
      debugError('Login error:', err);
    } finally {
      setIsSubmitting(false);
    }
  };

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-[300] flex items-center justify-center p-4 transition-all" role="dialog" aria-modal="true">
      {/* Backdrop */}
      <div
        className="absolute inset-0 bg-[#0c0c0c]/60 backdrop-blur-[8px] animate-in fade-in duration-300"
        onClick={onClose}
        aria-hidden
      />

      <div className="relative z-10 w-full max-w-[440px] transform transition-all animate-modalFadeIn">
        <div className="bg-white rounded-[28px] shadow-[0_25px_60px_rgba(0,0,0,0.2)] border border-gray-100 overflow-hidden">
          <div className="p-8 sm:p-10">
            <div className="mb-8 flex items-start justify-between">
              <div>
                <h2 className="text-[28px] font-bold text-gray-900 mb-2 leading-tight tracking-tight" style={{ fontFamily: 'var(--font-family-serif)' }}>
                  Welcome back
                </h2>
                <p className="text-[16px] text-gray-500 font-medium leading-relaxed">
                  Sign in to continue your career discovery journey
                </p>
              </div>
              <button
                type="button"
                onClick={onClose}
                className="p-2 -mr-2 -mt-2 cursor-pointer rounded-full hover:bg-gray-100 text-gray-400 hover:text-gray-900 transition-all shrink-0"
                aria-label="Close"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            {error && (
              <div className="mb-6 p-4 rounded-xl bg-red-50 border border-red-100 text-red-600 text-sm font-semibold animate-in slide-in-from-top-2">
                {error}
              </div>
            )}

            <form onSubmit={handleSubmit} className="space-y-6">
              <div className="space-y-5">
                {/* Email Field */}
                <div className="space-y-2">
                  <label htmlFor="login-email" className="block text-[13px] font-bold text-gray-700 uppercase tracking-widest ml-1">
                    Email address
                  </label>
                  <div className="relative group">
                    <Mail className="absolute left-4 top-1/2 -translate-y-1/2 w-5 h-5 text-gray-400 transition-colors group-focus-within:text-[var(--color-accent)]" />
                    <input
                      id="login-email"
                      type="email"
                      autoComplete="email"
                      value={email}
                      onChange={(e) => setEmail(e.target.value)}
                      placeholder="name@company.com"
                      className="w-full pl-12 pr-4 py-4 bg-gray-50/50 border border-gray-200 rounded-2xl focus:ring-2 focus:ring-[var(--color-accent)]/20 focus:border-[var(--color-accent)] transition-all text-gray-900 font-medium placeholder:text-gray-400"
                      required
                    />
                  </div>
                </div>

                {/* Password Field */}
                <div className="space-y-2">
                  <div className="flex items-center justify-between px-1">
                    <label htmlFor="login-password" className="block text-[13px] font-bold text-gray-700 uppercase tracking-widest">
                      Password
                    </label>
                    {onSwitchToForgotPassword && (
                      <button
                        type="button"
                        onClick={onSwitchToForgotPassword}
                        className="text-[13px] cursor-pointer font-semibold text-[var(--color-text-secondary)] hover:text-[var(--color-accent)] transition-colors"
                      >
                        Forgot password?
                      </button>
                    )}
                  </div>
                  <div className="relative group">
                    <Lock className="absolute left-4 top-1/2 -translate-y-1/2 w-5 h-5 text-gray-400 transition-colors group-focus-within:text-[var(--color-accent)]" />
                    <input
                      id="login-password"
                      type={showPassword ? "text" : "password"}
                      autoComplete="current-password"
                      value={password}
                      onChange={(e) => setPassword(e.target.value)}
                      placeholder="••••••••"
                      className="w-full pl-12 pr-12 py-4 bg-gray-50/50 border border-gray-200 rounded-2xl focus:ring-2 focus:ring-[var(--color-accent)]/20 focus:border-[var(--color-accent)] transition-all text-gray-900 font-medium placeholder:text-gray-400"
                      required
                    />
                    <button
                      type="button"
                      onClick={() => setShowPassword(!showPassword)}
                      className="absolute right-4 top-1/2 -translate-y-1/2 text-gray-400 hover:text-gray-600 p-1 rounded-md transition-colors"
                    >
                      {showPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                    </button>
                  </div>
                </div>
              </div>

              <button
                type="submit"
                disabled={!email || !password || isSubmitting}
                className="w-full py-4.5 cursor-pointer bg-gray-900 hover:bg-black text-white rounded-2xl font-bold text-[16px] shadow-xl shadow-gray-200 hover:shadow-2xl hover:-translate-y-1 transition-all disabled:opacity-50 disabled:translate-y-0 disabled:shadow-none flex items-center justify-center gap-2 group mb-2"
              >
                {isSubmitting ? (
                  <div className="w-5 h-5 border-2 border-white/30 border-t-white rounded-full animate-spin" />
                ) : (
                  <>
                    <span>Sign in</span>
                  </>
                )}
              </button>
            </form>

            <div className="mt-8 pt-8 border-t border-gray-100 text-center">
              <p className="text-[15px] text-gray-500 font-medium">
                Don&apos;t have an account?{' '}
                {onSwitchToSignup ? (
                  <button type="button" onClick={onSwitchToSignup} className="font-bold cursor-pointer text-[var(--color-accent)] hover:underline underline-offset-4 decoration-2">
                    Create your profile
                  </button>
                ) : (
                  <a href={returnUrl ? `/?auth=signup&returnUrl=${encodeURIComponent(returnUrl)}` : '/?auth=signup'} className="font-bold text-[var(--color-accent)] hover:underline underline-offset-4 decoration-2">
                    Create your profile
                  </a>
                )}
              </p>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
