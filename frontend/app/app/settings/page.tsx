'use client';

import React from 'react';
import { useRouter, useSearchParams } from 'next/navigation';
import UnifiedSettingsModal from '@/components/settings/UnifiedSettingsModal';
import type { SettingsTabKey } from '@/components/settings/UnifiedSettingsModal';
import { useAuth } from '@/hooks/useAuth';

const VALID_TABS: SettingsTabKey[] = ['settings', 'help', 'tasks', 'language', 'upgrade'];

export default function SettingsPage() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const { session } = useAuth();
  const tabParam = searchParams.get('tab');
  const initialTab: SettingsTabKey = (tabParam && VALID_TABS.includes(tabParam as SettingsTabKey))
    ? (tabParam as SettingsTabKey)
    : 'settings';

  return (
    <div className="flex-1 flex flex-col min-w-0 min-h-0 overflow-hidden bg-[var(--color-card)]">
      <UnifiedSettingsModal
        isOpen
        onClose={() => router.push('/app/chat')}
        initialTab={initialTab}
        userToken={session?.access_token}
        embedInPage
        backRoute="/app/chat"
      />
    </div>
  );
}
