// frontend/components/profile/IncompleteProfileBanner.tsx
// Warning banner shown when required profile fields are incomplete

import React from 'react';
import { Button } from '@/components/ui/button';
import type { ProfileData } from '../../types';

type TabKey = 'essential' | 'preferences' | 'resume' | 'persona' | 'private';

interface IncompleteProfileBannerProps {
  profileData: ProfileData;
  canProceedToMatches: boolean;
  onTabChange: (tab: TabKey) => void;
}

export default function IncompleteProfileBanner({
  profileData,
  canProceedToMatches,
  onTabChange,
}: IncompleteProfileBannerProps) {
  const hasSkills = profileData.resume_skills && (
    Array.isArray(profileData.resume_skills)
      ? profileData.resume_skills.length > 0
      : String(profileData.resume_skills).trim().length > 0
  );

  return (
    <div className="mb-6 rounded-xl border border-border px-4 py-3 animate-fade-in flex flex-col sm:flex-row sm:items-center justify-between gap-3 shadow-sm bg-background">
      <div className="flex items-center gap-3">
        <div className="flex -space-x-1">
          <div className={`w-2 h-2 rounded-full border-2 border-white ${profileData.target_role ? 'bg-success' : 'bg-destructive animate-pulse'}`} />
          <div className={`w-2 h-2 rounded-full border-2 border-white ${hasSkills ? 'bg-success' : 'bg-destructive animate-pulse'}`} />
        </div>
        <span className="text-[13px] font-semibold text-foreground">
          {canProceedToMatches
            ? 'All core details ready.'
            : 'Unlock profile matches by completing your core details.'}
        </span>
      </div>

      {!canProceedToMatches && (
        <div className="flex items-center gap-2">
          {!profileData.target_role && (
            <Button
              variant="outline"
              onClick={() => onTabChange('essential')}
              className="px-1 py-1 rounded-xl text-[6px] font-italic bg-white cursor-pointer border-destructive-light text-destructive h-auto"
            >
              Add Role
            </Button>
          )}
          {!hasSkills && (
            <Button
              variant="outline"
              onClick={() => onTabChange('resume')}
              className="px-1 py-1 rounded-xl text-[6px] font-italic bg-white cursor-pointer border-destructive-light text-destructive h-auto"
            >
              Add Skills
            </Button>
          )}
        </div>
      )}
    </div>
  );
}
