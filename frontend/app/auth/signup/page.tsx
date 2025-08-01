"use client";

import React, { useState } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { useAuth } from '../../../hooks/useAuth';
import { ArrowLeftIcon } from '@heroicons/react/24/outline';

export default function SignupPage() {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [successMessage, setSuccessMessage] = useState('');
  
  const { signUp, error, clearError } = useAuth();
  const router = useRouter();

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    
    if (password !== confirmPassword) {
      return;
    }

    setIsSubmitting(true);
    clearError();

    try {
      const { error } = await signUp(email, password);
      
      if (!error) {
        setSuccessMessage('Check your email for a verification link before signing in.');
        // Don't redirect immediately - let user verify email first
      }
    } catch (err) {
      console.error('Signup error:', err);
    } finally {
      setIsSubmitting(false);
    }
  };

  const passwordsMatch = password === confirmPassword;
  const canSubmit = email && password && confirmPassword && passwordsMatch && !isSubmitting;

  return (
    <div className="auth-page-container">
      <div className="auth-card">
        {/* Back to chat link */}
        <Link href="/" className="auth-back-link">
          <ArrowLeftIcon className="auth-back-icon" />
          Back to InterestInk
        </Link>

        {/* Header */}
        <div className="auth-header">
          <h1 className="auth-title">Create your account</h1>
          <p className="auth-subtitle">
            Start discovering companies that match your interests
          </p>
        </div>

        {/* Success Message */}
        {successMessage && (
          <div className="auth-success">
            {successMessage}
          </div>
        )}

        {/* Error Message */}
        {error && (
          <div className="auth-error">
            {error}
          </div>
        )}

        {/* Signup Form */}
        <form onSubmit={handleSubmit} className="auth-form">
          <div className="auth-form-group">
            <label htmlFor="email" className="auth-label">
              Email address
            </label>
            <input
              id="email"
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="Enter your email"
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
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="Create a password"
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
              value={confirmPassword}
              onChange={(e) => setConfirmPassword(e.target.value)}
              placeholder="Confirm your password"
              className="auth-input"
              required
              minLength={6}
            />
            {confirmPassword && !passwordsMatch && (
              <span className="text-xs" style={{ color: 'var(--color-error)' }}>
                Passwords don't match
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
                <span className="auth-spinner"></span>
                Creating account...
              </>
            ) : (
              'Create account'
            )}
          </button>
        </form>

        {/* Login Link */}
        <div className="auth-links">
          <p className="text-sm sidebar-text-secondary">
            Already have an account?{' '}
            <Link href="/auth/login" className="auth-link">
              Sign in
            </Link>
          </p>
        </div>
      </div>
    </div>
  );
}