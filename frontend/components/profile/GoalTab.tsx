// frontend/components/profile/GoalTab.tsx
// Essential/Goal tab — target role, compensation, availability, requirements

import React from 'react';
import ProfileFormSection from './ProfileFormSection';
import type { ProfileFieldConfig } from './ProfileFormField';
import type { ProfileData } from '@/types';

const GOAL_FIELDS: ProfileFieldConfig[] = [
  { key: 'goal_essentials_header', label: 'Career Goal', type: 'header', hint: 'Define your target career path', bold: true },
  { key: 'target_role', label: 'Target Role', type: 'text', required: true, placeholder: 'e.g., Senior Product Manager, Software Engineer', hint: 'Job title or role you are targeting' },
  { key: 'target_industry', label: 'Target Industry', type: 'text', required: false, placeholder: 'e.g., FinTech, Healthcare, SaaS', hint: 'Industry or sector you want to work in' },
  { key: 'target_company_type', label: 'Preferred Company Type', type: 'text', required: false, placeholder: 'e.g., Startup, Scaleup, Enterprise', hint: 'Company size/stage' },
  { key: 'target_location', label: 'Preferred Location(s)', type: 'text', required: false, placeholder: 'e.g., Amsterdam, Netherlands', hint: 'Physical city, country, or region only' },
  { key: 'compensation_header', label: 'Compensation', type: 'header', hint: "Stays private; we won't reach out below this." },
  { key: 'min_salary_fulltime', label: 'Min full-time salary', type: 'currency', suffix: '/ year' },
  { key: 'target_salary', label: 'Target salary', type: 'currency', suffix: '/ year', hint: 'What you aim for (min is your floor)' },
  { key: 'availability_header', label: 'Availability', type: 'header' },
  {
    key: 'availability_to_start', label: 'When can you start?', type: 'select', required: false, options: [
      { value: 'immediately', label: 'Immediately' },
      { value: '2_weeks', label: '2 weeks' },
      { value: '1_month', label: '1 month' },
      { value: '2_months', label: '2 months' },
      { value: '3_months', label: '3+ months' }
    ]
  },
  {
    key: 'remote_preference', label: 'Work style preference', type: 'select', required: false, hint: 'Choose remote, hybrid, onsite, or flexible here instead of using location', options: [
      { value: '', label: 'Select...' },
      { value: 'remote', label: 'Remote' },
      { value: 'hybrid', label: 'Hybrid' },
      { value: 'onsite', label: 'On-site' },
      { value: 'flexible', label: 'Flexible' }
    ]
  },
  { key: 'requirements_header', label: 'Requirements', type: 'header' },
  {
    key: 'visa_sponsorship_required', label: 'Visa Sponsorship', type: 'select', required: false, options: [
      { value: 'yes', label: 'Yes' },
      { value: 'no', label: 'No' }
    ]
  },
  { key: 'working_language_pref', label: 'Working Languages', type: 'text', required: false, placeholder: 'e.g., English, German' }
];

interface GoalTabProps {
  profileData: ProfileData;
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  onFieldChange: (fieldKey: string, value: any) => void;
  highlightRequired: boolean;
}

export default function GoalTab({ profileData, onFieldChange, highlightRequired }: GoalTabProps) {
  return (
    <ProfileFormSection
      title="Goal & essentials"
      description="Career target and basics"
      fields={GOAL_FIELDS}
      profileData={profileData}
      onFieldChange={onFieldChange}
      highlightRequired={highlightRequired}
    />
  );
}
