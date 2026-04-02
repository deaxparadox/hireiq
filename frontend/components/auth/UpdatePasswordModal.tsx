import React, { useState } from 'react';
import { useAuth } from '@/hooks/useAuth';
import { debugError } from '@/lib/debugLog';
import { X, Lock, Eye, EyeOff, CheckCircle2, ShieldCheck } from 'lucide-react';
import { Spinner } from '../ui/ios-spinner';

interface UpdatePasswordModalProps {
  isOpen: boolean;
  onClose: () => void;
  onSuccess?: () => void;
}

export default function UpdatePasswordModal({ isOpen, onClose, onSuccess }: UpdatePasswordModalProps) {
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [isSuccess, setIsSuccess] = useState(false);
  const { updatePassword, error, clearError } = useAuth();

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!password || !confirmPassword) return;
    
    if (password !== confirmPassword) {
      clearError();
      return;
    }

    setIsSubmitting(true);
    clearError();

    try {
      const { error: updateErr } = await updatePassword(password);
      if (!updateErr) {
        setIsSuccess(true);
        if (onSuccess) {
          // Allow user to see success state for a moment before closing/redirecting
          setTimeout(() => {
            onSuccess();
          }, 1500);
        }
      }
    } catch (err) {
      debugError('Update password error:', err);
    } finally {
      setIsSubmitting(false);
    }
  };

  const validationError = password && confirmPassword && password !== confirmPassword 
    ? "Passwords don't match" 
    : null;

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-[300] flex items-center justify-center p-4 transition-all" role="dialog" aria-modal="true">
      {/* Backdrop */}
      <div 
        className="absolute inset-0 bg-[#0c0c0c]/60 backdrop-blur-[8px] animate-in fade-in duration-300" 
        onClick={isSuccess ? undefined : onClose}
        aria-hidden 
      />

      <div className="relative z-10 w-full max-w-[420px] transform transition-all animate-modalFadeIn">
        <div className="bg-white rounded-[24px] shadow-[0_20px_50px_rgba(0,0,0,0.15)] border border-gray-100 overflow-hidden">
          {/* Decorative Header Gradient */}
          <div className="h-2 w-full bg-gradient-to-r from-[var(--color-accent)] to-[#4F46E5] opacity-80" />
          
          <div className="p-8">
            {/* Action Bar */}
            {!isSuccess && (
              <div className="flex items-center justify-end mb-6">
                <button
                  type="button"
                  onClick={onClose}
                  className="p-2 rounded-full hover:bg-gray-100 text-gray-400 hover:text-gray-900 transition-all"
                  aria-label="Close"
                >
                  <X className="w-5 h-5" />
                </button>
              </div>
            )}

            {/* Hero Icon */}
            <div className="flex justify-center mb-6">
              <div className={`w-16 h-16 rounded-2xl flex items-center justify-center transition-all duration-500 ${isSuccess ? 'bg-emerald-50 text-emerald-600 scale-110' : 'bg-indigo-50 text-[var(--color-accent)]'}`}>
                {isSuccess ? (
                  <CheckCircle2 className="w-8 h-8 animate-in zoom-in-50 duration-500" />
                ) : (
                  <Lock className="w-8 h-8" />
                )}
              </div>
            </div>

            <div className="text-center mb-8">
              <h2 className="text-2xl font-bold text-gray-900 mb-2 tracking-tight" style={{ fontFamily: 'var(--font-family-serif)' }}>
                {isSuccess ? 'Password secure' : 'Secure your account'}
              </h2>
              <p className="text-[15px] text-gray-500 leading-relaxed font-medium px-2">
                {isSuccess 
                  ? 'Your password has been updated. Redirecting you to sign in...' 
                  : 'Great! Now choose a strong password that you haven\'t used before.'}
              </p>
            </div>

            {(error || validationError) && (
              <div className="mb-6 p-4 rounded-xl bg-red-50 border border-red-100 text-red-600 text-sm font-medium animate-in slide-in-from-top-2">
                {error || validationError}
              </div>
            )}

            {!isSuccess ? (
              <form onSubmit={handleSubmit} className="space-y-6">
                <div className="space-y-4">
                  <div className="space-y-2">
                    <label htmlFor="new-password" className="block text-sm font-bold text-gray-700 uppercase tracking-wider ml-1">
                      New password
                    </label>
                    <div className="relative group">
                      <Lock className="absolute left-4 top-1/2 -translate-y-1/2 w-5 h-5 text-gray-400 transition-colors group-focus-within:text-[var(--color-accent)]" />
                      <input
                        id="new-password"
                        type={showPassword ? "text" : "password"}
                        autoComplete="new-password"
                        value={password}
                        onChange={(e) => setPassword(e.target.value)}
                        placeholder="Min. 8 characters"
                        className="w-full pl-12 pr-12 py-3.5 bg-gray-50/50 border border-gray-200 rounded-xl focus:ring-2 focus:ring-[var(--color-accent)]/20 focus:border-[var(--color-accent)] transition-all text-gray-900 font-medium placeholder:text-gray-400"
                        required
                        autoFocus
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

                  <div className="space-y-2">
                    <label htmlFor="confirm-password" className="block text-sm font-bold text-gray-700 uppercase tracking-wider ml-1">
                      Verify password
                    </label>
                    <div className="relative group">
                      <Lock className="absolute left-4 top-1/2 -translate-y-1/2 w-5 h-5 text-gray-400 transition-colors group-focus-within:text-[var(--color-accent)]" />
                      <input
                        id="confirm-password"
                        type={showPassword ? "text" : "password"}
                        autoComplete="new-password"
                        value={confirmPassword}
                        onChange={(e) => setConfirmPassword(e.target.value)}
                        placeholder="Re-type your password"
                        className="w-full pl-12 pr-4 py-3.5 bg-gray-50/50 border border-gray-200 rounded-xl focus:ring-2 focus:ring-[var(--color-accent)]/20 focus:border-[var(--color-accent)] transition-all text-gray-900 font-medium placeholder:text-gray-400"
                        required
                      />
                    </div>
                  </div>
                </div>

                <button
                  type="submit"
                  disabled={!password || !confirmPassword || !!validationError || isSubmitting}
                  className="w-full py-4 bg-gray-900 hover:bg-black text-white rounded-xl font-bold text-[15px] shadow-lg shadow-gray-200 hover:shadow-xl hover:-translate-y-0.5 transition-all disabled:opacity-50 disabled:translate-y-0 disabled:shadow-none flex items-center justify-center gap-2 group"
                >
                  {isSubmitting ? (
                    <Spinner size="sm" className="text-white/80" />
                  ) : (
                    <>
                      <span>Secure account</span>
                      <ShieldCheck className="w-4 h-4 opacity-0 group-hover:opacity-100 transition-opacity" />
                    </>
                  )}
                </button>
              </form>
            ) : (
              <div className="space-y-4 pt-2">
                <button
                  type="button"
                  onClick={onClose}
                  className="w-full py-4 bg-emerald-600 hover:bg-emerald-700 text-white rounded-xl font-bold text-[15px] transition-all shadow-md flex items-center justify-center gap-2"
                >
                  <CheckCircle2 className="w-5 h-5" />
                  <span>Success</span>
                </button>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
