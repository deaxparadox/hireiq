'use client';

import { useEffect, useRef } from 'react';
import { subscribeToApiTransientEvents } from '@/lib/apiNotifier';
import { useToast } from '@/components/ui/Toast';

/**
 * Listens for transient subscription-check events from apiClient and surfaces
 * them as toasts. Mounted once under ToastProvider so it has access to the
 * imperative addToast / removeToast API.
 *
 * Flow when backend returns 503 + subscription_status_unavailable:
 *  1. apiClient retries silently up to a small cap.
 *  2. On the first retry it emits 'subscription_check_retrying' — we show a
 *     persistent "Connection issue — retrying…" toast (no auto-dismiss).
 *  3. If the retry succeeds, 'subscription_check_recovered' fires and we
 *     dismiss the toast silently.
 *  4. If retries are exhausted, 'subscription_check_failed' fires and we
 *     replace the retry toast with a recovery-oriented error toast.
 */
export default function SubscriptionRetryBridge() {
  const { addToast, removeToast, error: errorToast } = useToast();
  const retryToastIdRef = useRef<string | null>(null);

  useEffect(() => {
    const unsubscribe = subscribeToApiTransientEvents((event) => {
      if (event.kind === 'subscription_check_retrying') {
        if (retryToastIdRef.current) return;
        retryToastIdRef.current = addToast({
          type: 'info',
          title: 'Connection issue — retrying…',
          message: event.message,
          duration: 0,
        });
        return;
      }

      if (event.kind === 'subscription_check_recovered') {
        if (retryToastIdRef.current) {
          removeToast(retryToastIdRef.current);
          retryToastIdRef.current = null;
        }
        return;
      }

      if (event.kind === 'subscription_check_failed') {
        if (retryToastIdRef.current) {
          removeToast(retryToastIdRef.current);
          retryToastIdRef.current = null;
        }
        errorToast('Still having trouble connecting', event.message);
      }
    });

    return unsubscribe;
  }, [addToast, removeToast, errorToast]);

  return null;
}
