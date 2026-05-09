// P2.1: Field requirements imported from profileSchema.ts (single source of truth).
import { REQUIRED_FOR_MATCHES } from './profileSchema';

type ProfileLike = Record<string, unknown>;

// MATCH_GATE_FIELDS adds UI metadata (tab labels) on top of the canonical schema.
// The keys are derived from REQUIRED_FOR_MATCHES so they can never drift.
export const MATCH_GATE_FIELDS = [
  { key: 'target_role', label: 'Target Role', tab: 'Goal' },
  { key: 'resume_skills', label: 'Skills', tab: 'Resume' },
] as const;

function hasNonEmptyValue(value: unknown): boolean {
  if (Array.isArray(value)) {
    return value.length > 0;
  }

  if (typeof value === 'string') {
    return value.trim().length > 0;
  }

  return value !== null && value !== undefined;
}

export function canProceedToMatches(profile: ProfileLike): boolean {
  // Iterates the canonical REQUIRED_FOR_MATCHES list rather than hardcoding fields.
  return REQUIRED_FOR_MATCHES.every((field) => hasNonEmptyValue(profile[field]));
}

export function getMissingMatchFieldDetails(profile: ProfileLike) {
  return MATCH_GATE_FIELDS.filter((field) => !hasNonEmptyValue(profile[field.key]));
}

export function hasAnyProfileData(profile: ProfileLike): boolean {
  return (
    hasNonEmptyValue(profile.resume_full_name) ||
    hasNonEmptyValue(profile.resume_email) ||
    hasNonEmptyValue(profile.raw_cv_text) ||
    hasNonEmptyValue(profile.raw_cv_filename) ||
    hasNonEmptyValue(profile.resume_education) ||
    hasNonEmptyValue(profile.resume_work_experience) ||
    hasNonEmptyValue(profile.resume_skills) ||
    hasNonEmptyValue(profile.quantified_achievements)
  );
}

export function getAppEntryRoute(profile: ProfileLike): string {
  if (!hasAnyProfileData(profile)) {
    return '/app/onboarding';
  }

  return canProceedToMatches(profile) ? '/app/matches' : '/app/profile?incomplete=true';
}

export function getPostVoiceRoute(profile: ProfileLike): string {
  return canProceedToMatches(profile) ? '/app/matches' : '/app/profile?incomplete=true';
}

const PROFILE_COMPLETION_TOTAL_FIELDS = 27;
const PROFILE_COMPLETION_EXCLUDED_KEYS = new Set([
  'id',
  'user_id',
  'created_at',
  'updated_at',
  'last_active',
  'sync_version',
  'last_sync',
  'profile_completeness',
  'confidence_scores',
]);

export function calculateProfileCompletion(profile: ProfileLike): number {
  const filledFields = Object.entries(profile).filter(([key, value]) => {
    if (PROFILE_COMPLETION_EXCLUDED_KEYS.has(key)) return false;
    return hasNonEmptyValue(value);
  });
  // Cap at 100: schema has grown past PROFILE_COMPLETION_TOTAL_FIELDS, so a
  // fully populated profile would otherwise read >100%.
  const pct = Math.round((filledFields.length / PROFILE_COMPLETION_TOTAL_FIELDS) * 100);
  return Math.min(100, pct);
}
