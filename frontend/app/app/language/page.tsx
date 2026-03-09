'use client';

import React from 'react';
import { useRouter } from 'next/navigation';
import LanguageSelector from '@/components/settings/LanguageSelector';

export default function LanguagePage() {
  const router = useRouter();

  return (
    <div className="flex-1 flex flex-col min-w-0 min-h-0 overflow-hidden bg-[var(--color-card)]">
      <LanguageSelector
        isOpen={true}
        onClose={() => router.push('/app/chat')}
        embedInPage={true}
        backRoute="/app/chat"
      />
    </div>
  );
}
