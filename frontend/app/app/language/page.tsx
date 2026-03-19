'use client';

import React, { useEffect } from 'react';
import { useRouter } from 'next/navigation';

/** Redirect to unified settings modal with Language tab (client feedback: one tabbed modal). */
export default function LanguagePage() {
  const router = useRouter();
  useEffect(() => {
    router.replace('/app/settings?tab=language');
  }, [router]);
  return null;
}
