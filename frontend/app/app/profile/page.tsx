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
  const { session, loading: authLoading } = useAuth();
  const [currentProfile, setCurrentProfile] = useState<ProfileData>({});
  const [isLoading, setIsLoading] = useState(true);

  const isIncompleteParam = searchParams.get('incomplete') === 'true';
  const isProfileDataIncomplete = !canProceedToMatches(currentProfile);
  // If we have loaded profile data, trust it more than the initial URL param.
  // If no data loaded yet, default to the param.
  const isIncomplete = Object.keys(currentProfile).length > 0 ? isProfileDataIncomplete : isIncompleteParam;

  useEffect(() => {
    if (authLoading) return;
    if (!session?.access_token) {
      setIsLoading(false);
      return;
    }

    (async () => {
      try {
        const data: any = await apiClient('/user/profile', {
          headers: { Authorization: `Bearer ${session.access_token}` },
        });
        const profile = data.profile || {};
        setCurrentProfile(profile);
        setProfile(profile as Record<string, unknown>);
      } catch (err) {
        console.error("Error fetching profile:", err);
        setCurrentProfile({});
      } finally {
        setIsLoading(false);
      }
    })();
  }, [session?.access_token, authLoading, setProfile]);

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

  // Loading state with high-fidelity spinner
  if (isLoading || authLoading) {
    return (
      <div className="flex-1 flex items-center justify-center p-8 bg-[var(--color-background)]">
        <div className="flex flex-col items-center gap-6 text-center animate-fade-in">
          <div className="relative flex justify-center">
            <div className="w-10 h-10 border-2 border-[var(--color-accent)] border-t-transparent rounded-full animate-spin" />
          </div>
          <div className="space-y-2">
            <h3 className="text-lg font-bold text-[var(--color-text-primary)]" style={{ fontFamily: 'var(--font-family-card)' }}>
              Preparing your profile
            </h3>
            <p className="text-sm text-[var(--color-text-muted)] max-w-[240px] leading-relaxed">
              Fetching your latest career data...
            </p>
          </div>
        </div>
      </div>
    );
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