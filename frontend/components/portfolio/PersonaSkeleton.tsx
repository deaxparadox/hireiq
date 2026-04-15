'use client';

import React, { useEffect, useMemo, useState } from 'react';
import Skeleton from '../ui/Skeleton';

/**
 * Loading skeleton for the Persona tab in ProfileModal.
 *
 * Mirrors the 3-block layout rendered by PortfolioRenderer's success state:
 *   1. Headline & pitch
 *   2. Interview profile
 *   3. Skill plan / market view
 *
 * Used for both initial generation ("Generating your persona summary…") and
 * the regeneration waiting state.
 */
export default function PersonaSkeleton() {
  const steps = useMemo(
    () => [
      'Analyzing your profile…',
      'Drafting your headline and pitch…',
      'Mapping your strengths and growth edge…',
      'Generating career intelligence…',
      'Finalizing labor market research…',
    ],
    []
  );
  const [stepIdx, setStepIdx] = useState(0);

  useEffect(() => {
    const id = window.setInterval(() => {
      setStepIdx((i) => (i + 1) % steps.length);
    }, 1400);
    return () => window.clearInterval(id);
  }, [steps.length]);

  return (
    <div
      aria-busy="true"
      aria-label="Generating your persona summary"
      className="portfolio-container space-y-6"
    >
      <div className="flex items-center justify-center gap-2 text-[12px] text-[var(--color-text-secondary)]">
        <span className="font-semibold">{steps[stepIdx]}</span>
        <span className="inline-flex items-center gap-1" aria-hidden>
          <span className="h-1.5 w-1.5 rounded-full bg-[var(--color-accent)]/70 animate-bounce [animation-delay:-0.2s]" />
          <span className="h-1.5 w-1.5 rounded-full bg-[var(--color-accent)]/70 animate-bounce [animation-delay:-0.1s]" />
          <span className="h-1.5 w-1.5 rounded-full bg-[var(--color-accent)]/70 animate-bounce" />
        </span>
      </div>

      {/* Block 1 — Headline & Pitch */}
      <div className="bg-[var(--color-surface)] rounded-2xl p-6 border border-[var(--color-border)] space-y-3 relative overflow-hidden">
        <div className="pointer-events-none absolute inset-0 opacity-[0.55]">
          <div className="absolute -inset-y-8 -left-24 w-44 rotate-12 bg-gradient-to-r from-transparent via-white/60 to-transparent animate-[personaShimmer_1.6s_linear_infinite]" />
        </div>
        <div className="flex items-center gap-3">
          <Skeleton width="w-2/3" height="h-6" />
          <Skeleton width="w-20" height="h-5" rounded="rounded-full" />
        </div>
        <Skeleton width="w-1/2" height="h-3" />
        <div className="space-y-2 pt-2">
          <Skeleton width="w-full" height="h-3" />
          <Skeleton width="w-11/12" height="h-3" />
          <Skeleton width="w-10/12" height="h-3" />
        </div>
      </div>

      {/* Block 2 — Interview Profile */}
      <div className="bg-[var(--color-surface)] rounded-2xl p-6 border border-[var(--color-border)] space-y-4 relative overflow-hidden">
        <div className="pointer-events-none absolute inset-0 opacity-[0.5]">
          <div className="absolute -inset-y-8 -left-24 w-44 rotate-12 bg-gradient-to-r from-transparent via-white/60 to-transparent animate-[personaShimmer_1.6s_linear_infinite] [animation-delay:0.2s]" />
        </div>
        <div className="flex items-center gap-2">
          <Skeleton width="w-5" height="h-5" rounded="rounded-full" />
          <Skeleton width="w-40" height="h-5" />
        </div>
        <div className="space-y-2 pb-3 border-b border-[var(--color-border)]">
          <Skeleton width="w-full" height="h-3" />
          <Skeleton width="w-9/12" height="h-3" />
        </div>
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 pt-1">
          {[1, 2, 3, 4].map((i) => (
            <div key={i} className="space-y-2">
              <Skeleton width="w-24" height="h-3" />
              <Skeleton width="w-full" height="h-3" />
            </div>
          ))}
        </div>
      </div>

      {/* Block 3 — Skill plan */}
      <div className="bg-[var(--color-surface)] rounded-2xl p-6 border border-[var(--color-border)] space-y-3 relative overflow-hidden">
        <div className="pointer-events-none absolute inset-0 opacity-[0.5]">
          <div className="absolute -inset-y-8 -left-24 w-44 rotate-12 bg-gradient-to-r from-transparent via-white/60 to-transparent animate-[personaShimmer_1.6s_linear_infinite] [animation-delay:0.35s]" />
        </div>
        <div className="flex items-center gap-2">
          <Skeleton width="w-5" height="h-5" rounded="rounded-full" />
          <Skeleton width="w-32" height="h-5" />
        </div>
        <div className="flex flex-wrap gap-2 pt-1">
          {[1, 2, 3, 4, 5].map((i) => (
            <Skeleton key={i} width="w-20" height="h-7" rounded="rounded-full" />
          ))}
        </div>
      </div>

      <style jsx global>{`
        @keyframes personaShimmer {
          0% {
            transform: translateX(-40%);
          }
          100% {
            transform: translateX(420%);
          }
        }
      `}</style>
    </div>
  );
}
