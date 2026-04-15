// frontend/components/profile/ProfileModal.tsx
// Mercor-inspired profile design with horizontal tabs, two-column layout, and indigo-violet FAB


import React, { useState, useEffect, useRef } from 'react';
import { useRouter } from 'next/navigation';
import { XMarkIcon } from '@heroicons/react/24/outline';
import {
  UserCircle,
  Lock,
  Mic,
  User,
  MessageSquare,
  Crosshair,
  ListFilter,
  FileUser,
  UserPen,
  LockKeyhole,
  AlertTriangle,
  type LucideIcon,
} from 'lucide-react';
import PortfolioRenderer from '../portfolio/PortfolioRenderer';
import ResumeTab from './ResumeTab';
import PowerSkillsAssessment from './PowerSkillsAssessment';
import { useAuth } from '../../hooks/useAuth';
import { useProfileOptional } from '@/contexts/ProfileContext';
import { useToast } from '../ui/Toast';
import { debugLog, debugError } from '../../lib/debugLog';
import { Spinner } from '../ui/ios-spinner';
import { trackEvent } from '@/lib/analytics';
import type { ProfileData } from '../../types';
import { apiClient, ApiError } from '@/lib/apiClient';
import { getEmbeddableWrapperClass } from '@/lib/embeddableModal';
import { useAkira } from '@/contexts/AkiraContext';
import {
  canProceedToMatches as canProfileProceedToMatches,
  getMissingMatchFieldDetails,
} from '@/lib/profileJourney';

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
  /** When true, highlight required empty fields in red and show an incomplete banner */
  highlightRequired?: boolean;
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
    ]
  },
  preferences: {
    title: "Career & deal-breakers",
    description: "What matters most and what to avoid",
    fields: [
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
      { key: 'urgency_level', label: 'How urgently you need a new role', type: 'text', required: false, placeholder: 'e.g. In the next month, Not in a rush', hint: 'Helps your agent prioritize' },
      { key: 'personal_context', label: 'Personal context for job change', type: 'textarea', required: false, placeholder: 'e.g. Relocating, family reasons, burnout', hint: 'Private context only your agent sees' },
      { key: 'negotiation_notes', label: 'Salary/negotiation notes', type: 'textarea', required: false, placeholder: 'e.g. Must meet X, flexible on equity', hint: 'Never shared' },
      { key: 'other_applications', label: 'Other companies you\'re considering', type: 'tags', required: false, placeholder: 'Company names or "in talks with 2"', hint: 'Helps avoid duplicate outreach' },
    ]
  }
};

// Custom Tags Input Component
const TagsInput = ({
  id,
  value,
  onChange,
  placeholder,
  className = ''
}: {
  id: string,
  value: string[],
  onChange: (v: string[]) => void,
  placeholder?: string,
  className?: string
}) => {
  const [inputValue, setInputValue] = useState('');

  const handleKeyDown = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === 'Enter' || e.key === ',') {
      e.preventDefault();
      const val = inputValue.trim();
      if (val && !value.includes(val)) {
        onChange([...value, val]);
      }
      setInputValue('');
    } else if (e.key === 'Backspace' && !inputValue && value.length > 0) {
      onChange(value.slice(0, -1));
    }
  };

  const removeTag = (indexToRemove: number) => {
    onChange(value.filter((_, i) => i !== indexToRemove));
  };

  return (
    <div className={`flex flex-wrap items-center gap-2 px-3 py-2 rounded-xl border border-[var(--color-border)] bg-[var(--color-card)] focus-within:border-[var(--color-accent)] focus-within:ring-2 focus-within:ring-[var(--color-accent)]/40 transition-colors min-h-[46px] ${className}`}>
      {value.map((tag, index) => (
        <span key={index} className="inline-flex items-center gap-1.5 px-3 py-1 bg-[var(--color-accent)]/10 text-[var(--color-accent)] rounded-full text-[13px] font-semibold tracking-wide">
          {tag}
          <button type="button" onClick={() => removeTag(index)} className="hover:text-red-500 hover:bg-white/50 rounded-full p-0.5 transition-colors">
            <XMarkIcon className="w-3.5 h-3.5" />
          </button>
        </span>
      ))}
      <input
        id={id}
        type="text"
        value={inputValue}
        onChange={(e) => setInputValue(e.target.value)}
        onKeyDown={handleKeyDown}
        onBlur={() => {
          if (inputValue.trim()) {
            if (!value.includes(inputValue.trim())) {
              onChange([...value, inputValue.trim()]);
            }
            setInputValue('');
          }
        }}
        placeholder={value.length === 0 ? placeholder : ''}
        className="flex-1 min-w-[120px] bg-transparent outline-none text-[var(--color-text-primary)] placeholder:text-[var(--color-text-muted)] text-[14px]"
      />
    </div>
  );
};

type TabKey = 'essential' | 'preferences' | 'resume' | 'persona' | 'private';

