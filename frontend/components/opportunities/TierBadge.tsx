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
  // Provenance fields for verified status computation
  source?: 'db' | 'llm' | string;
  company_id?: string;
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
 * Canonical DB source values (case-insensitive).
 * Only accept known database sources - don't over-accept variants.
 */
const CANONICAL_DB_SOURCES = new Set(['db', 'database']);

/**
 * Compute verified status from provenance fields.
 *
 * A company is "verified" if:
 * 1. source is a canonical DB source ('db', 'database'), OR
 * 2. company_id is present (has a database ID)
 *
 * This is independent of job availability.
 *
 * UI CONTRACT:
 * - Verified if: company_id present OR source in {'db','database'}
 * - Unverified if: Tier C OR (!company_id AND source==='llm')
 */
export function computeVerifiedStatus(input: TierBadgeInput): boolean {
  const { source, company_id, is_verified } = input;

  // Primary: check company_id (strongest signal)
  if (company_id && company_id.length > 0) {
    return true;
  }

  // Secondary: check canonical DB sources (case-insensitive)
  if (source && CANONICAL_DB_SOURCES.has(source.toLowerCase())) {
    return true;
  }

  // Fallback: use legacy is_verified field if set
  if (is_verified !== undefined) {
    return is_verified;
  }

  // Default: unverified
  return false;
}

/**
 * Get tier badge configuration from company tier fields.
 *
 * Canonical tier badge logic - DO NOT DUPLICATE this logic elsewhere.
 * All surfaces (Chat, Matches, Kanban) must use this function.
 *
 * KEY INVARIANT: DB companies (source='db' OR company_id present) should
 * NEVER display "Unverified". They should show job-related status instead.
 */
export function getTierBadgeConfig(input: TierBadgeInput): TierBadgeOutput {
  const { tier, has_matching_jobs, matching_job_count, has_open_jobs } = input;

  // Compute verified status from provenance fields
  const isVerified = computeVerifiedStatus(input);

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

  // Verified company without tier data: check if job matching actually ran
  // UI CONTRACT: Only show "No matching jobs" when we KNOW job matching ran and returned 0
  if (isVerified && !tier) {
    // Check for explicit job signals indicating job matching ran
    const jobMatchingRan = (
      has_matching_jobs !== undefined ||  // Explicit boolean from backend
      matching_job_count !== undefined || // Explicit count from backend
      has_open_jobs !== undefined         // Job availability signal
    );

    if (jobMatchingRan && !has_matching_jobs && matching_job_count === 0) {
      // Job matching ran and found 0 matches
      return {
        label: 'No matching jobs',
        bgClass: 'bg-gray-50',
        textClass: 'text-gray-500',
        borderClass: 'border-gray-200',
        tooltip: 'Verified company - no open positions matching your criteria',
      };
    }

    // Job matching didn't run (no job signals) - use neutral state
    // Don't claim "no matching jobs" when we simply didn't check
    return {
      label: 'Jobs unavailable',
      bgClass: 'bg-gray-50',
      textClass: 'text-gray-400',
      borderClass: 'border-gray-200',
      tooltip: 'Job information not available for this company',
    };
  }

  // Tier C OR truly unverified: show "Unverified"
  // Only show this for companies NOT in our database (source !== 'db', no company_id)
  if (tier === 'C' || !isVerified) {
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
 * View Jobs is disabled for truly unverified companies (not in our DB).
 * Uses computeVerifiedStatus to determine verified state from provenance.
 */
export function isViewJobsDisabled(input: TierBadgeInput): boolean {
  const isVerified = computeVerifiedStatus(input);
  return input.tier === 'C' || !isVerified;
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
