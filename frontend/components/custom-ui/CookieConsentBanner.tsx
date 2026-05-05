"use client";

import Link from 'next/link';
import { useEffect, useState } from 'react';
import { useSettings } from '@/contexts/SettingsContext';
import { Button } from '@/components/ui/button';

const CONSENT_CHOICE_KEY = 'analytics-consent-choice';

export default function CookieConsentBanner() {
  const { updateSettings } = useSettings();
  const [isVisible, setIsVisible] = useState(false);

  useEffect(() => {
    setIsVisible(window.localStorage.getItem(CONSENT_CHOICE_KEY) === null);
  }, []);

  const chooseConsent = (allowDataCollection: boolean) => {
    window.localStorage.setItem(CONSENT_CHOICE_KEY, allowDataCollection ? 'accepted' : 'declined');
    updateSettings({ allowDataCollection });
    setIsVisible(false);
  };

  if (!isVisible) return null;

  return (
    <div className="fixed inset-x-4 bottom-4 z-[100] mx-auto max-w-3xl rounded-2xl border border-border bg-card/95 p-4 shadow-[0_12px_40px_var(--color-panel-shadow-floating)] backdrop-blur">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div className="max-w-2xl">
          <p className="text-sm font-semibold text-foreground">Your privacy choices</p>
          <p className="mt-1 text-sm leading-6 text-muted-foreground">
            We use essential cookies to keep Trajectry secure and signed in. With your permission, we also use optional analytics to understand what works and improve the product. You can decline without losing access.
            {' '}
            <Link href="/privacy" className="font-medium text-foreground underline underline-offset-4 hover:text-primary">
              Privacy policy
            </Link>
          </p>
        </div>
        <div className="flex shrink-0 flex-col-reverse gap-2 sm:flex-row">
          <Button
            type="button"
            variant="secondary"
            onClick={() => chooseConsent(false)}
            className="h-auto rounded-full px-4 py-2 text-[13px] font-semibold"
          >
            Decline analytics
          </Button>
          <Button
            type="button"
            onClick={() => chooseConsent(true)}
            className="h-auto rounded-full px-4 py-2 text-[13px] font-semibold"
          >
            Allow analytics
          </Button>
        </div>
      </div>
    </div>
  );
}
