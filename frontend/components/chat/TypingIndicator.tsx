"use client";

import React, { useState, useEffect, useRef } from 'react';

// Progress event from backend SSE
interface ProgressEvent {
  type: 'progress' | 'complete' | 'ping';
  node?: string;
  display_name?: string;
  step_index?: number;
  total_steps?: number;
  timestamp?: string;
}

// Fallback thinking steps if no SSE progress is available
const FALLBACK_STEPS = [
  "Understanding your request",
  "Analyzing preferences",
  "Searching company database",
  "Evaluating matches",
  "Ranking by relevance",
  "Preparing recommendations"
];

// Fallback delays for each step (in milliseconds)
const FALLBACK_STEP_DELAYS = [
  2000,   // Step 0 → 1
  5000,   // Step 1 → 2
  8000,   // Step 2 → 3
  6000,   // Step 3 → 4
  5000,   // Step 4 → 5
];

interface TypingIndicatorProps {
  variant?: 'search' | 'general' | 'profile';
  progress?: ProgressEvent | null;
}

const TypingIndicator: React.FC<TypingIndicatorProps> = ({ variant = 'search', progress }) => {
  // For fallback mode (no SSE)
  const [fallbackStep, setFallbackStep] = useState(0);
  const [isTransitioning, setIsTransitioning] = useState(false);
  const stepRef = useRef(0);

  // Use real progress if available, otherwise fallback
  const hasRealProgress = progress && progress.type === 'progress' && progress.display_name;

  // Current display text
  const displayText = hasRealProgress
    ? progress.display_name
    : FALLBACK_STEPS[fallbackStep];

  // Current step index (for progress dots)
  const currentStepIndex = hasRealProgress
    ? (progress.step_index ?? 0)
    : fallbackStep;

  // Total steps
  const totalSteps = hasRealProgress
    ? (progress.total_steps ?? FALLBACK_STEPS.length)
    : FALLBACK_STEPS.length;

  // Fallback: Progress through thinking steps with variable timing
  // Only runs if we don't have real progress from backend
  useEffect(() => {
    // If we have real progress, don't run the fallback timer
    if (hasRealProgress) {
      return;
    }

    const advanceStep = () => {
      const step = stepRef.current;

      // Stop at the last step
      if (step >= FALLBACK_STEPS.length - 1) {
        return;
      }

      // Get delay for current step
      const delay = FALLBACK_STEP_DELAYS[step] || 3000;

      const timeoutId = setTimeout(() => {
        // Fade out
        setIsTransitioning(true);

        // After fade out, change step and fade in
        setTimeout(() => {
          stepRef.current += 1;
          setFallbackStep(stepRef.current);
          setIsTransitioning(false);

          // Schedule next step
          advanceStep();
        }, 200);
      }, delay);

      return timeoutId;
    };

    const timeoutId = advanceStep();

    return () => {
      if (timeoutId) clearTimeout(timeoutId);
    };
  }, [hasRealProgress]);

  // Handle smooth transition when real progress changes
  useEffect(() => {
    if (hasRealProgress) {
      // Brief fade effect when step changes
      setIsTransitioning(true);
      const timer = setTimeout(() => setIsTransitioning(false), 100);
      return () => clearTimeout(timer);
    }
  }, [progress?.step_index, hasRealProgress]);

  return (
    <div className="w-full animate-in fade-in slide-in-from-bottom-2 duration-300" role="status" aria-live="polite">
      {/* Thinking stream container - clean minimal design */}
      <div className="flex flex-col gap-2">
        {/* Current thinking step with animated indicator */}
        <div className="flex items-center gap-3">
          {/* Animated spinner */}
          <div className="relative w-4 h-4">
            <div className="absolute inset-0 rounded-full border-2 border-[var(--color-border)]" />
            <div className="absolute inset-0 rounded-full border-2 border-[var(--color-accent)] border-t-transparent animate-spin" />
          </div>

          {/* Thinking text with fade transition */}
          <span
            className={`text-sm transition-opacity duration-200 text-[var(--color-text-muted)] ${
              isTransitioning ? 'opacity-0' : 'opacity-100'
            }`}
          >
            {displayText}
            <span className="inline-flex ml-1">
              <span className="animate-pulse">.</span>
              <span className="animate-pulse" style={{ animationDelay: '200ms' }}>.</span>
              <span className="animate-pulse" style={{ animationDelay: '400ms' }}>.</span>
            </span>
          </span>
        </div>

        {/* Progress dots showing which step we're on */}
        <div className="flex items-center gap-1 ml-7">
          {Array.from({ length: totalSteps }).map((_, idx) => (
            <div
              key={idx}
              className={`h-1 rounded-full transition-all duration-300 ${
                idx <= currentStepIndex
                  ? 'w-4 bg-[var(--color-accent)]'
                  : 'w-1 bg-[var(--color-border)]'
              }`}
            />
          ))}
        </div>
      </div>
    </div>
  );
};

export default TypingIndicator;
