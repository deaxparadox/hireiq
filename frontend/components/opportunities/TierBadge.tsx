// frontend/components/opportunities/TierBadge.tsx
// Single source of truth for tier badge rendering
// Used by OpportunityCardHeader and KanbanCompanyList

'use client';

import React from 'react';

export interface TierBadgeInput {
  tier?: 'A' | 'B' | 'C';
  is_verified?: boolean;
  has_matching_jobs?: boolean;
  matching_job_count?: number;
  has_open_jobs?: boolean;
}

export interface TierBadgeOutput {
  label: string;
  bgClass: string;
  textClass: string;
  borderClass: string;
  tooltip?: string;
  showPulse?: boolean;  // Green pulse dot for actively hiring
}

/**
 * Get tier badge configuration from company tier fields.
 *
 * Canonical tier badge logic - DO NOT DUPLICATE this logic elsewhere.
 * All surfaces (Chat, Matches, Kanban) must use this function.
 */
export function getTierBadgeConfig(input: TierBadgeInput): TierBadgeOutput {
  const { tier, is_verified, has_matching_jobs, matching_job_count, has_open_jobs } = input;

  // Tier A: Verified + has matching jobs
  if (tier === 'A' && has_matching_jobs) {
    const count = matching_job_count || 0;
    return {
      label: `Hiring · ${count} matching`,
      bgClass: 'bg-emerald-50',
      textClass: 'text-emerald-700',
      borderClass: 'border-emerald-100',
      tooltip: `${count} open position${count !== 1 ? 's' : ''} matching your profile`,
      showPulse: true,
    };
  }

  // Tier B: Verified, check if has open jobs
  if (tier === 'B') {
    if (has_open_jobs) {
      // Has jobs but none match user intent
      return {
        label: 'Hiring, no roles match',
        bgClass: 'bg-amber-50',
        textClass: 'text-amber-700',
        borderClass: 'border-amber-100',
        tooltip: 'Company is hiring, but current openings don\'t match your criteria',
      };
    } else {
      // No open jobs
      return {
        label: 'Not currently hiring',
        bgClass: 'bg-gray-50',
        textClass: 'text-gray-500',
        borderClass: 'border-gray-200',
        tooltip: 'No open positions in the last 60 days',
      };
    }
  }

  // Tier C: Unverified prospect
  if (tier === 'C' || is_verified === false) {
    return {
      label: 'Unverified',
      bgClass: 'bg-gray-50',
      textClass: 'text-gray-400',
      borderClass: 'border-gray-200',
      tooltip: 'Company not in our verified database - job listings unavailable',
    };
  }

  // Fallback: No tier data (legacy)
  return {
    label: '',
    bgClass: '',
    textClass: '',
    borderClass: '',
  };
}

/**
 * Check if View Jobs should be disabled for this company.
 *
 * View Jobs is disabled for Tier C / unverified companies.
 */
export function isViewJobsDisabled(input: TierBadgeInput): boolean {
  return input.tier === 'C' || input.is_verified === false;
}

/**
 * TierBadge component - renders the badge with consistent styling.
 */
export default function TierBadge({
  input,
  size = 'sm'
}: {
  input: TierBadgeInput;
  size?: 'xs' | 'sm';
}) {
  const config = getTierBadgeConfig(input);

  if (!config.label) return null;

  const sizeClass = size === 'xs'
    ? 'text-xs px-2 py-0.5'
    : 'text-xs px-2 py-1';

  return (
    <span
      className={`inline-flex items-center gap-1 rounded-md font-medium border ${config.bgClass} ${config.textClass} ${config.borderClass} ${sizeClass}`}
      title={config.tooltip}
    >
      {config.showPulse && (
        <span className="w-1.5 h-1.5 rounded-full bg-emerald-500 animate-pulse" />
      )}
      {config.label}
    </span>
  );
}
