import {
  canProceedToMatches,
  getAppEntryRoute,
  getPostVoiceRoute,
  hasAnyProfileData,
} from '../profileJourney';

describe('profileJourney', () => {
  describe('canProceedToMatches', () => {
    it('returns true when target_role and resume_skills array are present', () => {
      expect(
        canProceedToMatches({
          target_role: 'Product Manager',
          resume_skills: ['Roadmapping', 'SQL'],
        })
      ).toBe(true);
    });

    it('returns true when resume_skills is a non-empty string', () => {
      expect(
        canProceedToMatches({
          target_role: 'Designer',
          resume_skills: 'Figma, UX research',
        })
      ).toBe(true);
    });

    it('returns false when target_role is missing', () => {
      expect(
        canProceedToMatches({
          resume_skills: ['Python'],
        })
      ).toBe(false);
    });

    it('returns false when resume_skills is empty', () => {
      expect(
        canProceedToMatches({
          target_role: 'Engineer',
          resume_skills: [],
        })
      ).toBe(false);
    });
  });

  describe('hasAnyProfileData', () => {
    it('returns false for an empty profile', () => {
      expect(hasAnyProfileData({})).toBe(false);
    });

    it('returns true when CV-prefill data exists without target_role', () => {
      expect(
        hasAnyProfileData({
          raw_cv_text: 'Experienced software engineer...',
          resume_work_experience: [{ company: 'Acme' }],
        })
      ).toBe(true);
    });

    it('returns false when only current_role exists', () => {
      expect(
        hasAnyProfileData({
          current_role: 'Software Engineer',
        })
      ).toBe(false);
    });
  });

  describe('getAppEntryRoute', () => {
    it('routes new users to onboarding', () => {
      expect(getAppEntryRoute({})).toBe('/app/onboarding');
    });

    it('routes complete users to matches', () => {
      expect(
        getAppEntryRoute({
          target_role: 'Engineer',
          resume_skills: ['TypeScript'],
        })
      ).toBe('/app/matches');
    });

    it('routes incomplete users to the incomplete profile flow', () => {
      expect(
        getAppEntryRoute({
          current_role: 'Engineer',
          resume_skills: ['TypeScript'],
        })
      ).toBe('/app/profile?incomplete=true');
    });
  });

  describe('getPostVoiceRoute', () => {
    it('routes complete users to matches after voice', () => {
      expect(
        getPostVoiceRoute({
          target_role: 'Engineer',
          resume_skills: ['Python'],
        })
      ).toBe('/app/matches');
    });

    it('routes incomplete users back to the profile recovery flow after voice', () => {
      expect(
        getPostVoiceRoute({
          target_role: 'Engineer',
          resume_skills: [],
        })
      ).toBe('/app/profile?incomplete=true');
    });
  });
});
