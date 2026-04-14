'use client';

import React from 'react';
import Skeleton from '../ui/Skeleton';

/**
 * Loading skeleton for the Pipeline (SavedCompaniesKanban) page.
 *
 * Shows the Prospects column shape with a stack of company-card placeholders.
 * Matches the landing-bg container used by the live component, so the
 * transition from loading -> loaded is visually stable (no layout jump).
 */
function CardSkeleton() {
  return (
    <div className="rounded-2xl border border-gray-100/60 bg-white p-4 shadow-sm space-y-3">
      <div className="flex items-start justify-between gap-3">
        <div className="flex-1 space-y-2">
          <Skeleton width="w-2/3" height="h-4" />
          <div className="flex gap-2">
            <Skeleton width="w-20" height="h-5" rounded="rounded-full" />
            <Skeleton width="w-24" height="h-5" rounded="rounded-full" />
          </div>
        </div>
        <Skeleton width="w-8" height="h-8" rounded="rounded-full" />
      </div>

      <div className="space-y-1.5 pt-1">
        <Skeleton width="w-full" height="h-3" />
        <Skeleton width="w-5/6" height="h-3" />
      </div>

      <div className="flex gap-2 pt-2">
        <Skeleton width="w-24" height="h-8" rounded="rounded-lg" />
        <Skeleton width="w-20" height="h-8" rounded="rounded-lg" />
      </div>
    </div>
  );
}

export default function KanbanSkeleton() {
  return (
    <div
      aria-busy="true"
      aria-label="Loading your pipeline"
      className="h-full min-w-0 overflow-hidden px-4 py-3 sm:px-8 md:px-4"
    >
      <div className="flex h-full min-w-0 flex-col">
        {/* Toolbar */}
        <div className="flex items-center justify-between pb-3">
          <Skeleton width="w-32" height="h-4" />
          <Skeleton width="w-20" height="h-6" rounded="rounded" />
        </div>

        {/* Single column stack (matches pipeline's "Prospects"-first layout) */}
        <div className="flex-1 min-h-0 overflow-y-auto space-y-3 pb-4">
          {[1, 2, 3, 4].map((i) => (
            <CardSkeleton key={i} />
          ))}
        </div>
      </div>
    </div>
  );
}
