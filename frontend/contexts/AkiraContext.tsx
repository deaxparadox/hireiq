'use client';

import React, { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from 'react';

export type AkiraUiState = 'closed' | 'open' | 'minimized';

export interface AkiraContextValue {
  ui: AkiraUiState;
  open: (opts?: { onClose?: () => void }) => void;
  minimize: () => void;
  close: () => void;
  voiceConsent: boolean;
  setVoiceConsent: (v: boolean) => void;
}

const AkiraContext = createContext<AkiraContextValue | null>(null);

export function AkiraProvider({ children }: { children: React.ReactNode }) {
  const [ui, setUi] = useState<AkiraUiState>('closed');
  const onCloseRef = useRef<(() => void) | undefined>(undefined);
  const [voiceConsent, setVoiceConsentState] = useState(false);

  useEffect(() => {
    try {
      const raw = localStorage.getItem('akira_voice_consent_v1');
      if (raw === 'true') setVoiceConsentState(true);
    } catch {
      // ignore
    }
  }, []);

  const setVoiceConsent = useCallback((v: boolean) => {
    setVoiceConsentState(v);
    try {
      localStorage.setItem('akira_voice_consent_v1', v ? 'true' : 'false');
    } catch {
      // ignore
    }
  }, []);

  const open = useCallback((opts?: { onClose?: () => void }) => {
    if (opts && 'onClose' in opts) {
      onCloseRef.current = opts.onClose;
    }
    setUi('open');
  }, []);
  const minimize = useCallback(() => setUi((s) => (s === 'open' ? 'minimized' : s)), []);
  const close = useCallback(() => {
    try {
      onCloseRef.current?.();
    } finally {
      onCloseRef.current = undefined;
      setUi('closed');
    }
  }, []);

  const value = useMemo<AkiraContextValue>(
    () => ({ ui, open, minimize, close, voiceConsent, setVoiceConsent }),
    [ui, open, minimize, close, voiceConsent, setVoiceConsent]
  );

  return <AkiraContext.Provider value={value}>{children}</AkiraContext.Provider>;
}

export function useAkira() {
  const ctx = useContext(AkiraContext);
  if (!ctx) throw new Error('useAkira must be used within AkiraProvider');
  return ctx;
}

