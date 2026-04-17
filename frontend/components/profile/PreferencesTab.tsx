// frontend/components/profile/PreferencesTab.tsx
// Preferences tab — career priority, deal-breakers, professional summary

import React from 'react';
import ProfileFormSection from './ProfileFormSection';
import type { ProfileFieldConfig } from './ProfileFormField';
import type { ProfileData } from '@/types';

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
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  onFieldChange: (fieldKey: string, value: any) => void;
  highlightRequired: boolean;
}

export default function PreferencesTab({ profileData, onFieldChange, highlightRequired }: PreferencesTabProps) {
  return (
    <ProfileFormSection
      title="Career & deal-breakers"
      description="What matters most and what to avoid"
      fields={PREFERENCES_FIELDS}
      profileData={profileData}
      onFieldChange={onFieldChange}
      highlightRequired={highlightRequired}
    />
  );
}
