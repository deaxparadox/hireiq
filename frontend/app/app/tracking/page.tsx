'use client';

import React from 'react';
import { useRouter } from 'next/navigation';
import TrackingModal from '@/components/tracking/TrackingModal';
import { useAppShell } from '@/contexts/AppShellContext';

export default function TrackingPage() {
  const router = useRouter();
  const { onNewChat } = useAppShell();

  return (
    <div className="flex-1 flex flex-col min-w-0 min-h-0 overflow-hidden bg-[var(--color-card)]">
      <TrackingModal
        isOpen={true}
        onClose={() => router.push('/app/chat')}
        onNavigateToAuth={() => router.push('/?auth=signup')}
        onNewChat={onNewChat}
        embedInPage={true}
        backRoute="/app/chat"
      />
    </div>
  );
}
