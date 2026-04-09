type ProfileLike = Record<string, unknown>;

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
  return hasNonEmptyValue(profile.target_role) && hasNonEmptyValue(profile.resume_skills);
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
