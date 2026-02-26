"use client";

import React, { useState, useEffect } from 'react';
import Link from 'next/link';
import { useRouter, useSearchParams } from 'next/navigation';
import { useAuth } from '../../../hooks/useAuth';
import { debugError } from '../../../lib/debugLog';
import { ArrowLeftIcon } from '@heroicons/react/24/outline';

export default function LoginPage() {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);
  
  const { signIn, user, error, clearError } = useAuth();
  const router = useRouter();
  const searchParams = useSearchParams();
  const returnUrl = searchParams.get('returnUrl') || '/app';

  // Redirect if already authenticated (e.g. after Personalize sent them here)
  useEffect(() => {
    if (user) {
      router.replace(returnUrl);
    }
  }, [user, router, returnUrl]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    
    setIsSubmitting(true);
    clearError();

    try {
      const { error } = await signIn(email, password);
      
      if (!error) {
        router.replace(returnUrl);
      }
    } catch (err) {
      debugError('Login error:', err);
    } finally {
      setIsSubmitting(false);
    }
  };

  const canSubmit = email && password && !isSubmitting;

  return (
    <div className="auth-page-container">
      <div className="absolute top-0 right-0 w-[80vw] h-[60vh] max-w-[800px] max-h-[600px] bg-blue-800/60 rounded-full blur-[120px] pointer-events-none -translate-x-1/4 -translate-y-1/4" aria-hidden />
      <div className="absolute bottom-0 left-0 w-[70vw] h-[50vh] max-w-[700px] max-h-[500px] bg-blue-800/30 rounded-full blur-[100px] pointer-events-none translate-x-1/4 translate-y-1/4" aria-hidden />

      <Link href="/app" className="auth-back-link font-bold" aria-label="Back to InterestInk">
        <ArrowLeftIcon className="auth-back-icon" />
        Back to InterestInk
      </Link>

      <div className="auth-card-wrap auth-card-wrap--login">
        <div className="auth-card">
          <div className="auth-header">
            <h1 className="auth-title">Welcome back</h1>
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
              <Link href={returnUrl ? `/auth/signup?returnUrl=${encodeURIComponent(returnUrl)}` : '/auth/signup'} className="auth-link">
                Create one
              </Link>
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}
