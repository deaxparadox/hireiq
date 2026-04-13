'use client';

import { Suspense, useEffect, useState } from 'react';
import { useRouter, useSearchParams } from 'next/navigation';
import { useAuth } from '@/hooks/useAuth';
import { apiClient } from '@/lib/apiClient';
import { getAppEntryRoute } from '@/lib/profileJourney';

function AppPage() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const { session, loading: authLoading } = useAuth();
  const [checking, setChecking] = useState(true);

  useEffect(() => {
    if (authLoading) return;
    if (searchParams.get('view') === 'profile') return;

    const checkProfileAndRedirect = async () => {
      if (!session?.access_token) {
        router.replace('/app/chat');
        return;
      }

      try {
        // P3.6: apiClient sends auth via httpOnly session cookie; the
        // Authorization header would be stripped if passed.
        const data: any = await apiClient('/user/profile');
        const profile = data.profile || {};
        router.replace(getAppEntryRoute(profile));
      } catch {
        router.replace('/app/chat');
      } finally {
        setChecking(false);
      }
    };

    checkProfileAndRedirect();
  }, [authLoading, session?.access_token, router, searchParams]);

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
