// frontend/components/profile/ProfileModal.tsx
// Mercor-inspired profile design with horizontal tabs, two-column layout, and indigo-violet FAB

import React, { useState, useEffect } from 'react';
import {
  XMarkIcon,
  CheckIcon,
} from '@heroicons/react/24/outline';
import PortfolioRenderer from '../portfolio/PortfolioRenderer';
import ResumeTab from './ResumeTab';
import PowerSkillsAssessment from './PowerSkillsAssessment';
import { useToast } from '../ui/Toast';
import { debugError, debugLog } from '../../lib/debugLog';
import type { ProfileData } from '../../types';

interface ProfileModalProps {
  isOpen: boolean;
  onClose: () => void;
  sessionId: string;
  currentProfile?: ProfileData;
  onProfileUpdate?: (profile: ProfileData) => void;
  userToken?: string;
}

// All profile fields for accurate completion calculation
const ALL_PROFILE_FIELDS = [
  // Essential (10) - includes 3 target fields + 1 location + 6 other essential fields
  'target_role', 'target_industry', 'target_company_type', 'target_location',
  'min_salary_fulltime', 'min_salary_parttime',
  'availability_to_start', 'preferred_hours_per_week',
  'visa_sponsorship_required', 'working_language_pref',
  // Career Priorities (6)
  'purpose_culture_priority', 'diversity_inclusion_priority', 'career_growth_priority',
  'work_life_balance_priority', 'tech_stack_priority', 'location_flexibility_priority',
  // Soft Skills (4)
  'communication_style', 'teamwork_leadership', 'adaptability_creativity', 'personality_type',
  // Resume fields (tracked separately in ResumeTab) - 7 fields (removed resume_city, resume_country)
  'current_role', 'resume_full_name', 'resume_email',
  'resume_education', 'resume_work_experience', 'resume_skills', 'resume_certifications'
];

