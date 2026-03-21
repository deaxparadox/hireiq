'use client';

import { Suspense, useEffect } from 'react';
import { useRouter, useSearchParams } from 'next/navigation';

/**
 * Redirect to landing page with signup modal.
 * Login/signup are now shown as modals over the landing page (/?auth=signup).
 */
function SignupPage() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const returnUrl = searchParams.get('returnUrl') || '/app';

  useEffect(() => {
    const query = returnUrl !== '/app' ? `auth=signup&returnUrl=${encodeURIComponent(returnUrl)}` : 'auth=signup';
    router.replace(`/?${query}`);
  }, [router, returnUrl]);

  return (
    <div className="flex min-h-screen items-center justify-center bg-[var(--color-background)]">
      <div className="auth-spinner w-8 h-8" aria-hidden />
    </div>
  );
}
export default function SignUpPageWrapper() {
  return (
    <Suspense fallback={<div className="min-h-screen bg-gray-50 flex items-center justify-center"><div className="text-gray-500">Loading...</div></div>}>
      <SignupPage />
    </Suspense>
  );
}
