'use client';

import { useCallback, useEffect, useRef, useState } from 'react';
import { ApiError } from '@/lib/apiClient';

/**
 * Per-button cooldown driven by a 429 ApiError's Retry-After.
 *
 * Usage:
 *   const cooldown = useRateLimitCooldown();
 *   try { await someAction(); } catch (err) { if (cooldown.handleApiError(err)) return; throw err; }
 *   <Button disabled={cooldown.isOnCooldown}>{cooldown.formatLabel('Generate')}</Button>
 */
export interface RateLimitCooldown {
  /** Seconds remaining before the action can run again. 0 when free. */
  remainingSeconds: number;
  /** Convenience flag: true while the cooldown is counting down. */
  isOnCooldown: boolean;
  /** Start a cooldown for the given number of seconds. */
  startCooldown: (seconds: number) => void;
  /** Inspect an unknown error; if it is a 429 ApiError, start the cooldown and return the wait seconds. Else null. */
  handleApiError: (err: unknown) => number | null;
  /** Render a button label that appends "— Try again in Ns" while cooling down. */
  formatLabel: (baseLabel: string) => string;
  /** Compose a toast message that names the user-facing action. Pass secondsOverride right after handleApiError to avoid stale state. */
  buildToastMessage: (actionName: string, secondsOverride?: number) => string;
}

export function useRateLimitCooldown(): RateLimitCooldown {
  const [remainingSeconds, setRemainingSeconds] = useState(0);
  const intervalRef = useRef<ReturnType<typeof setInterval> | null>(null);

  const stopInterval = useCallback(() => {
    if (intervalRef.current != null) {
      clearInterval(intervalRef.current);
      intervalRef.current = null;
    }
  }, []);

  const startCooldown = useCallback(
    (seconds: number) => {
      const safe = Math.max(0, Math.ceil(seconds));
      if (safe <= 0) {
        stopInterval();
        setRemainingSeconds(0);
        return;
      }
      setRemainingSeconds(safe);
      stopInterval();
      intervalRef.current = setInterval(() => {
        setRemainingSeconds((prev) => {
          if (prev <= 1) {
            stopInterval();
            return 0;
          }
          return prev - 1;
        });
      }, 1000);
    },
    [stopInterval],
  );

  useEffect(() => stopInterval, [stopInterval]);

  /** Returns the number of seconds applied if it was a 429, else null. */
  const handleApiError = useCallback(
    (err: unknown): number | null => {
      if (err instanceof ApiError && err.status === 429) {
        const seconds = err.retryAfter ?? 60;
        startCooldown(seconds);
        return seconds;
      }
      return null;
    },
    [startCooldown],
  );

  const formatLabel = useCallback(
    (baseLabel: string) =>
      remainingSeconds > 0 ? `Try again in ${remainingSeconds}s` : baseLabel,
    [remainingSeconds],
  );

  const buildToastMessage = useCallback(
    (actionName: string, secondsOverride?: number) => {
      const seconds = secondsOverride ?? remainingSeconds;
      const wait = seconds > 0 ? `${seconds}s` : 'a moment';
      return `You've hit the limit for ${actionName}. Try again in ${wait}.`;
    },
    [remainingSeconds],
  );

  return {
    remainingSeconds,
    isOnCooldown: remainingSeconds > 0,
    startCooldown,
    handleApiError,
    formatLabel,
    buildToastMessage,
  };
}
