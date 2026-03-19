'use client';

import React, { useEffect } from 'react';
import { useRouter } from 'next/navigation';

/** Redirect to unified settings modal with Tasks tab (client feedback: one tabbed modal). */
export default function TasksPage() {
  const router = useRouter();
  useEffect(() => {
    router.replace('/app/settings?tab=tasks');
  }, [router]);
  return null;
}
