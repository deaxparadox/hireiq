// frontend/components/profile/PersonaTab.tsx
// Persona tab — shows PortfolioRenderer when profile is complete, else a gate message

import React from 'react';
import PortfolioRenderer from '../portfolio/PortfolioRenderer';
import { Card, CardContent } from '@/components/ui/card';
import type { ProfileData } from '@/types';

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
