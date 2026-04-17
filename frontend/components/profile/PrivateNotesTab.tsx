// frontend/components/profile/PrivateNotesTab.tsx
// Private notes tab — privacy notice + private-only fields

import React from 'react';
import { Lock } from 'lucide-react';
import { Card, CardContent } from '@/components/ui/card';
import ProfileFormSection from './ProfileFormSection';
import type { ProfileFieldConfig } from './ProfileFormField';
import type { ProfileData } from '@/types';

const PRIVATE_FIELDS: ProfileFieldConfig[] = [
  { key: 'urgency_level', label: 'How urgently you need a new role', type: 'text', required: false, placeholder: 'e.g. In the next month, Not in a rush', hint: 'Helps your agent prioritize' },
  { key: 'personal_context', label: 'Personal context for job change', type: 'textarea', required: false, placeholder: 'e.g. Relocating, family reasons, burnout', hint: 'Private context only your agent sees' },
  { key: 'negotiation_notes', label: 'Salary/negotiation notes', type: 'textarea', required: false, placeholder: 'e.g. Must meet X, flexible on equity', hint: 'Never shared' },
  { key: 'other_applications', label: 'Other companies you\'re considering', type: 'tags', required: false, placeholder: 'Company names or "in talks with 2"', hint: 'Helps avoid duplicate outreach' },
];

interface PrivateNotesTabProps {
  profileData: ProfileData;
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  onFieldChange: (fieldKey: string, value: any) => void;
  highlightRequired: boolean;
}

export default function PrivateNotesTab({ profileData, onFieldChange, highlightRequired }: PrivateNotesTabProps) {
  return (
    <>
      <Card className="rounded-xl bg-border-light/70 mb-4 shadow-none">
        <CardContent className="p-4">
          <p className="text-sm text-foreground font-medium flex items-center gap-2">
            <Lock className="w-4 h-4 shrink-0 text-secondary-foreground" aria-hidden />
            This tab is private. Nothing here is shared with employers or in outreach.
          </p>
        </CardContent>
      </Card>
      <ProfileFormSection
        title="Private notes"
        description="For your eyes and your agent only. Never shared with employers or in outreach."
        fields={PRIVATE_FIELDS}
        profileData={profileData}
        onFieldChange={onFieldChange}
        highlightRequired={highlightRequired}
      />
    </>
  );
}
