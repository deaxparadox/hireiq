'use client';

import React, { useState, useEffect } from 'react';
import { useAuth } from '@/hooks/useAuth';
import { debugError } from '@/lib/debugLog';
import { XMarkIcon } from '@heroicons/react/24/outline';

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
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [successMessage, setSuccessMessage] = useState('');

  const { signUp, error, clearError } = useAuth();

  // Lock body scroll when modal is open
  useEffect(() => {
    if (isOpen) {
      const prev = document.body.style.overflow;
      document.body.style.overflow = 'hidden';
      return () => { document.body.style.overflow = prev; };
    }
  }, [isOpen]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();

    if (password !== confirmPassword) return;

    setIsSubmitting(true);
    clearError();
    setSuccessMessage('');

    try {
      const { error } = await signUp(email, password);

      if (!error) {
        setSuccessMessage('Check your email for a verification link before signing in.');
      }
    } catch (err) {
      debugError('Signup error:', err);
    } finally {
      setIsSubmitting(false);
    }
  };

  const passwordsMatch = password === confirmPassword;
  const canSubmit = email && password && confirmPassword && passwordsMatch && !isSubmitting;

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-[300] flex items-center justify-center p-4" role="dialog" aria-modal="true" aria-labelledby="signup-modal-title">
      {/* Backdrop - click to close */}
      <div
        className="absolute inset-0 bg-black/40 backdrop-blur-sm"
        onClick={onClose}
        aria-hidden
      />

      <div className="relative z-10 w-full auth-card-wrap auth-card-wrap--signup animate-modalFadeIn">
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
            <h2 id="signup-modal-title" className="auth-title">Create your account</h2>
            <p className="auth-subtitle">
              Start discovering companies that match your interests
            </p>
          </div>

          {successMessage && (
            <div className="auth-success" role="status">
              {successMessage}
            </div>
          )}

          {error && (
            <div className="auth-error" role="alert">
              {error}
            </div>
          )}

          <form onSubmit={handleSubmit} className="auth-form">
            <div className="auth-form-group">
              <label htmlFor="signup-email" className="auth-label">
                Email address
              </label>
              <input
                id="signup-email"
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
              <label htmlFor="signup-password" className="auth-label">
                Password
              </label>
              <input
                id="signup-password"
                type="password"
                autoComplete="new-password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="At least 6 characters"
                className="auth-input"
                required
                minLength={6}
              />
            </div>

            <div className="auth-form-group">
              <label htmlFor="signup-confirmPassword" className="auth-label">
                Confirm password
              </label>
              <input
                id="signup-confirmPassword"
                type="password"
                autoComplete="new-password"
                value={confirmPassword}
                onChange={(e) => setConfirmPassword(e.target.value)}
                placeholder="Confirm your password"
                className={`auth-input ${confirmPassword && !passwordsMatch ? 'auth-input--error' : ''}`}
                required
                minLength={6}
              />
              {confirmPassword && !passwordsMatch && (
                <span className="auth-field-hint auth-field-hint--error">
                  Passwords don&apos;t match
                </span>
              )}
            </div>

            <button
              type="submit"
              disabled={!canSubmit}
              className="auth-button"
            >
              {isSubmitting ? (
                <>
                  <span className="auth-spinner" aria-hidden />
                  Creating account...
                </>
              ) : (
                'Create account'
              )}
            </button>
          </form>

          <div className="auth-links">
            <p className="auth-links-text">
              Already have an account?{' '}
              {onSwitchToLogin ? (
                <button type="button" onClick={onSwitchToLogin} className="auth-link bg-none border-none cursor-pointer p-0 font-inherit">
                  Sign in
                </button>
              ) : (
                <a href={returnUrl ? `/?auth=login&returnUrl=${encodeURIComponent(returnUrl)}` : '/?auth=login'} className="auth-link">
                  Sign in
                </a>
              )}
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}
