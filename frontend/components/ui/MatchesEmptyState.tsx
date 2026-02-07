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
            className="relative p-5 rounded-xl border border-gray-200 bg-gradient-to-b from-gray-50 to-white overflow-hidden"
          >
            {/* Blur overlay */}
            <div className="absolute inset-0 backdrop-blur-[2px] bg-white/60 z-10" />

            {/* Ghost content */}
            <div className="relative z-0">
              <div className="w-10 h-10 rounded-lg bg-gray-200 mb-3" />
              <div className="h-4 bg-gray-200 rounded w-3/4 mb-2" />
              <div className="h-3 bg-gray-100 rounded w-full mb-1" />
              <div className="h-3 bg-gray-100 rounded w-2/3" />
              <div className="mt-4 flex gap-2">
                <div className="h-5 bg-gray-100 rounded-full w-16" />
                <div className="h-5 bg-gray-100 rounded-full w-20" />
              </div>
            </div>
          </div>
        ))}
      </div>

      {/* CTA Card */}
      <div className="bg-white rounded-2xl border border-gray-200 shadow-sm p-8 text-center">
        {/* Icon */}
        <div className="w-16 h-16 rounded-2xl bg-[var(--color-accent-light)] flex items-center justify-center mx-auto mb-5">
          <Sparkles className="w-8 h-8 text-[var(--color-accent)]" />
        </div>

        {/* Headline */}
        <h3 className="text-xl font-semibold text-gray-900 mb-2">
          Get personalized company matches
        </h3>

        {/* Description */}
        <p className="text-gray-500 mb-6 max-w-md mx-auto">
          Tell us your skills and goals, and we'll find companies that actually fit YOU -
          with specific reasons why you'd be a great match.
        </p>

        {/* CTAs */}
        <div className="flex flex-col sm:flex-row gap-3 justify-center">
          <button
            onClick={onSignUp}
            className="inline-flex items-center justify-center gap-2 px-6 py-3 bg-[var(--color-accent)] text-white font-medium rounded-xl hover:bg-[var(--color-accent-hover)] transition-colors"
          >
            <User className="w-4 h-4" />
            Sign Up - It's Free
          </button>

          <button
            onClick={onExplore}
            className="inline-flex items-center justify-center gap-2 px-6 py-3 border border-gray-200 text-gray-700 font-medium rounded-xl hover:bg-gray-50 transition-colors"
          >
            <MessageSquare className="w-4 h-4" />
            Explore with Chatbot
          </button>
        </div>

        {/* Supporting text */}
        <p className="text-xs text-gray-400 mt-4">
          No credit card required. 2 minutes to set up.
        </p>
      </div>

      {/* Alternative: Explore section */}
      <div className="mt-8 text-center">
        <p className="text-sm text-gray-500 mb-3">
          Want to explore first? Try asking our chatbot:
        </p>
        <div className="flex flex-wrap gap-2 justify-center">
          {[
            "Show me fintech startups",
            "AI companies in Amsterdam",
            "Remote-friendly scaleups",
          ].map((query) => (
            <button
              key={query}
              onClick={onExplore}
              className="px-3 py-1.5 text-sm bg-gray-100 text-gray-600 rounded-full hover:bg-gray-200 transition-colors"
            >
              "{query}"
            </button>
          ))}
        </div>
      </div>
    </div>
  );
};

export default MatchesEmptyState;
