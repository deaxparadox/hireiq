'use client';

import React, { useState, useEffect, useCallback, Suspense } from 'react';
import { useRouter, useSearchParams } from 'next/navigation';
import ProfileModal from '@/components/profile/ProfileModal';
import { useAppShell } from '@/contexts/AppShellContext';
import { useAuth } from '@/hooks/useAuth';
import { apiClient } from '@/lib/apiClient';
import { canProceedToMatches } from '@/lib/profileJourney';
import type { ProfileData } from '@/types';

function ProfilePage() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const { setProfile, sessionId } = useAppShell();
  const { session } = useAuth();
  const [currentProfile, setCurrentProfile] = useState<ProfileData>({});

  const isIncomplete = searchParams.get('incomplete') === 'true';

  useEffect(() => {
    if (!session?.access_token || !session?.user?.id) return;
    (async () => {
      try {
        const data: any = await apiClient('/user/profile', {
          headers: { Authorization: `Bearer ${session.access_token}` },
        });
        setCurrentProfile(data.profile || {});
      } catch {
        setCurrentProfile({});
      }
    })();
  }, [session?.user?.id]);

  const onProfileUpdate = useCallback((p: ProfileData) => {
    setCurrentProfile(prev => ({ ...prev, ...p }));
    setProfile(p as Record<string, unknown>);
  }, [setProfile]);

  const closeRoute = canProceedToMatches(currentProfile as Record<string, unknown>)
    ? '/app/matches'
    : '/app/chat';

  const handleBack = useCallback(() => {
    router.push(closeRoute);
  }, [closeRoute, router]);

  return (
    <div className="flex-1 flex flex-col min-w-0 min-h-0 overflow-hidden bg-[var(--color-card)]">
      <ProfileModal
        isOpen={true}
        onClose={handleBack}
        backRoute={closeRoute}
        sessionId={sessionId}
        currentProfile={currentProfile}
        onProfileUpdate={onProfileUpdate}
        userToken={session?.access_token ?? undefined}
        startWithVoice={!isIncomplete}
        highlightRequired={isIncomplete}
        embedInPage={true}
      />
    </div>
  );
}

export default function ProfilePageWrapper() {
  return (
    <Suspense fallback={<div className="min-h-screen bg-gray-50 flex items-center justify-center"><div className="text-gray-500">Loading...</div></div>}>
      <ProfilePage />
    </Suspense> )
};