// frontend/components/profile/PrivateNotesTab.tsx
// Private notes tab — privacy notice + private-only fields

import React from 'react';
import { Lock } from 'lucide-react';
import { Card, CardContent } from '@/components/ui/card';
import ProfileFormField, { type ProfileFieldConfig } from './ProfileFormField';
import type { ProfileData, ProfileFieldValue } from '@/types';

const PRIVATE_FIELDS: ProfileFieldConfig[] = [
  { key: 'urgency_level', label: 'How urgently you need a new role', type: 'text', required: false, placeholder: 'e.g. In the next month, Not in a rush', hint: 'Helps your agent prioritize' },
  { key: 'personal_context', label: 'Personal context for job change', type: 'textarea', required: false, placeholder: 'e.g. Relocating, family reasons, burnout', hint: 'Private context only your agent sees' },
  { key: 'negotiation_notes', label: 'Salary/negotiation notes', type: 'textarea', required: false, placeholder: 'e.g. Must meet X, flexible on equity', hint: 'Never shared' },
  { key: 'other_applications', label: 'Other companies you\'re considering', type: 'tags', required: false, placeholder: 'Company names or "in talks with 2"', hint: 'Helps avoid duplicate outreach' },
];

interface PrivateNotesTabProps {
  profileData: ProfileData;
  onFieldChange: (fieldKey: string, value: ProfileFieldValue) => void;
  highlightRequired: boolean;
}

export default function PrivateNotesTab({ profileData, onFieldChange, highlightRequired }: PrivateNotesTabProps) {
  const fieldMap = new Map(PRIVATE_FIELDS.map((field) => [field.key, field]));
  const sections = [
    {
      sectionKey: 'urgency_level',
      title: 'Urgency level',
      hint: fieldMap.get('urgency_level')?.hint,
      fieldKeys: ['urgency_level'],
      contentClassName: 'grid grid-cols-1 gap-x-4 gap-y-4',
    },
    {
      sectionKey: 'personal_context',
      title: 'Personal context',
      hint: fieldMap.get('personal_context')?.hint,
      fieldKeys: ['personal_context'],
      contentClassName: 'grid grid-cols-1 gap-x-4 gap-y-4',
    },
    {
      sectionKey: 'negotiation_notes',
      title: 'Negotiation notes',
      hint: fieldMap.get('negotiation_notes')?.hint,
      fieldKeys: ['negotiation_notes'],
      contentClassName: 'grid grid-cols-1 gap-x-4 gap-y-4',
    },
    {
      sectionKey: 'other_applications',
      title: 'Other applications',
      hint: fieldMap.get('other_applications')?.hint,
      fieldKeys: ['other_applications'],
      contentClassName: 'grid grid-cols-1 gap-x-4 gap-y-4',
    },
  ] as const;

  return (
    <>
      <Card className="mx-5 mb-4 rounded-xl bg-border-light/70 shadow-none sm:mx-6">
        <CardContent className="p-4">
          <p className="text-sm text-foreground font-medium flex items-center gap-2">
            <Lock className="w-4 h-4 shrink-0 text-secondary-foreground" aria-hidden />
            This tab is private. Nothing here is shared with employers or in outreach.
          </p>
        </CardContent>
      </Card>
      <div className="rounded-sm p-5 sm:p-6">
        <div className="divide-y divide-border-light rounded-sm border border-border-light bg-card">
          {sections.map((section) => (
            <div
              key={section.sectionKey}
              className="grid grid-cols-1 gap-5 px-4 py-5 sm:px-5 lg:grid-cols-[360px_minmax(0,1fr)] lg:gap-6"
            >
              <div className="min-w-0">
                <h4 className="text-[12px] font-semibold uppercase tracking-[0.12em] font-card text-secondary-foreground">
                  {section.title}
                </h4>
                {section.hint && (
                  <p className="mt-1 text-[12px] leading-relaxed text-muted-foreground">
                    {section.hint}
                  </p>
                )}
              </div>

              <div className={section.contentClassName}>
                {section.fieldKeys.map((fieldKey) => {
                  const field = fieldMap.get(fieldKey);
                  if (!field) return null;

                  return (
                    <ProfileFormField
                      key={field.key}
                      field={field}
                      value={profileData[field.key]}
                      onChange={onFieldChange}
                      highlightRequired={highlightRequired}
                      controlClassName="rounded-sm"
                    />
                  );
                })}
              </div>
            </div>
          ))}
        </div>
      </div>
    </>
  );
}
