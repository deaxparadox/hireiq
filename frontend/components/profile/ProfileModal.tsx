// frontend/components/profile/ProfileModal.tsx
// Mercor-inspired profile design with horizontal tabs, two-column layout, and indigo-violet FAB


import React, { useState, useEffect, useRef } from 'react';
import { useRouter } from 'next/navigation';
import { AkiraOnboarding } from '../voice/AkiraOnboarding';
import { XMarkIcon, ArrowLeftIcon } from '@heroicons/react/24/outline';
import PortfolioRenderer from '../portfolio/PortfolioRenderer';
import ResumeTab from './ResumeTab';
import PowerSkillsAssessment from './PowerSkillsAssessment';
import { useToast } from '../ui/Toast';
import { debugError, debugLog } from '../../lib/debugLog';
import { API_URL } from '@/lib/config';
import { trackEvent } from '@/lib/analytics';
import type { ProfileData } from '../../types';

interface ProfileModalProps {
  isOpen: boolean;
  onClose: () => void;
  sessionId: string;
  currentProfile?: ProfileData;
  onProfileUpdate?: (profile: ProfileData) => void;
  userToken?: string;
  startWithVoice?: boolean;
  embedInPage?: boolean;
  backRoute?: string;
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
  },
  persona: {
    title: "Your Persona",
    description: "How you show up at work: communication, leadership style, and personality. This helps match you with roles and teams that fit.",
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
  { key: 'persona', label: 'Your Persona' },
];

