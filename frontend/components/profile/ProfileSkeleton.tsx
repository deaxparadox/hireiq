'use client';

import React from 'react';
import Skeleton from '../ui/Skeleton';

/**
 * Loading skeleton for the Profile page.
 *
 * Mirrors ProfileModal's shape: header, tabs strip, and a form column with
 * section headers and input rows. Better than a spinner because the shape
 * of the destination UI is visible while data loads.
 */
export default function ProfileSkeleton() {
  return (
    <div
      aria-busy="true"
      aria-label="Loading your profile"
      className="flex-1 flex flex-col min-w-0 min-h-0 overflow-hidden bg-[var(--color-card)]"
    >
      {/* Header bar */}
      <div className="flex items-center justify-between border-b border-[var(--color-border)] px-6 py-4">
        <div className="flex items-center gap-3">
          <Skeleton width="w-8" height="h-8" rounded="rounded-full" />
          <Skeleton width="w-40" height="h-5" />
        </div>
        <Skeleton width="w-24" height="h-8" rounded="rounded-lg" />
      </div>

      {/* Tabs strip */}
      <div className="flex gap-2 border-b border-[var(--color-border)] px-6 py-3 overflow-x-auto">
        {[1, 2, 3, 4, 5].map((i) => (
          <Skeleton key={i} width="w-24" height="h-8" rounded="rounded-full" />
        ))}
      </div>

      {/* Form body */}
      <div className="flex-1 overflow-y-auto px-6 py-6">
        <div className="max-w-2xl mx-auto space-y-8">
          {/* Section 1 */}
          <div className="space-y-4">
            <Skeleton width="w-48" height="h-5" />
            <Skeleton width="w-72" height="h-3" />
            <div className="space-y-3 pt-2">
              {[1, 2, 3].map((i) => (
                <div key={i} className="space-y-2">
                  <Skeleton width="w-32" height="h-3" />
                  <Skeleton width="w-full" height="h-10" rounded="rounded-lg" />
                </div>
              ))}
            </div>
          </div>

          {/* Section 2 */}
          <div className="space-y-4 pt-4 border-t border-[var(--color-border)]">
            <Skeleton width="w-40" height="h-5" />
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 pt-2">
              {[1, 2, 3, 4].map((i) => (
                <div key={i} className="space-y-2">
                  <Skeleton width="w-24" height="h-3" />
                  <Skeleton width="w-full" height="h-10" rounded="rounded-lg" />
                </div>
              ))}
            </div>
          </div>

          {/* Section 3 — tag cluster */}
          <div className="space-y-3 pt-4 border-t border-[var(--color-border)]">
            <Skeleton width="w-36" height="h-5" />
            <div className="flex flex-wrap gap-2 pt-2">
              {[1, 2, 3, 4, 5, 6].map((i) => (
                <Skeleton key={i} width="w-20" height="h-7" rounded="rounded-full" />
              ))}
            </div>
          </div>
        </div>
      </div>

      {/* Footer actions */}
      <div className="flex items-center justify-between border-t border-[var(--color-border)] px-6 py-4">
        <Skeleton width="w-20" height="h-9" rounded="rounded-lg" />
        <Skeleton width="w-28" height="h-9" rounded="rounded-lg" />
      </div>
    </div>
  );
}
