'use client';

import React from 'react';
import Skeleton from '../ui/Skeleton';

/**
 * Loading skeletons for the Tracking page.
 *
 *   - TrackingOverviewSkeleton: KPI row + status breakdown + two-column
 *     (recent activity + reminders) layout. Used for the Overview tab load.
 *   - ActivityListSkeleton: timeline of stacked activity rows for the
 *     Activities tab.
 *   - ReminderListSkeleton: stacked reminder cards for the Reminders tab.
 */

export function TrackingOverviewSkeleton() {
  return (
    <div aria-busy="true" aria-label="Loading tracking overview" className="p-6 space-y-6">
      {/* KPI tiles */}
      <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
        {[1, 2, 3, 4].map((i) => (
          <div
            key={i}
            className="rounded-2xl border border-[var(--color-border)] bg-[var(--color-card)] p-4 space-y-3"
          >
            <Skeleton width="w-20" height="h-3" />
            <Skeleton width="w-16" height="h-8" />
            <Skeleton width="w-24" height="h-3" />
          </div>
        ))}
      </div>

      {/* Status breakdown row */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        {[1, 2, 3, 4].map((i) => (
          <div
            key={i}
            className="rounded-xl border border-[var(--color-border)] bg-white p-4 flex items-center gap-3"
          >
            <Skeleton width="w-8" height="h-8" rounded="rounded-full" />
            <div className="flex-1 space-y-2">
              <Skeleton width="w-12" height="h-5" />
              <Skeleton width="w-20" height="h-3" />
            </div>
          </div>
        ))}
      </div>

      {/* Two-column: recent activity + reminders */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        {[1, 2].map((col) => (
          <div
            key={col}
            className="rounded-2xl border border-[var(--color-border)] bg-white p-5 space-y-4"
          >
            <div className="flex items-center justify-between">
              <Skeleton width="w-32" height="h-4" />
              <Skeleton width="w-16" height="h-3" />
            </div>
            <div className="space-y-3">
              {[1, 2, 3].map((i) => (
                <div key={i} className="flex items-center gap-3">
                  <Skeleton width="w-9" height="h-9" rounded="rounded-lg" />
                  <div className="flex-1 space-y-2">
                    <Skeleton width="w-3/4" height="h-3" />
                    <Skeleton width="w-1/3" height="h-3" />
                  </div>
                </div>
              ))}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

export function ActivityListSkeleton() {
  return (
    <div aria-busy="true" aria-label="Loading activities" className="space-y-3 py-2">
      {[1, 2, 3, 4, 5].map((i) => (
        <div
          key={i}
          className="rounded-xl border border-[var(--color-border)] bg-white p-4 flex items-start gap-3"
        >
          <Skeleton width="w-9" height="h-9" rounded="rounded-full" />
          <div className="flex-1 space-y-2">
            <div className="flex items-center justify-between gap-3">
              <Skeleton width="w-1/2" height="h-4" />
              <Skeleton width="w-20" height="h-3" />
            </div>
            <Skeleton width="w-5/6" height="h-3" />
          </div>
        </div>
      ))}
    </div>
  );
}

export function ReminderListSkeleton() {
  return (
    <div aria-busy="true" aria-label="Loading reminders" className="space-y-3 py-2">
      {[1, 2, 3, 4].map((i) => (
        <div
          key={i}
          className="rounded-xl border border-[var(--color-border)] bg-white p-4 flex items-center gap-3"
        >
          <Skeleton width="w-5" height="h-5" rounded="rounded" />
          <div className="flex-1 space-y-2">
            <Skeleton width="w-2/3" height="h-4" />
            <div className="flex items-center gap-2">
              <Skeleton width="w-16" height="h-3" />
              <Skeleton width="w-20" height="h-3" />
            </div>
          </div>
          <Skeleton width="w-8" height="h-8" rounded="rounded-lg" />
        </div>
      ))}
    </div>
  );
}
