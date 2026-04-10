'use client';

import { useEffect, useRef } from 'react';
import posthog from 'posthog-js';
import { PostHogProvider as PHProvider } from 'posthog-js/react';
import { useSettings } from '@/contexts/SettingsContext';

const key = process.env.NEXT_PUBLIC_POSTHOG_KEY;
const host = process.env.NEXT_PUBLIC_POSTHOG_HOST || 'https://us.i.posthog.com';

export function PostHogProvider({ children }: { children: React.ReactNode }) {
  const { settings } = useSettings();
  const hasInitialized = useRef(false);

  useEffect(() => {
    if (!key || typeof window === 'undefined') {
      return;
    }

    if (!settings.allowDataCollection) {
      if (hasInitialized.current) {
        posthog.opt_out_capturing();
      }
      return;
    }

    if (!hasInitialized.current) {
      posthog.init(key, {
        api_host: host,
        capture_pageview: false, // we send pageview manually on route change
        person_profiles: 'identified_only',
      });
      hasInitialized.current = true;
    }

    posthog.opt_in_capturing();
  }, [settings.allowDataCollection]);

  if (!key) {
    return <>{children}</>;
  }

  return <PHProvider client={posthog}>{children}</PHProvider>;
}
