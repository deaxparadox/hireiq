'use client';

import React from 'react';
import { useRouter } from 'next/navigation';
import SettingsModal from '@/components/settings/SettingsModal';
import { useAuth } from '@/hooks/useAuth';

export default function SettingsPage() {
  const router = useRouter();
  const { session } = useAuth();

  return (
    <div className="flex-1 flex flex-col min-w-0 min-h-0 overflow-hidden bg-[var(--color-card)]">
      <SettingsModal
        isOpen={true}
        onClose={() => router.push('/app/chat')}
        userToken={session?.access_token}
        embedInPage={true}
        backRoute="/app/chat"
      />
    </div>
  );
}
