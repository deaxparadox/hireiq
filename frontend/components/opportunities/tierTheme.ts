// frontend/components/opportunities/tierTheme.ts
// Centralized tier-based color theme for company cards
//
// Single source of truth for all tier color mappings.
// Tier A = Verified + matching jobs (green)
// Tier B = Verified, no matching jobs (amber)
// Tier C = Unverified/LLM-generated (blue-purple)

export type Tier = 'A' | 'B' | 'C';

/**
 * Complete color scheme for a tier.
 * Redesigned for glow effect + flat sections (no inner boxes).
 */
export interface TierColorScheme {
  // Card-level styling (OpportunityCard.tsx)
  cardBorder: string;        // Card border color on hover/focus (fallback)

  // Glow effect properties
  glowGradient: string;      // Tailwind gradient classes for the glow blob
  glowShadow: string;        // rgba() for outer box-shadow on hover
  glowStaticOpacity: number; // Static border gradient opacity (no hover)
  glowHoverOpacity: number;  // Border gradient opacity on hover

  // Section styling - FLAT (no more boxes)
  sectionText: string;       // Section heading text color
  iconColor: string;         // Section icon color
  adviceText: string;        // Body text color

  // Badge accent (for tier-specific UI hints)
  badgeAccent: string;       // Used in "Why you match" section header
}

const TIER_A: TierColorScheme = {
  // Green theme - best matches (verified + matching jobs)
  cardBorder: 'border-green-200',
  glowGradient: 'from-emerald-400 via-green-500 to-teal-500',
  glowShadow: 'rgba(16, 185, 129, 0.15)',
  glowStaticOpacity: 0.08,
  glowHoverOpacity: 0.18,
  sectionText: 'text-green-800',
  iconColor: 'text-green-600',
  adviceText: 'text-gray-700',
  badgeAccent: 'text-green-700',
};

const TIER_B: TierColorScheme = {
  // Amber theme - verified but no matching jobs
  cardBorder: 'border-amber-200',
  glowGradient: 'from-amber-400 via-yellow-500 to-orange-400',
  glowShadow: 'rgba(245, 158, 11, 0.15)',
  glowStaticOpacity: 0.08,
  glowHoverOpacity: 0.18,
  sectionText: 'text-amber-800',
  iconColor: 'text-amber-600',
  adviceText: 'text-gray-700',
  badgeAccent: 'text-amber-700',
};

const TIER_C: TierColorScheme = {
  // Blue-purple theme - unverified/LLM-generated
  cardBorder: 'border-slate-200',
  glowGradient: 'from-indigo-500 via-violet-600 to-purple-600',
  glowShadow: 'rgba(79, 70, 229, 0.18)',
  glowStaticOpacity: 0.06,
  glowHoverOpacity: 0.16,
  sectionText: 'text-gray-700',
  iconColor: 'text-gray-500',
  adviceText: 'text-gray-600',
  badgeAccent: 'text-indigo-600',
};

const DEFAULT_THEME: TierColorScheme = {
  // Indigo/purple theme - fallback when tier is unknown
  cardBorder: 'border-indigo-200',
  glowGradient: 'from-indigo-500 via-violet-600 to-purple-600',
  glowShadow: 'rgba(79, 70, 229, 0.15)',
  glowStaticOpacity: 0.06,
  glowHoverOpacity: 0.16,
  sectionText: 'text-gray-700',
  iconColor: 'text-gray-500',
  adviceText: 'text-gray-600',
  badgeAccent: 'text-indigo-600',
};

/**
 * Get the complete color scheme for a card.
 *
 * Sprint 3b Story 1: prefers Apply Now `match_quality` over legacy A/B/C letters.
 */
export function getTierColorScheme(tierOrMatch?: Tier | string): TierColorScheme {
  switch (tierOrMatch) {
    case 'role_match':
    case 'A':
      return TIER_A;
    case 'skills_match':
    case 'B':
      return TIER_B;
    case 'explore':
    case 'C':
      return TIER_C;
    default:
      return DEFAULT_THEME;
  }
}
