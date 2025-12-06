// frontend/components/chat/InlineRecruiterCard.tsx

'use client';

import React from 'react';
import OpportunityCard from '../opportunities/OpportunityCard';
import type { Recruiter } from '../opportunities/types';

interface InlineRecruiterCardProps {
  recruiter: Recruiter;
  onSave?: (recruiter: Recruiter) => void;
  isSaved?: boolean;
}

export default function InlineRecruiterCard({
  recruiter,
  onSave,
  isSaved = false
}: InlineRecruiterCardProps) {
  // The OpportunityCard component now handles all the rendering
  // This wrapper maintains backwards compatibility with existing usage
  // NEW: Recruiters now have save functionality!
  return (
    <OpportunityCard
      opportunity={recruiter}
      onSave={onSave}
      isSaved={isSaved}
    />
  );
}
