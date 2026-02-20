// frontend/components/profile/ProfileModal.tsx
// Mercor-inspired profile design with horizontal tabs, two-column layout, and indigo-violet FAB


import React, { useState, useEffect, useRef } from 'react';
import { VoiceCall } from '../voice/VoiceCall';
import { useRouter } from 'next/navigation';
import { AkiraOnboarding } from '../voice/AkiraOnboarding';
// const router = useRouter();
// const [profileComplete, setProfileComplete] = useState(false);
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
  const router = useRouter();
  const [profileComplete, setProfileComplete] = useState(false);
  // Ref to prevent duplicate toasts from race conditions in the polling interval
  const hasShownCompleteToast = useRef(false);
  const intervalRef = useRef<ReturnType<typeof setInterval> | null>(null);

  // Reset the ref when modal closes
  useEffect(() => {
    if (!isOpen) {
      hasShownCompleteToast.current = false;
    }
  }, [isOpen]);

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

  // Poll GET /user/profile to detect when voice bot has saved the profile (then show "Profile Complete" and redirect)
  useEffect(() => {
    if (!isOpen || !userToken || profileComplete) return;

    const checkProfileCompletion = async () => {
      if (hasShownCompleteToast.current) return;

      try {
        const response = await fetch(`${process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000'}/user/profile`, {
          method: 'GET',
          headers: { 'Authorization': `Bearer ${userToken}` }
        });

        if (response.ok) {
          const data = await response.json();
          const profile = data.profile || {};

          const requiredFields = [
            'resume_full_name', 'resume_email', 'target_role', 'target_industry',
            'target_location', 'current_role', 'preferred_hours_per_week',
            'availability_to_start', 'visa_sponsorship_required', 'working_language_pref',
            'work_life_balance_priority', 'career_growth_priority', 'tech_stack_priority',
            'diversity_inclusion_priority', 'purpose_culture_priority', 'location_flexibility_priority',
            'communication_style', 'teamwork_leadership', 'adaptability_creativity', 'personality_type'
          ];

          const allFieldsFilled = requiredFields.every(field => {
            const value = profile[field];
            return value !== null && value !== undefined && value !== '';
          });

          if (allFieldsFilled && !hasShownCompleteToast.current) {
            hasShownCompleteToast.current = true;
            setProfileComplete(true);
            toast.success('Profile Complete', 'Your profile has been saved successfully!');
            setTimeout(() => {
              onClose();
              router.push('/app');
            }, 2000);
          }
        }
      } catch (error) {
        console.error('Error checking profile:', error);
      }
    };

    const POLL_INTERVAL_MS = 8000;  // Check every 8s (was 3s) to avoid hammering the API while modal is open
    const INITIAL_DELAY_MS = 2000; // Start polling after 2s so we don't hit API the moment modal opens

    const startDelay = setTimeout(() => {
      checkProfileCompletion();
      const interval = setInterval(checkProfileCompletion, POLL_INTERVAL_MS);
      intervalRef.current = interval;
    }, INITIAL_DELAY_MS);

    return () => {
      clearTimeout(startDelay);
      if (intervalRef.current) clearInterval(intervalRef.current);
    };
  }, [isOpen, userToken, profileComplete, toast, onClose, router]);
  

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
  // const isStandardFormTab = activeTab !== 'persona' && activeTab !== 'resume';
  // const isFormTab = activeTab !== 'persona'; // Resume tab also shows save button
  // const currentSection = isStandardFormTab ? activeTab as keyof typeof PROFILE_FIELDS : null;
  // const missingFields = currentSection ? getMissingFields(currentSection) : [];

  return (
    <div className="fixed inset-0 bg-[var(--color-card)] z-[100] flex flex-col animate-modalFadeIn">
    {/* Header */}
    <div className="px-6 py-4 border-b border-[var(--color-border)] bg-[var(--color-card)]">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-2xl font-bold text-[var(--color-text-primary)]" style={{ fontFamily: 'var(--font-family-serif)' }}>
            Complete Your Profile
          </h2>
          <p className="text-sm text-[var(--color-text-secondary)] mt-1">
            Have a conversation with Akira to set up your profile
          </p>
        </div>
        <button
          onClick={onClose}
          aria-label="Close"
          className="p-2 hover:bg-[var(--color-border-light)] rounded-lg transition-colors"
        >
          <XMarkIcon className="w-6 h-6 text-[var(--color-text-muted)] hover:text-[var(--color-text-secondary)]" />
        </button>
      </div>
    </div>

    {/* Voice Call Content */}
    <div className="flex-1 flex items-center justify-center p-8 overflow-auto bg-[var(--color-background)]">
      {profileComplete ? (
        <div className="text-center">
          <div className="w-16 h-16 bg-green-500 rounded-full flex items-center justify-center mx-auto mb-4">
            <CheckIcon className="w-8 h-8 text-white" />
          </div>
          <h3 className="text-xl font-semibold text-[var(--color-text-primary)] mb-2">
            Profile Complete!
          </h3>
          <p className="text-[var(--color-text-secondary)]">
            Redirecting to explore page...
          </p>
        </div>
      ) : (
        // <VoiceCall 
        //   onClose={() => {
        //     // Don't close modal when voice call ends
        //   }}
        // />
        <AkiraOnboarding 
        onClose={() => {
          // Don't close modal when voice call ends
        }}
      />
      )}
    </div>
  </div>
  );
};

export default ProfileModal;
