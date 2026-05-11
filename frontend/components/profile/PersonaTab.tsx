// frontend/components/profile/PersonaTab.tsx
// Persona tab — shows PortfolioRenderer when profile is complete, else a gate message

'use client';

import React from 'react';
import dynamic from 'next/dynamic';
import { Card, CardContent } from '@/components/ui/card';
import type { ProfileData } from '@/types';

// Audit F5: PortfolioRenderer pulls in CareerIntelligenceGrid, SalaryBenchmarkWidget,
// the persona schema, and ~30 lucide icons — a big chunk that doesn't need to
// load until a user actually opens the persona tab AND has a complete profile.
// `ssr: false` is safe here: PersonaTab itself only renders inside the
// authenticated app shell, and the underlying renderer is already 'use client'.
const PortfolioRenderer = dynamic(() => import('../portfolio/PortfolioRenderer'), {
  ssr: false,
  loading: () => (
    <div className="min-h-[400px] flex items-center justify-center text-secondary-foreground text-sm">
      Loading persona…
    </div>
  ),
});

interface PersonaTabProps {
  profileData: ProfileData;
  sessionId: string;
  userToken?: string;
  canProceedToMatches: boolean;
  missingMatchSummary: string;
  portfolioCacheClearRef: React.MutableRefObject<{ clearCache?: () => void }>;
}

export default function PersonaTab({
  profileData,
  sessionId,
  userToken,
  canProceedToMatches,
  missingMatchSummary,
  portfolioCacheClearRef,
}: PersonaTabProps) {
  return (
    <div className="min-h-[400px]">
      {canProceedToMatches ? (
        <PortfolioRenderer
          profileData={profileData}
          sessionId={sessionId}
          userToken={userToken}
          manualTrigger={false}
          onCacheClear={portfolioCacheClearRef}
        />
      ) : (
        <Card className="rounded-sm border-border shadow-sm">
          <CardContent className="p-6 text-center sm:p-8">
            <p className="text-base font-semibold text-foreground">
              Complete your target role and skills to generate your persona.
            </p>
            <p className="mt-2 text-sm text-secondary-foreground">
              Missing: {missingMatchSummary || 'Target Role on Goal tab, Skills on Resume tab'}.
            </p>
          </CardContent>
        </Card>
      )}
    </div>
  );
}
