// frontend/components/opportunities/TierBadge.tsx
// Single source of truth for tier badge rendering
// Used by OpportunityCardHeader and KanbanCompanyList

'use client';

import React from 'react';

export interface TierBadgeInput {
  tier?: 'A' | 'B' | 'C';
  is_verified?: boolean;
  has_matching_jobs?: boolean;
  matching_job_count?: number;  // DEPRECATED: Use role_match_job_count + skills_match_job_count
  has_open_jobs?: boolean;
  // Provenance fields for verified status computation
  source?: 'db' | 'llm' | string;
  company_id?: string;
  // Eligibility class job counts (GPT 5.2 - Career Intelligence Matching)
  role_match_job_count?: number;  // Jobs matching user's target ROLE (Tier A)
  skills_match_job_count?: number;  // Jobs using user's SKILLS (Tier B)
  tier_reason?: string;  // Human-readable tier reason from backend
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
 * CAREER INTELLIGENCE MATCHING (GPT 5.2):
 * - Tier A: "Jobs For You" - shows role_match_job_count with honest label
 * - Tier B: "Jobs Using Your Skills" - shows skills_match_job_count
 * - Tier C: "Companies to Explore" - career intelligence/unverified
 *
 * KEY INVARIANT: DB companies (source='db' OR company_id present) should
 * NEVER display "Unverified". They should show job-related status instead.
 */
export function getTierBadgeConfig(input: TierBadgeInput): TierBadgeOutput {
  const {
    tier,
    has_matching_jobs,
    matching_job_count,
    has_open_jobs,
    role_match_job_count,
    skills_match_job_count,
    tier_reason
  } = input;

  // Compute verified status from provenance fields
  const isVerified = computeVerifiedStatus(input);

  // Tier A: "Jobs For You" - Role matches (HONEST LABEL per GPT 5.2)
  if (tier === 'A' && has_matching_jobs) {
    // Prefer new role_match_job_count, fallback to matching_job_count
    const count = role_match_job_count ?? matching_job_count ?? 0;

    // Use tier_reason from backend if available, otherwise construct label
    // tier_reason is more honest: "3 jobs for QA Engineers" vs "3 matching"
    const label = tier_reason || `${count} role match${count !== 1 ? 'es' : ''}`;

    return {
      label: label,
      bgClass: 'bg-emerald-50',
      textClass: 'text-emerald-700',
      borderClass: 'border-emerald-100',
      tooltip: `${count} open position${count !== 1 ? 's' : ''} matching your target role`,
      showPulse: true,
    };
  }

  // Tier B: "Jobs Using Your Skills" - Skills matches (HONEST LABEL per GPT 5.2)
  if (tier === 'B') {
    // Check if we have skills matches
    const skillsCount = skills_match_job_count ?? 0;

    if (has_open_jobs || skillsCount > 0) {
      // Use tier_reason from backend if available (e.g., "5 jobs using Python, React")
      const label = tier_reason ||
        (skillsCount > 0 ? `${skillsCount} using your skills` : 'Hiring, different roles');

      return {
        label: label,
        bgClass: 'bg-amber-50',
        textClass: 'text-amber-700',
        borderClass: 'border-amber-100',
        tooltip: tier_reason || 'Company has jobs using your skills, but not your target role',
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

  // Tier C: "Companies to Explore" - Career intelligence (GPT 5.2)
  // Shows why this company is worth exploring even without direct job matches
  if (tier === 'C') {
    // Use tier_reason from backend if available (e.g., "Adjacent to EV Charging")
    const label = tier_reason || 'Company to explore';

    return {
      label: label,
      bgClass: 'bg-blue-50',
      textClass: 'text-blue-600',
      borderClass: 'border-blue-100',
      tooltip: tier_reason || 'Interesting company in your space - worth watching',
    };
  }

  // Truly unverified (no tier, not in database): show "Unverified"
  if (!isVerified) {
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
 * TIER DEFINITIONS:
 * - Tier A: Role-matching jobs → SHOW jobs (Apply Now)
 * - Tier B: Skills-matching jobs → SHOW jobs (different role, but uses your skills)
 * - Tier C: No matching jobs OR unverified → HIDE jobs (Connect Anyway)
 *
 * Jobs are also disabled for unverified companies (not in our DB).
 */
export function isViewJobsDisabled(input: TierBadgeInput): boolean {
  const isVerified = computeVerifiedStatus(input);

  // Tier C: No matching jobs - hide jobs section
  // These companies have jobs but none match user's role OR skills
  if (input.tier === 'C') {
    return true;
  }

  // Unverified companies also don't show jobs
  return !isVerified;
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
