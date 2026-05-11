'use client';

import React, { Suspense } from 'react';
import { useRouter, useSearchParams } from 'next/navigation';
import dynamic from 'next/dynamic';
import type { SettingsTabKey } from '@/components/settings/UnifiedSettingsModal';
import { useAuth } from '@/hooks/useAuth';

// Audit F5: SettingsModal + SettingsLayout drag in language-selector, help-center,
// upgrade/billing UI, etc. — most users land on /chat first and never open
// settings. Splitting it off keeps the initial app shell lighter.
const UnifiedSettingsModal = dynamic(
  () => import('@/components/settings/UnifiedSettingsModal'),
  {
    ssr: false,
    loading: () => <SettingsPageSkeleton />,
  },
);

const VALID_TABS: SettingsTabKey[] = ['settings', 'help', 'language', 'upgrade'];

function SettingsPageSkeleton() {
  return (
    <div className="flex-1 flex flex-col min-w-0 min-h-0 overflow-hidden bg-card animate-pulse">
      <div className="section-header border-b">
        <div className="section-header-icon">
          <div className="h-5 w-5 rounded bg-muted" />
        </div>
        <div className="section-header-text space-y-2">
          <div className="h-5 w-32 rounded bg-muted" />
          <div className="h-3 w-56 rounded bg-muted" />
        </div>
      </div>
      <div className="flex gap-6 border-b border-border bg-card px-6 py-3 shrink-0">
        {[0, 1, 2, 3].map((i) => (
          <div key={i} className="h-4 w-20 rounded bg-muted" />
        ))}
      </div>
      <div className="flex-1 overflow-hidden bg-landing-bg p-6">
        <div className="space-y-4">
          {[0, 1, 2, 3].map((i) => (
            <div key={i} className="rounded-lg border border-border bg-card p-4">
              <div className="flex items-start justify-between gap-4">
                <div className="flex-1 space-y-2">
                  <div className="h-4 w-1/3 rounded bg-muted" />
                  <div className="h-3 w-2/3 rounded bg-muted" />
                </div>
                <div className="h-6 w-12 rounded-full bg-muted" />
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

function SettingsPage() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const { session, loading: authLoading } = useAuth();
  const tabParam = searchParams?.get('tab');
  const initialTab: SettingsTabKey = (tabParam && VALID_TABS.includes(tabParam as SettingsTabKey))
    ? (tabParam as SettingsTabKey)
    : 'settings';

  if (authLoading) {
    return <SettingsPageSkeleton />;
  }

  return (
    <div className="flex-1 flex flex-col min-w-0 min-h-0 overflow-hidden bg-card">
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

export default function SettingsPageWrapper() {
  return (
    <Suspense fallback={<SettingsPageSkeleton />}>
      <SettingsPage />
    </Suspense>
  );
}