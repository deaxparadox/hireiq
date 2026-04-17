// frontend/components/profile/ProfileFormSection.tsx
// Card wrapper with title, description, and a 2-col grid of ProfileFormFields

import React from 'react';
import ProfileFormField from './ProfileFormField';
import type { ProfileFieldConfig } from './ProfileFormField';
import type { ProfileData } from '@/types';

export interface ProfileFormSectionProps {
  title: string;
  description: string;
  fields: ProfileFieldConfig[];
  profileData: ProfileData;
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  onFieldChange: (fieldKey: string, value: any) => void;
  highlightRequired: boolean;
}

export default function ProfileFormSection({
  title,
  description,
  fields,
  profileData,
  onFieldChange,
  highlightRequired,
}: ProfileFormSectionProps) {
  return (
    <div
      className="rounded-2xl border border-border bg-card p-5 sm:p-6 shadow-md ring-1 ring-border"
    >
      <div className="flex items-start justify-between gap-4">
        <div className="min-w-0">
          <h3 className="font-semibold text-foreground leading-snug text-[length:var(--font-size-xl)]">
            {title}
          </h3>
          <p className="text-[13px] text-secondary-foreground mt-1 leading-relaxed">{description}</p>
        </div>
      </div>
      <div className="mt-5 grid grid-cols-1 sm:grid-cols-2 gap-x-6 gap-y-5">
        {fields.map((f) => (
          <ProfileFormField
            key={f.key}
            field={f}
            value={profileData[f.key]}
            onChange={onFieldChange}
            highlightRequired={highlightRequired}
          />
        ))}
      </div>
    </div>
  );
}