const ProfileModal: React.FC<ProfileModalProps> = ({
  isOpen,
  onClose,
  sessionId,
  currentProfile = {},
  onProfileUpdate,
  userToken,
  startWithVoice = true,
  embedInPage,
  backRoute,
}) => {
  const router = useRouter();
  const toast = useToast();
  const [activeTab, setActiveTab] = useState<TabKey>('essential');
  const [profileData, setProfileData] = useState<ProfileData>({});
  const [isSaving, setIsSaving] = useState(false);
  const [showAssessment, setShowAssessment] = useState(false);
  const [profileComplete, setProfileComplete] = useState(false);
  // When true, show the full tabbed form (data from API). When false and startWithVoice, show voice.
  const [showFormView, setShowFormView] = useState(!startWithVoice);
  // When true, we've done the initial "is profile already complete?" check (Personalize flow only).
  const [profileCheckDone, setProfileCheckDone] = useState(!startWithVoice);
  const hasShownCompleteToast = useRef(false);
  const intervalRef = useRef<ReturnType<typeof setInterval> | null>(null);
  // Throttle GET /user/profile: skip if we fetched in the last 2s (avoids storm when token/session re-run effects)
  const lastProfileFetchAt = useRef<number>(0);
  const PROFILE_FETCH_THROTTLE_MS = 2000;
  // Ref for portfolio cache clear (used when profile is saved so Persona tab can regenerate)
  const portfolioCacheClearRef = useRef<{ clearCache?: () => void }>({});
  // Refs for callbacks used in profile-fetch effects so deps stay stable and we avoid request storms (GET /user/profile)
  const onProfileUpdateRef = useRef(onProfileUpdate);
  const toastRef = useRef(toast);
  onProfileUpdateRef.current = onProfileUpdate;
  toastRef.current = toast;

  const REQUIRED_PROFILE_FIELDS = [
    'resume_full_name', 'resume_email', 'target_role', 'target_industry',
    'target_location', 'current_role', 'preferred_hours_per_week',
    'availability_to_start', 'visa_sponsorship_required', 'working_language_pref',
    'work_life_balance_priority', 'career_growth_priority', 'tech_stack_priority',
    'diversity_inclusion_priority', 'purpose_culture_priority', 'location_flexibility_priority',
    'communication_style', 'teamwork_leadership', 'adaptability_creativity', 'personality_type'
  ];

  const isProfileComplete = (profile: Record<string, unknown>) =>
    REQUIRED_PROFILE_FIELDS.every(f => {
      const v = profile[f];
      return v !== null && v !== undefined && v !== '';
    });

  useEffect(() => {
    if (!isOpen) {
      hasShownCompleteToast.current = false;
      setShowFormView(!startWithVoice);
      setProfileCheckDone(!startWithVoice);
    }
  }, [isOpen, startWithVoice]);

  // Initialize profileData from currentProfile (e.g. Sidebar fetches and passes it)
  useEffect(() => {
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

  // Personalize flow: on open, check if profile is already complete → show form; else show voice agent
  useEffect(() => {
    if (!isOpen || !startWithVoice || !userToken) return;

    let cancelled = false;
    const check = async () => {
      if (Date.now() - lastProfileFetchAt.current < PROFILE_FETCH_THROTTLE_MS) return;
      lastProfileFetchAt.current = Date.now();
      try {
        const response = await fetch(`${API_URL}/user/profile`, {
          method: 'GET',
          headers: { 'Authorization': `Bearer ${userToken}` }
        });
        if (!response.ok || cancelled) {
          setProfileCheckDone(true);
          return;
        }
        const data = await response.json();
        const profile = data.profile || {};
        if (cancelled) return;

        setProfileCheckDone(true);
        if (isProfileComplete(profile)) {
          const merged = {
            ...profile,
            purpose_culture_priority: profile.purpose_culture_priority ?? 3,
            diversity_inclusion_priority: profile.diversity_inclusion_priority ?? 3,
            career_growth_priority: profile.career_growth_priority ?? 3,
            work_life_balance_priority: profile.work_life_balance_priority ?? 3,
            tech_stack_priority: profile.tech_stack_priority ?? 3,
            location_flexibility_priority: profile.location_flexibility_priority ?? 3,
          };
          setProfileData(merged);
          setShowFormView(true);
          onProfileUpdateRef.current?.(merged);
        }
      } catch (e) {
        if (!cancelled) setProfileCheckDone(true);
        debugError('Error checking profile:', e);
      }
    };
    check();
    return () => { cancelled = true; };
  }, [isOpen, startWithVoice, userToken]);

  // Poll GET /user/profile when in voice flow; when complete, fetch profile and switch to form view (no redirect)
  useEffect(() => {
    if (!isOpen || !userToken || !startWithVoice || showFormView || !profileCheckDone) return;

    const fetchAndShowForm = async () => {
      if (Date.now() - lastProfileFetchAt.current < PROFILE_FETCH_THROTTLE_MS) return;
      lastProfileFetchAt.current = Date.now();
      try {
        const response = await fetch(`${API_URL}/user/profile`, {
          method: 'GET',
          headers: { 'Authorization': `Bearer ${userToken}` }
        });
        if (!response.ok) return;
        const data = await response.json();
        const profile = data.profile || {};
        if (!isProfileComplete(profile) || hasShownCompleteToast.current) return;

        hasShownCompleteToast.current = true;
        setProfileComplete(true);
        // Merge fetched profile with priority defaults and switch to form view (no redirect)
        const merged = {
          ...profile,
          purpose_culture_priority: profile.purpose_culture_priority ?? 3,
          diversity_inclusion_priority: profile.diversity_inclusion_priority ?? 3,
          career_growth_priority: profile.career_growth_priority ?? 3,
          work_life_balance_priority: profile.work_life_balance_priority ?? 3,
          tech_stack_priority: profile.tech_stack_priority ?? 3,
          location_flexibility_priority: profile.location_flexibility_priority ?? 3,
        };
        setProfileData(merged);
        setShowFormView(true);
        if (onProfileUpdate) onProfileUpdate(merged);
        toast.success('Profile saved', 'Your profile has been saved. You can review or edit it below.');
        trackEvent('profile_saved');
        onProfileUpdateRef.current?.(merged);
        toastRef.current?.success('Profile saved', 'Your profile has been saved. You can review or edit it below.');
      } catch (e) {
        debugError('Error checking profile:', e);
      }
    };

    const POLL_INTERVAL_MS = 8000;
    const INITIAL_DELAY_MS = 2000;
    const startDelay = setTimeout(() => {
      fetchAndShowForm();
      const interval = setInterval(fetchAndShowForm, POLL_INTERVAL_MS);
      intervalRef.current = interval;
    }, INITIAL_DELAY_MS);
    return () => {
      clearTimeout(startDelay);
      if (intervalRef.current) clearInterval(intervalRef.current);
    };
  }, [isOpen, userToken, startWithVoice, showFormView, profileCheckDone]);
  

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
        const saveResponse = await fetch(`${API_URL}/user/profile`, {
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

        // Clear portfolio cache so Your Persona tab can regenerate with new profile data
        (portfolioCacheClearRef as any).clearCache?.();

        // Notify parent
        if (onProfileUpdate) {
          onProfileUpdate(profileData);
        }

        toast.success('Profile saved', 'Your changes have been saved.');
        trackEvent('profile_saved');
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

  const inputBaseClass = 'w-full px-3.5 py-2.5 rounded-xl border border-[var(--color-border)] bg-[var(--color-card)] text-[var(--color-text-primary)] placeholder:text-[var(--color-text-muted)] focus:outline-none focus:ring-2 focus:ring-[var(--color-accent)]/40 focus:border-[var(--color-accent)] transition-colors';

  // Render a single form field (header, text, number, currency, select, rating)
  const renderField = (field: { key: string; label: string; type: string; required?: boolean; placeholder?: string; hint?: string; options?: { value: string; label: string }[]; suffix?: string; bold?: boolean }) => {
    if (field.type === 'header') {
      return (
        <h3 key={field.key} className={`text-sm font-medium text-[var(--color-text-secondary)] mt-6 first:mt-0 mb-2 ${field.bold ? 'font-semibold text-[var(--color-text-primary)] text-base' : ''}`}>
          {field.label}
        </h3>
      );
    }
    const value = profileData[field.key];
    const common = {
      id: field.key,
      value: value ?? '',
      onChange: (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => handleFieldChange(field.key, e.target.value),
      className: inputBaseClass,
    };
    if (field.type === 'rating') {
      const numValue = typeof value === 'number' ? value : Number(value) || 3;
      return (
        <div key={field.key} className="space-y-2">
          <label className="block text-sm font-medium text-[var(--color-text-secondary)]">{field.label}</label>
          <div className="flex flex-wrap gap-2">
            {[1, 2, 3, 4, 5].map((i) => (
              <button
                key={i}
                type="button"
                onClick={() => handleFieldChange(field.key, i)}
                className={`min-w-[2.75rem] h-11 rounded-xl border text-sm font-semibold transition-all ${numValue === i ? 'border-[var(--color-accent)] bg-[var(--color-accent-subtle)] text-[var(--color-accent)] ring-1 ring-[var(--color-accent)]/30' : 'border-[var(--color-border)] hover:border-[var(--color-accent)]/50 hover:bg-[var(--color-border-light)]'}`}
              >
                {i}
              </button>
            ))}
          </div>
          {field.hint && <p className="text-xs text-[var(--color-text-muted)] mt-1">{field.hint}</p>}
        </div>
      );
    }
    if (field.type === 'select') {
      return (
        <div key={field.key} className="space-y-1.5">
          <label htmlFor={field.key} className="block text-sm font-medium text-[var(--color-text-secondary)]">{field.label}{field.required ? ' *' : ''}</label>
          <select {...common} value={String(value ?? '')} className={common.className + ' cursor-pointer'}>
            <option value="">Select...</option>
            {(field.options || []).map((o) => (
              <option key={o.value} value={o.value}>{o.label}</option>
            ))}
          </select>
          {field.hint && <p className="text-xs text-[var(--color-text-muted)]">{field.hint}</p>}
        </div>
      );
    }
    if (field.type === 'number' || field.type === 'currency') {
      const numVal = value !== undefined && value !== null && value !== '' ? value : '';
      return (
        <div key={field.key} className="space-y-1.5">
          <label htmlFor={field.key} className="block text-sm font-medium text-[var(--color-text-secondary)]">{field.label}{field.required ? ' *' : ''}</label>
          <div className="flex items-center gap-2 flex-wrap">
            <input
              id={field.key}
              type="number"
              placeholder={field.placeholder}
              className={common.className}
              value={numVal}
              onChange={(e) => handleFieldChange(field.key, e.target.value === '' ? '' : Number(e.target.value))}
            />
            {field.suffix && <span className="text-sm text-[var(--color-text-muted)]">{field.suffix}</span>}
          </div>
          {field.hint && <p className="text-xs text-[var(--color-text-muted)]">{field.hint}</p>}
        </div>
      );
    }
    return (
      <div key={field.key} className="space-y-1.5">
        <label htmlFor={field.key} className="block text-sm font-medium text-[var(--color-text-secondary)]">{field.label}{field.required ? ' *' : ''}</label>
        <input {...common} type="text" placeholder={field.placeholder} />
        {field.hint && <p className="text-xs text-[var(--color-text-muted)]">{field.hint}</p>}
      </div>
    );
  };

  const renderFormSection = (sectionKey: keyof typeof PROFILE_FIELDS) => {
    const section = PROFILE_FIELDS[sectionKey];
    if (!section) return null;
    return (
      <div className="rounded-2xl border border-[var(--color-border)] bg-[var(--color-card)] p-5 sm:p-6 shadow-sm">
        <h3 className="text-lg font-semibold text-[var(--color-text-primary)] mb-1" style={{ fontFamily: 'var(--font-family-serif)' }}>
          {section.title}
        </h3>
        <p className="text-sm text-[var(--color-text-secondary)] mb-5">{section.description}</p>
        <div className="grid gap-5">
          {section.fields.map((f) => renderField(f as Parameters<typeof renderField>[0]))}
        </div>
      </div>
    );
  };

  if (!isOpen) return null;

  const isCheckingProfile = startWithVoice && !profileCheckDone;
  const isVoiceView = startWithVoice && profileCheckDone && !showFormView;

  const wrapperClass = embedInPage
    ? 'flex-1 flex flex-col min-h-0 overflow-hidden bg-[var(--color-background)]'
    : 'fixed inset-0 z-[100] flex flex-col animate-modalFadeIn bg-[var(--color-background)]';

  const handleBack = () => {
    if (backRoute) {
      router.push(backRoute);
    } else {
      onClose();
    }
  };

  return (
    <div className={wrapperClass}>
      <div className="shrink-0 px-4 sm:px-6 py-4 sm:py-5 border-b relative" style={{ borderColor: 'var(--color-border)', backgroundColor: 'var(--color-card)' }}>
        <div className="absolute bottom-0 left-0 right-0 h-px bg-gradient-to-r from-transparent via-[var(--color-accent)]/30 to-transparent opacity-80" aria-hidden />
        <div className="flex items-center gap-4 relative">
          {embedInPage && (
            <button
              onClick={handleBack}
              aria-label="Back"
              className="shrink-0 p-2.5 rounded-xl text-[var(--color-text-muted)] cursor-pointer hover:text-[var(--color-text-primary)] hover:bg-[var(--color-border-light)] active:scale-95 focus:outline-none focus:ring-2 focus:ring-[var(--color-accent)] focus:ring-offset-2 transition-all duration-200"
            >
              <ArrowLeftIcon className="w-5 h-5 sm:w-6 sm:h-6" />
            </button>
          )}
          <div className="flex-1 min-w-0">
            <h2 className="text-xl sm:text-2xl font-bold tracking-tight text-[var(--color-text-primary)]" style={{ fontFamily: 'var(--font-family-serif)' }}>
              {isVoiceView ? 'Complete Your Profile' : 'Your Profile'}
            </h2>
            <p className="text-sm text-[var(--color-text-secondary)] mt-1.5 max-w-xl leading-relaxed">
              {isVoiceView ? 'Have a conversation with Akira to set up your profile' : 'Review and edit your profile. Changes are saved when you click Save.'}
            </p>
          </div>
          {!embedInPage && (
            <button
              onClick={onClose}
              aria-label="Close"
              className="shrink-0 p-2.5 rounded-xl text-[var(--color-text-muted)] cursor-pointer hover:text-[var(--color-text-primary)] hover:bg-[var(--color-border-light)] active:scale-95 focus:outline-none focus:ring-2 focus:ring-[var(--color-accent)] focus:ring-offset-2 transition-all duration-200"
            >
              <XMarkIcon className="w-5 h-5 sm:w-6 sm:h-6" />
            </button>
          )}
        </div>
      </div>

      {isCheckingProfile ? (
        <div className="flex-1 flex items-center justify-center p-8 bg-[var(--color-background)]">
          <div className="flex flex-col items-center gap-5 animate-fade-in rounded-2xl border border-[var(--color-border)] bg-[var(--color-card)] px-10 py-8 shadow-[var(--shadow-md)]">
            <div className="auth-spinner w-8 h-8" />
            <p className="text-sm text-[var(--color-text-secondary)]">Checking your profile...</p>
            <p className="text-xs text-[var(--color-text-muted)]">This may take a moment</p>
          </div>
        </div>
      ) : isVoiceView ? (
        <div className="flex-1 flex items-center justify-center p-6 sm:p-8 overflow-auto bg-[var(--color-background)]">
          <div className="w-full max-w-2xl animate-fade-in">
            <AkiraOnboarding onClose={() => {}} />
          </div>
        </div>
      ) : (
        <>
          {startWithVoice && (
            <div className="shrink-0 px-4 sm:px-6 py-3 border-b border-[var(--color-border)] bg-[var(--color-accent-subtle)] flex items-center justify-between gap-4 flex-wrap">
              <p className="text-sm text-[var(--color-text-secondary)]">
                You can also complete your profile by talking to Akira.
              </p>
              <button
                type="button"
                onClick={() => setShowFormView(false)}
                className="px-4 py-2 rounded-xl text-sm font-medium bg-[var(--color-accent)] text-[var(--color-text-inverse)] hover:bg-[var(--color-accent-hover)] transition-colors"
              >
                Start voice interview
              </button>
            </div>
          )}
          <div className="shrink-0 border-b" style={{ borderColor: 'var(--color-border)', backgroundColor: 'var(--color-card)' }}>
            <nav className="flex px-4 sm:px-6 gap-1 overflow-x-auto scrollbar-thin py-1" aria-label="Profile sections">
              {TABS.map((tab) => (
                <button
                  key={tab.key}
                  type="button"
                  onClick={() => setActiveTab(tab.key)}
                  className={`shrink-0 py-3 px-4 rounded-xl text-sm font-medium transition-all duration-200 border-b-2 -mb-px ${
                    activeTab === tab.key
                      ? 'border-[var(--color-accent)] text-[var(--color-accent)] bg-[var(--color-accent-subtle)]'
                      : 'border-transparent text-[var(--color-text-muted)] hover:text-[var(--color-text-secondary)] hover:bg-[var(--color-border-light)]/60'
                  }`}
                >
                  {tab.label}
                </button>
              ))}
            </nav>
          </div>

          <div className="flex-1 overflow-auto p-4 sm:p-6 bg-[var(--color-background)] relative">
            <div className="absolute top-0 left-0 right-0 h-4 bg-gradient-to-b from-[var(--color-background)] to-transparent pointer-events-none z-10" aria-hidden />
            <div className="max-w-3xl mx-auto animate-fade-in">
              {activeTab === 'resume' && <ResumeTab profileData={profileData} onFieldChange={handleFieldChange} />}
              {activeTab === 'essential' && renderFormSection('essential')}
              {activeTab === 'careerPriorities' && renderFormSection('careerPriorities')}
              {activeTab === 'softSkills' && renderFormSection('softSkills')}
              {activeTab === 'persona' && (
                <div className="min-h-[400px]">
                  <PortfolioRenderer
                    profileData={profileData}
                    sessionId={sessionId}
                    userToken={userToken}
                    manualTrigger={true}
                    onCacheClear={portfolioCacheClearRef as unknown as () => void}
                  />
                </div>
              )}
            </div>
          </div>

          <div className="shrink-0 px-4 sm:px-6 py-3 sm:py-4 border-t border-[var(--color-border)] bg-[var(--color-card)] shadow-[0_-2px_12px_rgba(0,0,0,0.04)]">
            <div className="max-w-3xl mx-auto flex flex-wrap items-center justify-end gap-3">
              <button
                type="button"
                onClick={onClose}
                className="px-4 py-2.5 rounded-xl border border-[var(--color-border)] bg-[var(--color-background)] text-[var(--color-text-secondary)] font-medium text-sm hover:bg-[var(--color-border-light)] focus:outline-none focus:ring-2 focus:ring-[var(--color-accent)] focus:ring-offset-2 transition-colors"
              >
                Close
              </button>
              <button
                onClick={handleSave}
                disabled={isSaving || !userToken}
                className="px-6 py-2.5 rounded-xl font-semibold text-sm shadow-sm hover:opacity-90 hover:shadow-md focus:outline-none focus:ring-2 focus:ring-[var(--color-accent)] focus:ring-offset-2 disabled:opacity-50 disabled:cursor-not-allowed transition-all duration-200"
                style={{ backgroundColor: 'var(--color-accent)', color: '#ffffff' }}
              >
                {isSaving ? (
                  <span className="inline-flex items-center gap-2">
                    <span className="auth-spinner w-4 h-4 border-2 border-white border-t-transparent rounded-full animate-spin" aria-hidden />
                    Saving...
                  </span>
                ) : (
                  'Save profile'
                )}
              </button>
            </div>
          </div>
        </>
      )}
    </div>
  );
};

export default ProfileModal;
