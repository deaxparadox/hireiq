'use client';

import React, { useEffect } from 'react';
import { useRouter } from 'next/navigation';

/** Redirect to unified settings modal with Help tab (client feedback: one tabbed modal). */
export default function HelpPage() {
  const router = useRouter();
  useEffect(() => {
    router.replace('/app/settings?tab=help');
  }, [router]);
  return null;
}
