/**
 * Analytics (PostHog) helpers. No PII in event names or properties.
 * No-op when NEXT_PUBLIC_POSTHOG_KEY is not set.
 */

import posthog from 'posthog-js';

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
