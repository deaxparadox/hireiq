// frontend/components/opportunities/__tests__/TierBadge.test.ts
// Tests for tier badge labels - ensures consistent UX across all surfaces

import {
  getTierBadgeConfig,
  isViewJobsDisabled,
  computeVerifiedStatus,
  type TierBadgeInput,
} from '../TierBadge';

describe('getTierBadgeConfig', () => {
  describe('Apply Now — role_match (and legacy Tier A)', () => {
    it('shows Apply now label with role match count', () => {
      const input: TierBadgeInput = {
        match_quality: 'role_match',
        is_verified: true,
        has_matching_jobs: true,
        matching_job_count: 5,
        has_open_jobs: true,
      };
      const config = getTierBadgeConfig(input);

      expect(config.label).toBe('Hiring · 5 role matches');
      expect(config.showPulse).toBe(true);
      expect(config.bgClass).toBe('bg-emerald-50');
      expect(config.textClass).toBe('text-emerald-700');
    });

    it('handles singular role match (legacy tier A)', () => {
      const input: TierBadgeInput = {
        tier: 'A',
        is_verified: true,
        has_matching_jobs: true,
        matching_job_count: 1,
        has_open_jobs: true,
      };
      const config = getTierBadgeConfig(input);

      expect(config.label).toBe('Hiring · 1 role match');
      expect(config.tooltip).toBe('1 open position matching your target role');
    });

    it('handles zero matching_job_count with has_matching_jobs=true', () => {
      const input: TierBadgeInput = {
        tier: 'A',
        is_verified: true,
        has_matching_jobs: true,
        matching_job_count: 0,
        has_open_jobs: true,
      };
      const config = getTierBadgeConfig(input);

      expect(config.label).toBe('Hiring · Role fit');
    });
  });

  describe('Apply Now — skills_match (and legacy Tier B)', () => {
    /**
     * TIER INVARIANT: Tier B = has skills-matching jobs by definition.
     * If a company has no jobs, backend assigns Tier C, not B.
     * Tier B always shows amber color.
     */
    it('shows Apply now skills label with amber styling', () => {
      const input: TierBadgeInput = {
        tier: 'B',
        is_verified: true,
        has_matching_jobs: true,  // Tier B always has jobs
        skills_match_job_count: 5,
        has_open_jobs: true,
      };
      const config = getTierBadgeConfig(input);

      expect(config.label).toBe('Hiring · 5 skill matches');
      // Tier B (skills match) gets a pulse to signal active hiring,
      // same as role match. The pulse colour distinguishes the two:
      // amber for skills, primary for role.
      expect(config.showPulse).toBe(true);
      expect(config.pulseColor).toBe('bg-amber-500');
      expect(config.bgClass).toBe('bg-amber-50');
      expect(config.textClass).toBe('text-amber-700');
    });

    it('uses tier_reason in tooltip when available', () => {
      const input: TierBadgeInput = {
        tier: 'B',
        is_verified: true,
        has_matching_jobs: true,
        skills_match_job_count: 3,
        tier_reason: '3 jobs using Python, React',
      };
      const config = getTierBadgeConfig(input);

      expect(config.label).toBe('Hiring · 3 jobs using Python, React');
      expect(config.tooltip).toBe('3 jobs using Python, React');
      expect(config.bgClass).toBe('bg-amber-50');
    });
  });

  describe('Tier C - explore / legacy', () => {
    it('shows explore label for Tier C before unverified fallback', () => {
      const input: TierBadgeInput = {
        tier: 'C',
        is_verified: false,
        has_matching_jobs: false,
        matching_job_count: 0,
        has_open_jobs: false,
      };
      const config = getTierBadgeConfig(input);

      expect(config.label).toBe('Company to explore');
      expect(config.bgClass).toBe('bg-blue-50');
      expect(config.textClass).toBe('text-blue-600');
    });

    it('shows "Unverified" when is_verified is false (regardless of tier)', () => {
      const input: TierBadgeInput = {
        tier: undefined, // No tier set
        is_verified: false,
        has_matching_jobs: false,
        matching_job_count: 0,
        has_open_jobs: false,
      };
      const config = getTierBadgeConfig(input);

      expect(config.label).toBe('Unverified');
    });
  });

  describe('Legacy fallback - no tier data', () => {
    it('returns Unverified when no tier fields are present', () => {
      // When no provenance data is available, default to Unverified
      const input: TierBadgeInput = {};
      const config = getTierBadgeConfig(input);

      expect(config.label).toBe('Unverified');
      expect(config.bgClass).toBe('bg-gray-50');
      expect(config.textClass).toBe('text-gray-400');
    });

    it('shows "Jobs unavailable" for verified company with no tier and no job signals', () => {
      // DB company (verified via is_verified) but no tier or job data
      const input: TierBadgeInput = {
        is_verified: true,
        // tier is undefined, no job signals - we didn't compute jobs
      };
      const config = getTierBadgeConfig(input);

      // Neutral state: don't claim "no matching jobs" when job matching didn't run
      expect(config.label).toBe('Jobs unavailable');
      expect(config.tooltip).toContain('not available');
    });

    it('shows "No matching jobs" only when job matching explicitly ran', () => {
      // DB company with explicit job signals showing 0 matches
      const input: TierBadgeInput = {
        is_verified: true,
        has_matching_jobs: false,
        matching_job_count: 0,
        // tier is undefined but job matching ran
      };
      const config = getTierBadgeConfig(input);

      // Job matching ran and returned 0 - show "No matching jobs"
      expect(config.label).toBe('No matching jobs');
      expect(config.tooltip).toContain('Verified company');
    });
  });
});

