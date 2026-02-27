"use client";

import React, { useState } from 'react';
import Link from 'next/link';
import { useRouter, useSearchParams } from 'next/navigation';
import { useAuth } from '../../../hooks/useAuth';
import { debugError } from '../../../lib/debugLog';
import { ArrowLeftIcon } from '@heroicons/react/24/outline';

export default function SignupPage() {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [successMessage, setSuccessMessage] = useState('');

  const { signUp, error, clearError } = useAuth();
  const router = useRouter();
  const searchParams = useSearchParams();
  const returnUrl = searchParams.get('returnUrl') || '/app';

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();

    if (password !== confirmPassword) return;

    setIsSubmitting(true);
    clearError();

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

  return (
    <div className="auth-page-container">
      <div className="absolute top-0 right-0 w-[50vw] h-[60vh] max-w-[800px] max-h-[600px] bg-blue-800/60 rounded-full blur-[120px] pointer-events-none -translate-x-1/4 -translate-y-1/4" aria-hidden />
      <div className="absolute bottom-0 left-0 w-[70vw] h-[50vh] max-w-[700px] max-h-[500px] bg-blue-800/30 rounded-full blur-[100px] pointer-events-none translate-x-1/4 translate-y-1/4" aria-hidden />

      <Link href="/app" className="auth-back-link font-bold" aria-label="Back to InterestInk">
        <ArrowLeftIcon className="auth-back-icon" />
        Back to InterestInk
      </Link>

      <div className="auth-card-wrap auth-card-wrap--signup">
        <div className="auth-card">
          <div className="auth-header">
            <h1 className="auth-title">Create your account</h1>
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
              <label htmlFor="email" className="auth-label">
                Email address
              </label>
              <input
                id="email"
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
              <label htmlFor="password" className="auth-label">
                Password
              </label>
              <input
                id="password"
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
              <label htmlFor="confirmPassword" className="auth-label">
                Confirm password
              </label>
              <input
                id="confirmPassword"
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
              <Link href={returnUrl ? `/auth/login?returnUrl=${encodeURIComponent(returnUrl)}` : '/auth/login'} className="auth-link">
                Sign in
              </Link>
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}
