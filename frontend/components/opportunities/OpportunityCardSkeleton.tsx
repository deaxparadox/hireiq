// frontend/components/opportunities/OpportunityCardSkeleton.tsx

'use client';

import React from 'react';

/**
 * Loading skeleton for OpportunityCard component
 *
 * Matches the structure and layout of OpportunityCard with animated placeholders
 * during enrichment phase. Shows loading state while LLM generates personalized
 * match reasons and positioning advice.
 *
 * Structure mirrors OpportunityCard:
 * - Header: Company name, industry badge, save button
 * - Value Section: "Why you'd fit" placeholder
 * - Details Section: Truncated additional info
 */
interface OpportunityCardSkeletonProps {
  /** Match compact OpportunityCard tiles (Matches / Shortlist grid). */
  compact?: boolean;
}

export default function OpportunityCardSkeleton({ compact = false }: OpportunityCardSkeletonProps) {
  return (
    <div
      className={`relative flex flex-1 min-h-[340px] h-full flex-col overflow-hidden rounded-2xl border border-gray-100/60 bg-white shadow-sm ${
        compact ? 'gap-1 p-2.5' : 'gap-3 p-5'
      }`}
    >
      {/* No left accent bar - matches new glow-based card design */}

      {/* Header Section - Company name, industry, save button */}
      <div className={`flex items-start justify-between ${compact ? 'gap-2' : 'gap-3'}`}>
        <div className="flex-1 space-y-2">
          {/* Company name */}
          <div className={`bg-gray-200 rounded w-3/4 animate-pulse ${compact ? 'h-4' : 'h-5'}`} />

          {/* Industry and location badges */}
          <div className="flex gap-2">
            <div className="h-6 bg-gray-100 rounded-full w-20 animate-pulse" />
            <div className="h-6 bg-gray-100 rounded-full w-24 animate-pulse" />
          </div>
        </div>

        {/* Save button placeholder */}
        <div className="h-8 w-8 bg-gray-100 rounded-full animate-pulse" />
      </div>

      {/* Middle blocks flex to fill row height in Matches grid */}
      <div className="flex min-h-0 flex-1 flex-col gap-2 pt-2">
        {/* Value — "Why you'd fit" */}
        <div className="h-4 bg-gray-100 rounded w-32 animate-pulse" />
        <div className="space-y-1.5">
          <div className="h-3.5 bg-gray-100 rounded w-full animate-pulse" />
          <div className="h-3.5 bg-gray-100 rounded w-5/6 animate-pulse" />
        </div>

        {/* Positioning advice */}
        <div className="space-y-2 pt-1">
          <div className="h-4 bg-gray-100 rounded w-40 animate-pulse" />
          <div className="space-y-1.5">
            <div className="flex gap-2">
              <div className="h-3 w-3 bg-gray-100 rounded-full animate-pulse flex-shrink-0 mt-1" />
              <div className="h-3.5 bg-gray-100 rounded w-11/12 animate-pulse" />
            </div>
            <div className="flex gap-2">
              <div className="h-3 w-3 bg-gray-100 rounded-full animate-pulse flex-shrink-0 mt-1" />
              <div className="h-3.5 bg-gray-100 rounded w-10/12 animate-pulse" />
            </div>
          </div>
        </div>
      </div>

      {/* Details Section - Tech stack, job count, etc. */}
      <div className="space-y-2 pt-2 border-t border-gray-50">
        {/* Tech stack tags */}
        <div className="flex gap-2 flex-wrap">
          <div className="h-5 bg-gray-100 rounded w-16 animate-pulse" />
          <div className="h-5 bg-gray-100 rounded w-20 animate-pulse" />
          <div className="h-5 bg-gray-100 rounded w-14 animate-pulse" />
        </div>

        {/* Job count and other metadata */}
        <div className="h-3 bg-gray-100 rounded w-40 animate-pulse" />
      </div>
    </div>
  );
}