// Field categorization for UI display
const PROFILE_FIELDS = {
  careerPriorities: {
    title: "Career Priorities",
    description: "Rate what matters most to you in your next role (1 = Not important, 5 = Very important)",
    fields: [
      { key: 'purpose_culture_priority', label: 'Purpose & Culture', type: 'rating', hint: 'Mission-driven work, company values, social impact, workplace culture' },
      { key: 'diversity_inclusion_priority', label: 'Diversity & Inclusion', type: 'rating', hint: 'Diverse teams, inclusive environment, equity initiatives' },
      { key: 'career_growth_priority', label: 'Career Growth', type: 'rating', hint: 'Learning opportunities, mentorship, skill development, advancement paths' },
      { key: 'work_life_balance_priority', label: 'Work-Life Balance', type: 'rating', hint: 'Flexible hours, reasonable workload, time off, remote options' },
      { key: 'tech_stack_priority', label: 'Tech Stack & Innovation', type: 'rating', hint: 'Modern technologies, cutting-edge tools, technical challenges' },
      { key: 'location_flexibility_priority', label: 'Location Flexibility', type: 'rating', hint: 'Remote work, hybrid options, relocation assistance, distributed teams' }
    ]
  },
  essential: {
    title: "Essential Info",
    description: "Tell us about your career aspirations",
    fields: [
      { key: 'career_goal_header', label: 'Career Goal', type: 'header', hint: 'Define your target career path', bold: true },
      { key: 'target_role', label: 'Target Role', type: 'text', required: true, placeholder: 'e.g., Senior Product Manager, Software Engineer, Data Scientist', hint: 'The specific job title or role you are targeting' },
      { key: 'target_industry', label: 'Target Industry', type: 'text', required: true, placeholder: 'e.g., FinTech, Healthcare, E-commerce, SaaS', hint: 'The industry or sector you want to work in' },
      { key: 'target_company_type', label: 'Preferred Company Type', type: 'text', required: false, placeholder: 'e.g., Startup, Scaleup, Mid-sized, Large, Enterprise', hint: 'Company size/stage you prefer to work at' },
      { key: 'target_location', label: 'Preferred Location(s)', type: 'text', required: false, placeholder: 'e.g., Amsterdam, Netherlands OR Remote (Europe)', hint: 'Where you want to work (city, country, or region). Can specify "Remote" or "Flexible"' },
      { key: 'compensation_header', label: 'Minimum expected compensation', type: 'header', hint: "We won't reach out about roles below this. This stays private and won't impact your offers." },
      { key: 'min_salary_fulltime', label: 'Full-time', type: 'currency', suffix: '/ year' },
      { key: 'min_salary_parttime', label: 'Part-time', type: 'currency', suffix: '/ hour' },
      { key: 'availability_header', label: 'Availability', type: 'header', hint: 'Set when you are typically available for work.' },
      { key: 'availability_to_start', label: 'Availability to start', type: 'select', required: true, hint: 'How soon you could begin a new role if offered', options: [
        { value: 'immediately', label: 'Immediately' },
        { value: '2_weeks', label: '2 weeks' },
        { value: '1_month', label: '1 month' },
        { value: '2_months', label: '2 months' },
        { value: '3_months', label: '3+ months' }
      ]},
      { key: 'preferred_hours_per_week', label: 'Preferred time commitment', type: 'number', required: true, hint: "Ideal number of hours you'd like to work each week", placeholder: 'Ex: 40' },
      { key: 'requirements_header', label: 'Job Requirements', type: 'header', hint: 'Specify any job-related requirements for your search' },
      { key: 'visa_sponsorship_required', label: 'Visa Sponsorship', type: 'select', required: false, hint: 'Do you require visa sponsorship for work authorization?', options: [
        { value: 'yes', label: 'Yes' },
        { value: 'no', label: 'No' }
      ]},
      { key: 'working_language_pref', label: 'Working Languages', type: 'text', required: false, hint: 'Languages you prefer to work in (comma-separated)', placeholder: 'e.g., English, German, French' }
    ]
  },
  softSkills: {
    title: "Power Skills",
    description: "Your soft skills and working style",
    fields: [
      { key: 'communication_style', label: 'Communication Style', type: 'text', hint: 'How you communicate with others' },
      { key: 'teamwork_leadership', label: 'Teamwork & Leadership', type: 'text', hint: 'Your approach to working with teams' },
      { key: 'adaptability_creativity', label: 'Adaptability & Creativity', type: 'text', hint: 'How you handle change and solve problems' },
      { key: 'personality_type', label: 'Personality Type', type: 'text', hint: 'Your personality characteristics' }
    ]
  }
};

// Tab configuration including Resume and Persona
type TabKey = 'careerPriorities' | 'resume' | 'essential' | 'softSkills' | 'persona';

const TABS: { key: TabKey; label: string }[] = [
  { key: 'essential', label: 'Goal' },
  { key: 'careerPriorities', label: 'Priorities' },
  { key: 'resume', label: 'Resume' },
  { key: 'softSkills', label: 'Power Skills' },
];

const PERSONA_TAB = { key: 'persona' as TabKey, label: 'Your Persona' };

