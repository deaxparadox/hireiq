'use client';

import React, { useCallback } from 'react';
import ChatInterface from '@/components/chat/ChatInterface';
import { useAppShell } from '@/contexts/AppShellContext';
import { debugLog } from '@/lib/debugLog';

export default function ChatPage() {
  const { sessionId, setSessionId, setProfile, fileUploadTrigger, chatRemountKey } = useAppShell();

  const handleSessionIdUpdate = useCallback((newSessionId: string) => {
    debugLog('🔑 ChatPage: SessionId updated:', newSessionId);
    setSessionId(newSessionId);
  }, [setSessionId]);

  return (
    <div className="flex-1 flex flex-col min-w-0 min-h-0 overflow-hidden bg-[var(--color-card)]">
      <ChatInterface
        key={chatRemountKey}
        fileUploadTrigger={fileUploadTrigger}
        sidebarCollapsed={true}
        onProfileUpdate={setProfile as (p: Record<string, unknown>) => void}
        onSessionIdUpdate={handleSessionIdUpdate}
      />
    </div>
  );
}
