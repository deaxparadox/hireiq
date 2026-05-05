'use client';

import React, { useEffect } from 'react';
import { useRouter } from 'next/navigation';
import DiscoverModal from '@/components/settings/DiscoverModal';
import { useAppShell } from '@/contexts/AppShellContext';
import { useAuth } from '@/hooks/useAuth';
import { apiClient, isApiAbortError } from '@/lib/apiClient';

export default function MatchesPage() {
  const router = useRouter();
  const { onNewChat } = useAppShell();
  const { session, loading: authLoading } = useAuth();

  useEffect(() => {
    if (authLoading || !session?.access_token) {
      return;
    }

    let cancelled = false;
    const controller = new AbortController();

    const verifyAccess = async () => {
      try {
        const data = await apiClient<{ can_proceed_to_matches?: boolean }>('/user/profile-completeness', {
          signal: controller.signal,
        });

        if (!cancelled && !data.can_proceed_to_matches) {
          router.replace('/app/profile?incomplete=true');
        }
      } catch (err) {
        if (isApiAbortError(err)) return;
        if (!cancelled) {
          router.replace('/app');
        }
      }
    };

    void verifyAccess();

    return () => {
      cancelled = true;
      controller.abort();
    };
  }, [authLoading, router, session?.access_token]);

  return (
    <div className="flex-1 flex flex-col min-w-0 min-h-0 overflow-hidden bg-card">
      <DiscoverModal
        isOpen={true}
        onClose={() => router.push('/app/chat')}
        onNewChat={onNewChat}
        onNavigateToAuth={() => router.push('/auth/signup')}
        embedInPage={true}
        backRoute="/app/chat"
      />
    </div>
  );
}