const ProfileModal: React.FC<ProfileModalProps> = ({
  isOpen,
  onClose,
  sessionId,
  currentProfile = {},
  onProfileUpdate,
  userToken
}) => {
  const toast = useToast();
  const [activeTab, setActiveTab] = useState<TabKey>('essential');
  const [profileData, setProfileData] = useState<ProfileData>({});
  const [isSaving, setIsSaving] = useState(false);
  const [showAssessment, setShowAssessment] = useState(false);

  // Initialize data when modal opens or props change
  useEffect(() => {
    // Initialize with default values for career priorities (defaults to 3 if not set)
    const initialData = {
      ...currentProfile,
      purpose_culture_priority: currentProfile?.purpose_culture_priority ?? 3,
      diversity_inclusion_priority: currentProfile?.diversity_inclusion_priority ?? 3,
      career_growth_priority: currentProfile?.career_growth_priority ?? 3,
      work_life_balance_priority: currentProfile?.work_life_balance_priority ?? 3,
      tech_stack_priority: currentProfile?.tech_stack_priority ?? 3,
      location_flexibility_priority: currentProfile?.location_flexibility_priority ?? 3,
    };

    setProfileData(initialData);
  }, [currentProfile]);

  // Handle field change - accepts strings, numbers, and arrays (for resume fields)
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const handleFieldChange = (fieldKey: string, value: any) => {
    // Convert rating fields to integers
    if (fieldKey.endsWith('_priority') && typeof value === 'string') {
      const finalValue = parseInt(value, 10);
      setProfileData(prev => ({ ...prev, [fieldKey]: finalValue }));
    }
    // Default handling for strings and arrays
    else {
      setProfileData(prev => ({ ...prev, [fieldKey]: value }));
    }
  };

  // Get missing required fields for current section
  const getMissingFields = (section: keyof typeof PROFILE_FIELDS) => {
    const fields = PROFILE_FIELDS[section].fields;
    return fields
      .filter((field: any) => field.required && !profileData[field.key])
      .map((field: any) => field.label);
  };

  // Save profile
  const handleSave = async () => {
    setIsSaving(true);

    try {
      if (userToken) {
        const saveResponse = await fetch(`${process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000'}/user/profile`, {
          method: 'PUT',
          headers: {
            'Content-Type': 'application/json',
            'Authorization': `Bearer ${userToken}`
          },
          body: JSON.stringify({
            session_id: sessionId,
            profile_data: profileData
          })
        });

        if (!saveResponse.ok) {
          debugError('Failed to save profile');
          toast.error('Save failed', 'Please try again.');
          return;
        }

        // Clear portfolio cache since profile has changed
        if ((window as any).portfolioClearCache) {
          (window as any).portfolioClearCache();
        }

        // Notify parent
        if (onProfileUpdate) {
          onProfileUpdate(profileData);
        }

        toast.success('Profile saved', 'Your changes have been saved.');
      } else {
        if (onProfileUpdate) {
          onProfileUpdate(profileData);
        }
      }
    } catch (error) {
      debugError('Error saving profile:', error);
      toast.error('Save failed', 'An unexpected error occurred. Please try again.');
    } finally {
      setIsSaving(false);
    }
  };

  // Handle assessment completion - update all power skills at once
  const handleAssessmentComplete = (results: {
    communication_style: string;
    teamwork_leadership: string;
    adaptability_creativity: string;
    personality_type: string;
  }) => {
    setProfileData(prev => ({
      ...prev,
      ...results
    }));
    setShowAssessment(false);
  };

  if (!isOpen) return null;

  // Check if current tab is a standard form section (not Persona or Resume)
  const isStandardFormTab = activeTab !== 'persona' && activeTab !== 'resume';
  const isFormTab = activeTab !== 'persona'; // Resume tab also shows save button
  const currentSection = isStandardFormTab ? activeTab as keyof typeof PROFILE_FIELDS : null;
  const missingFields = currentSection ? getMissingFields(currentSection) : [];

  return (
    <div className="fixed inset-0 bg-[var(--color-card)] z-[100] flex flex-col animate-modalFadeIn">
      {/* Header - Simple title + close */}
      <div className="px-6 py-4 border-b border-[var(--color-border)] bg-[var(--color-card)]">
        <div className="flex items-center justify-between">
          <h2 className="text-2xl font-bold text-[var(--color-text-primary)]" style={{ fontFamily: 'var(--font-family-serif)' }}>Profile</h2>
          <button
            onClick={onClose}
            aria-label="Close"
            className="p-2 hover:bg-[var(--color-border-light)] rounded-lg transition-colors"
          >
            <XMarkIcon className="w-6 h-6 text-[var(--color-text-muted)] hover:text-[var(--color-text-secondary)]" />
          </button>
        </div>
      </div>

      {/* Tab Navigation - Mercor style with indigo underline */}
      <div className="border-b border-[var(--color-border)] bg-[var(--color-card)]">
        <nav className="flex justify-between px-6" role="tablist">
          <div className="flex gap-8">
            {TABS.map((tab) => (
              <button
                key={tab.key}
                role="tab"
                aria-selected={activeTab === tab.key}
                className={`py-4 text-sm font-medium border-b-2 transition-colors ${
                  activeTab === tab.key
                    ? 'border-[var(--color-accent)] text-[var(--color-accent)]'
                    : 'border-transparent text-[var(--color-text-muted)] hover:text-[var(--color-text-secondary)]'
                }`}
                onClick={() => setActiveTab(tab.key)}
              >
                {tab.label}
              </button>
            ))}
          </div>
          <button
            role="tab"
            aria-selected={activeTab === PERSONA_TAB.key}
            className={`py-4 text-sm font-medium border-b-2 transition-colors ${
              activeTab === PERSONA_TAB.key
                ? 'border-[var(--color-accent)] text-[var(--color-accent)]'
                : 'border-transparent text-[var(--color-text-muted)] hover:text-[var(--color-text-secondary)]'
            }`}
            onClick={() => setActiveTab(PERSONA_TAB.key)}
          >
            {PERSONA_TAB.label}
          </button>
        </nav>
      </div>

      {/* Main Content */}
      <div className="flex-1 flex overflow-hidden" role="tabpanel">
        <div key={activeTab} className="animate-fade-in-up flex-1 flex overflow-hidden">
        {isStandardFormTab && currentSection ? (
          <>
            {/* Left Sidebar - Section info + validation */}
            <div className="w-72 flex-shrink-0 p-8 border-r border-[var(--color-border)] bg-[var(--color-card)]">
              <h3 className="text-lg font-semibold text-[var(--color-text-primary)] mb-2">
                {PROFILE_FIELDS[currentSection].title}
              </h3>
              <p className="text-sm text-[var(--color-text-muted)] mb-6 leading-relaxed">
                {PROFILE_FIELDS[currentSection].description}
              </p>

              {/* Take Assessment button for Power Skills tab */}
              {activeTab === 'softSkills' && !showAssessment && (
                <button
                  onClick={() => setShowAssessment(true)}
                  className="w-full mt-6 px-4 py-3 bg-[var(--color-accent)] text-white rounded-lg text-sm font-medium hover:bg-[var(--color-accent-hover)] transition-colors"
                >
                  Take Assessment
                </button>
              )}

              {/* Validation warnings */}
              {missingFields.length > 0 && (
                <div className="mt-6">
                  <p className="text-sm font-medium text-[var(--color-error)] mb-2">Missing required fields:</p>
                  <ul className="list-disc list-inside text-sm text-[var(--color-error)] space-y-1">
                    {missingFields.map(field => (
                      <li key={field}>{field}</li>
                    ))}
                  </ul>
                </div>
              )}
            </div>

            {/* Right Form Area */}
            <div className="flex-1 overflow-y-auto p-8 bg-[var(--color-card)]">
              {/* Show assessment when active on Power Skills tab */}
              {activeTab === 'softSkills' && showAssessment ? (
                <div className="max-w-2xl">
                  <PowerSkillsAssessment
                    onComplete={handleAssessmentComplete}
                    onCancel={() => setShowAssessment(false)}
                  />
                </div>
              ) : activeTab === 'softSkills' && !profileData.communication_style && !profileData.teamwork_leadership && !profileData.adaptability_creativity && !profileData.personality_type ? (
                /* Power Skills empty state — encourage user to take the assessment */
                <div className="flex flex-col items-center text-center py-16 max-w-md mx-auto">
                  <div className="w-14 h-14 rounded-full bg-[var(--color-accent-light)] flex items-center justify-center mb-4">
                    <svg className="w-7 h-7 text-[var(--color-accent)]" fill="none" viewBox="0 0 24 24" strokeWidth={1.5} stroke="currentColor">
                      <path strokeLinecap="round" strokeLinejoin="round" d="M9.813 15.904 9 18.75l-.813-2.846a4.5 4.5 0 0 0-3.09-3.09L2.25 12l2.846-.813a4.5 4.5 0 0 0 3.09-3.09L9 5.25l.813 2.846a4.5 4.5 0 0 0 3.09 3.09L15.75 12l-2.846.813a4.5 4.5 0 0 0-3.09 3.09ZM18.259 8.715 18 9.75l-.259-1.035a3.375 3.375 0 0 0-2.455-2.456L14.25 6l1.036-.259a3.375 3.375 0 0 0 2.455-2.456L18 2.25l.259 1.035a3.375 3.375 0 0 0 2.455 2.456L21.75 6l-1.036.259a3.375 3.375 0 0 0-2.455 2.456Z" />
                    </svg>
                  </div>
                  <h4 className="text-lg font-semibold text-[var(--color-text-primary)] mb-1" style={{ fontFamily: 'var(--font-family-serif)' }}>
                    Discover Your Power Skills
                  </h4>
                  <p className="text-sm text-[var(--color-text-muted)] mb-6">
                    Take a quick 2-minute assessment to uncover your communication style, leadership approach, and personality traits. This helps us match you with the right teams and cultures.
                  </p>
                  <button
                    onClick={() => setShowAssessment(true)}
                    className="px-6 py-2.5 bg-[var(--color-accent)] text-white rounded-lg hover:bg-[var(--color-accent-hover)] transition-colors text-sm font-medium"
                  >
                    Start Assessment
                  </button>
                </div>
              ) : (
              <div className="max-w-2xl space-y-6">
                {PROFILE_FIELDS[currentSection].fields.map((field) => (
                  <div key={field.key} className={field.type === 'header' ? 'space-y-1 mt-8 first:mt-0' : 'space-y-2'}>
                    {field.type === 'header' ? (
                      /* Section header - displays title with info icon and hint */
                      <>
                        <div className="flex items-center gap-2">
                          <span className="text-sm font-semibold text-[var(--color-text-primary)]">{field.label}</span>
                          <div className="w-4 h-4 rounded-full border border-[var(--color-border)] flex items-center justify-center text-xs text-[var(--color-text-muted)]">i</div>
                        </div>
                        {field.hint && (
                          <p className="text-xs text-[var(--color-text-muted)]">{field.hint}</p>
                        )}
                      </>
                    ) : (
                      /* Regular field rendering */
                      <>
                        <label className={`block text-sm ${(field as any).bold ? 'font-semibold' : 'font-medium'} text-[var(--color-text-secondary)]`}>
                          {field.label}
                          {(field as any).required && <span className="text-[var(--color-error)] ml-1">*</span>}
                        </label>

                        {field.hint && (
                          <p className="text-xs text-[var(--color-text-muted)]">{field.hint}</p>
                        )}

                        {field.type === 'rating' ? (
                      <div className="mt-2">
                        {/* Slider row with labels aligned to slider only */}
                        <div className="flex items-center gap-4">
                          <span className="text-xs text-[var(--color-text-muted)] w-20 flex-shrink-0">Not important</span>
                          <input
                            type="range"
                            min="1"
                            max="5"
                            step="1"
                            className="flex-1 h-2 bg-[var(--color-border)] rounded-lg appearance-none cursor-pointer accent-[var(--color-accent)]"
                            value={profileData[field.key] || 3}
                            onChange={(e) => handleFieldChange(field.key, e.target.value)}
                          />
                          <span className="text-xs text-[var(--color-text-muted)] w-20 text-right flex-shrink-0">Very important</span>
                          <div className="w-10 h-10 flex items-center justify-center bg-[var(--color-accent)] text-white font-semibold rounded-lg text-lg flex-shrink-0">
                            {profileData[field.key] || 3}
                          </div>
                        </div>
                        {/* Number labels below - aligned with slider */}
                        <div className="flex gap-4">
                          <div className="w-20 flex-shrink-0"></div>
                          <div className="flex-1 flex justify-between text-xs text-[var(--color-text-muted)] mt-1 px-1">
                            <span>1</span>
                            <span>2</span>
                            <span>3</span>
                            <span>4</span>
                            <span>5</span>
                          </div>
                          <div className="w-20 flex-shrink-0"></div>
                          <div className="w-10 flex-shrink-0"></div>
                        </div>
                      </div>
                    ) : field.type === 'currency' ? (
                      <div className="flex items-center border border-[var(--color-border)] rounded-lg focus-within:border-[var(--color-accent)] focus-within:ring-2 focus-within:ring-[var(--color-accent-light)] transition-colors duration-200">
                        <span className="px-4 py-3 text-[var(--color-text-muted)] bg-[var(--color-background)] border-r border-[var(--color-border)] rounded-l-lg">$</span>
                        <input
                          type="number"
                          min="0"
                          className="flex-1 px-4 py-3 text-sm focus:outline-none rounded-r-lg [appearance:textfield] [&::-webkit-outer-spin-button]:appearance-none [&::-webkit-inner-spin-button]:appearance-none"
                          value={profileData[field.key] || ''}
                          onChange={(e) => handleFieldChange(field.key, e.target.value)}
                          placeholder="0"
                        />
                        <span className="px-4 py-3 text-[var(--color-text-muted)] bg-[var(--color-background)] border-l border-[var(--color-border)] rounded-r-lg">{(field as any).suffix}</span>
                      </div>
                    ) : field.type === 'select' ? (
                      <select
                        className="w-full px-4 py-3 rounded-lg text-sm transition-colors duration-200 border border-[var(--color-border)] focus:border-[var(--color-accent)] focus:ring-2 focus:ring-[var(--color-accent-light)] focus:outline-none bg-white appearance-none cursor-pointer"
                        value={profileData[field.key] || ''}
                        onChange={(e) => handleFieldChange(field.key, e.target.value)}
                        style={{ backgroundImage: `url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' fill='none' viewBox='0 0 20 20'%3E%3Cpath stroke='%236b7280' stroke-linecap='round' stroke-linejoin='round' stroke-width='1.5' d='m6 8 4 4 4-4'/%3E%3C/svg%3E")`, backgroundPosition: 'right 0.75rem center', backgroundRepeat: 'no-repeat', backgroundSize: '1.5em 1.5em', paddingRight: '2.5rem' }}
                      >
                        <option value="">Select an option</option>
                        {(field as any).options?.map((opt: { value: string; label: string }) => (
                          <option key={opt.value} value={opt.value}>{opt.label}</option>
                        ))}
                      </select>
                    ) : field.type === 'number' ? (
                      <input
                        type="number"
                        min="0"
                        className="w-full px-4 py-3 rounded-lg text-sm transition-colors duration-200 border border-[var(--color-border)] focus:border-[var(--color-accent)] focus:ring-2 focus:ring-[var(--color-accent-light)] focus:outline-none [appearance:textfield] [&::-webkit-outer-spin-button]:appearance-none [&::-webkit-inner-spin-button]:appearance-none"
                        value={profileData[field.key] || ''}
                        onChange={(e) => handleFieldChange(field.key, e.target.value)}
                        placeholder={(field as any).placeholder || ''}
                      />
                    ) : field.type === 'timezone' ? (
                      <select
                        className="w-full px-4 py-3 rounded-lg text-sm transition-colors duration-200 border border-[var(--color-border)] focus:border-[var(--color-accent)] focus:ring-2 focus:ring-[var(--color-accent-light)] focus:outline-none bg-white appearance-none cursor-pointer"
                        value={profileData[field.key] || ''}
                        onChange={(e) => handleFieldChange(field.key, e.target.value)}
                        style={{ backgroundImage: `url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' fill='none' viewBox='0 0 20 20'%3E%3Cpath stroke='%236b7280' stroke-linecap='round' stroke-linejoin='round' stroke-width='1.5' d='m6 8 4 4 4-4'/%3E%3C/svg%3E")`, backgroundPosition: 'right 0.75rem center', backgroundRepeat: 'no-repeat', backgroundSize: '1.5em 1.5em', paddingRight: '2.5rem' }}
                      >
                        <option value="">Select timezone</option>
                        <option value="America/New_York">Eastern Time (ET)</option>
                        <option value="America/Chicago">Central Time (CT)</option>
                        <option value="America/Denver">Mountain Time (MT)</option>
                        <option value="America/Los_Angeles">Pacific Time (PT)</option>
                        <option value="America/Anchorage">Alaska Time (AKT)</option>
                        <option value="Pacific/Honolulu">Hawaii Time (HT)</option>
                        <option value="Europe/London">London (GMT/BST)</option>
                        <option value="Europe/Paris">Central European (CET)</option>
                        <option value="Europe/Berlin">Berlin (CET)</option>
                        <option value="Asia/Dubai">Dubai (GST)</option>
                        <option value="Asia/Kolkata">India (IST)</option>
                        <option value="Asia/Singapore">Singapore (SGT)</option>
                        <option value="Asia/Tokyo">Tokyo (JST)</option>
                        <option value="Asia/Shanghai">China (CST)</option>
                        <option value="Australia/Sydney">Sydney (AEST)</option>
                        <option value="Pacific/Auckland">New Zealand (NZST)</option>
                      </select>
                    ) : field.type === 'textarea' ? (
                      <textarea
                        className="w-full px-4 py-3 rounded-lg min-h-[120px] resize-y text-sm transition-colors duration-200 border border-[var(--color-border)] focus:border-[var(--color-accent)] focus:ring-2 focus:ring-[var(--color-accent-light)] focus:outline-none"
                        value={profileData[field.key] || ''}
                        onChange={(e) => handleFieldChange(field.key, e.target.value)}
                        placeholder={(field as any).placeholder || field.hint || `Enter your ${field.label.toLowerCase()}`}
                      />
                    ) : (
                      <input
                        type="text"
                        className="w-full px-4 py-3 rounded-lg text-sm transition-colors duration-200 border border-[var(--color-border)] focus:border-[var(--color-accent)] focus:ring-2 focus:ring-[var(--color-accent-light)] focus:outline-none"
                        value={profileData[field.key] || ''}
                        onChange={(e) => handleFieldChange(field.key, e.target.value)}
                        placeholder={(field as any).placeholder || field.hint || `Enter your ${field.label.toLowerCase()}`}
                      />
                    )}
                      </>
                    )}
                  </div>
                ))}
              </div>
              )}
            </div>
          </>
        ) : activeTab === 'resume' ? (
          /* Resume Tab - Mercor-style structured resume */
          <div className="flex-1 overflow-y-auto p-8 bg-[var(--color-card)]">
            <ResumeTab
              profileData={profileData}
              onFieldChange={handleFieldChange}
            />
          </div>
        ) : (
          /* Persona Tab - Portfolio Renderer */
          <div className="flex-1 overflow-y-auto bg-[var(--color-background)]">
            <PortfolioRenderer
              profileData={profileData}
              sessionId={sessionId}
              userToken={userToken}
              manualTrigger={true}
              onError={(error) => {
                debugError('Portfolio generation error:', error);
              }}
              onCacheClear={() => {
                debugLog('Portfolio cache was cleared');
              }}
            />
          </div>
        )}
        </div>
      </div>

      {/* Purple FAB - Save button (bottom-right like Mercor) */}
      {isFormTab && (
        <button
          onClick={handleSave}
          disabled={isSaving}
          className="fixed bottom-8 right-8 w-14 h-14 bg-[var(--color-accent)] hover:bg-[var(--color-accent-hover)] text-white rounded-full shadow-lg flex items-center justify-center transition-all disabled:opacity-50 z-50"
          title="Save Profile"
        >
          {isSaving ? (
            <div className="w-5 h-5 border-2 border-white border-t-transparent rounded-full animate-spin" />
          ) : (
            <CheckIcon className="w-6 h-6" />
          )}
        </button>
      )}
    </div>
  );
};

export default ProfileModal;
