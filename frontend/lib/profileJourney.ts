type ProfileLike = Record<string, unknown>;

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

export function hasAnyProfileData(profile: ProfileLike): boolean {
  return (
    hasNonEmptyValue(profile.target_role) ||
    hasNonEmptyValue(profile.current_role) ||
    hasNonEmptyValue(profile.resume_work_experience) ||
    hasNonEmptyValue(profile.resume_skills)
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
