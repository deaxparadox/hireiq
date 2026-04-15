/**
 * Frontend mirror of backend/models/profile_schema.py.
 *
 * P2.1: Single source of truth for profile field requirements across the
 * frontend. Stays in sync with the backend definition by convention --
 * if you change one, change the other and bump SCHEMA_VERSION in both.
 *
 * Tests should pin SCHEMA_VERSION in both files to detect drift.
 */

export const SCHEMA_VERSION = '2026-04-14.1';

/**
 * Tier 1: Matches Gate.
 * Profile must have BOTH of these (non-empty) to access /app/matches.
 * Backend equivalent: REQUIRED_FOR_MATCHES in profile_schema.py.
 */
export const REQUIRED_FOR_MATCHES = ['target_role', 'resume_skills'] as const;

/**
 * Tier 2: Full Profile.
 * Voice agent collects all of these before considering the session complete.
 * Backend equivalent: REQUIRED_FOR_FULL_PROFILE in profile_schema.py.
 */
export const REQUIRED_FOR_FULL_PROFILE = [
  'resume_full_name',
  'resume_email',
  'current_role',
  'target_role',          // also in REQUIRED_FOR_MATCHES
  'target_industry',
  'target_location',
  'remote_preference',
  'deal_breakers',
  'resume_skills',        // also in REQUIRED_FOR_MATCHES
] as const;

/**
 * Tier 3: Optional fields.
 * Collected if conversation flows naturally; absence does NOT block matches.
 * Backend equivalent: OPTIONAL_FIELDS in profile_schema.py.
 */
export const OPTIONAL_FIELDS = [
  'target_company_type',
  'availability_to_start',
  'visa_sponsorship_required',
  'working_language_pref',
  'min_salary_fulltime',
  'target_salary',
  'career_priority',
  'years_experience',
] as const;

export const ALL_PROFILE_FIELDS = [
  ...REQUIRED_FOR_FULL_PROFILE,
  ...OPTIONAL_FIELDS,
] as const;

/**
 * Human-friendly labels for UI.
 * Backend equivalent: FIELD_DISPLAY_NAMES in profile_schema.py.
 */
export const FIELD_DISPLAY_NAMES: Record<string, string> = {
  resume_full_name: 'full name',
  resume_email: 'email address',
  current_role: 'current role',
  target_role: 'target role',
  target_industry: 'target industry',
  target_location: 'preferred location',
  remote_preference: 'remote/hybrid/onsite preference',
  deal_breakers: 'deal-breakers',
  resume_skills: 'key skills',
  target_company_type: 'preferred company type',
  availability_to_start: 'availability to start',
  visa_sponsorship_required: 'visa sponsorship requirement',
  working_language_pref: 'working language preference',
  min_salary_fulltime: 'minimum salary',
  target_salary: 'target salary',
  career_priority: 'career priority',
  years_experience: 'years of experience',
};

export function getDisplayName(field: string): string {
  return FIELD_DISPLAY_NAMES[field] ?? field;
}

export type ProfileField = (typeof ALL_PROFILE_FIELDS)[number];
