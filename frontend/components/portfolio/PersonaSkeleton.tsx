'use client';

import React from 'react';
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
  return (
    <div
      aria-busy="true"
      aria-label="Generating your persona summary"
      className="portfolio-container space-y-6"
    >
      {/* Block 1 — Headline & Pitch */}
      <div className="bg-[var(--color-surface)] rounded-xl p-6 border border-[var(--color-border)] space-y-3">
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
      <div className="bg-[var(--color-surface)] rounded-xl p-6 border border-[var(--color-border)] space-y-4">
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
      <div className="bg-[var(--color-surface)] rounded-xl p-6 border border-[var(--color-border)] space-y-3">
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

      <p className="text-center text-xs text-[var(--color-text-muted)] italic">
        Generating your persona summary — this takes just a few seconds…
      </p>
    </div>
  );
}
