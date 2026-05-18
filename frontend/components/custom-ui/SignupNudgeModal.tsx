// frontend/components/ui/SignupNudgeModal.tsx
// Modal component to nudge anonymous users to sign up at key moments
// Triggered when user tries to save, view personalized content, or after exploration

"use client";

import React, { useRef } from 'react';
import { X, Bookmark, Wand2, User, Lock, TrendingUp } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { NudgeReason, NUDGE_REASONS } from '../../constants/nudgeReasons';
import { useFocusTrap } from '@/hooks/useFocusTrap';

interface SignupNudgeModalProps {
  isOpen: boolean;
  onClose: () => void;
  onSignUp: () => void;
  reason: NudgeReason;
  companyName?: string;
}

/**
 * Contextual signup nudge modal shown at key conversion moments.
 *
 * Trigger points:
 * - 'save': User tries to save a company without being logged in
 * - 'personalize': User wants to see personalized "Why you'd fit" content
 * - 'explore_limit': User has viewed several companies (soft limit)
 * - 'profile_view': User tries to view detailed match reasons
 *
 * Design principles:
 * - Clear value proposition specific to the action they tried
 * - Always has a "Maybe Later" option (no dead ends)
 * - Non-blocking - dismissible
 */
const SignupNudgeModal: React.FC<SignupNudgeModalProps> = ({
  isOpen,
  onClose,
  onSignUp,
  reason,
  companyName,
}) => {
  const dialogRef = useRef<HTMLDivElement>(null);
  useFocusTrap(dialogRef, isOpen, onClose);

  if (!isOpen) return null;

  // Content varies based on what triggered the nudge
  // Using NUDGE_REASONS constants ensures type safety and consistency
  const content: Record<NudgeReason, {
    icon: typeof Bookmark;
    iconBg: string;
    iconColor: string;
    title: string;
    description: string;
    benefits: string[];
  }> = {
    [NUDGE_REASONS.SAVE]: {
      icon: Bookmark,
      iconBg: 'bg-amber-100',
      iconColor: 'text-amber-600',
      title: 'Save companies to your list',
      description: companyName
        ? `Create a free account to save ${companyName} and track your job search progress.`
        : 'Create a free account to save companies and track your job search progress.',
      benefits: [
        'Build your shortlist of target companies',
        'Track application status and notes',
        'Get notified about new opportunities',
      ],
    },
    [NUDGE_REASONS.PERSONALIZE]: {
      icon: Wand2,
      iconBg: 'bg-primary-light',
      iconColor: 'text-primary',
      title: 'Get personalized matches',
      description: 'Sign up to see why YOU specifically fit each company based on your skills and goals.',
      benefits: [
        'See tailored "Why you\'d fit" reasons',
        'Get positioning advice for interviews',
        'Discover skill gaps and growth areas',
      ],
    },
    [NUDGE_REASONS.EXPLORE_LIMIT]: {
      icon: TrendingUp,
      iconBg: 'bg-green-100',
      iconColor: 'text-green-600',
      title: 'Enjoying the exploration?',
      description: 'You\'ve found some great companies! Sign up to unlock personalized recommendations.',
      benefits: [
        'Save your favorites for later',
        'Get matches based on your profile',
        'Track your progress in one place',
      ],
    },
    [NUDGE_REASONS.PROFILE_VIEW]: {
      icon: User,
      iconBg: 'bg-primary-light',
      iconColor: 'text-primary',
      title: 'Unlock detailed insights',
      description: 'Create a profile to see exactly how your experience matches each company.',
      benefits: [
        'Detailed skill matching analysis',
        'Interview preparation tips',
        'Career path recommendations',
      ],
    },
  };

  const { icon: Icon, iconBg, iconColor, title, description, benefits } = content[reason];

  return (
    <div className="fixed inset-0 z-[var(--z-modal)] flex items-center justify-center">
      {/* Backdrop */}
      <div
        className="absolute inset-0 bg-black/40 backdrop-blur-sm"
        onClick={onClose}
      />

      {/* Modal */}
      <div
        ref={dialogRef}
        className="relative bg-card rounded-2xl shadow-2xl w-full max-w-md mx-4 overflow-hidden"
        role="dialog"
        aria-modal="true"
        aria-labelledby="signup-nudge-title"
        aria-describedby="signup-nudge-description"
        tabIndex={-1}
      >
        {/* Close button */}
        <Button
          variant="ghost"
          size="icon"
          onClick={onClose}
          aria-label="Close"
          className="absolute top-4 right-4 p-2 hover:bg-muted rounded-lg transition-colors z-10 h-auto w-auto [&_svg]:size-auto"
        >
          <X className="w-5 h-5 text-muted-foreground" />
        </Button>

        {/* Content */}
        <div className="p-8">
          {/* Icon */}
          <div className={`w-14 h-14 rounded-2xl ${iconBg} flex items-center justify-center mb-5`}>
            <Icon className={`w-7 h-7 ${iconColor}`} />
          </div>

          {/* Title & Description */}
          <h2 id="signup-nudge-title" className="text-xl font-semibold text-foreground mb-2">
            {title}
          </h2>
          <p id="signup-nudge-description" className="text-muted-foreground mb-6">
            {description}
          </p>

          {/* Benefits */}
          <ul className="space-y-3 mb-8">
            {benefits.map((benefit, index) => (
              <li key={index} className="flex items-start gap-3">
                <div className="w-5 h-5 rounded-full bg-green-100 flex items-center justify-center flex-shrink-0 mt-0.5">
                  <svg className="w-3 h-3 text-green-600" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={3} d="M5 13l4 4L19 7" />
                  </svg>
                </div>
                <span className="text-sm text-secondary-foreground">{benefit}</span>
              </li>
            ))}
          </ul>

          {/* CTAs */}
          <div className="space-y-3">
            <Button
              onClick={onSignUp}
              className="w-full flex items-center justify-center gap-2 px-6 py-3 bg-primary text-white font-medium rounded-xl hover:bg-primary-hover transition-colors h-auto [&_svg]:size-auto"
            >
              <User className="w-4 h-4" />
              Sign Up Free
            </Button>

            <Button
              variant="ghost"
              onClick={onClose}
              className="w-full px-6 py-3 text-muted-foreground font-medium rounded-xl hover:bg-muted transition-colors h-auto"
            >
              Maybe Later
            </Button>
          </div>

          {/* Footer */}
          <p className="text-xs text-muted-foreground text-center mt-4">
            No credit card required
          </p>
        </div>
      </div>
    </div>
  );
};

export default SignupNudgeModal;
