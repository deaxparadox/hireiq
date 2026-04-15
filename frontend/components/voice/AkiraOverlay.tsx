'use client';

import React, { useEffect, useRef } from 'react';
import { usePathname } from 'next/navigation';
import { AkiraOnboarding } from './AkiraOnboarding';
import { useAkira } from '@/contexts/AkiraContext';

/**
 * Global Akira UI that persists across /app routes.
 * - Fullscreen overlay when `ui === 'open'`
 * - Bottom-right minimized widget when `ui === 'minimized'`
 * - Auto-minimize on route change (sidebar navigation)
 */
export default function AkiraOverlay() {
  const { ui, open, minimize, close, voiceConsent, setVoiceConsent } = useAkira();
  const pathname = usePathname();
  const lastPathRef = useRef<string | null>(null);

  useEffect(() => {
    if (lastPathRef.current === null) {
      lastPathRef.current = pathname;
      return;
    }
    if (lastPathRef.current !== pathname) {
      lastPathRef.current = pathname;
      minimize();
    }
  }, [pathname, minimize]);

  if (ui === 'closed') return null;

  // Keep Akira mounted in minimized mode so the call continues.
  return (
    <>
      {/* Full-screen (main-area) overlay */}
      <div
        className={`fixed top-0 bottom-0 z-[90] ${ui === 'open' ? 'block' : 'hidden'} left-0 md:left-20 right-0`}
        aria-hidden={ui !== 'open'}
      >
        <div className="h-full w-full bg-[var(--color-background)]">
          <div className="h-full flex flex-col">
            <div className="shrink-0 border-b bg-[var(--color-card)]" style={{ borderColor: 'var(--color-border)' }}>
              <div className="px-4 sm:px-6 py-3 flex items-center justify-between gap-3">
                <div className="min-w-0">
                  <p className="text-[14px] font-semibold text-[var(--color-text-primary)] leading-tight">Akira</p>
                  <p className="text-[12px] text-[var(--color-text-muted)] leading-tight">Voice assistant</p>
                </div>
                <div className="flex items-center gap-2 shrink-0">
                  <button
                    type="button"
                    onClick={minimize}
                    className="px-3 py-2 rounded-xl border bg-white/70 hover:bg-white transition-colors text-[12px] font-semibold cursor-pointer"
                    style={{ borderColor: 'var(--color-border)', color: 'var(--color-text-secondary)' }}
                  >
                    Minimize
                  </button>
                  <button
                    type="button"
                    onClick={close}
                    className="px-3 py-2 rounded-xl border bg-white/70 hover:bg-white transition-colors text-[12px] font-semibold cursor-pointer"
                    style={{ borderColor: 'var(--color-border)', color: 'var(--color-text-secondary)' }}
                  >
                    Close
                  </button>
                </div>
              </div>
            </div>

            <div className="flex-1 overflow-auto">
              <div className="w-full max-w-3xl mx-auto p-4 sm:p-6">
                <AkiraOnboarding onClose={close} voiceConsent={voiceConsent} onVoiceConsentChange={setVoiceConsent} />
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* Minimized widget */}
      <div className={`fixed z-[95] ${ui === 'minimized' ? 'block' : 'hidden'} bottom-6 right-6 md:right-8 md:bottom-6`}>
        <div className="rounded-2xl border border-[var(--color-border)] bg-[var(--color-card)] shadow-xl overflow-hidden w-[320px] max-w-[86vw]">
          <div className="px-3 py-2 flex items-center justify-between gap-2 border-b" style={{ borderColor: 'var(--color-border)' }}>
            <div className="min-w-0">
              <p className="text-[12px] font-semibold text-[var(--color-text-primary)] leading-tight">Akira</p>
              <p className="text-[11px] text-[var(--color-text-muted)] leading-tight">Minimized</p>
            </div>
            <div className="flex items-center gap-2 shrink-0">
              <button
                type="button"
                onClick={() => open()}
                className="px-2.5 py-1.5 rounded-xl bg-[var(--color-accent)] text-white text-[11px] font-bold cursor-pointer hover:bg-[var(--color-accent-hover)] transition-colors"
                style={{ fontFamily: 'var(--font-family-card)' }}
              >
                Open
              </button>
              <button
                type="button"
                onClick={close}
                className="px-2.5 py-1.5 rounded-xl border bg-white/70 hover:bg-white transition-colors text-[11px] font-semibold cursor-pointer"
                style={{ borderColor: 'var(--color-border)', color: 'var(--color-text-secondary)' }}
              >
                Close
              </button>
            </div>
          </div>

          <div className="p-2">
            <AkiraOnboarding onClose={close} isCompact voiceConsent={voiceConsent} onVoiceConsentChange={setVoiceConsent} />
          </div>
        </div>
      </div>
    </>
  );
}

