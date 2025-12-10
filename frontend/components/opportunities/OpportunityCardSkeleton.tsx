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
export default function OpportunityCardSkeleton() {
  return (
    <div
      className="
        relative overflow-hidden rounded-2xl border border-gray-100/60
        bg-white p-5 space-y-3 shadow-sm
      "
    >
      {/* Left accent bar - default indigo for companies */}
      <div className="absolute left-0 top-0 bottom-0 w-0.5 bg-gray-200 animate-pulse" />

      {/* Header Section - Company name, industry, save button */}
      <div className="flex items-start justify-between gap-3">
        <div className="flex-1 space-y-2">
          {/* Company name */}
          <div className="h-5 bg-gray-200 rounded w-3/4 animate-pulse" />

          {/* Industry and location badges */}
          <div className="flex gap-2">
            <div className="h-6 bg-gray-100 rounded-full w-20 animate-pulse" />
            <div className="h-6 bg-gray-100 rounded-full w-24 animate-pulse" />
          </div>
        </div>

        {/* Save button placeholder */}
        <div className="h-8 w-8 bg-gray-100 rounded-full animate-pulse" />
      </div>

      {/* Value Section - "Why you'd fit" and positioning advice */}
      <div className="space-y-2 pt-2">
        {/* "Why you'd fit" header */}
        <div className="h-4 bg-gray-100 rounded w-32 animate-pulse" />

        {/* "Why you'd fit" content (2-3 lines) */}
        <div className="space-y-1.5">
          <div className="h-3.5 bg-gray-100 rounded w-full animate-pulse" />
          <div className="h-3.5 bg-gray-100 rounded w-5/6 animate-pulse" />
        </div>
      </div>

      {/* Positioning Advice Section (optional, shown during enrichment) */}
      <div className="space-y-2 pt-1">
        {/* Section header */}
        <div className="h-4 bg-gray-100 rounded w-40 animate-pulse" />

        {/* Advice items (2-3 bullet points) */}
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
