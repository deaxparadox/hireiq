'use client';

import React, { useEffect, useCallback, Suspense } from 'react';
import { useRouter, useSearchParams } from 'next/navigation';
import ProfileModal from '@/components/profile/ProfileModal';
import ProfileSkeleton from '@/components/profile/ProfileSkeleton';
import { useAppShell } from '@/contexts/AppShellContext';
import { useAuth } from '@/hooks/useAuth';
import { useProfile } from '@/contexts/ProfileContext';
import { canProceedToMatches } from '@/lib/profileJourney';
import type { ProfileData } from '@/types';

function ProfilePage() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const { setProfile, sessionId } = useAppShell();
  const { session, loading: authLoading } = useAuth();
  // CA.6: Read profile from ProfileContext (single source of truth) instead
  // of fetching independently. ProfileContext de-dupes concurrent fetches
  // and propagates updates from voice/voicebot/save to all consumers.
  const profileCtx = useProfile();
  const currentProfile = profileCtx.profile as ProfileData;
  const isLoading = profileCtx.loading;

  const isIncompleteParam = searchParams?.get('incomplete') === 'true';
  const isProfileDataIncomplete = !canProceedToMatches(currentProfile);
  // If we have loaded profile data, trust it more than the initial URL param.
  // If no data loaded yet, default to the param.
  const isIncomplete = Object.keys(currentProfile).length > 0 ? isProfileDataIncomplete : isIncompleteParam;

  // Mirror profile into AppShellContext so legacy consumers that read from
  // there still see updates. (Eventually AppShellContext.profile should be
  // removed in favour of ProfileContext directly.)
  useEffect(() => {
    if (Object.keys(currentProfile).length > 0) {
      setProfile(currentProfile as Record<string, unknown>);
    }
  }, [currentProfile, setProfile]);

  const onProfileUpdate = useCallback((p: ProfileData) => {
    profileCtx.mergeLocal(p as Record<string, unknown>);
    setProfile(p as Record<string, unknown>);
  }, [setProfile, profileCtx]);

  const closeRoute = canProceedToMatches(currentProfile as Record<string, unknown>)
    ? '/app/matches'
    : '/app/chat';

  const handleBack = useCallback(() => {
    router.push(closeRoute);
  }, [closeRoute, router]);

  // Skeleton loading: shows the profile page shape while data loads
  if (isLoading || authLoading) {
    return <ProfileSkeleton />;
  }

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