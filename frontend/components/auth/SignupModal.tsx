import React, { useState, useEffect } from 'react';
import { useAuth } from '@/hooks/useAuth';
import { debugError } from '@/lib/debugLog';
import { X, Mail, Lock, UserPlus, Eye, EyeOff, CheckCircle2, Sparkles } from 'lucide-react';
import { Spinner } from '../ui/ios-spinner';

interface SignupModalProps {
  isOpen: boolean;
  onClose: () => void;
  returnUrl?: string;
  onSwitchToLogin?: () => void;
}

export default function SignupModal({ isOpen, onClose, returnUrl = '/app', onSwitchToLogin }: SignupModalProps) {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [successMessage, setSuccessMessage] = useState('');

  const { signUp, error, clearError } = useAuth();

  // Lock body scroll
  useEffect(() => {
    if (isOpen) {
      const prev = document.body.style.overflow;
      document.body.style.overflow = 'hidden';
      return () => { document.body.style.overflow = prev; };
    }
  }, [isOpen]);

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

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-[300] flex items-center justify-center p-4 transition-all" role="dialog" aria-modal="true">
      {/* Backdrop */}
      <div
        className="absolute inset-0 bg-[#0c0c0c]/60 backdrop-blur-[8px] animate-in fade-in duration-300"
        onClick={onClose}
        aria-hidden
      />

      <div className="relative z-10 w-full max-w-[460px] transform transition-all animate-modalFadeIn">
        <div className="bg-white rounded-[28px] shadow-[0_25px_60px_rgba(0,0,0,0.2)] border border-gray-100 overflow-hidden">
          <div className="p-4 sm:p-6">
            <div className="mb-8 flex items-start justify-between">
              <div>
                <h2 className="text-[28px] font-bold text-gray-900 mb-2 leading-tight tracking-tight" style={{ fontFamily: 'var(--font-family-serif)' }}>
                  Get started
                </h2>
                <p className="text-[16px] text-gray-500 font-medium leading-relaxed">
                  Create your profile and start discovering opportunities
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

            {successMessage && (
              <div className="mb-6 p-4 rounded-xl bg-emerald-50 border border-emerald-100 text-emerald-700 text-sm font-semibold animate-in zoom-in-95 flex items-start gap-3">
                <CheckCircle2 className="w-5 h-5 shrink-0 mt-0.5" />
                <span>{successMessage}</span>
              </div>
            )}

            {error && (
              <div className="mb-6 p-4 rounded-xl bg-red-50 border border-red-100 text-red-600 text-sm font-semibold animate-in slide-in-from-top-2">
                {error}
              </div>
            )}

            {!successMessage && (
              <form onSubmit={handleSubmit} className="space-y-5">
                {/* Email Field */}
                <div className="space-y-2">
                  <label htmlFor="signup-email" className="block text-[13px] font-bold text-gray-700 uppercase tracking-widest ml-1">
                    Email address
                  </label>
                  <div className="relative group">
                    <Mail className="absolute left-4 top-1/2 -translate-y-1/2 w-5 h-5 text-gray-400 transition-colors group-focus-within:text-[var(--color-accent)]" />
                    <input
                      id="signup-email"
                      type="email"
                      autoComplete="email"
                      value={email}
                      onChange={(e) => setEmail(e.target.value)}
                      placeholder="name@company.com"
                      className="w-full pl-12 pr-4 py-3.5 bg-gray-50/50 border border-gray-200 rounded-2xl focus:ring-2 focus:ring-[var(--color-accent)]/20 focus:border-[var(--color-accent)] transition-all text-gray-900 font-medium placeholder:text-gray-400"
                      required
                    />
                  </div>
                </div>

                {/* Password Fields Row */}
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                  <div className="space-y-2">
                    <label htmlFor="signup-password" className="block text-[13px] font-bold text-gray-700 uppercase tracking-widest ml-1">
                      Password
                    </label>
                    <div className="relative group">
                      <Lock className="absolute left-4 top-1/2 -translate-y-1/2 w-4 h-4 text-gray-400" />
                      <input
                        id="signup-password"
                        type={showPassword ? "text" : "password"}
                        autoComplete="new-password"
                        value={password}
                        onChange={(e) => setPassword(e.target.value)}
                        placeholder="••••••••"
                        className="w-full pl-10 pr-10 py-3.5 bg-gray-50/50 border border-gray-200 rounded-2xl focus:ring-2 focus:ring-[var(--color-accent)]/20 focus:border-[var(--color-accent)] transition-all text-sm font-medium"
                        required
                        minLength={6}
                      />
                    </div>
                  </div>
                  <div className="space-y-2">
                    <label htmlFor="signup-confirmPassword" className="block text-[13px] font-bold text-gray-700 uppercase tracking-widest ml-1">
                      Confirm
                    </label>
                    <div className="relative group">
                      <Lock className="absolute left-4 top-1/2 -translate-y-1/2 w-4 h-4 text-gray-400" />
                      <input
                        id="signup-confirmPassword"
                        type={showPassword ? "text" : "password"}
                        autoComplete="new-password"
                        value={confirmPassword}
                        onChange={(e) => setConfirmPassword(e.target.value)}
                        placeholder="••••••••"
                        className={`w-full pl-10 pr-4 py-3.5 bg-gray-50/50 border ${!passwordsMatch ? 'border-red-300 focus:ring-red-100 focus:border-red-400' : 'border-gray-200 focus:ring-[var(--color-accent)]/20 focus:border-[var(--color-accent)]'} rounded-2xl transition-all text-sm font-medium`}
                        required
                      />
                      <button
                        type="button"
                        onClick={() => setShowPassword(!showPassword)}
                        className="absolute right-3 top-1/2 -translate-y-1/2 text-gray-400 hover:text-gray-600 p-1 transition-colors"
                      >
                        {showPassword ? <EyeOff className="w-3.5 h-3.5" /> : <Eye className="w-3.5 h-3.5" />}
                      </button>
                    </div>
                  </div>
                </div>

                {!passwordsMatch && (
                  <p className="text-xs font-bold text-red-500 ml-1 animate-in slide-in-from-left-2">
                    Passwords do not match
                  </p>
                )}

                <button
                  type="submit"
                  disabled={!canSubmit}
                  className="w-full py-4 bg-gray-900 cursor-pointer hover:bg-black text-white rounded-2xl font-bold text-[16px] shadow-xl shadow-gray-200 hover:shadow-2xl hover:-translate-y-1 transition-all disabled:opacity-50 disabled:translate-y-0 disabled:shadow-none flex items-center justify-center gap-2 group mt-2"
                >
                  {isSubmitting ? (
                    <Spinner size="sm" className="text-white/80" />
                  ) : (
                    <>
                      <span>Join Trajectry</span>
                    </>
                  )}
                </button>

                <p className="text-[12px] text-gray-400 text-center px-4 leading-relaxed">
                  By joining, you agree to our{' '}
                  <a href="/terms" target="_blank" className="font-semibold text-gray-600 hover:text-[var(--color-accent)] underline underline-offset-2">Terms</a>
                  {' '}and{' '}
                  <a href="/privacy" target="_blank" className="font-semibold text-gray-600 hover:text-[var(--color-accent)] underline underline-offset-2">Privacy Policy</a>.
                </p>
              </form>
            )}

            <div className="mt-8 pt-8 border-t border-gray-100 text-center">
              <p className="text-[15px] text-gray-500 font-medium">
                {successMessage ? (
                  <button onClick={onSwitchToLogin} className="font-bold text-[var(--color-accent)] hover:underline underline-offset-4 decoration-2">
                    Back to sign in
                  </button>
                ) : (
                  <>
                    Already have an account?{' '}
                    {onSwitchToLogin ? (
                      <button type="button" onClick={onSwitchToLogin} className="font-bold cursor-pointer text-[var(--color-accent)] hover:underline underline-offset-4 decoration-2">
                        Sign in
                      </button>
                    ) : (
                      <a href={returnUrl ? `/?auth=login&returnUrl=${encodeURIComponent(returnUrl)}` : '/?auth=login'} className="font-bold text-[var(--color-accent)] hover:underline underline-offset-4 decoration-2">
                        Sign in
                      </a>
                    )}
                  </>
                )}
              </p>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
