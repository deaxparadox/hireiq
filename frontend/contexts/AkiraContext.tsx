'use client';

import React, { createContext, useCallback, useContext, useMemo, useRef, useState } from 'react';

export type AkiraUiState = 'closed' | 'open' | 'minimized';

export interface AkiraContextValue {
  ui: AkiraUiState;
  open: (opts?: { onClose?: () => void }) => void;
  minimize: () => void;
  close: () => void;
}

const AkiraContext = createContext<AkiraContextValue | null>(null);

export function AkiraProvider({ children }: { children: React.ReactNode }) {
  const [ui, setUi] = useState<AkiraUiState>('closed');
  const onCloseRef = useRef<(() => void) | undefined>(undefined);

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

  const value = useMemo<AkiraContextValue>(() => ({ ui, open, minimize, close }), [ui, open, minimize, close]);

  return <AkiraContext.Provider value={value}>{children}</AkiraContext.Provider>;
}

export function useAkira() {
  const ctx = useContext(AkiraContext);
  if (!ctx) throw new Error('useAkira must be used within AkiraProvider');
  return ctx;
}

