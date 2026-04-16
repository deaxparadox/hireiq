// frontend/components/ui/MatchesEmptyState.tsx
// Empty state component for non-authenticated users in the Matches section
// Shows ghost cards and prompts user to sign up or continue exploring

"use client";

import React from 'react';
import { Building2, Sparkles, MessageSquare, User } from 'lucide-react';

interface MatchesEmptyStateProps {
  onSignUp: () => void;
  onExplore: () => void;
  title?: string;
  description?: string;
  showGhostCards?: boolean;
}

/**
 * Empty state shown in the Matches section when user is not logged in.
 *
 * Features:
 * - Ghost/blurred company cards to show "there's something here"
 * - Clear value proposition for signing up
 * - Two CTAs: Sign up OR continue exploring via chatbot
 * - No dead ends - always gives user a next action
 */
const MatchesEmptyState: React.FC<MatchesEmptyStateProps> = ({
  onSignUp,
  onExplore,
  title = 'Get personalized company matches',
  description = "Tell us your skills and goals; we'll find companies that fit you, with reasons why.",
  showGhostCards = true,
}) => {
  return (
    <div className="w-full max-w-3xl mx-auto">
      {/* Ghost Cards - shows "there's something here for you" */}
      {showGhostCards && (
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mb-8">
          {[1, 2, 3].map((i) => (
            <div
              key={i}
              className="relative p-5 rounded-xl overflow-hidden"
              style={{ border: '1px solid var(--color-border)', background: 'var(--color-card)' }}
            >
              <div className="absolute inset-0 backdrop-blur-[2px] bg-white/60 z-10" />
              <div className="relative z-0">
                <div className="w-10 h-10 rounded-lg mb-3 opacity-20" style={{ backgroundColor: 'var(--color-text-muted)' }} />
                <div className="h-4 rounded w-3/4 mb-2 opacity-20" style={{ backgroundColor: 'var(--color-text-muted)' }} />
                <div className="h-3 rounded w-full mb-1 opacity-10" style={{ backgroundColor: 'var(--color-text-muted)' }} />
                <div className="h-3 rounded w-2/3 opacity-10" style={{ backgroundColor: 'var(--color-text-muted)' }} />
                <div className="mt-4 flex gap-2">
                  <div className="h-5 rounded-full w-16 opacity-10" style={{ backgroundColor: 'var(--color-text-muted)' }} />
                  <div className="h-5 rounded-full w-20 opacity-10" style={{ backgroundColor: 'var(--color-text-muted)' }} />
                </div>
              </div>
            </div>
          ))}
        </div>
      )}

      {/* CTA Card - minimal theme */}
      <div className="rounded-2xl p-8 text-center">
        <h3 className="landing-heading-explore empty-state-heading mb-3">
          {title}
        </h3>
        <p className="text-sm mb-6 max-w-md mx-auto" style={{ color: 'var(--color-text-muted)' }}>
          {description}
        </p>
        <div className="flex flex-col sm:flex-row gap-3 justify-center">
          <button
            onClick={onSignUp}
            className="inline-flex items-center cursor-pointer justify-center gap-2 px-[18px] py-[9px] font-[14px] min-w-[160px] font-bold rounded-xl transition-all active:scale-95 shadow-sm hover:shadow-md font-card"
            style={{ backgroundColor: 'var(--color-accent)', color: 'var(--color-text-inverse)' }}
          >
            <User className="w-4 h-4" />
            Sign up
          </button>
          <button
            onClick={onExplore}
            className="inline-flex items-center cursor-pointer justify-center gap-2 px-[18px] py-[9px] font-[14px] min-w-[160px] font-bold rounded-xl transition-all active:scale-95 border bg-white/80 hover:bg-white hover:shadow-md font-card"
            style={{ borderColor: 'var(--color-border)', color: 'var(--color-text-secondary)' }}
          >
            <MessageSquare className="w-4 h-4" />
            Explore
          </button>
        </div>
        <p className="text-xs mt-4" style={{ color: 'var(--color-text-muted)' }}>
          No credit card · 2 min setup
        </p>
      </div>
    </div>
  );
};

export default MatchesEmptyState;
