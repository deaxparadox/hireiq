'use client';

import React, { useEffect } from 'react';
import { useRouter } from 'next/navigation';
import DiscoverModal from '@/components/settings/DiscoverModal';
import { useAppShell } from '@/contexts/AppShellContext';
import { useAuth } from '@/hooks/useAuth';
import { apiClient } from '@/lib/apiClient';

export default function MatchesPage() {
  const router = useRouter();
  const { onNewChat } = useAppShell();
  const { session, loading: authLoading } = useAuth();

  useEffect(() => {
    if (authLoading) {
      return;
    }

    if (!session?.access_token) {
      router.replace(`/auth/login?returnUrl=${encodeURIComponent('/app/matches')}`);
      return;
    }

    let cancelled = false;

    const verifyAccess = async () => {
      try {
        const data: any = await apiClient('/user/profile-completeness', {
          headers: { Authorization: `Bearer ${session.access_token}` },
        });

        if (!cancelled && !data.can_proceed_to_matches) {
          router.replace('/app/profile?incomplete=true');
        }
      } catch {
        if (!cancelled) {
          router.replace('/app');
        }
      }
    };

    void verifyAccess();

    return () => {
      cancelled = true;
    };
  }, [authLoading, router, session?.access_token]);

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
