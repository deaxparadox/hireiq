import React, { useState } from 'react';
import { useAuth } from '@/hooks/useAuth';
import { debugError } from '@/lib/debugLog';
import { X, ChevronLeft, Mail, ShieldCheck, Sparkles } from 'lucide-react';

interface ForgotPasswordModalProps {
  isOpen: boolean;
  onClose: () => void;
  onBackToLogin?: () => void;
}

export default function ForgotPasswordModal({ isOpen, onClose, onBackToLogin }: ForgotPasswordModalProps) {
  const [email, setEmail] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [isSent, setIsSent] = useState(false);
  const { resetPassword, error, clearError } = useAuth();

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!email) return;

    setIsSubmitting(true);
    clearError();

    try {
      const { error: resetErr } = await resetPassword(email);
      if (!resetErr) {
        setIsSent(true);
      }
    } catch (err) {
      debugError('Forgot password error:', err);
    } finally {
      setIsSubmitting(false);
    }
  };

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-[300] flex items-center justify-center p-4 transition-all" role="dialog" aria-modal="true">
      {/* Backdrop with premium blur */}
      <div
        className="absolute inset-0 bg-[#0c0c0c]/60 backdrop-blur-[8px] animate-in fade-in duration-300"
        onClick={onClose}
        aria-hidden
      />

      <div className="relative z-10 w-full max-w-[420px] transform transition-all animate-modalFadeIn">
        <div className="bg-white rounded-[24px] shadow-[0_20px_50px_rgba(0,0,0,0.15)] border border-gray-100 overflow-hidden">
          <div className="p-8">
            {onBackToLogin && !isSent && (
              <button
                type="button"
                onClick={onBackToLogin}
                className="flex items-center cursor-pointer gap-1.5 text-gray-400 hover:text-gray-900 transition-colors text-sm font-semibold group mb-6"
              >
                <ChevronLeft className="w-4 h-4  transition-transform group-hover:-translate-x-0.5" />
                <span>Back to sign in</span>
              </button>
            )}

            <div className="mb-8 flex items-start justify-between">
              <div>
                <h2 className="text-2xl font-bold text-gray-900 mb-2 tracking-tight" style={{ fontFamily: 'var(--font-family-serif)' }}>
                  {isSent ? 'Check your inbox' : 'Reset password'}
                </h2>
                <p className="text-[15px] text-gray-500 leading-relaxed font-medium">
                  {isSent
                    ? `We've sent a secure reset link to ${email}. Please check your spam folder too.`
                    : 'Enter your email address and we\'ll send you a secure link to reset your password.'}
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
              <div className="mb-6 p-4 rounded-xl bg-red-50 border border-red-100 text-red-600 text-sm font-medium animate-in slide-in-from-top-2">
                {error}
              </div>
            )}

            {!isSent ? (
              <form onSubmit={handleSubmit} className="space-y-5">
                <div className="space-y-2">
                  <label htmlFor="reset-email" className="block text-sm font-bold text-gray-700 uppercase tracking-wider ml-1">
                    Email address
                  </label>
                  <div className="relative group">
                    <Mail className="absolute left-4 top-1/2 -translate-y-1/2 w-5 h-5 text-gray-400 transition-colors group-focus-within:text-[var(--color-accent)]" />
                    <input
                      id="reset-email"
                      type="email"
                      autoComplete="email"
                      value={email}
                      onChange={(e) => setEmail(e.target.value)}
                      placeholder="name@company.com"
                      className="w-full pl-12 pr-4 py-3.5 bg-gray-50/50 border border-gray-200 rounded-xl focus:ring-2 focus:ring-[var(--color-accent)]/20 focus:border-[var(--color-accent)] transition-all text-gray-900 font-medium placeholder:text-gray-400"
                      required
                      autoFocus
                    />
                  </div>
                </div>

                <button
                  type="submit"
                  disabled={!email || isSubmitting}
                  className="w-full py-4 bg-gray-900 hover:bg-black text-white rounded-xl font-bold text-[15px] shadow-lg shadow-gray-200 hover:shadow-xl hover:-translate-y-0.5 transition-all disabled:opacity-50 disabled:translate-y-0 disabled:shadow-none flex items-center justify-center gap-2 group"
                >
                  {isSubmitting ? (
                    <div className="w-5 h-5 border-2 border-white/30 border-t-white rounded-full animate-spin" />
                  ) : (
                    <>
                      <span>Send reset link</span>
                      <Sparkles className="w-4 h-4 opacity-0 group-hover:opacity-100 transition-opacity" />
                    </>
                  )}
                </button>
              </form>
            ) : (
              <div className="space-y-4">
                <button
                  type="button"
                  onClick={onClose}
                  className="w-full py-4 bg-gray-900 hover:bg-black text-white rounded-xl font-bold text-[15px] transition-all shadow-md"
                >
                  Return to app
                </button>
                <div className="text-center pt-2">
                  <span className="text-sm text-gray-400 font-medium">Didn't get the email? </span>
                  <button
                    onClick={() => { setIsSent(false); clearError(); }}
                    className="text-sm font-bold text-[var(--color-accent)] hover:underline underline-offset-4 decoration-2"
                  >
                    Try another address
                  </button>
                </div>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
