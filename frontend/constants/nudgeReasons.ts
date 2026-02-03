// frontend/constants/nudgeReasons.ts
// Centralized source of truth for signup nudge reasons
// Prevents magic strings and enables consistent analytics tracking

/**
 * NUDGE_REASONS: All possible reasons to show a signup nudge modal
 *
 * - SAVE: User tried to save a company without being logged in
 * - PERSONALIZE: User tried to access personalized content (match scores, fit analysis)
 * - EXPLORE_LIMIT: User has explored beyond threshold (e.g., viewed 5+ companies)
 * - PROFILE_VIEW: User tried to view their profile or matches section
 */
export const NUDGE_REASONS = {
  SAVE: 'save',
  PERSONALIZE: 'personalize',
  EXPLORE_LIMIT: 'explore_limit',
  PROFILE_VIEW: 'profile_view',
} as const;

// Type derived from the constant object for type safety
export type NudgeReason = typeof NUDGE_REASONS[keyof typeof NUDGE_REASONS];

/**
 * Nudge metadata for analytics and UI customization
 * Maps each reason to its display configuration
 */
export const NUDGE_CONFIG: Record<NudgeReason, {
  analyticsEvent: string;
  priority: number; // Higher = more important to show
}> = {
  [NUDGE_REASONS.SAVE]: {
    analyticsEvent: 'nudge_shown_save',
    priority: 3,
  },
  [NUDGE_REASONS.PERSONALIZE]: {
    analyticsEvent: 'nudge_shown_personalize',
    priority: 2,
  },
  [NUDGE_REASONS.EXPLORE_LIMIT]: {
    analyticsEvent: 'nudge_shown_explore_limit',
    priority: 1,
  },
  [NUDGE_REASONS.PROFILE_VIEW]: {
    analyticsEvent: 'nudge_shown_profile_view',
    priority: 4,
  },
};
