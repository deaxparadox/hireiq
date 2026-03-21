// frontend/components/profile/ProfileModal.tsx
// Mercor-inspired profile design with horizontal tabs, two-column layout, and indigo-violet FAB


import React, { useState, useEffect, useRef } from 'react';
import { AkiraOnboarding } from '../voice/AkiraOnboarding';
import { XMarkIcon } from '@heroicons/react/24/outline';
import { UserCircle, Lock } from 'lucide-react';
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

// All profile fields for completion (post 012 schema - 20 fields)
const ALL_PROFILE_FIELDS = [
  'current_role', 'target_role', 'target_industry', 'target_company_type', 'target_location',
  'min_salary_fulltime', 'target_salary', 'availability_to_start', 'remote_preference',
  'visa_sponsorship_required', 'working_language_pref', 'career_priority',
  'deal_breakers', 'resume_full_name', 'resume_email', 'resume_education',
  'resume_work_experience', 'resume_skills', 'quantified_achievements', 'professional_summary',
];

// Field categorization for UI (post 012 schema)
const PROFILE_FIELDS = {
  essential: {
    title: "Goal & essentials",
    description: "Career target and basics",
    fields: [
      { key: 'career_goal_header', label: 'Career Goal', type: 'header', hint: 'Define your target career path', bold: true },
      { key: 'target_role', label: 'Target Role', type: 'text', required: true, placeholder: 'e.g., Senior Product Manager, Software Engineer', hint: 'Job title or role you are targeting' },
      { key: 'target_industry', label: 'Target Industry', type: 'text', required: true, placeholder: 'e.g., FinTech, Healthcare, SaaS', hint: 'Industry or sector you want to work in' },
      { key: 'target_company_type', label: 'Preferred Company Type', type: 'text', required: false, placeholder: 'e.g., Startup, Scaleup, Enterprise', hint: 'Company size/stage' },
      { key: 'target_location', label: 'Preferred Location(s)', type: 'text', required: false, placeholder: 'e.g., Amsterdam OR Remote (Europe)', hint: 'Where you want to work' },
      { key: 'compensation_header', label: 'Compensation', type: 'header', hint: "Stays private; we won't reach out below this." },
      { key: 'min_salary_fulltime', label: 'Min full-time salary', type: 'currency', suffix: '/ year' },
      { key: 'target_salary', label: 'Target salary', type: 'currency', suffix: '/ year', hint: 'What you aim for (min is your floor)' },
      { key: 'availability_header', label: 'Availability', type: 'header' },
      { key: 'availability_to_start', label: 'When can you start?', type: 'select', required: true, options: [
        { value: 'immediately', label: 'Immediately' },
        { value: '2_weeks', label: '2 weeks' },
        { value: '1_month', label: '1 month' },
        { value: '2_months', label: '2 months' },
        { value: '3_months', label: '3+ months' }
      ]},
      { key: 'remote_preference', label: 'Remote preference', type: 'select', required: false, options: [
        { value: '', label: 'Select...' },
        { value: 'remote', label: 'Remote' },
        { value: 'hybrid', label: 'Hybrid' },
        { value: 'onsite', label: 'On-site' },
        { value: 'flexible', label: 'Flexible' }
      ]},
      { key: 'requirements_header', label: 'Requirements', type: 'header' },
      { key: 'visa_sponsorship_required', label: 'Visa Sponsorship', type: 'select', required: false, options: [
        { value: 'yes', label: 'Yes' },
        { value: 'no', label: 'No' }
      ]},
      { key: 'working_language_pref', label: 'Working Languages', type: 'text', required: false, placeholder: 'e.g., English, German' }
    ]
  },
  preferences: {
    title: "Career & deal-breakers",
    description: "What matters most and what to avoid",
    fields: [
      { key: 'career_priority', label: 'Career priority', type: 'select', required: false, hint: 'What matters most in your next role', options: [
        { value: '', label: 'Select...' },
        { value: 'growth', label: 'Growth (learning, advancement)' },
        { value: 'stability', label: 'Stability (security, predictability)' },
        { value: 'balanced', label: 'Balanced' }
      ]},
      { key: 'deal_breakers_header', label: 'Deal-breakers', type: 'header', hint: 'e.g. no fully onsite, no tobacco companies' },
      { key: 'deal_breakers', label: 'Deal-breakers', type: 'tags', required: false, placeholder: 'Add one per line or comma-separated' },
      { key: 'professional_summary', label: 'Professional summary', type: 'textarea', required: false, placeholder: 'Short narrative for outreach (can be AI-generated in Persona tab)' }
    ]
  },
  persona: {
    title: "Your Persona",
    description: "AI-generated pitch and interview profile. Generate from your profile data.",
    fields: []
  },
  // Story 7: PrivateFactSheet — never shared with employers
  private: {
    title: "Private notes",
    description: "For your eyes and your agent only. Never shared with employers or in outreach.",
    fields: [
      { key: 'private_header', label: 'Private notes', type: 'header', hint: 'Lock icon: this data is never shared with employers.', bold: true },
      { key: 'urgency_level', label: 'How urgently you need a new role', type: 'text', required: false, placeholder: 'e.g. In the next month, Not in a rush', hint: 'Helps your agent prioritize' },
      { key: 'personal_context', label: 'Personal context for job change', type: 'textarea', required: false, placeholder: 'e.g. Relocating, family reasons, burnout', hint: 'Private context only your agent sees' },
      { key: 'negotiation_notes', label: 'Salary/negotiation notes', type: 'textarea', required: false, placeholder: 'e.g. Must meet X, flexible on equity', hint: 'Never shared' },
      { key: 'other_applications', label: 'Other companies you\'re considering', type: 'tags', required: false, placeholder: 'Company names or "in talks with 2"', hint: 'Helps avoid duplicate outreach' },
    ]
  }
};

