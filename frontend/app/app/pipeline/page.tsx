'use client';

import React from 'react';
import { useRouter } from 'next/navigation';
import SavedCompaniesKanban from '@/components/dashboard/SavedCompaniesKanban';

export default function PipelinePage() {
  const router = useRouter();

  return (
    <div className="flex-1 flex flex-col min-w-0 min-h-0 overflow-hidden bg-[var(--color-card)]">
      <SavedCompaniesKanban
        isOpen={true}
        onClose={() => router.push('/app/chat')}
        embedInPage={true}
        backRoute="/app/chat"
      />
    </div>
  );
}
