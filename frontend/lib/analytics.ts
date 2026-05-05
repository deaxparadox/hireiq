/**
 * Analytics (PostHog) helpers. No PII in event names or properties.
 * No-op when NEXT_PUBLIC_POSTHOG_KEY is not set.
 */

import posthog from 'posthog-js';
import type { NextWebVitalsMetric } from 'next/app';

const isClient = typeof window !== 'undefined';
const USER_SETTINGS_STORAGE_KEY = 'user-settings';

function hasAnalyticsConsent(): boolean {
  if (!isClient) return false;

  try {
    const stored = window.localStorage.getItem(USER_SETTINGS_STORAGE_KEY);
    if (!stored) return false;
    const parsed = JSON.parse(stored) as { allowDataCollection?: boolean };
    return parsed.allowDataCollection === true;
  } catch {
    return false;
  }
}

export function isAnalyticsEnabled(): boolean {
  return isClient && !!process.env.NEXT_PUBLIC_POSTHOG_KEY && hasAnalyticsConsent();
}

export function getPostHog(): typeof posthog | null {
  if (!isClient || !process.env.NEXT_PUBLIC_POSTHOG_KEY) return null;
  return posthog;
}

/**
 * Track a custom event. Only pass non-PII properties (counts, ids, booleans).
 */
export function trackEvent(
  eventName: string,
  properties?: Record<string, string | number | boolean | undefined>
): void {
  if (!isClient) return;
  const client = getPostHog();
  if (!client) return;
  const safe = properties
    ? Object.fromEntries(
        Object.entries(properties).filter(
          ([_, v]) => v !== undefined && v !== null
        )
      )
    : undefined;
  client.capture(eventName, safe);
}

/**
 * Track a page view (path). Call from client when route changes.
 */
export function trackPageView(path: string, options?: { title?: string }): void {
  if (!isClient) return;
  const client = getPostHog();
  if (!client) return;
  client.capture('$pageview', {
    $current_url: path.startsWith('http') ? path : `${window.location.origin}${path}`,
    ...(options?.title && { title: options.title }),
  });
}

type WebVitalRating = 'good' | 'needs-improvement' | 'poor';

function getWebVitalRating(metric: NextWebVitalsMetric): WebVitalRating {
  const value = metric.value;

  switch (metric.name) {
    case 'CLS':
      if (value <= 0.1) return 'good';
      if (value <= 0.25) return 'needs-improvement';
      return 'poor';
    case 'FID':
      if (value <= 100) return 'good';
      if (value <= 300) return 'needs-improvement';
      return 'poor';
    case 'INP':
      if (value <= 200) return 'good';
      if (value <= 500) return 'needs-improvement';
      return 'poor';
    case 'LCP':
      if (value <= 2500) return 'good';
      if (value <= 4000) return 'needs-improvement';
      return 'poor';
    case 'FCP':
      if (value <= 1800) return 'good';
      if (value <= 3000) return 'needs-improvement';
      return 'poor';
    case 'TTFB':
      if (value <= 800) return 'good';
      if (value <= 1800) return 'needs-improvement';
      return 'poor';
    default:
      return 'good';
  }
}

function normalizeWebVitalValue(metric: NextWebVitalsMetric): number {
  if (metric.name === 'CLS') {
    return Math.round(metric.value * 1000) / 1000;
  }

  return Math.round(metric.value);
}

/**
 * Track Core Web Vitals from Next.js. Values are rounded to keep payloads small
 * and avoid accidental high-cardinality data.
 */
export function trackWebVital(metric: NextWebVitalsMetric): void {
  if (!isAnalyticsEnabled()) return;

  trackEvent('web_vital', {
    metric_id: metric.id,
    metric_name: metric.name,
    metric_label: metric.label,
    metric_value: normalizeWebVitalValue(metric),
    metric_start_time: Math.round(metric.startTime),
    metric_rating: getWebVitalRating(metric),
  });
}
