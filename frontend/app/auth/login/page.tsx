'use client';

import { useEffect } from 'react';
import { useRouter, useSearchParams } from 'next/navigation';

/**
 * Redirect to landing page with login modal.
 * Login/signup are now shown as modals over the landing page (/?auth=login).
 */
export default function LoginPage() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const returnUrl = searchParams.get('returnUrl') || '/app';

  useEffect(() => {
    const query = returnUrl !== '/app' ? `auth=login&returnUrl=${encodeURIComponent(returnUrl)}` : 'auth=login';
    router.replace(`/?${query}`);
  }, [router, returnUrl]);

  return (
    <div className="flex min-h-screen items-center justify-center bg-[var(--color-background)]">
      <div className="auth-spinner w-8 h-8" aria-hidden />
    </div>
  );
}
