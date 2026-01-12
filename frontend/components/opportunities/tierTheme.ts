// frontend/components/opportunities/tierTheme.ts
// Centralized tier-based color theme for company cards
//
// Single source of truth for all tier color mappings.
// Tier A = Verified + matching jobs (green)
// Tier B = Verified, no matching jobs (amber)
// Tier C = Unverified/LLM-generated (slate)

export type Tier = 'A' | 'B' | 'C';

/**
 * Complete color scheme for a tier.
 * Only includes properties that are actually used by components.
 */
export interface TierColorScheme {
  // Card-level styling (OpportunityCard.tsx)
  accentBar: string;       // Left accent bar background
  cardBorder: string;      // Card border color on hover/focus

  // Section styling (OpportunityValueSection.tsx - "Why you'd fit" section)
  sectionBg: string;       // Section background
  sectionText: string;     // Section heading text
  iconColor: string;       // Section icon color
  leftBorder: string;      // Left border accent
  adviceText: string;      // Body text color
}

const TIER_A: TierColorScheme = {
  // Green theme - best matches (verified + matching jobs)
  accentBar: 'bg-green-500',
  cardBorder: 'border-green-200',
  sectionBg: 'bg-green-50/40',
  sectionText: 'text-green-900',
  iconColor: 'text-green-600',
  leftBorder: 'border-l-green-400',
  adviceText: 'text-green-800/90',
};

const TIER_B: TierColorScheme = {
  // Amber theme - verified but no matching jobs
  accentBar: 'bg-amber-500',
  cardBorder: 'border-amber-200',
  sectionBg: 'bg-amber-50/40',
  sectionText: 'text-amber-900',
  iconColor: 'text-amber-600',
  leftBorder: 'border-l-amber-400',
  adviceText: 'text-amber-800/90',
};

const TIER_C: TierColorScheme = {
  // Slate theme - unverified/LLM-generated
  accentBar: 'bg-slate-400',
  cardBorder: 'border-slate-200',
  sectionBg: 'bg-slate-50/40',
  sectionText: 'text-slate-900',
  iconColor: 'text-slate-600',
  leftBorder: 'border-l-slate-400',
  adviceText: 'text-slate-800/90',
};

const DEFAULT_THEME: TierColorScheme = {
  // Blue/indigo theme - fallback when tier is unknown
  accentBar: 'bg-indigo-500',
  cardBorder: 'border-indigo-200',
  sectionBg: 'bg-blue-50/40',
  sectionText: 'text-blue-900',
  iconColor: 'text-blue-600',
  leftBorder: 'border-l-blue-400',
  adviceText: 'text-blue-800/90',
};

/**
 * Get the complete color scheme for a tier.
 *
 * @param tier - Company tier (A, B, C) or undefined
 * @returns Full color scheme for consistent styling
 */
export function getTierColorScheme(tier?: Tier | string): TierColorScheme {
  switch (tier) {
    case 'A':
      return TIER_A;
    case 'B':
      return TIER_B;
    case 'C':
      return TIER_C;
    default:
      return DEFAULT_THEME;
  }
}
