'use client';

import { Suspense, useEffect } from 'react';
import { useRouter, useSearchParams } from 'next/navigation';
import { useAuth } from '@/hooks/useAuth';
import { useProfile } from '@/contexts/ProfileContext';
import { getAppEntryRoute } from '@/lib/profileJourney';

function AppPage() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const { session, loading: authLoading } = useAuth();
  // CA.6: Read profile from ProfileContext instead of fetching independently.
  // The provider already loaded the profile when the app shell mounted, so
  // this routing decision is essentially synchronous.
  const { profile, loading: profileLoading } = useProfile();

  useEffect(() => {
    if (authLoading || profileLoading) return;
    if (searchParams.get('view') === 'profile') return;

    if (!session?.access_token) {
      router.replace('/app/chat');
      return;
    }

    router.replace(getAppEntryRoute(profile));
  }, [authLoading, profileLoading, session?.access_token, router, searchParams, profile]);

  return (
    <div className="flex flex-1 items-center justify-center bg-[var(--color-card)]">
      <div className="auth-spinner w-8 h-8" />
    </div>
  );
}

export default function AppPageWrapper() {
  return (
    <Suspense fallback={<div className="min-h-screen bg-gray-50 flex items-center justify-center"><div className="text-gray-500">Loading...</div></div>}>
      <AppPage />
    </Suspense>
  );
}
