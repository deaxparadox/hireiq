'use client';

import React, { createContext, useContext } from 'react';

/**
 * App shell context: shared state for the app layout (session, profile, new-chat, file upload).
 * Provided by app/app/layout.tsx. Use useAppShell() only inside AppShellProvider.
 */
export interface AppShellContextValue {
  sessionId: string;
  setSessionId: (id: string) => void;
  profile: Record<string, unknown>;
  setProfile: (p: Record<string, unknown>) => void;
  fileUploadTrigger: File | null;
  setFileUploadTrigger: (f: File | null) => void;
  /** Bumps when the user starts a new chat; lets Chat remount without a full page reload. */
  chatRemountKey: number;
  onNewChat: () => void;
}

const AppShellContext = createContext<AppShellContextValue | null>(null);

export function AppShellProvider({
  value,
  children,
}: {
  value: AppShellContextValue;
  children: React.ReactNode;
}) {
  return (
    <AppShellContext.Provider value={value}>
      {children}
    </AppShellContext.Provider>
  );
}

export function useAppShell() {
  const ctx = useContext(AppShellContext);
  if (!ctx) throw new Error('useAppShell must be used within AppShellProvider');
  return ctx;
}
