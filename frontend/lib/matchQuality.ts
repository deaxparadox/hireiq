/**
 * Sprint 3b Story 1: public match quality (no Tier A/B/C in API contracts).
 */
export type MatchQualityPublic = 'role_match' | 'skills_match' | 'explore';

export function matchQualityFromCompanyData(data: {
  match_quality?: string;
  tier?: string;
}): MatchQualityPublic {
  const mq = data.match_quality;
  if (mq === 'role_match' || mq === 'skills_match' || mq === 'explore') {
    return mq;
  }
  if (data.tier === 'A') return 'role_match';
  if (data.tier === 'B') return 'skills_match';
  return 'explore';
}
