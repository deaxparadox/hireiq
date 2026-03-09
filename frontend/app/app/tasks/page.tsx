'use client';

import React from 'react';
import { useRouter } from 'next/navigation';
import TasksModal from '@/components/settings/TasksModal';

export default function TasksPage() {
  const router = useRouter();

  return (
    <div className="flex-1 flex flex-col min-w-0 min-h-0 overflow-hidden bg-[var(--color-card)]">
      <TasksModal
        isOpen={true}
        onClose={() => router.push('/app/chat')}
        embedInPage={true}
        backRoute="/app/chat"
      />
    </div>
  );
}
