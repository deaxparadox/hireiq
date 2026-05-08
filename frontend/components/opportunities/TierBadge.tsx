// frontend/components/opportunities/TierBadge.tsx
// Single source of truth for tier badge rendering
// Used by OpportunityCardHeader and KanbanCompanyList

'use client';

import React from 'react';

export interface TierBadgeInput {
  /** Sprint 3b Story 1: preferred over legacy tier letter */
  match_quality?: 'role_match' | 'skills_match' | 'explore';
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
  tier_c_fallback?: boolean;  // Tier C fallback: no A/B matches, showing nearby companies
}

export interface TierBadgeOutput {
  label: string;
  bgClass: string;
  textClass: string;
  borderClass: string;
  tooltip?: string;
  showPulse?: boolean;  // Pulse dot indicating hiring/activity
  pulseColor?: string;  // Tailwind bg-* class for the dot. Defaults to bg-emerald-500.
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
 * Sprint 3b Story 1 (Apply Now):
 * - role_match: strong role / O*NET-aligned open roles
 * - skills_match: open roles using your skills (weaker role line-up)
 * Legacy tier A/B/C still supported for saved Kanban data.
 *
 * KEY INVARIANT: DB companies (source='db' OR company_id present) should
 * NEVER display "Unverified". They should show job-related status instead.
 */
export function getTierBadgeConfig(input: TierBadgeInput): TierBadgeOutput {
  const {
    match_quality,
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

  const isRoleApply =
    match_quality === 'role_match' ||
    (tier === 'A' && has_matching_jobs !== false);
  const isSkillsApply = match_quality === 'skills_match' || tier === 'B';
  const isExplore = match_quality === 'explore';

  // Apply Now — role match quality
  if (isRoleApply) {
    const count = role_match_job_count ?? matching_job_count ?? 0;
    // Use backend tier_reason when available — it distinguishes
    // "N open positions" (industry-focused) from "N jobs for Role"
    // (role-focused) automatically.
    const label = tier_reason
      ? `Hiring · ${tier_reason}`
      : count > 0
        ? `Hiring · ${count} role match${count !== 1 ? 'es' : ''}`
        : 'Hiring · Role fit';

    return {
      label,
      bgClass: 'bg-emerald-50',
      textClass: 'text-emerald-700',
      borderClass: 'border-emerald-100',
      tooltip:
        tier_reason ||
        `${count} open position${count !== 1 ? 's' : ''} matching your target role`,
      showPulse: true,
    };
  }

  // Apply Now — skills match quality
  if (isSkillsApply) {
    const skillsCount = skills_match_job_count ?? 0;
    const label = tier_reason
      ? `Hiring · ${tier_reason}`
      : skillsCount > 0
        ? `Hiring · ${skillsCount} skill match${skillsCount !== 1 ? 'es' : ''}`
        : 'Hiring · Skills fit';

    return {
      label,
      bgClass: 'bg-amber-50',
      textClass: 'text-amber-700',
      borderClass: 'border-amber-100',
      tooltip:
        tier_reason ||
        'Open roles use your skills; role title may differ from your target role',
      showPulse: true,
      pulseColor: 'bg-amber-500',
    };
  }

  // Verified company without Apply Now / tier data: check if job matching actually ran
  // UI CONTRACT: Only show "No matching jobs" when we KNOW job matching ran and returned 0
  if (isVerified && !tier && !match_quality) {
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

  // Tier C fallback: no A/B matches found, but company has open jobs in user's area
  if (input.tier_c_fallback && tier === 'C') {
    return {
      label: 'Hiring · No role match',
      bgClass: 'bg-sky-50',
      textClass: 'text-sky-700',
      borderClass: 'border-sky-100',
      tooltip: tier_reason
        ? `${tier_reason} — worth exploring even though none match your target role`
        : 'This company is hiring but has no openings matching your target role',
    };
  }

  // Explore (public) / legacy Tier C — career intelligence, no Apply Now job line-up
  if (isExplore || tier === 'C') {
    // Use tier_reason from backend if available (e.g., "Adjacent to EV Charging")
    const label = tier_reason || 'Company to explore';

    return {
      label: label,
      bgClass: 'bg-blue-50',
      textClass: 'text-blue-600',
      borderClass: 'border-blue-100',
      tooltip: tier_reason || 'Interesting company in your space - worth watching',
      showPulse: true,
      pulseColor: 'bg-blue-400',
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

  if (
    input.match_quality === 'role_match' ||
    input.match_quality === 'skills_match' ||
    input.tier === 'A' ||
    input.tier === 'B'
  ) {
    return false;
  }

  if (input.match_quality === 'explore' || input.tier === 'C') {
    return true;
  }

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
      className={`inline-flex max-w-full min-w-0 items-center gap-1 rounded-md font-medium border font-card ${config.bgClass} ${config.textClass} ${config.borderClass} ${sizeClass}`}
      title={config.tooltip}
    >
      {config.showPulse && (
        <span className={`h-1.5 w-1.5 shrink-0 rounded-full animate-pulse ${config.pulseColor || 'bg-emerald-500'}`} />
      )}
      <span className="min-w-0 text-left leading-snug line-clamp-2">{config.label}</span>
    </span>
  );
}
