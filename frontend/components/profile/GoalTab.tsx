// frontend/components/profile/GoalTab.tsx
// Essential/Goal tab — target role, compensation, availability, requirements

import React from 'react';
import ProfileFormField, { type ProfileFieldConfig } from './ProfileFormField';
import type { ProfileData, ProfileFieldValue } from '@/types';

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
  { key: 'working_language_pref', label: 'Working Languages', type: 'text', required: false, placeholder: 'e.g., English, German' },
  { key: 'deal_breakers_header', label: 'Deal-breakers', type: 'header', hint: 'e.g. no fully onsite, no tobacco companies' },
  { key: 'deal_breakers', label: 'Deal-breakers', type: 'tags', required: false, placeholder: 'Add one per line or comma-separated' },
];

interface GoalTabProps {
  profileData: ProfileData;
  onFieldChange: (fieldKey: string, value: ProfileFieldValue) => void;
  highlightRequired: boolean;
}

export default function GoalTab({ profileData, onFieldChange, highlightRequired }: GoalTabProps) {
  const fieldMap = new Map(GOAL_FIELDS.map((field) => [field.key, field]));
  const sections = [
    {
      headerKey: 'goal_essentials_header',
      fieldKeys: ['target_role', 'target_industry', 'target_company_type', 'target_location'],
    },
    {
      headerKey: 'compensation_header',
      fieldKeys: ['min_salary_fulltime', 'target_salary'],
    },
    {
      headerKey: 'availability_header',
      fieldKeys: ['availability_to_start', 'remote_preference'],
    },
    {
      headerKey: 'requirements_header',
      fieldKeys: ['visa_sponsorship_required', 'working_language_pref'],
    },
    {
      headerKey: 'deal_breakers_header',
      fieldKeys: ['deal_breakers'],
    },
  ] as const;

  return (
    <div className="rounded-sm">
      <div className="divide-y divide-border-light rounded-sm border border-border-light bg-card">
        {sections.map((section) => {
          const header = fieldMap.get(section.headerKey);
          if (!header) return null;

          return (
            <div
              key={section.headerKey}
              className="grid grid-cols-1 gap-5 px-4 py-5 sm:px-5 lg:grid-cols-[360px_minmax(0,1fr)] lg:gap-6"
            >
              <div className="min-w-0">
                <h4
                  className={`text-[12px] font-semibold uppercase tracking-[0.12em] font-card ${
                    header.bold ? 'text-foreground' : 'text-secondary-foreground'
                  }`}
                >
                  {header.label}
                </h4>
                {header.hint && (
                  <p className="mt-1 text-[12px] leading-relaxed text-muted-foreground">
                    {header.hint}
                  </p>
                )}
              </div>

              <div className="grid grid-cols-1 gap-x-8 gap-y-4 sm:grid-cols-2">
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
          );
        })}
      </div>
    </div>
  );
}
