import { isAnalyticsEnabled } from '../analytics';

describe('analytics consent gate', () => {
  const originalPosthogKey = process.env.NEXT_PUBLIC_POSTHOG_KEY;

  beforeEach(() => {
    process.env.NEXT_PUBLIC_POSTHOG_KEY = 'test-key';
    window.localStorage.clear();
  });

  afterEach(() => {
    process.env.NEXT_PUBLIC_POSTHOG_KEY = originalPosthogKey;
  });

  it('returns false when analytics consent has not been granted', () => {
    expect(isAnalyticsEnabled()).toBe(false);
  });

  it('returns true when a stored settings opt-in exists', () => {
    window.localStorage.setItem(
      'user-settings',
      JSON.stringify({ allowDataCollection: true })
    );

    expect(isAnalyticsEnabled()).toBe(true);
  });
});
