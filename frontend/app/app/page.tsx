'use client';

import { Suspense, useEffect, useState } from 'react';
import { useRouter, useSearchParams } from 'next/navigation';
import { useAuth } from '@/hooks/useAuth';
import { apiClient } from '@/lib/apiClient';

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
        const data: any = await apiClient('/user/profile', {
          headers: { Authorization: `Bearer ${session.access_token}` },
        });
        const profile = data.profile || {};

        // 3-path user journey routing
        const hasAnyProfile = Boolean(
          profile.target_role ||
          profile.current_role ||
          (profile.resume_work_experience?.length > 0) ||
          (profile.resume_skills?.length > 0)
        );
        const hasRequiredFields = Boolean(
          profile.target_role &&
          (profile.resume_skills?.length > 0 || typeof profile.resume_skills === 'string' && profile.resume_skills.trim())
        );

        if (!hasAnyProfile) {
          // New user — send to onboarding (CV upload + voice)
          router.replace('/app/onboarding');
        } else if (hasRequiredFields) {
          // Returning complete user — send straight to matches
          router.replace('/app/matches');
        } else {
          // Returning incomplete — show profile form with missing fields highlighted
          router.replace('/app/profile?incomplete=true');
        }
      } catch {
        router.replace('/app/profile?incomplete=true');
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
