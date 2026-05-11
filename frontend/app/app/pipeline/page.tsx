'use client';

import React from 'react';
import { useRouter } from 'next/navigation';
import dynamic from 'next/dynamic';

// Audit F5: SavedCompaniesKanban pulls in the contacts panel + email draft
// + kanban-board widgets, all of which are heavy and only needed once a user
// actually navigates to /app/pipeline. Dynamic + ssr:false keeps the initial
// app bundle smaller. The route shell still SSRs.
const SavedCompaniesKanban = dynamic(
  () => import('@/components/dashboard/SavedCompaniesKanban'),
  {
    ssr: false,
    loading: () => (
      <div className="flex-1 flex items-center justify-center text-sm text-secondary-foreground">
        Loading pipeline…
      </div>
    ),
  },
);

export default function PipelinePage() {
  const router = useRouter();

  return (
    <div className="flex-1 flex flex-col min-w-0 min-h-0 overflow-hidden bg-card">
      <SavedCompaniesKanban
        isOpen={true}
        onClose={() => router.push('/app/chat')}
        embedInPage={true}
        backRoute="/app/chat"
      />
    </div>
  );
}
