'use client';

import React, { useState, useEffect } from 'react';
import { useRouter } from 'next/navigation';
import { useAuth } from '@/hooks/useAuth';
import { debugError } from '@/lib/debugLog';
import { XMarkIcon } from '@heroicons/react/24/outline';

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
  const [isSubmitting, setIsSubmitting] = useState(false);

  const { signIn, user, error, clearError } = useAuth();
  const router = useRouter();

  // Lock body scroll when modal is open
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
    setIsSubmitting(true);
    clearError();

    try {
      const { error } = await signIn(email, password);

      if (!error) {
        onClose();
        router.replace(returnUrl);
      }
    } catch (err) {
      debugError('Login error:', err);
    } finally {
      setIsSubmitting(false);
    }
  };

  const canSubmit = email && password && !isSubmitting;

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-[300] flex items-center justify-center p-4" role="dialog" aria-modal="true" aria-labelledby="login-modal-title">
      {/* Backdrop - click to close */}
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

          <div className="auth-header pr-10">
            <h2 id="login-modal-title" className="auth-title">Welcome back</h2>
            <p className="auth-subtitle">
              Sign in to continue your career discovery journey
            </p>
          </div>

          {error && (
            <div className="auth-error" role="alert">
              {error}
            </div>
          )}

          <form onSubmit={handleSubmit} className="auth-form">
            <div className="auth-form-group">
              <label htmlFor="login-email" className="auth-label">
                Email address
              </label>
              <input
                id="login-email"
                type="email"
                autoComplete="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="you@example.com"
                className="auth-input"
                required
              />
            </div>

            <div className="auth-form-group">
              <div className="flex items-center justify-between">
                <label htmlFor="login-password" className="auth-label">
                  Password
                </label>
                {onSwitchToForgotPassword && (
                  <button
                    type="button"
                    onClick={onSwitchToForgotPassword}
                    className="text-[13px] font-medium text-[var(--color-text-secondary)] hover:text-[var(--color-accent)] transition-colors cursor-pointer"
                  >
                    Forgot password?
                  </button>
                )}
              </div>
              <input
                id="login-password"
                type="password"
                autoComplete="current-password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="Enter your password"
                className="auth-input"
                required
              />
            </div>

            <button
              type="submit"
              disabled={!canSubmit}
              className="auth-button"
            >
              {isSubmitting ? (
                <>
                  <span className="auth-spinner" aria-hidden />
                  Signing in...
                </>
              ) : (
                'Sign in'
              )}
            </button>
          </form>

          <div className="auth-links">
            <p className="auth-links-text">
              Don&apos;t have an account?{' '}
              {onSwitchToSignup ? (
                <button type="button" onClick={onSwitchToSignup} className="auth-link bg-none border-none cursor-pointer p-0 font-inherit">
                  Create one
                </button>
              ) : (
                <a href={returnUrl ? `/?auth=signup&returnUrl=${encodeURIComponent(returnUrl)}` : '/?auth=signup'} className="auth-link">
                  Create one
                </a>
              )}
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}
