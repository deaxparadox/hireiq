'use client';

import React, { useState } from 'react';
import { useAuth } from '@/hooks/useAuth';
import { debugError } from '@/lib/debugLog';
import { XMarkIcon, ChevronLeftIcon } from '@heroicons/react/24/outline';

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
    setIsSubmitting(true);
    clearError();

    try {
      const { error } = await resetPassword(email);
      if (!error) {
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
    <div className="fixed inset-0 z-[300] flex items-center justify-center p-4" role="dialog" aria-modal="true" aria-labelledby="forgot-password-title">
      {/* Backdrop */}
      <div 
        className="absolute inset-0 bg-black/40 backdrop-blur-sm" 
        onClick={onClose}
        aria-hidden 
      />

      <div className="relative z-10 w-full auth-card-wrap animate-modalFadeIn">
        <div className="auth-card relative">
          {/* Close button */}
          <button
            type="button"
            onClick={onClose}
            className="absolute top-4 right-4 p-2 rounded-lg text-[var(--color-text-secondary)] hover:bg-[var(--color-border-light)] hover:text-[var(--color-text-primary)] transition-colors"
            aria-label="Close"
          >
            <XMarkIcon className="w-5 h-5" />
          </button>

          {/* Back button */}
          {onBackToLogin && !isSent && (
            <button
              type="button"
              onClick={onBackToLogin}
              className="absolute top-4 left-4 p-2 rounded-lg text-[var(--color-text-secondary)] hover:bg-[var(--color-border-light)] hover:text-[var(--color-text-primary)] transition-colors flex items-center gap-1 text-sm font-medium"
            >
              <ChevronLeftIcon className="w-4 h-4" />
              <span>Back</span>
            </button>
          )}

          <div className="auth-header pt-4">
            <h2 id="forgot-password-title" className="auth-title">
              {isSent ? 'Check your email' : 'Reset password'}
            </h2>
            <p className="auth-subtitle">
              {isSent 
                ? `We've sent a password reset link to ${email}` 
                : 'Enter your email address and we\'ll send you a link to reset your password'}
            </p>
          </div>

          {error && (
            <div className="auth-error" role="alert">
              {error}
            </div>
          )}

          {!isSent ? (
            <form onSubmit={handleSubmit} className="auth-form">
              <div className="auth-form-group">
                <label htmlFor="reset-email" className="auth-label">
                  Email address
                </label>
                <input
                  id="reset-email"
                  type="email"
                  autoComplete="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="you@example.com"
                  className="auth-input"
                  required
                />
              </div>

              <button
                type="submit"
                disabled={!email || isSubmitting}
                className="auth-button"
              >
                {isSubmitting ? (
                  <>
                    <span className="auth-spinner" aria-hidden />
                    Sending link...
                  </>
                ) : (
                  'Send reset link'
                )}
              </button>
            </form>
          ) : (
            <div className="mt-6 flex flex-col gap-3">
              <button
                type="button"
                onClick={onClose}
                className="auth-button"
              >
                Done
              </button>
              <p className="text-center text-sm text-[var(--color-text-secondary)]">
                Didn&apos;t receive an email?{' '}
                <button 
                  onClick={() => { setIsSent(false); clearError(); }} 
                  className="auth-link bg-none border-none cursor-pointer p-0 font-inherit"
                >
                  Try again
                </button>
              </p>
            </div>
          )}

          {!isSent && (
            <div className="auth-links">
              <p className="auth-links-text">
                Remember your password?{' '}
                <button type="button" onClick={onBackToLogin} className="auth-link bg-none border-none cursor-pointer p-0 font-inherit">
                  Sign in
                </button>
              </p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
