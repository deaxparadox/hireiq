// frontend/components/opportunities/__tests__/TierBadge.test.ts
// Tests for tier badge labels - ensures consistent UX across all surfaces

import {
  getTierBadgeConfig,
  isViewJobsDisabled,
  type TierBadgeInput,
} from '../TierBadge';

describe('getTierBadgeConfig', () => {
  describe('Tier A - Verified with matching jobs', () => {
    it('shows "Hiring · X matching" for Tier A companies', () => {
      const input: TierBadgeInput = {
        tier: 'A',
        is_verified: true,
        has_matching_jobs: true,
        matching_job_count: 5,
        has_open_jobs: true,
      };
      const config = getTierBadgeConfig(input);

      expect(config.label).toBe('Hiring · 5 matching');
      expect(config.showPulse).toBe(true);
      expect(config.bgClass).toBe('bg-emerald-50');
      expect(config.textClass).toBe('text-emerald-700');
    });

    it('handles singular matching job correctly', () => {
      const input: TierBadgeInput = {
        tier: 'A',
        is_verified: true,
        has_matching_jobs: true,
        matching_job_count: 1,
        has_open_jobs: true,
      };
      const config = getTierBadgeConfig(input);

      expect(config.label).toBe('Hiring · 1 matching');
      expect(config.tooltip).toBe('1 open position matching your profile');
    });

    it('handles zero matching_job_count with has_matching_jobs=true', () => {
      // Edge case: has_matching_jobs is true but count is 0 (shouldn't happen but test defensive code)
      const input: TierBadgeInput = {
        tier: 'A',
        is_verified: true,
        has_matching_jobs: true,
        matching_job_count: 0,
        has_open_jobs: true,
      };
      const config = getTierBadgeConfig(input);

      expect(config.label).toBe('Hiring · 0 matching');
    });
  });

  describe('Tier B - Verified, hiring but no matching jobs', () => {
    it('shows "Hiring, no roles match" when has_open_jobs is true', () => {
      const input: TierBadgeInput = {
        tier: 'B',
        is_verified: true,
        has_matching_jobs: false,
        matching_job_count: 0,
        has_open_jobs: true,
      };
      const config = getTierBadgeConfig(input);

      expect(config.label).toBe('Hiring, no roles match');
      expect(config.showPulse).toBeUndefined();
      expect(config.bgClass).toBe('bg-amber-50');
      expect(config.textClass).toBe('text-amber-700');
      expect(config.tooltip).toContain("don't match your criteria");
    });

    it('shows "Not currently hiring" when has_open_jobs is false', () => {
      const input: TierBadgeInput = {
        tier: 'B',
        is_verified: true,
        has_matching_jobs: false,
        matching_job_count: 0,
        has_open_jobs: false,
      };
      const config = getTierBadgeConfig(input);

      expect(config.label).toBe('Not currently hiring');
      expect(config.showPulse).toBeUndefined();
      expect(config.bgClass).toBe('bg-gray-50');
      expect(config.textClass).toBe('text-gray-500');
      expect(config.tooltip).toContain('No open positions');
    });
  });

  describe('Tier C - Unverified prospect', () => {
    it('shows "Unverified" for Tier C companies', () => {
      const input: TierBadgeInput = {
        tier: 'C',
        is_verified: false,
        has_matching_jobs: false,
        matching_job_count: 0,
        has_open_jobs: false,
      };
      const config = getTierBadgeConfig(input);

      expect(config.label).toBe('Unverified');
      expect(config.bgClass).toBe('bg-gray-50');
      expect(config.textClass).toBe('text-gray-400');
      expect(config.tooltip).toContain('not in our verified database');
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
    it('returns empty config when no tier fields are present', () => {
      const input: TierBadgeInput = {};
      const config = getTierBadgeConfig(input);

      expect(config.label).toBe('');
      expect(config.bgClass).toBe('');
      expect(config.textClass).toBe('');
    });

    it('returns empty config for verified company with no tier assigned', () => {
      const input: TierBadgeInput = {
        is_verified: true,
        // tier is undefined - legacy company without tiering
      };
      const config = getTierBadgeConfig(input);

      expect(config.label).toBe('');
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

  it('returns false for Tier B companies (even without jobs)', () => {
    const input: TierBadgeInput = {
      tier: 'B',
      is_verified: true,
      has_matching_jobs: false,
      has_open_jobs: false,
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

  it('Tier A label matches spec exactly', () => {
    const input: TierBadgeInput = {
      tier: 'A',
      has_matching_jobs: true,
      matching_job_count: 3,
    };
    const config = getTierBadgeConfig(input);

    // Format: "Hiring · X matching" - NOT "Hiring - 3 matching jobs" or variants
    expect(config.label).toMatch(/^Hiring · \d+ matching$/);
  });

  it('Tier B (with jobs) label matches spec exactly', () => {
    const input: TierBadgeInput = {
      tier: 'B',
      has_open_jobs: true,
    };
    const config = getTierBadgeConfig(input);

    // Exact text - NOT "Hiring, no match" or "Hiring but no roles match"
    expect(config.label).toBe('Hiring, no roles match');
  });

  it('Tier B (no jobs) label matches spec exactly', () => {
    const input: TierBadgeInput = {
      tier: 'B',
      has_open_jobs: false,
    };
    const config = getTierBadgeConfig(input);

    // Exact text - NOT "Not hiring" or "No open positions"
    expect(config.label).toBe('Not currently hiring');
  });

  it('Tier C label matches spec exactly', () => {
    const input: TierBadgeInput = {
      tier: 'C',
      is_verified: false,
    };
    const config = getTierBadgeConfig(input);

    // Exact text - NOT "Not verified" or "Unknown"
    expect(config.label).toBe('Unverified');
  });
});
