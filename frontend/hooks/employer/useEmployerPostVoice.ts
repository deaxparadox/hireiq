'use client';

import { useState, useRef, useCallback } from 'react';
import { apiClient } from '@/lib/apiClient';

interface EnrichedJDSummary {
  title: string;
  seniority_level: string;
  location: string;
  remote_policy: string;
  required_skills: string[];
  required_experience_years: number;
}

export interface UseEmployerPostVoiceReturn {
  enrichedJD: EnrichedJDSummary | null;
  pollStatus: 'idle' | 'polling' | 'done' | 'timeout';
  startPolling: (roleId: string) => void;
  reset: () => void;
}

const POLL_INTERVAL_MS = 5_000;
const POLL_TIMEOUT_MS = 60_000;

export function useEmployerPostVoice(): UseEmployerPostVoiceReturn {
  const [enrichedJD, setEnrichedJD] = useState<EnrichedJDSummary | null>(null);
  const [pollStatus, setPollStatus] = useState<'idle' | 'polling' | 'done' | 'timeout'>('idle');
  const intervalRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const timeoutRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  const clear = () => {
    if (intervalRef.current) clearInterval(intervalRef.current);
    if (timeoutRef.current) clearTimeout(timeoutRef.current);
  };

  const startPolling = useCallback((roleId: string) => {
    clear();
    setPollStatus('polling');
    setEnrichedJD(null);

    intervalRef.current = setInterval(async () => {
      try {
        const role = await apiClient<{ enriched_jd: EnrichedJDSummary | null }>(
          `/api/employer/roles/${roleId}`
        );
        if (role?.enriched_jd) {
          clear();
          setEnrichedJD(role.enriched_jd);
          setPollStatus('done');
        }
      } catch {
        // best-effort
      }
    }, POLL_INTERVAL_MS);

    timeoutRef.current = setTimeout(() => {
      clear();
      setPollStatus((s) => (s === 'polling' ? 'timeout' : s));
    }, POLL_TIMEOUT_MS);
  }, []);

  const reset = useCallback(() => {
    clear();
    setEnrichedJD(null);
    setPollStatus('idle');
  }, []);

  return { enrichedJD, pollStatus, startPolling, reset };
}
