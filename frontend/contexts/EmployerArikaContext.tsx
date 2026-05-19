'use client';

import React, { createContext, useContext, useState, useCallback } from 'react';

export type SessionStatus = 'idle' | 'connecting' | 'active' | 'ended';

interface EmployerArikaContextType {
  isOpen: boolean;
  roleId: string | null;
  open: (roleId: string) => void;   // roleId required — always string (ISSUE-05)
  close: () => void;
  sessionStatus: SessionStatus;
  setSessionStatus: (s: SessionStatus) => void;
}

const EmployerArikaContext = createContext<EmployerArikaContextType | null>(null);

export function EmployerArikaProvider({ children }: { children: React.ReactNode }) {
  const [isOpen, setIsOpen] = useState(false);
  const [roleId, setRoleId] = useState<string | null>(null);
  const [sessionStatus, setSessionStatus] = useState<SessionStatus>('idle');

  const open = useCallback((id: string) => {
    setRoleId(id);
    setIsOpen(true);
    setSessionStatus('idle');
  }, []);

  const close = useCallback(() => {
    setIsOpen(false);
    setRoleId(null);
    setSessionStatus('idle');
  }, []);

  return (
    <EmployerArikaContext.Provider value={{ isOpen, roleId, open, close, sessionStatus, setSessionStatus }}>
      {children}
    </EmployerArikaContext.Provider>
  );
}

export function useEmployerArika(): EmployerArikaContextType {
  const ctx = useContext(EmployerArikaContext);
  if (!ctx) throw new Error('useEmployerArika must be used inside EmployerArikaProvider');
  return ctx;
}
