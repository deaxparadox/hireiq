// frontend/components/chat/InlineCompanyCard.tsx

'use client';

import React from 'react';
import OpportunityCard from '../opportunities/OpportunityCard';
import type { Company } from '../opportunities/types';

interface InlineCompanyCardProps {
  company: Company;
  onSave?: (company: Company) => void;
  isSaved?: boolean;
}

export default function InlineCompanyCard({
  company,
  onSave,
  isSaved = false
}: InlineCompanyCardProps) {
  // The OpportunityCard component now handles all the rendering
  // This wrapper maintains backwards compatibility with existing usage
  return (
    <OpportunityCard
      opportunity={company}
      onSave={onSave}
      isSaved={isSaved}
    />
  );
}