/** Tab icons keyed by tab — avoids stale identifier refs (e.g. removed imports) on hot reload. */
const PROFILE_TAB_ICONS: Record<TabKey, LucideIcon> = {
  essential: Crosshair,
  preferences: ListFilter,
  resume: FileUser,
  persona: UserPen,
  private: LockKeyhole,
};

const TABS: { key: TabKey; label: string; isPrivate?: boolean }[] = [
  { key: 'essential', label: 'Goal' },
  { key: 'preferences', label: 'Preferences' },
  { key: 'resume', label: 'Resume' },
  { key: 'persona', label: 'Your Persona' },
  { key: 'private', label: 'Private notes', isPrivate: true },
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
  highlightRequired = false,
}) => {
  const router = useRouter();
  const toast = useToast();
  const { user } = useAuth();
  const akira = useAkira();
  // P2.3: Hook into the shared ProfileProvider to refresh the cached profile
  // after a save. useProfileOptional returns null on public pages where the
  // provider isn't mounted (this modal isn't rendered there, but be safe).
  const profileCtx = useProfileOptional();

  const [activeTab, setActiveTab] = useState<TabKey>('essential');
  const [profileData, setProfileData] = useState<ProfileData>({});
  const [isSaving, setIsSaving] = useState(false);
  const [showAssessment, setShowAssessment] = useState(false);
  const [profileComplete, setProfileComplete] = useState(false);
  // When true, show the full tabbed form (data from API). When false and startWithVoice, show voice.
  const [showFormView, setShowFormView] = useState(!startWithVoice);
  // When true, we've done the initial "is profile already complete?" check (Personalize flow only).
  const [profileCheckDone, setProfileCheckDone] = useState(!startWithVoice);
  const didAutoOpenAkiraRef = useRef(false);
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

  const isProfileComplete = (profile: Record<string, unknown>) =>
    canProfileProceedToMatches(profile);

  useEffect(() => {
    if (!isOpen) {
      hasShownCompleteToast.current = false;
      setShowFormView(!startWithVoice);
      setProfileCheckDone(!startWithVoice);
      didAutoOpenAkiraRef.current = false;
    }
  }, [isOpen, startWithVoice]);

  // Initialize profileData from currentProfile (e.g. Sidebar fetches and passes it)
  useEffect(() => {
    setProfileData({ ...currentProfile });
    if (isProfileComplete(currentProfile)) {
      hasShownCompleteToast.current = true;
    }
  }, [currentProfile]);

  // Personalize flow: on open, check if profile is already complete → show form; else show voice agent
  useEffect(() => {
    if (!isOpen || !startWithVoice || !userToken) return;

    // Skip redundant fetch if parent already provided populated profile data
    const isProfileAlreadyPopulated = currentProfile && Object.keys(currentProfile).length > 0;
    if (isProfileAlreadyPopulated) {
      setProfileCheckDone(true);
      // Always allow access to tabs; Akira can overlay on top.
      setShowFormView(true);
      return;
    }

    let cancelled = false;
    const check = async () => {
      if (Date.now() - lastProfileFetchAt.current < PROFILE_FETCH_THROTTLE_MS) return;
      lastProfileFetchAt.current = Date.now();
      try {
        const data: any = await apiClient('/user/profile', {
          method: 'GET',
        });
        if (cancelled) {
          setProfileCheckDone(true);
          return;
        }
        const profile = data.profile || {};
        if (cancelled) return;

        setProfileCheckDone(true);
        if (isProfileComplete(profile)) {
          setProfileData({ ...profile });
          hasShownCompleteToast.current = true;
          onProfileUpdateRef.current?.(profile);
        }
        // Always allow access to tabs; Akira can overlay on top.
        setShowFormView(true);
      } catch (e) {
        if (!cancelled) setProfileCheckDone(true);
        debugError('Error checking profile:', e);
      }
    };
    check();
    return () => { cancelled = true; };
  }, [isOpen, startWithVoice, userToken]);

  // Poll GET /user/profile while Akira is active; when complete, fetch profile and show toast (no redirect)
  useEffect(() => {
    if (!isOpen || !userToken || !startWithVoice || akira.ui === 'closed' || !profileCheckDone) return;

    const fetchAndShowForm = async () => {
      if (Date.now() - lastProfileFetchAt.current < PROFILE_FETCH_THROTTLE_MS) return;
      lastProfileFetchAt.current = Date.now();
      try {
        const data: any = await apiClient('/user/profile', {
          method: 'GET',
        });
        const profile = data.profile || {};
        if (!isProfileComplete(profile) || hasShownCompleteToast.current) return;

        hasShownCompleteToast.current = true;
        setProfileComplete(true);
        setProfileData({ ...profile });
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
  }, [isOpen, userToken, startWithVoice, akira.ui, profileCheckDone]);

  // Auto-open Akira overlay for voice-first flows, but keep tabs accessible.
  useEffect(() => {
    if (!isOpen || !startWithVoice || !userToken) return;
    if (!profileCheckDone) return;
    if (didAutoOpenAkiraRef.current) return;
    const complete = isProfileComplete(currentProfile);
    if (!complete) {
      didAutoOpenAkiraRef.current = true;
      akira.open({ onClose: () => { void handleVoiceClose(); } });
    }
  }, [isOpen, startWithVoice, userToken, profileCheckDone, currentProfile, akira]);


  // Handle field change - strings, numbers, arrays (career_priority is string)
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const handleFieldChange = (fieldKey: string, value: any) => {
    setProfileData(prev => {
      const next = { ...prev, [fieldKey]: value };
      // Story: Persist to localStorage to prevent loss on refresh
      if (user?.id) {
        localStorage.setItem(`profile_draft_${user.id}`, JSON.stringify(next));
      }
      return next;
    });
  };

  // Rehydrate draft from localStorage on mount or user change
  useEffect(() => {
    if (user?.id && isOpen) {
      const saved = localStorage.getItem(`profile_draft_${user.id}`);
      if (saved) {
        const draft = JSON.parse(saved);
        // Only rehydrate if draft has content
        if (Object.keys(draft).length > 0) {
          setProfileData(prev => ({ ...prev, ...draft }));
          debugLog('Rehydrated profile draft from localStorage');
        }
      }
    }
  }, [user?.id, isOpen]);

  const fetchLatestProfile = async (): Promise<Record<string, unknown> | null> => {
    if (!userToken) return null;

    try {
      const data: any = await apiClient('/user/profile', {
        method: 'GET',
      });
      return data.profile || {};
    } catch (error) {
      debugError('Error fetching latest profile:', error);
      return null;
    }
  };

  const handleVoiceClose = async () => {
    const latestProfile = await fetchLatestProfile();
    const mergedProfile = latestProfile || profileData;

    setProfileCheckDone(true);
    setActiveTab('essential');

    if (latestProfile) {
      setProfileData({ ...latestProfile });
      onProfileUpdateRef.current?.(latestProfile as ProfileData);
    }

    if (canProfileProceedToMatches(mergedProfile as Record<string, unknown>)) {
      router.push('/app/matches');
      return;
    }

    toast.info('Profile still incomplete', 'Add your target role and skills, or continue with Akira to unlock matches.');
  };

  // Get missing required fields for current section
  const getMissingFields = (section: keyof typeof PROFILE_FIELDS) => {
    const fields = PROFILE_FIELDS[section].fields;
    return fields
      .filter((field: any) => field.required && !profileData[field.key])
      .map((field: any) => field.label);
  };

  const persistProfile = async ({
    showSuccessToast,
    redirectOnComplete,
  }: {
    showSuccessToast: boolean;
    redirectOnComplete: boolean;
  }): Promise<boolean> => {
    setIsSaving(true);

    try {
      if (userToken) {
        await apiClient('/user/profile', {
          method: 'PUT',
          body: JSON.stringify({ session_id: sessionId, profile_data: profileData }),
        });

        // Clear portfolio cache so Your Persona tab can regenerate with new profile data
        portfolioCacheClearRef.current?.clearCache?.();

        // P2.3: Update the shared profile cache so the sidebar (and anything
        // else reading useProfile) sees the new values immediately. We merge
        // locally for instant UI feedback, then trigger a refresh to reconcile
        // with the authoritative server state.
        if (profileCtx) {
          profileCtx.mergeLocal(profileData as Record<string, unknown>);
          void profileCtx.refresh();
        }

        // Notify parent
        if (onProfileUpdate) {
          onProfileUpdate(profileData);
        }

        if (redirectOnComplete && highlightRequired && canProfileProceedToMatches(profileData as Record<string, unknown>)) {
          router.replace('/app/profile');
        }

        if (showSuccessToast) {
          toast.success('Profile saved', 'Your changes have been saved.');
        }
        trackEvent('profile_saved');

        // Clear draft after successful save
        if (user?.id) {
          localStorage.removeItem(`profile_draft_${user.id}`);
        }
      } else {
        if (onProfileUpdate) {
          onProfileUpdate(profileData);
        }
      }

      return true;
    } catch (error) {
      debugError('Error saving profile:', error);
      toast.error('Save failed', error instanceof ApiError ? error.message : 'An unexpected error occurred. Please try again.');
      return false;
    } finally {
      setIsSaving(false);
    }
  };

  // Save profile
  const handleSave = async () => {
    await persistProfile({
      showSuccessToast: true,
      redirectOnComplete: true,
    });
  };

  // Gate check: incomplete users need target_role + resume_skills before proceeding
  const canProceedToMatches = canProfileProceedToMatches(profileData as Record<string, unknown>);
  // Reactively determine if we should still highlight required fields based on internal state
  const isActuallyIncomplete = !canProceedToMatches;
  const effectiveHighlightRequired = highlightRequired && isActuallyIncomplete;

  const missingMatchFields = getMissingMatchFieldDetails(profileData as Record<string, unknown>);
  const missingMatchSummary = missingMatchFields
    .map((field) => `${field.label} on ${field.tab} tab`)
    .join(', ');

  // Hiding tabs (Persona/Private) is only for the restricted onboarding popup.
  // When embedded in the full Profile Page, we always show all 5 tabs for better UX.
  const visibleTabs = (effectiveHighlightRequired && !embedInPage)
    ? TABS.filter(tab => tab.key !== 'persona' && tab.key !== 'private')
    : TABS;

  // Handle next tab
  const handleNext = async () => {
    const didSave = await persistProfile({
      showSuccessToast: false,
      redirectOnComplete: false,
    });
    if (!didSave) return;

    const currentIndex = visibleTabs.findIndex(tab => tab.key === activeTab);
    if (currentIndex < visibleTabs.length - 1) {
      setActiveTab(visibleTabs[currentIndex + 1].key);
      // Scroll to top of the content area
      const modalContent = document.querySelector('.flex-1.overflow-auto');
      if (modalContent) modalContent.scrollTo({ top: 0, behavior: 'smooth' });
    } else {
      // Gate: incomplete users must have target_role + resume_skills before matches
      if (highlightRequired && !canProceedToMatches) {
        setActiveTab('essential');
        const modalContent = document.querySelector('.flex-1.overflow-auto');
        if (modalContent) modalContent.scrollTo({ top: 0, behavior: 'smooth' });
        return;
      }
      onClose();
    }
  };

  // Assessment completion - no longer writing to profile (soft skills removed from schema)
  const handleAssessmentComplete = () => {
    setShowAssessment(false);
  };

  const inputBaseClass =
    'w-full px-3.5 py-2.5 rounded-xl border border-[var(--color-border)] bg-white text-[var(--color-text-primary)] shadow-[var(--shadow-sm)] placeholder:text-[var(--color-text-muted)] focus:outline-none focus:ring-4 focus:ring-[var(--color-accent)]/18 focus:border-[var(--color-accent)] transition-[border-color,box-shadow,background-color]';

  // Render a single form field (header, text, number, currency, select, rating)
  const renderField = (field: { key: string; label: string; type: string; required?: boolean; placeholder?: string; hint?: string; options?: { value: string; label: string }[]; suffix?: string; bold?: boolean }) => {
    const isFullWidth = field.type === 'header' || field.type === 'textarea' || field.type === 'tags' || field.type === 'rating';
    const colClass = isFullWidth ? 'col-span-1 sm:col-span-2' : '';

    if (field.type === 'header') {
      return (
        <div key={field.key} className={`${colClass} mt-6 first:mt-0`}>
          <h3
            className={`text-[12px] font-semibold tracking-[0.12em] uppercase ${field.bold ? 'text-[var(--color-text-primary)]' : 'text-[var(--color-text-secondary)]'}`}
            style={{ fontFamily: 'var(--font-family-card)' }}
          >
            {field.label}
          </h3>
          {field.hint && (
            <p className="mt-1 text-[12px] text-[var(--color-text-muted)] leading-relaxed">
              {field.hint}
            </p>
          )}
          <div className="mt-4 h-px w-full bg-[var(--color-border-light)]" aria-hidden />
        </div>
      );
    }
    const value = profileData[field.key];
    const isEmpty = value === undefined || value === null || value === '' || (Array.isArray(value) && value.length === 0);
    const fieldInputClass = (effectiveHighlightRequired && field.required && isEmpty)
      ? inputBaseClass + ' !border-red-400 !ring-2 !ring-red-100'
      : inputBaseClass;
    const common = {
      id: field.key,
      value: value ?? '',
      onChange: (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => handleFieldChange(field.key, e.target.value),
      className: fieldInputClass,
    };
    if (field.type === 'rating') {
      const numValue = typeof value === 'number' ? value : Number(value) || 3;
      return (
        <div key={field.key} className={`space-y-2 ${colClass}`}>
          <label className="block text-[13px] font-semibold text-[var(--color-text-secondary)]">{field.label}</label>
          <div className="flex flex-wrap gap-2">
            {[1, 2, 3, 4, 5].map((i) => (
              <button
                key={i}
                type="button"
                onClick={() => handleFieldChange(field.key, i)}
                className={`min-w-[2.75rem] h-11 rounded-xl border text-[13px] font-semibold transition-all shadow-[var(--shadow-sm)] ${numValue === i ? 'border-[var(--color-accent)] bg-[var(--color-accent-subtle)] text-[var(--color-accent)] ring-1 ring-[var(--color-accent)]/25' : 'border-[var(--color-border)] bg-white hover:border-[var(--color-accent)]/50 hover:bg-[var(--color-border-light)]'}`}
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
      if ((field as any).ui_type === 'segmented') {
        const selectedValue = String(value ?? '');
        return (
          <div key={field.key} className={`space-y-2 ${colClass}`}>
            <label className="block text-[13px] font-semibold text-[var(--color-text-secondary)]">
              {field.label}{field.required ? ' *' : ''}
            </label>
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5">
              {(field.options || []).filter(o => o.value).map((o) => {
                const isSelected = selectedValue === o.value;
                return (
                  <button
                    key={o.value}
                    type="button"
                    onClick={() => handleFieldChange(field.key, o.value)}
                    className={`px-3 py-3 rounded-xl border text-[13px] font-semibold transition-all text-center flex flex-col items-center justify-center gap-1 shadow-[var(--shadow-sm)] ${isSelected
                        ? 'border-[var(--color-accent)] bg-[var(--color-accent-subtle)] text-[var(--color-accent)] ring-1 ring-[var(--color-accent)]/20'
                        : 'border-[var(--color-border)] bg-white hover:border-[var(--color-accent)]/50 hover:bg-[var(--color-border-light)] text-[var(--color-text-primary)]'
                      }`}
                  >
                    <span>{o.label.split(' (')[0]}</span>
                    {o.label.includes('(') && (
                      <span className={`text-[11px] font-normal ${isSelected ? 'text-[var(--color-accent)]/80' : 'text-[var(--color-text-muted)]'}`}>
                        ({o.label.split(' (')[1]}
                      </span>
                    )}
                  </button>
                );
              })}
            </div>
            {field.hint && <p className="text-xs text-[var(--color-text-muted)] mt-1">{field.hint}</p>}
          </div>
        );
      }
      return (
        <div key={field.key} className={`space-y-1.5 ${colClass}`}>
          <label htmlFor={field.key} className="block text-[13px] font-semibold text-[var(--color-text-secondary)]">
            {field.label}{field.required ? ' *' : ''}
          </label>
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
        <div key={field.key} className={`space-y-1.5 ${colClass}`}>
          <label htmlFor={field.key} className="block text-[13px] font-semibold text-[var(--color-text-secondary)]">
            {field.label}{field.required ? ' *' : ''}
          </label>
          <div className="flex items-center gap-3">
            <div className="relative flex-1 min-w-0">
              {field.type === 'currency' && (
                <span className="absolute left-3.5 top-1/2 -translate-y-1/2 text-[var(--color-text-muted)] font-medium">
                  $
                </span>
              )}
              <input
                id={field.key}
                type="number"
                placeholder={field.placeholder}
                className={`${common.className} ${field.type === 'currency' ? 'pl-8' : ''}`}
                value={numVal}
                onChange={(e) => handleFieldChange(field.key, e.target.value === '' ? '' : Number(e.target.value))}
              />
            </div>
            {field.suffix && <span className="text-sm font-medium text-[var(--color-text-secondary)] shrink-0">{field.suffix}</span>}
          </div>
          {field.hint && <p className="text-xs text-[var(--color-text-muted)]">{field.hint}</p>}
        </div>
      );
    }
    if (field.type === 'textarea') {
      const textVal = value ?? '';
      return (
        <div key={field.key} className={`space-y-1.5 ${colClass}`}>
          <label htmlFor={field.key} className="block text-[13px] font-semibold text-[var(--color-text-secondary)]">
            {field.label}{field.required ? ' *' : ''}
          </label>
          <textarea
            id={field.key}
            value={textVal}
            onChange={(e) => handleFieldChange(field.key, e.target.value)}
            placeholder={field.placeholder}
            className={common.className + ' min-h-[110px] resize-y'}
            rows={4}
          />
          {field.hint && <p className="text-xs text-[var(--color-text-muted)]">{field.hint}</p>}
        </div>
      );
    }
    if (field.type === 'tags') {
      const arr = Array.isArray(value) ? value : (typeof value === 'string' && value ? value.split(/[\n,]+/).map((s: string) => s.trim()).filter(Boolean) : []);
      return (
        <div key={field.key} className={`space-y-1.5 ${colClass}`}>
          <label htmlFor={field.key} className="block text-[13px] font-semibold text-[var(--color-text-secondary)]">
            {field.label}{field.required ? ' *' : ''}
          </label>
          <TagsInput
            id={field.key}
            value={arr}
            onChange={(next) => handleFieldChange(field.key, next)}
            placeholder={field.placeholder}
          />
          {field.hint && <p className="text-xs text-[var(--color-text-muted)]">{field.hint}</p>}
        </div>
      );
    }
    return (
      <div key={field.key} className={`space-y-1.5 ${colClass}`}>
        <label htmlFor={field.key} className="block text-[13px] font-semibold text-[var(--color-text-secondary)]">
          {field.label}{field.required ? ' *' : ''}
        </label>
        <input {...common} type="text" placeholder={field.placeholder} />
        {field.hint && <p className="text-xs text-[var(--color-text-muted)]">{field.hint}</p>}
      </div>
    );
  };

  const renderFormSection = (sectionKey: keyof typeof PROFILE_FIELDS) => {
    const section = PROFILE_FIELDS[sectionKey];
    if (!section) return null;
    return (
      <div
        className="rounded-2xl border border-[var(--color-border)] bg-[var(--color-card)] p-5 sm:p-6 shadow-[var(--shadow-md)]"
        style={{ boxShadow: 'var(--shadow-md), 0 0 0 1px rgba(229,229,229,0.8)' }}
      >
        <div className="flex items-start justify-between gap-4">
          <div className="min-w-0">
            <h3 className="text-[18px] sm:text-[19px] font-semibold text-[var(--color-text-primary)] leading-snug">
              {section.title}
            </h3>
            <p className="text-[13px] text-[var(--color-text-secondary)] mt-1 leading-relaxed">{section.description}</p>
          </div>
        </div>
        <div className="mt-5 grid grid-cols-1 sm:grid-cols-2 gap-x-6 gap-y-5">
          {section.fields.map((f) => renderField(f as Parameters<typeof renderField>[0]))}
        </div>
      </div>
    );
  };

  if (!isOpen) return null;

  const isCheckingProfile = startWithVoice && !profileCheckDone;
  const isVoiceView = profileCheckDone && startWithVoice && akira.ui !== 'closed';

  const wrapperClass = getEmbeddableWrapperClass({
    embedInPage,
    embedExtra: 'overflow-hidden bg-[var(--color-background)]',
    modalExtra: 'bg-[var(--color-background)]',
  });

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

      {!userToken ? (
        <div className="flex-1 flex items-center justify-center p-6 bg-white/50" style={{ backgroundColor: 'var(--landing-bg)' }}>
          <div className="w-full max-w-2xl animate-fade-in-up">
            <div
              className="rounded-2xl p-8 text-center"
            >
              <h3 className="landing-heading-explore empty-state-heading mb-3">
                View your career profile
              </h3>

              <p className="text-sm mb-8 max-w-md mx-auto leading-relaxed" style={{ color: 'var(--landing-text-muted)', fontFamily: 'var(--font-family-card)' }}>
                Sign up to save your resume, skills, and preferences to get better company matches and progress tracking.
              </p>

              <div className="flex flex-col sm:flex-row gap-4 justify-center">
                <button
                  onClick={() => { onClose(); trackEvent('profile_signup_click'); window.location.href = '/auth/signup'; }}
                  className="inline-flex items-center cursor-pointer justify-center gap-2 px-[18px] py-[9px] font-[14px] min-w-[160px] font-bold rounded-xl transition-all active:scale-95 shadow-sm hover:shadow-md"
                  style={{ backgroundColor: 'var(--color-accent)', color: 'var(--color-text-inverse)', fontFamily: 'var(--font-family-card)' }}
                >
                  <User className="w-4 h-4" />
                  Sign up
                </button>
                <button
                  onClick={() => { onClose(); window.location.href = '/app/chat'; }}
                  className="inline-flex items-center cursor-pointer justify-center gap-2 px-[18px] py-[9px] font-[14px] min-w-[160px] font-bold rounded-xl transition-all active:scale-95 border bg-white/80 hover:bg-white hover:shadow-md"
                  style={{ borderColor: 'var(--color-border)', color: 'var(--color-text-secondary)', fontFamily: 'var(--font-family-card)' }}
                >
                  <MessageSquare className="w-4 h-4" />
                  Explore
                </button>
              </div>

              <p className="text-xs mt-6 opacity-60" style={{ color: 'var(--landing-text-muted)' }}>
                No credit card · 2 min setup
              </p>
            </div>
          </div>
        </div>
      ) : isCheckingProfile ? (
        <div className="flex-1 flex items-center justify-center p-8 bg-[var(--color-background)]">
          <div className="flex flex-col items-center gap-6 animate-fade-in text-center">
            {/* iOS Spinner Array */}
            <div className="relative mt-2 mb-4 flex justify-center">
              <Spinner size="xl" className="text-[var(--color-accent)]" />
            </div>

            <div className="space-y-2">
              <h3 className="text-lg font-bold text-[var(--color-text-primary)]" style={{ fontFamily: 'var(--font-family-card)' }}>
                Checking your career profile
              </h3>
              <p className="text-sm text-[var(--color-text-muted)] max-w-[240px] leading-relaxed">
                Syncing data and preparing your personalized experience...
              </p>
            </div>

            {/* Minimal Progress indicator */}
            <div className="flex gap-1.5">
              {[0, 1, 2].map(i => (
                <div
                  key={i}
                  className="w-1.5 h-1.5 rounded-full bg-[var(--color-accent)] animate-bounce"
                  style={{ animationDelay: `${i * 150}ms` }}
                />
              ))}
            </div>
          </div>
        </div>
      ) : (
        <>
          <div className="shrink-0 border-b" style={{ borderColor: 'var(--color-border)', backgroundColor: 'var(--color-card)' }}>
            <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between px-4 sm:px-6 py-1 sm:py-1 relative">
              <nav className="min-w-0 flex-1 overflow-x-auto scrollbar-none" role="tablist" aria-label="Profile sections">
                <div
                  className="inline-flex items-stretch gap-0.5 p-1 rounded-[13px] min-w-min"
                  style={{
                    backgroundColor: 'var(--color-border-light)',
                    boxShadow: 'inset 0 1px 0 rgba(0,0,0,0.04)',
                  }}
                >
                  {visibleTabs.map((tab) => {
                    const isActive = activeTab === tab.key;
                    const TabIcon = PROFILE_TAB_ICONS[tab.key];
                    return (
                      <button
                        key={tab.key}
                        type="button"
                        role="tab"
                        aria-selected={isActive}
                        onClick={() => {
                          setActiveTab(tab.key);
                        }}
                        className={`shrink-0 cursor-pointer rounded-[10px] px-2.5 sm:px-3.5 py-2 text-[12px] sm:text-[13px] font-medium leading-tight inline-flex items-center gap-1.5 sm:gap-2 transition-[color,background-color,box-shadow,transform] duration-200 ${isActive
                            ? 'bg-[var(--color-card)] text-[var(--color-text-primary)] shadow-[var(--shadow-sm)] ring-1 ring-[var(--color-border)]'
                            : tab.isPrivate
                              ? 'text-[var(--color-text-primary)] hover:bg-[var(--color-card)]/70'
                              : 'text-[var(--color-text-muted)] hover:text-[var(--color-text-secondary)] hover:bg-[var(--color-card)]/55'
                          } ${isActive ? 'scale-[1.01]' : 'active:scale-[0.99]'}`}
                      >
                        <TabIcon
                          className={`w-3.5 h-3.5 shrink-0 ${isActive ? 'text-[var(--color-accent)]' : tab.isPrivate ? 'text-[var(--color-text-secondary)]' : 'opacity-65'}`}
                          aria-hidden
                          strokeWidth={isActive ? 2.25 : 2}
                        />
                        <span className="whitespace-nowrap">{tab.label}</span>
                      </button>
                    );
                  })}
                </div>
              </nav>

              {/* Voice Interview Button with persistent incomplete cue */}
              <div className="relative group shrink-0 sm:pl-1">
                <button
                  type="button"
                  onClick={() => akira.open({ onClose: () => { void handleVoiceClose(); } })}
                  className="px-[18px] py-[9px] rounded-xl text-[13px] font-bold bg-[var(--color-accent)] text-white hover:bg-[var(--color-accent-hover)] transition-all shadow-sm inline-flex items-center justify-center gap-2 active:scale-95 cursor-pointer min-w-[168px]"
                  style={{ fontFamily: 'var(--font-family-card)' }}
                >
                  <Mic className="w-4 h-4" />
                  <span className="hidden sm:inline">Talk to Akira</span>
                  <span className="sm:hidden text-[11px]">Talk to Akira</span>
                </button>

                <div className={`absolute bottom-full right-0 mb-3 w-56 px-4 py-1 bg-white border border-[var(--color-border)] text-[var(--color-text-primary)] rounded-2xl z-50 shadow-2xl transition-all duration-300 ${
                  effectiveHighlightRequired
                    ? 'opacity-100 visible translate-y-0'
                    : 'opacity-0 invisible translate-y-2 group-hover:opacity-100 group-hover:visible group-hover:translate-y-0'
                }`}>
                  <p className="text-[12px] font-bold mb-1 leading-tight" style={{ fontFamily: 'var(--font-family-card)' }}>Complete by talking</p>
                  <p className="text-[11px] opacity-70 leading-relaxed" style={{ fontFamily: 'var(--font-family-card)' }}>
                    {effectiveHighlightRequired
                      ? `Ask Akira for ${missingMatchSummary || 'your missing fields'} first, then fill in the rest for better matches.`
                      : 'You can also complete your profile by talking to Akira.'}
                  </p>
                  {/* Arrow pointing down */}
                  <div className="absolute -bottom-1.5 right-8 w-3 h-3 bg-white border-b border-r border-[var(--color-border)] rotate-45 rounded-sm" />
                </div>
              </div>
            </div>
          </div>

          <div className="flex-1 overflow-auto p-4 sm:p-6 bg-[var(--color-background)] relative">
            <div className="absolute top-0 left-0 right-0 h-4 bg-gradient-to-b from-[var(--color-background)] to-transparent pointer-events-none z-10" aria-hidden />
            <div className="max-w-full mx-auto animate-fade-in pb-24">
              {effectiveHighlightRequired && (
                <div className="mb-6 rounded-xl border border-[var(--color-border)] bg-[#f9fafb] px-4 py-3 animate-fade-in flex flex-col sm:flex-row sm:items-center justify-between gap-3 shadow-[0_1px_2px_rgba(0,0,0,0.03)]">
                  <div className="flex items-center gap-3">
                    <div className="flex -space-x-1">
                      <div className={`w-2 h-2 rounded-full border-2 border-white ${profileData.target_role ? 'bg-emerald-500' : 'bg-red-500 animate-pulse'}`} />
                      <div className={`w-2 h-2 rounded-full border-2 border-white ${profileData.resume_skills && (Array.isArray(profileData.resume_skills) ? profileData.resume_skills.length > 0 : String(profileData.resume_skills).trim().length > 0) ? 'bg-emerald-500' : 'bg-red-500 animate-pulse'}`} />
                    </div>
                    <span className="text-[13px] font-semibold text-[var(--color-text-primary)]">
                      {canProceedToMatches 
                        ? 'All core details ready.' 
                        : 'Unlock profile matches by completing your core details.'}
                    </span>
                  </div>

                  {!canProceedToMatches && (
                    <div className="flex items-center gap-2">
                      {!profileData.target_role && (
                        <button 
                          onClick={() => setActiveTab('essential')}
                          className="px-1 py-1 rounded-xl text-[6px] font-italic bg-white border border-red-200 text-red-600 hover:bg-red-50 transition-colors cursor-pointer"
                        >
                          Add Role
                        </button>
                      )}
                      {(!profileData.resume_skills || (Array.isArray(profileData.resume_skills) && profileData.resume_skills.length === 0)) && (
                        <button 
                          onClick={() => setActiveTab('resume')}
                          className="px-1 py-1 rounded-xl text-[6px] font-italic bg-white border border-red-200 text-red-600 hover:bg-red-50 transition-colors cursor-pointer"
                        >
                          Add Skills
                        </button>
                      )}
                    </div>
                  )}
                </div>
              )}
              {activeTab === 'resume' && (
                <div className="max-w-3xl mx-auto rounded-2xl border border-[var(--color-border)] bg-[var(--color-card)] p-5 sm:p-6 shadow-sm">

                  <ResumeTab
                    profileData={profileData}
                    onFieldChange={handleFieldChange}
                    userToken={userToken}
                    highlightSkillsRequired={highlightRequired && missingMatchFields.some((field) => field.key === 'resume_skills')}
                  />
                </div>
              )}
              {activeTab === 'essential' && renderFormSection('essential')}
              {activeTab === 'preferences' && renderFormSection('preferences')}
              {activeTab === 'private' && (
                <div className="rounded-xl border border-[var(--color-border)] bg-[var(--color-border-light)]/70 p-4 mb-4">
                  <p className="text-sm text-[var(--color-text-primary)] font-medium flex items-center gap-2">
                    <Lock className="w-4 h-4 shrink-0 text-[var(--color-text-secondary)]" aria-hidden />
                    This tab is private. Nothing here is shared with employers or in outreach.
                  </p>
                </div>
              )}
              {activeTab === 'private' && renderFormSection('private')}
              {activeTab === 'persona' && (
                <div className="min-h-[400px]">
                  {canProceedToMatches ? (
                    <PortfolioRenderer
                      profileData={profileData}
                      sessionId={sessionId}
                      userToken={userToken}
                      manualTrigger={false}
                      onCacheClear={portfolioCacheClearRef as any}
                    />
                  ) : (
                    <div className="rounded-xl border border-[var(--color-border)] bg-[var(--color-card)] p-6 text-center">
                      <p className="text-base font-semibold text-[var(--color-text-primary)]">
                        Complete your target role and skills to generate your persona.
                      </p>
                      <p className="mt-2 text-sm text-[var(--color-text-secondary)]">
                        Missing: {missingMatchSummary || 'Target Role on Goal tab, Skills on Resume tab'}.
                      </p>
                    </div>
                  )}
                </div>
              )}
            </div>

            {/* Floating Action Buttons */}
            <div className="fixed bottom-6 right-8 flex items-center gap-3 z-[60] p-2 rounded-[22px] animate-fade-in-up">
              <button
                type="button"
                onClick={handleSave}
                disabled={isSaving || !userToken}
                className="px-[18px] py-[9px] rounded-xl border cursor-pointer border-[var(--color-border)] bg-white/80 text-[var(--color-text-secondary)] font-bold text-[13px] hover:bg-white hover:shadow-md transition-all active:scale-95 cursor-pointer uppercase tracking-wider flex items-center justify-center min-w-[140px]"
                style={{ fontFamily: 'var(--font-family-card)' }}
              >
                {isSaving ? (
                  <span className="inline-flex items-center gap-2">
                    <Spinner size="sm" className="text-[var(--color-accent)]" />
                    Saving
                  </span>
                ) : (
                  'Save'
                )}
              </button>
              <button
                type="button"
                onClick={() => { void handleNext(); }}
                disabled={isSaving || (effectiveHighlightRequired && visibleTabs.findIndex(tab => tab.key === activeTab) === visibleTabs.length - 1 && !canProceedToMatches)}
                title={effectiveHighlightRequired && !canProceedToMatches ? 'Fill in Target Role and Skills first' : undefined}
                className="px-[18px] py-[9px] rounded-xl font-bold cursor-pointer text-[13px] shadow-lg hover:opacity-90 hover:shadow-xl active:scale-95 transition-all duration-200 uppercase tracking-wider flex items-center justify-center min-w-[140px] disabled:opacity-50 disabled:cursor-not-allowed"
                style={{ backgroundColor: 'var(--color-accent)', color: '#ffffff', fontFamily: 'var(--font-family-card)' }}
              >
                {isSaving ? 'Saving...' : visibleTabs.findIndex(tab => tab.key === activeTab) === visibleTabs.length - 1 ? 'Go to Matches' : 'Next'}
              </button>
            </div>
          </div>
        </>
      )}
    </div>
  );
};

export default ProfileModal;
