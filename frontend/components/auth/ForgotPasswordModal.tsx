import React, { useState } from 'react';
import { useAuth } from '@/hooks/useAuth';
import { debugError } from '@/lib/debugLog';
import { X, ChevronLeft, Mail } from 'lucide-react';
import { Spinner } from '../custom-ui/ios-spinner';
import { Input } from '@/components/ui/input';
import { Button } from '@/components/ui/button';
import { Label } from '@/components/ui/label';
import AuthModalShell from './AuthModalShell';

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

  return (
    <AuthModalShell isOpen={isOpen} onClose={onClose}>
            {onBackToLogin && !isSent && (
              <Button
                type="button"
                variant="ghost"
                onClick={onBackToLogin}
                className="flex items-center cursor-pointer gap-1.5 text-gray-400 hover:text-gray-900 hover:bg-transparent text-sm font-semibold group mb-6 h-auto p-0 [&_svg]:size-auto"
              >
                <ChevronLeft className="w-4 h-4  transition-transform group-hover:-translate-x-0.5" />
                <span>Back to sign in</span>
              </Button>
            )}

            <div className="mb-8 flex items-start justify-between">
              <div>
                <h2 className="text-2xl font-bold text-gray-900 mb-2 tracking-tight font-serif">
                  {isSent ? 'Check your inbox' : 'Reset password'}
                </h2>
                <p className="text-[15px] text-gray-500 leading-relaxed font-medium">
                  {isSent
                    ? `We've sent a secure reset link to ${email}. Please check your spam folder too.`
                    : 'Enter your email address and we\'ll send you a secure link to reset your password.'}
                </p>
              </div>
              <Button
                type="button"
                variant="ghost"
                size="icon"
                onClick={onClose}
                className="p-2 -mr-2 -mt-2 cursor-pointer rounded-full hover:bg-gray-100 text-gray-400 hover:text-gray-900 shrink-0 h-auto w-auto [&_svg]:size-auto"
                aria-label="Close"
              >
                <X className="w-5 h-5" />
              </Button>
            </div>

            {error && (
              <div className="mb-6 p-4 rounded-xl bg-red-50 border border-red-100 text-red-600 text-sm font-medium animate-in slide-in-from-top-2">
                {error}
              </div>
            )}

            {!isSent ? (
              <form onSubmit={handleSubmit} className="space-y-5">
                <div className="space-y-2">
                  <Label htmlFor="reset-email" className="block text-sm font-bold text-gray-700 uppercase tracking-wider ml-1">
                    Email address
                  </Label>
                  <div className="relative group">
                    <Mail className="absolute left-4 top-1/2 -translate-y-1/2 w-5 h-5 text-gray-400 transition-colors group-focus-within:text-primary" />
                    <Input
                      id="reset-email"
                      type="email"
                      autoComplete="email"
                      value={email}
                      onChange={(e) => setEmail(e.target.value)}
                      placeholder="name@company.com"
                      className="w-full pl-12 pr-4 py-3.5 bg-gray-50/50 border border-gray-200 rounded-xl focus:ring-2 focus:ring-primary/20 focus:border-primary transition-all text-gray-900 font-medium placeholder:text-gray-400"
                      required
                      autoFocus
                    />
                  </div>
                </div>

                <Button
                  type="submit"
                  disabled={!email || isSubmitting}
                  className="w-full py-4 h-auto bg-primary hover:bg-primary-hover text-primary-foreground rounded-xl font-bold text-[15px] shadow-sm hover:shadow-md transition-all disabled:opacity-50 flex items-center justify-center gap-2 group"
                >
                  {isSubmitting ? (
                    <Spinner size="sm" className="text-white/80" />
                  ) : (
                    <>
                      <span>Send reset link</span>
                      <Mail className="w-4 h-4 opacity-0 group-hover:opacity-100 transition-opacity" />
                    </>
                  )}
                </Button>
              </form>
            ) : (
              <div className="space-y-4">
                <Button
                  type="button"
                  onClick={onClose}
                  className="w-full py-4 h-auto bg-primary hover:bg-primary-hover text-primary-foreground rounded-xl font-bold text-[15px] transition-all shadow-md"
                >
                  Return to app
                </Button>
                <div className="text-center pt-2">
                  <span className="text-sm text-gray-400 font-medium">Didn't get the email? </span>
                  <Button
                    variant="link"
                    onClick={() => { setIsSent(false); clearError(); }}
                    className="text-sm font-bold text-primary hover:underline underline-offset-4 decoration-2 cursor-pointer h-auto p-0"
                  >
                    Try another address
                  </Button>
                </div>
              </div>
            )}
    </AuthModalShell>
  );
}
