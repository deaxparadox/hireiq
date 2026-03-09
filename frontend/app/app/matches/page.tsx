'use client';

import React from 'react';
import { useRouter } from 'next/navigation';
import DiscoverModal from '@/components/settings/DiscoverModal';
import { useAppShell } from '@/contexts/AppShellContext';

export default function MatchesPage() {
  const router = useRouter();
  const { onNewChat } = useAppShell();

  return (
    <div className="flex-1 flex flex-col min-w-0 min-h-0 overflow-hidden bg-[var(--color-card)]">
      <DiscoverModal
        isOpen={true}
        onClose={() => router.push('/app/chat')}
        onNewChat={onNewChat}
        onNavigateToAuth={() => router.push('/?auth=signup')}
        embedInPage={true}
        backRoute="/app/chat"
      />
    </div>
  );
}