describe('isViewJobsDisabled', () => {
  it('returns true for Tier C companies', () => {
    const input: TierBadgeInput = {
      tier: 'C',
      is_verified: false,
    };
    expect(isViewJobsDisabled(input)).toBe(true);
  });

  it('returns true when is_verified is false', () => {
    const input: TierBadgeInput = {
      is_verified: false,
    };
    expect(isViewJobsDisabled(input)).toBe(true);
  });

  it('returns false for Tier A companies', () => {
    const input: TierBadgeInput = {
      tier: 'A',
      is_verified: true,
      has_matching_jobs: true,
    };
    expect(isViewJobsDisabled(input)).toBe(false);
  });

  it('returns false when match_quality is set (Apply Now)', () => {
    const input: TierBadgeInput = {
      match_quality: 'role_match',
      company_id: 'x',
    };
    expect(isViewJobsDisabled(input)).toBe(false);
  });

  it('returns false for Tier B companies (skills-matching jobs)', () => {
    /**
     * TIER INVARIANT: Tier B = has skills-matching jobs.
     * Jobs section is enabled for Tier B.
     */
    const input: TierBadgeInput = {
      tier: 'B',
      is_verified: true,
      has_matching_jobs: true,  // Tier B always has jobs
      skills_match_job_count: 3,
    };
    expect(isViewJobsDisabled(input)).toBe(false);
  });

  it('returns false when is_verified is true and tier is undefined', () => {
    // Legacy company - verified but no tier
    const input: TierBadgeInput = {
      is_verified: true,
    };
    expect(isViewJobsDisabled(input)).toBe(false);
  });
});

describe('Tier badge label consistency', () => {
  // These tests ensure the exact text labels match the product spec
  // and are consistent across all surfaces (Chat, Matches, Kanban)

  it('Role Apply Now label format', () => {
    const input: TierBadgeInput = {
      tier: 'A',
      has_matching_jobs: true,
      matching_job_count: 3,
    };
    const config = getTierBadgeConfig(input);

    expect(config.label).toMatch(/^Hiring · \d+ role matches$/);
  });

  it('Tier B label shows skills-matching jobs', () => {
    /**
     * TIER INVARIANT: Tier B = has skills-matching jobs.
     * If no skills_match_job_count, shows fallback "Jobs using your skills".
     */
    const input: TierBadgeInput = {
      tier: 'B',
      skills_match_job_count: 3,
    };
    const config = getTierBadgeConfig(input);

    expect(config.label).toBe('Hiring · 3 skill matches');
    expect(config.bgClass).toBe('bg-amber-50');
  });

  it('Tier B without count shows fallback label', () => {
    const input: TierBadgeInput = {
      tier: 'B',
      // No skills_match_job_count provided
    };
    const config = getTierBadgeConfig(input);

    expect(config.label).toBe('Hiring · Skills fit');
    expect(config.bgClass).toBe('bg-amber-50');
  });

  it('Tier C shows explore-style label', () => {
    const input: TierBadgeInput = {
      tier: 'C',
      is_verified: false,
    };
    const config = getTierBadgeConfig(input);

    expect(config.label).toBe('Company to explore');
  });
});

/**
 * VERIFICATION CONTRACT TESTS
 *
 * These tests lock the invariant: DB companies (source='db' OR company_id present)
 * should NEVER display "Unverified". This prevents false UX bug reports.
 */
