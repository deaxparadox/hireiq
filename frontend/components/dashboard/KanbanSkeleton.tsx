'use client';

import React from 'react';
import Skeleton from '../ui/Skeleton';

/**
 * Loading skeleton for the Pipeline (SavedCompaniesKanban) page.
 *
 * Mirrors `KanbanCompanyList` layout: responsive grid with up to 3 cards per row
 * on large screens, and each tile uses the same layered shell as `OpportunityCard`
 * (outer rounded ring + inner white card) so loading → loaded feels continuous.
 */
function CardSkeleton() {
  return (
    <div
      className="relative flex w-full min-w-0 flex-col rounded-2xl p-[2px] shadow-sm"
      style={{ backgroundColor: 'var(--color-border-light)' }}
    >
      <div className="absolute inset-0 z-0 rounded-2xl bg-gradient-to-br from-slate-200/40 via-slate-100/30 to-slate-200/40 opacity-[0.35]" />

      <div className="relative z-10 flex w-full min-w-0 flex-col gap-2 rounded-[14px] bg-white p-2.5">
        {/* Header row — title + tier/status chips */}
        <div className="flex items-start justify-between gap-2">
          <div className="min-w-0 flex-1 space-y-2">
            <Skeleton width="w-3/4" height="h-4" rounded="rounded-md" />
            <div className="flex flex-wrap gap-1.5">
              <Skeleton width="w-14" height="h-5" rounded="rounded-full" />
              <Skeleton width="w-16" height="h-5" rounded="rounded-full" />
            </div>
          </div>
          <Skeleton width="w-7" height="h-7" rounded="rounded-full" />
        </div>

        {/* Value section */}
        <div className="space-y-1.5 pt-0.5">
          <Skeleton width="w-full" height="h-3" rounded="rounded-md" />
          <Skeleton width="w-11/12" height="h-3" rounded="rounded-md" />
          <Skeleton width="w-4/5" height="h-3" rounded="rounded-md" />
        </div>

        {/* Jobs / actions strip */}
        <div className="mt-1 space-y-2 border-t border-dotted border-black/10 pt-2">
          <div className="flex items-center justify-between gap-2">
            <Skeleton width="w-24" height="h-3" rounded="rounded-md" />
            <Skeleton width="w-16" height="h-3" rounded="rounded-md" />
          </div>
          <div className="flex gap-2">
            <Skeleton width="w-24" height="h-8" rounded="rounded-lg" />
            <Skeleton width="w-28" height="h-8" rounded="rounded-lg" />
            <Skeleton className="ml-auto" width="w-8" height="h-8" rounded="rounded-lg" />
          </div>
        </div>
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
        {/* Prospects header — matches KanbanCompanyList when hideHeader is false */}
        <div className="flex shrink-0 items-center justify-between pb-3">
          <Skeleton width="w-24" height="h-4" rounded="rounded-md" />
          <div className="flex items-center gap-2">
            <Skeleton width="w-16" height="h-3" rounded="rounded-md" />
            <Skeleton width="w-6" height="h-4" rounded="rounded-md" />
          </div>
        </div>

        {/* Card grid — matches KanbanCompanyList: 1 / 2 / 3 columns */}
        <div className="scrollbar-none min-h-0 flex-1 overflow-y-auto pb-4">
          <div className="grid grid-cols-1 items-start gap-3 p-2 sm:grid-cols-2 lg:grid-cols-3">
            {[1, 2, 3, 4, 5, 6].map((i) => (
              <CardSkeleton key={i} />
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
