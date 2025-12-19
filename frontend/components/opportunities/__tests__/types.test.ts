// frontend/components/opportunities/__tests__/types.test.ts

import { formatIndustryFit, IndustryFit } from '../types';

describe('formatIndustryFit', () => {
  it('returns empty string for undefined fit', () => {
    expect(formatIndustryFit(undefined)).toBe('');
  });

  it('formats numeric employment_share as percentage', () => {
    const fit: IndustryFit = {
      fit_category: 'primary',
      employment_share: 0.35,
    };
    expect(formatIndustryFit(fit)).toBe('35% employment share');
  });

  it('handles null weight gracefully - no percentage shown', () => {
    const fit: IndustryFit = {
      fit_category: 'primary',
      employment_share: null,
    };
    const result = formatIndustryFit(fit);

    // Should NOT contain a percentage
    expect(result).not.toContain('%');
    // Should have qualitative text
    expect(result).toBe('Commonly associated');
  });

  it('handles undefined weight gracefully', () => {
    const fit: IndustryFit = {
      fit_category: 'secondary',
      // employment_share is undefined
    };
    const result = formatIndustryFit(fit);

    expect(result).not.toContain('%');
    expect(result).toBe('Growing opportunity');
  });

  it('shows cross-industry text for that category', () => {
    const fit: IndustryFit = {
      fit_category: 'cross_industry',
      employment_share: null,
    };
    expect(formatIndustryFit(fit)).toBe('Cross-industry move');
  });

  it('uses correct wording - NOT "match %"', () => {
    const fit: IndustryFit = {
      fit_category: 'primary',
      employment_share: 0.45,
    };
    const result = formatIndustryFit(fit);

    // Correct wording
    expect(result).toContain('employment share');
    // NOT match/fit percentage
    expect(result).not.toContain('match');
    expect(result).not.toContain('fit');
  });

  it('rounds percentages correctly', () => {
    const fit: IndustryFit = {
      fit_category: 'primary',
      employment_share: 0.333,
    };
    expect(formatIndustryFit(fit)).toBe('33% employment share');
  });
});
