// frontend/components/profile/ProfileFormSection.tsx
// Card wrapper with title, description, and a 2-col grid of ProfileFormFields

import React from 'react';
import ProfileFormField from './ProfileFormField';
import type { ProfileFieldConfig } from './ProfileFormField';
import type { ProfileData, ProfileFieldValue } from '@/types';

export interface ProfileFormSectionProps {
  title: string;
  description: string;
  fields: ProfileFieldConfig[];
  profileData: ProfileData;
  onFieldChange: (fieldKey: string, value: ProfileFieldValue) => void;
  highlightRequired: boolean;
  controlClassName?: string;
}

export default function ProfileFormSection({
  title,
  description,
  fields,
  profileData,
  onFieldChange,
  highlightRequired,
  controlClassName,
}: ProfileFormSectionProps) {
  return (
    <div
      className="rounded-sm border border-border bg-card p-5 sm:p-6 shadow-sm"
    >
      <div className="flex items-start justify-between gap-4">
        <div className="min-w-0">
          <h3 className="font-semibold text-foreground leading-snug text-[length:var(--font-size-xl)]">
            {title}
          </h3>
          <p className="text-[13px] text-secondary-foreground mt-1 leading-relaxed">{description}</p>
        </div>
      </div>
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-x-6 gap-y-5">
        {fields.map((f) => (
          <ProfileFormField
            key={f.key}
            field={f}
            value={profileData[f.key]}
            onChange={onFieldChange}
            highlightRequired={highlightRequired}
            controlClassName={controlClassName}
          />
        ))}
      </div>
    </div>
  );
}
