// frontend/components/ui/MatchesEmptyState.tsx
// Empty state component for non-authenticated users in the Matches section
// Shows ghost cards and prompts user to sign up or continue exploring

"use client";

import React from 'react';
import { Building2, Sparkles, MessageSquare, User } from 'lucide-react';

interface MatchesEmptyStateProps {
  onSignUp: () => void;
  onExplore: () => void;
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
}) => {
  return (
    <div className="w-full max-w-3xl mx-auto">
      {/* Ghost Cards - shows "there's something here for you" */}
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

      {/* CTA Card - minimal theme */}
      <div className="rounded-2xl p-8 text-center" style={{ backgroundColor: 'var(--color-card)', border: '1px solid var(--color-border)' }}>
        <div className="w-14 h-14 rounded-xl flex items-center justify-center mx-auto mb-4" style={{ backgroundColor: 'var(--color-accent-light)' }}>
          <Sparkles className="w-7 h-7" style={{ color: 'var(--color-accent)' }} />
        </div>
        <h3 className="text-lg font-semibold mb-2" style={{ color: 'var(--color-text-primary)' }}>
          Get personalized company matches
        </h3>
        <p className="text-sm mb-6 max-w-md mx-auto" style={{ color: 'var(--color-text-muted)' }}>
          Tell us your skills and goals; we'll find companies that fit you, with reasons why.
        </p>
        <div className="flex flex-col sm:flex-row gap-3 justify-center">
          <button
            onClick={onSignUp}
            className="inline-flex items-center justify-center gap-2 px-5 py-2.5 font-medium rounded-xl transition-colors"
            style={{ backgroundColor: 'var(--color-accent)', color: 'var(--color-text-inverse)' }}
          >
            <User className="w-4 h-4" />
            Sign up — free
          </button>
          <button
            onClick={onExplore}
            className="inline-flex items-center justify-center gap-2 px-5 py-2.5 font-medium rounded-xl transition-colors border"
            style={{ borderColor: 'var(--color-border)', color: 'var(--color-text-primary)' }}
          >
            <MessageSquare className="w-4 h-4" />
            Explore with chatbot
          </button>
        </div>
        <p className="text-xs mt-4" style={{ color: 'var(--color-text-muted)' }}>
          No credit card · 2 min setup
        </p>
      </div>

      <div className="mt-8 text-center">
        <p className="text-sm mb-3" style={{ color: 'var(--color-text-muted)' }}>
          Or try asking:
        </p>
        <div className="flex flex-wrap gap-2 justify-center">
          {["Show me fintech startups", "AI companies in Amsterdam", "Remote-friendly scaleups"].map((query) => (
            <button
              key={query}
              onClick={onExplore}
              className="px-3 py-1.5 text-sm rounded-full transition-colors"
              style={{ backgroundColor: 'var(--color-border-light)', color: 'var(--color-text-secondary)' }}
            >
              {query}
            </button>
          ))}
        </div>
      </div>
    </div>
  );
};

export default MatchesEmptyState;
