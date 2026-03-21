'use client';

import { Suspense, useEffect, useState } from 'react';
import { useRouter, useSearchParams } from 'next/navigation';
import { useAuth } from '@/hooks/useAuth';
import { API_URL } from '@/lib/config';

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
        const res = await fetch(`${API_URL}/user/profile`, {
          headers: { Authorization: `Bearer ${session.access_token}` },
        });

        if (res.ok) {
          const data = await res.json();
          const profile = data.profile || {};

          const hasBasicProfile = Boolean(
            profile.target_role ||
            profile.target_industry ||
            profile.current_role ||
            profile.skills?.length > 0
          );

          if (hasBasicProfile) {
            router.replace('/app/chat');
          } else {
            router.replace('/app/profile?view=profile');
          }
        } else {
          router.replace('/app/profile?view=profile');
        }
      } catch {
        router.replace('/app/profile?view=profile');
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
