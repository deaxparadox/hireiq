/** @jest-environment jsdom */

// Audit G2 added five conversion-funnel helpers to lib/analytics.ts:
//   trackMatchShown
//   trackApplicationStarted
//   trackFirstMatchAt
//   trackReturnSession
//   trackInterviewQualitySignal
//
// Each is a thin wrapper around posthog.capture. F7 adds the coverage.
//
// We test the shaping (event name + property pass-through) by spying on
// the underlying posthog client and asserting the captured payload.

import {
  trackMatchShown,
  trackApplicationStarted,
  trackFirstMatchAt,
  trackReturnSession,
  trackInterviewQualitySignal,
} from '../analytics';

const captureMock = jest.fn();

jest.mock('posthog-js', () => ({
  __esModule: true,
  default: {
    capture: (...args: unknown[]) => captureMock(...args),
  },
}));

describe('analytics funnel helpers (audit G2)', () => {
  const originalKey = process.env.NEXT_PUBLIC_POSTHOG_KEY;

  beforeEach(() => {
    process.env.NEXT_PUBLIC_POSTHOG_KEY = 'test-key';
    captureMock.mockClear();
  });

  afterAll(() => {
    process.env.NEXT_PUBLIC_POSTHOG_KEY = originalKey;
  });

  it('trackMatchShown forwards position + source + company_id + score', () => {
    trackMatchShown({
      company_id: 'co-1',
      position: 0,
      source: 'chat',
      score: 87,
    });
    expect(captureMock).toHaveBeenCalledTimes(1);
    expect(captureMock).toHaveBeenCalledWith('match_shown', {
      company_id: 'co-1',
      position: 0,
      source: 'chat',
      score: 87,
    });
  });

  it('trackMatchShown drops undefined props (avoid PostHog nulls)', () => {
    trackMatchShown({ company_id: 'co-2', position: 3, source: 'browse' });
    // No `score` in payload → trackEvent's filter removes undefined keys.
    const props = captureMock.mock.calls[0][1] as Record<string, unknown>;
    expect(props).not.toHaveProperty('score');
    expect(props.company_id).toBe('co-2');
    expect(props.source).toBe('browse');
    expect(props.position).toBe(3);
  });

  it('trackApplicationStarted requires company_id + source, allows optional job_id', () => {
    trackApplicationStarted({
      company_id: 'co-1',
      job_id: 'job-1',
      source: 'saved_company',
    });
    expect(captureMock).toHaveBeenCalledWith('application_started', {
      company_id: 'co-1',
      job_id: 'job-1',
      source: 'saved_company',
    });
  });

  it('trackFirstMatchAt forwards elapsed_ms + source', () => {
    trackFirstMatchAt({ elapsed_ms: 1842, source: 'chat' });
    expect(captureMock).toHaveBeenCalledWith('first_match_at', {
      elapsed_ms: 1842,
      source: 'chat',
    });
  });

  it('trackReturnSession encodes null days_since_last as -1', () => {
    trackReturnSession({ days_since_last_session: null });
    expect(captureMock).toHaveBeenCalledWith('return_session', {
      days_since_last_session: -1,
    });
  });

  it('trackReturnSession passes through a numeric days value', () => {
    trackReturnSession({ days_since_last_session: 7 });
    expect(captureMock).toHaveBeenCalledWith('return_session', {
      days_since_last_session: 7,
    });
  });

  it('trackInterviewQualitySignal forwards credibility + dimensions', () => {
    trackInterviewQualitySignal({
      credibility_score: 87,
      dimensions_complete: 6,
    });
    expect(captureMock).toHaveBeenCalledWith('interview_quality_signal', {
      credibility_score: 87,
      dimensions_complete: 6,
    });
  });
});
