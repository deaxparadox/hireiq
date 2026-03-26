'use client';

import React, { useState } from 'react';
import { useAuth } from '@/hooks/useAuth';
import { debugError } from '@/lib/debugLog';
import { XMarkIcon } from '@heroicons/react/24/outline';

interface UpdatePasswordModalProps {
  isOpen: boolean;
  onClose: () => void;
  onSuccess?: () => void;
}

export default function UpdatePasswordModal({ isOpen, onClose, onSuccess }: UpdatePasswordModalProps) {
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [isSuccess, setIsSuccess] = useState(false);
  const { updatePassword, error, clearError } = useAuth();

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (password !== confirmPassword) {
      // Manual error set because the hook won't throw this yet
      // But clearing first
      clearError();
      return;
    }

    setIsSubmitting(true);
    clearError();

    try {
      const { error } = await updatePassword(password);
      if (!error) {
        setIsSuccess(true);
        if (onSuccess) onSuccess();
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
    <div className="fixed inset-0 z-[300] flex items-center justify-center p-4" role="dialog" aria-modal="true" aria-labelledby="update-password-title">
      {/* Backdrop */}
      <div 
        className="absolute inset-0 bg-black/40 backdrop-blur-sm" 
        onClick={onClose}
        aria-hidden 
      />

      <div className="relative z-10 w-full auth-card-wrap animate-modalFadeIn">
        <div className="auth-card relative">
          {/* Close button */}
          {!isSuccess && (
            <button
              type="button"
              onClick={onClose}
              className="absolute top-4 right-4 p-2 rounded-lg text-[var(--color-text-secondary)] hover:bg-[var(--color-border-light)] hover:text-[var(--color-text-primary)] transition-colors"
              aria-label="Close"
            >
              <XMarkIcon className="w-5 h-5" />
            </button>
          )}

          <div className="auth-header">
            <h2 id="update-password-title" className="auth-title">
              {isSuccess ? 'Password updated' : 'Create new password'}
            </h2>
            <p className="auth-subtitle">
              {isSuccess 
                ? 'Your password has been successfully reset. You can now continue your journey' 
                : 'Enter your new password below to secure your account'}
            </p>
          </div>

          {(error || validationError) && (
            <div className="auth-error" role="alert">
              {error || validationError}
            </div>
          )}

          {!isSuccess ? (
            <form onSubmit={handleSubmit} className="auth-form">
              <div className="auth-form-group">
                <label htmlFor="new-password" className="auth-label">
                  New password
                </label>
                <input
                  id="new-password"
                  type="password"
                  autoComplete="new-password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="At least 6 characters"
                  className="auth-input"
                  required
                  autoFocus
                />
              </div>

              <div className="auth-form-group">
                <label htmlFor="confirm-password" className="auth-label">
                  Confirm new password
                </label>
                <input
                  id="confirm-password"
                  type="password"
                  autoComplete="new-password"
                  value={confirmPassword}
                  onChange={(e) => setConfirmPassword(e.target.value)}
                  placeholder="Confirm your new password"
                  className="auth-input"
                  required
                />
              </div>

              <button
                type="submit"
                disabled={!password || !confirmPassword || !!validationError || isSubmitting}
                className="auth-button"
              >
                {isSubmitting ? (
                  <>
                    <span className="auth-spinner" aria-hidden />
                    Updating...
                  </>
                ) : (
                  'Update password'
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
                Continue to App
              </button>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
