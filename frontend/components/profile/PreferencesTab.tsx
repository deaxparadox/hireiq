// frontend/components/profile/PreferencesTab.tsx
// Preferences tab — career priority, deal-breakers, professional summary

import React from 'react';
import ProfileFormField, { type ProfileFieldConfig } from './ProfileFormField';
import type { ProfileData, ProfileFieldValue } from '@/types';

const PREFERENCES_FIELDS: ProfileFieldConfig[] = [
  {
    key: 'career_priority', label: 'Career priority', type: 'select', ui_type: 'segmented', required: false, hint: 'What matters most in your next role', options: [
      { value: '', label: 'Select...' },
      { value: 'growth', label: 'Growth (learning, advancement)' },
      { value: 'stability', label: 'Stability (security, predictability)' },
      { value: 'balanced', label: 'Balanced' }
    ]
  },
  { key: 'deal_breakers_header', label: 'Deal-breakers', type: 'header', hint: 'e.g. no fully onsite, no tobacco companies' },
  { key: 'deal_breakers', label: 'Deal-breakers', type: 'tags', required: false, placeholder: 'Add one per line or comma-separated' },
  { key: 'professional_summary', label: 'Professional summary', type: 'textarea', required: false, placeholder: 'Short narrative for outreach (can be AI-generated in Persona tab)' }
];

interface PreferencesTabProps {
  profileData: ProfileData;
  onFieldChange: (fieldKey: string, value: ProfileFieldValue) => void;
  highlightRequired: boolean;
}

export default function PreferencesTab({ profileData, onFieldChange, highlightRequired }: PreferencesTabProps) {
  const fieldMap = new Map(PREFERENCES_FIELDS.map((field) => [field.key, field]));
  const sections = [
    {
      sectionKey: 'career_priority',
      title: 'Career priority',
      hint: fieldMap.get('career_priority')?.hint,
      titleClassName: 'text-secondary-foreground',
      fieldKeys: ['career_priority'],
    },
    {
      sectionKey: 'deal_breakers_header',
      title: fieldMap.get('deal_breakers_header')?.label ?? 'Deal-breakers',
      hint: fieldMap.get('deal_breakers_header')?.hint,
      titleClassName: fieldMap.get('deal_breakers_header')?.bold ? 'text-foreground' : 'text-secondary-foreground',
      fieldKeys: ['deal_breakers'],
    },
    {
      sectionKey: 'professional_summary',
      title: 'Professional summary',
      hint: 'Short narrative for outreach and positioning.',
      titleClassName: 'text-secondary-foreground',
      fieldKeys: ['professional_summary'],
    },
  ] as const;

  return (
    <div className="rounded-sm p-5 sm:p-6">
      <div className="divide-y divide-border-light rounded-sm border border-border-light bg-card">
        {sections.map((section) => (
          <div
            key={section.sectionKey}
            className="grid grid-cols-1 gap-5 px-4 py-5 sm:px-5 lg:grid-cols-[360px_minmax(0,1fr)] lg:gap-6"
          >
            <div className="min-w-0">
              <h4 className={`text-[12px] font-semibold uppercase tracking-[0.12em] font-card ${section.titleClassName}`}>
                {section.title}
              </h4>
              {section.hint && (
                <p className="mt-1 text-[12px] leading-relaxed text-muted-foreground">
                  {section.hint}
                </p>
              )}
            </div>

            <div className="grid grid-cols-1 gap-x-4 gap-y-4 sm:grid-cols-2">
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
                  />
                );
              })}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