describe('Verification Contract - DB companies never show Unverified', () => {
  describe('computeVerifiedStatus', () => {
    it('returns true when source is "db"', () => {
      const input: TierBadgeInput = {
        source: 'db',
        // No company_id, no is_verified
      };
      expect(computeVerifiedStatus(input)).toBe(true);
    });

    it('returns true when source is "DB" (case-insensitive)', () => {
      const input: TierBadgeInput = {
        source: 'DB',
      };
      expect(computeVerifiedStatus(input)).toBe(true);
    });

    it('returns true when source is "database" (legacy variant)', () => {
      const input: TierBadgeInput = {
        source: 'database',
      };
      expect(computeVerifiedStatus(input)).toBe(true);
    });

    it('returns true when source is "Database" (case-insensitive)', () => {
      const input: TierBadgeInput = {
        source: 'Database',
      };
      expect(computeVerifiedStatus(input)).toBe(true);
    });

    it('returns true when company_id is present', () => {
      const input: TierBadgeInput = {
        company_id: 'abc-123',
        // source is undefined, is_verified is undefined
      };
      expect(computeVerifiedStatus(input)).toBe(true);
    });

    it('returns true when is_verified is explicitly true', () => {
      const input: TierBadgeInput = {
        is_verified: true,
        // No source, no company_id
      };
      expect(computeVerifiedStatus(input)).toBe(true);
    });

    it('returns false for LLM-sourced companies without company_id', () => {
      const input: TierBadgeInput = {
        source: 'llm',
        // No company_id, no is_verified
      };
      expect(computeVerifiedStatus(input)).toBe(false);
    });

    it('returns false for unknown source variants', () => {
      // Don't over-accept - only canonical sources are trusted
      const input: TierBadgeInput = {
        source: 'supabase',
      };
      expect(computeVerifiedStatus(input)).toBe(false);
    });

    it('returns false for grounded_search source without company_id', () => {
      const input: TierBadgeInput = {
        source: 'grounded_search',
      };
      expect(computeVerifiedStatus(input)).toBe(false);
    });

    it('returns false when all fields are undefined', () => {
      const input: TierBadgeInput = {};
      expect(computeVerifiedStatus(input)).toBe(false);
    });
  });

  describe('INVARIANT: DB companies never display "Unverified"', () => {
    it('DB company with source="db" shows "Jobs unavailable", not "Unverified"', () => {
      const input: TierBadgeInput = {
        source: 'db',
        // No tier, no job signals - job matching didn't run
      };
      const config = getTierBadgeConfig(input);

      expect(config.label).not.toBe('Unverified');
      expect(config.label).toBe('Jobs unavailable');
    });

    it('DB company with source="DB" (uppercase) is verified', () => {
      const input: TierBadgeInput = {
        source: 'DB',
        // Case-insensitive matching
      };
      const config = getTierBadgeConfig(input);

      expect(config.label).not.toBe('Unverified');
      expect(config.label).toBe('Jobs unavailable');
    });

    it('DB company with source="database" is verified', () => {
      const input: TierBadgeInput = {
        source: 'database',
        // Legacy variant support
      };
      const config = getTierBadgeConfig(input);

      expect(config.label).not.toBe('Unverified');
      expect(config.label).toBe('Jobs unavailable');
    });

    it('DB company with company_id shows "Jobs unavailable", not "Unverified"', () => {
      const input: TierBadgeInput = {
        company_id: 'uuid-from-database',
        // source is undefined, no job signals
      };
      const config = getTierBadgeConfig(input);

      expect(config.label).not.toBe('Unverified');
      expect(config.label).toBe('Jobs unavailable');
    });

    it('DB company with job signals shows "No matching jobs" when 0 matches', () => {
      const input: TierBadgeInput = {
        source: 'db',
        has_matching_jobs: false,
        matching_job_count: 0,
        // Job matching ran and returned 0
      };
      const config = getTierBadgeConfig(input);

      expect(config.label).not.toBe('Unverified');
      expect(config.label).toBe('No matching jobs');
    });

    it('DB company with both source and company_id shows skills-matching status', () => {
      /**
       * TIER INVARIANT: Tier B = has skills-matching jobs.
       * DB company with Tier B shows amber badge with job count.
       */
      const input: TierBadgeInput = {
        source: 'db',
        company_id: 'uuid-from-database',
        tier: 'B',
        skills_match_job_count: 3,
      };
      const config = getTierBadgeConfig(input);

      expect(config.label).not.toBe('Unverified');
      expect(config.label).toBe('Hiring · 3 skill matches');
      expect(config.bgClass).toBe('bg-amber-50');
    });

    it('LLM company without company_id correctly shows "Unverified"', () => {
      const input: TierBadgeInput = {
        source: 'llm',
        // No company_id - truly unverified
      };
      const config = getTierBadgeConfig(input);

      expect(config.label).toBe('Unverified');
    });

    it('Tier C shows explore label even with DB provenance', () => {
      const input: TierBadgeInput = {
        tier: 'C',
        source: 'db',
      };
      const config = getTierBadgeConfig(input);

      expect(config.label).toBe('Company to explore');
    });
  });

  describe('isViewJobsDisabled uses provenance', () => {
    it('returns false for DB companies (source="db")', () => {
      const input: TierBadgeInput = {
        source: 'db',
        // No tier, no is_verified
      };
      expect(isViewJobsDisabled(input)).toBe(false);
    });

    it('returns false for companies with company_id', () => {
      const input: TierBadgeInput = {
        company_id: 'uuid-from-database',
      };
      expect(isViewJobsDisabled(input)).toBe(false);
    });

    it('returns true for LLM companies without company_id', () => {
      const input: TierBadgeInput = {
        source: 'llm',
      };
      expect(isViewJobsDisabled(input)).toBe(true);
    });
  });
});