type TabKey = 'essential' | 'preferences' | 'resume' | 'persona' | 'private';

const TABS: { key: TabKey; label: string; private?: boolean }[] = [
  { key: 'essential', label: 'Goal' },
  { key: 'preferences', label: 'Preferences' },
  { key: 'resume', label: 'Resume' },
  { key: 'persona', label: 'Your Persona' },
  { key: 'private', label: 'Private notes', private: true },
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
}) => {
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
    'target_location', 'current_role', 'availability_to_start',
    'visa_sponsorship_required', 'working_language_pref'
  ];

  const isProfileComplete = (profile: Record<string, unknown>) =>
    REQUIRED_PROFILE_FIELDS.every(f => {
      const v = profile[f];
      if (Array.isArray(v)) return v.length > 0;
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
    setProfileData({ ...currentProfile });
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
          setProfileData({ ...profile });
          setShowFormView(true);
          onProfileUpdateRef.current?.(profile);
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
        setProfileData({ ...profile });
        setShowFormView(true);
        if (onProfileUpdate) onProfileUpdate(profile);
        toast.success('Profile saved', 'Your profile has been saved. You can review or edit it below.');
        trackEvent('profile_saved');
        onProfileUpdateRef.current?.(profile);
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
  

  // Handle field change - strings, numbers, arrays (career_priority is string)
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const handleFieldChange = (fieldKey: string, value: any) => {
    setProfileData(prev => ({ ...prev, [fieldKey]: value }));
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

  // Assessment completion - no longer writing to profile (soft skills removed from schema)
  const handleAssessmentComplete = () => {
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
    if (field.type === 'textarea') {
      const textVal = value ?? '';
      return (
        <div key={field.key} className="space-y-1.5">
          <label htmlFor={field.key} className="block text-sm font-medium text-[var(--color-text-secondary)]">{field.label}{field.required ? ' *' : ''}</label>
          <textarea
            id={field.key}
            value={textVal}
            onChange={(e) => handleFieldChange(field.key, e.target.value)}
            placeholder={field.placeholder}
            className={common.className + ' min-h-[100px] resize-y'}
            rows={4}
          />
          {field.hint && <p className="text-xs text-[var(--color-text-muted)]">{field.hint}</p>}
        </div>
      );
    }
    if (field.type === 'tags') {
      const arr = Array.isArray(value) ? value : (typeof value === 'string' && value ? value.split(/[\n,]+/).map((s: string) => s.trim()).filter(Boolean) : []);
      const str = arr.join(', ');
      return (
        <div key={field.key} className="space-y-1.5">
          <label htmlFor={field.key} className="block text-sm font-medium text-[var(--color-text-secondary)]">{field.label}{field.required ? ' *' : ''}</label>
          <input
            id={field.key}
            type="text"
            value={str}
            onChange={(e) => {
              const s = e.target.value;
              const next = s ? s.split(/[\n,]+/).map((x: string) => x.trim()).filter(Boolean) : [];
              handleFieldChange(field.key, next);
            }}
            placeholder={field.placeholder}
            className={common.className}
          />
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
        <h2 className="text-lg font-semibold text-[var(--color-text-primary)] mb-1" style={{ fontFamily: 'var(--font-family-serif)' }}>
          {section.title}
        </h2>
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

  return (
    <div className={wrapperClass}>
      <header className="section-header border-b">
        <div className="section-header-icon" aria-hidden>
          <UserCircle className="w-5 h-5" strokeWidth={1.5} />
        </div>
        <div className="section-header-text">
          <h1 className="section-header-title">
            {isVoiceView ? 'Complete Your Profile' : 'Your Profile'}
          </h1>
          <p className="section-header-subtitle">
            {isVoiceView ? 'Have a conversation with Akira to set up your profile' : 'Review and edit your profile. Changes are saved when you click Save.'}
          </p>
        </div>
        {!embedInPage && (
          <button type="button" onClick={onClose} aria-label="Close" className="section-header-close">
            <XMarkIcon className="w-5 h-5" />
          </button>
        )}
      </header>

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
                  className={`shrink-0 py-3 px-4 rounded-xl text-sm font-medium transition-all duration-200 inline-flex items-center gap-1.5 ${
                    activeTab === tab.key
                      ? 'border-[var(--color-accent)] text-[var(--color-accent)] bg-[var(--color-accent-subtle)]'
                      : 'border-transparent text-[var(--color-text-muted)] hover:text-[var(--color-text-secondary)] hover:bg-[var(--color-border-light)]/60'
                  }`}
                >
                  {tab.private && <Lock className="w-3.5 h-3.5" aria-hidden />}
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
              {activeTab === 'preferences' && renderFormSection('preferences')}
              {activeTab === 'private' && (
                <div className="rounded-xl border border-amber-200/60 bg-amber-50/30 dark:bg-amber-900/10 dark:border-amber-700/40 p-4 mb-4">
                  <p className="text-sm text-amber-800 dark:text-amber-200 flex items-center gap-2">
                    <Lock className="w-4 h-4 shrink-0" aria-hidden />
                    This tab is private. Nothing here is shared with employers or in outreach.
                  </p>
                </div>
              )}
              {activeTab === 'private' && renderFormSection('private')}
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
