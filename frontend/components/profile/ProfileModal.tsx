// frontend/components/profile/ProfileModal.tsx
// Mercor-inspired profile design with horizontal tabs, two-column layout, and indigo-violet FAB

import React, { useState, useEffect } from 'react';
import {
  XMarkIcon,
  CheckIcon,
} from '@heroicons/react/24/outline';
import PortfolioRenderer from '../portfolio/PortfolioRenderer';
import ResumeTab from './ResumeTab';

interface ProfileModalProps {
  isOpen: boolean;
  onClose: () => void;
  sessionId: string;
  currentProfile?: Record<string, any>;
  onProfileUpdate?: (profile: Record<string, any>) => void;
  userToken?: string;
}

// All profile fields for accurate completion calculation
const ALL_PROFILE_FIELDS = [
  // Essential (1)
  'career_goal',
  // Career Priorities (6)
  'purpose_culture_priority', 'diversity_inclusion_priority', 'career_growth_priority',
  'work_life_balance_priority', 'tech_stack_priority', 'location_flexibility_priority',
  // Soft Skills (4)
  'communication_style', 'teamwork_leadership', 'adaptability_creativity', 'personality_type',
  // Resume fields (tracked separately in ResumeTab)
  'resume_full_name', 'resume_email', 'resume_city', 'resume_country',
  'resume_education', 'resume_work_experience', 'resume_skills', 'resume_certifications',
  'resume_projects', 'resume_languages', 'resume_achievements', 'resume_published_works', 'resume_interests'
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
      { key: 'career_goal', label: 'Career Goal', type: 'textarea', required: true, placeholder: 'Describe your target role (e.g., Senior Product Manager), target industry (e.g., FinTech, Healthcare), and preferred company type (e.g., startup, enterprise, remote-first)' }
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
  const [activeTab, setActiveTab] = useState<TabKey>('essential');
  const [profileData, setProfileData] = useState<Record<string, any>>({});
  const [isSaving, setIsSaving] = useState(false);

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

  // Handle field change
  const handleFieldChange = (fieldKey: string, value: string) => {
    // Convert rating fields to integers
    const finalValue = fieldKey.endsWith('_priority') ? parseInt(value, 10) : value;

    setProfileData(prev => ({
      ...prev,
      [fieldKey]: finalValue
    }));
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
        const saveResponse = await fetch('http://localhost:8000/user/profile', {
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
          console.error('Failed to save profile');
          alert('Failed to save profile. Please try again.');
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

        alert('Profile saved successfully!');
      } else {
        if (onProfileUpdate) {
          onProfileUpdate(profileData);
        }
      }
    } catch (error) {
      console.error('Error saving profile:', error);
      alert('An error occurred while saving. Please try again.');
    } finally {
      setIsSaving(false);
    }
  };

  if (!isOpen) return null;

  // Check if current tab is a standard form section (not Persona or Resume)
  const isStandardFormTab = activeTab !== 'persona' && activeTab !== 'resume';
  const isFormTab = activeTab !== 'persona'; // Resume tab also shows save button
  const currentSection = isStandardFormTab ? activeTab as keyof typeof PROFILE_FIELDS : null;
  const missingFields = currentSection ? getMissingFields(currentSection) : [];

  return (
    <div className="fixed inset-0 bg-white z-[100] flex flex-col">
      {/* Header - Simple title + close */}
      <div className="px-6 py-4 border-b border-gray-200 bg-white">
        <div className="flex items-center justify-between">
          <h2 className="text-2xl font-bold text-gray-900">Profile</h2>
          <button
            onClick={onClose}
            className="p-2 hover:bg-gray-100 rounded-lg transition-colors"
          >
            <XMarkIcon className="w-6 h-6 text-gray-400 hover:text-gray-600" />
          </button>
        </div>
      </div>

      {/* Tab Navigation - Mercor style with indigo underline */}
      <div className="border-b border-gray-200 bg-white">
        <nav className="flex justify-between px-6">
          <div className="flex gap-8">
            {TABS.map((tab) => (
              <button
                key={tab.key}
                className={`py-4 text-sm font-medium border-b-2 transition-colors ${
                  activeTab === tab.key
                    ? 'border-indigo-500 text-indigo-600'
                    : 'border-transparent text-gray-500 hover:text-gray-700'
                }`}
                onClick={() => setActiveTab(tab.key)}
              >
                {tab.label}
              </button>
            ))}
          </div>
          <button
            className={`py-4 text-sm font-medium border-b-2 transition-colors ${
              activeTab === PERSONA_TAB.key
                ? 'border-indigo-500 text-indigo-600'
                : 'border-transparent text-gray-500 hover:text-gray-700'
            }`}
            onClick={() => setActiveTab(PERSONA_TAB.key)}
          >
            {PERSONA_TAB.label}
          </button>
        </nav>
      </div>

      {/* Main Content */}
      <div className="flex-1 flex overflow-hidden">
        {isStandardFormTab && currentSection ? (
          <>
            {/* Left Sidebar - Section info + validation */}
            <div className="w-72 flex-shrink-0 p-8 border-r border-gray-200 bg-white">
              <h3 className="text-lg font-semibold text-gray-900 mb-2">
                {PROFILE_FIELDS[currentSection].title}
              </h3>
              <p className="text-sm text-gray-500 mb-6 leading-relaxed">
                {PROFILE_FIELDS[currentSection].description}
              </p>

              {/* Validation warnings */}
              {missingFields.length > 0 && (
                <div className="mt-6">
                  <p className="text-sm font-medium text-red-500 mb-2">Missing required fields:</p>
                  <ul className="list-disc list-inside text-sm text-red-500 space-y-1">
                    {missingFields.map(field => (
                      <li key={field}>{field}</li>
                    ))}
                  </ul>
                </div>
              )}
            </div>

            {/* Right Form Area */}
            <div className="flex-1 overflow-y-auto p-8 bg-white">
              <div className="max-w-2xl space-y-6">
                {PROFILE_FIELDS[currentSection].fields.map((field) => (
                  <div key={field.key} className="space-y-2">
                    <label className="block text-sm font-medium text-gray-700">
                      {field.label}
                      {(field as any).required && <span className="text-red-500 ml-1">*</span>}
                    </label>

                    {field.hint && (
                      <p className="text-xs text-gray-500">{field.hint}</p>
                    )}

                    {field.type === 'rating' ? (
                      <div className="mt-2">
                        {/* Slider row with labels aligned to slider only */}
                        <div className="flex items-center gap-4">
                          <span className="text-xs text-gray-500 w-20 flex-shrink-0">Not important</span>
                          <input
                            type="range"
                            min="1"
                            max="5"
                            step="1"
                            className="flex-1 h-2 bg-gray-200 rounded-lg appearance-none cursor-pointer accent-indigo-500"
                            value={profileData[field.key] || 3}
                            onChange={(e) => handleFieldChange(field.key, e.target.value)}
                          />
                          <span className="text-xs text-gray-500 w-20 text-right flex-shrink-0">Very important</span>
                          <div className="w-10 h-10 flex items-center justify-center bg-indigo-500 text-white font-semibold rounded-lg text-lg flex-shrink-0">
                            {profileData[field.key] || 3}
                          </div>
                        </div>
                        {/* Number labels below - aligned with slider */}
                        <div className="flex gap-4">
                          <div className="w-20 flex-shrink-0"></div>
                          <div className="flex-1 flex justify-between text-xs text-gray-400 mt-1 px-1">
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
                    ) : field.type === 'textarea' ? (
                      <textarea
                        className="w-full px-4 py-3 rounded-lg min-h-[120px] resize-y text-sm transition-colors duration-200 border-2 border-gray-300 focus:border-indigo-500 focus:outline-none"
                        value={profileData[field.key] || ''}
                        onChange={(e) => handleFieldChange(field.key, e.target.value)}
                        placeholder={(field as any).placeholder || field.hint || `Enter your ${field.label.toLowerCase()}`}
                      />
                    ) : (
                      <input
                        type="text"
                        className="w-full px-4 py-3 rounded-lg text-sm transition-colors duration-200 border-2 border-gray-300 focus:border-indigo-500 focus:outline-none"
                        value={profileData[field.key] || ''}
                        onChange={(e) => handleFieldChange(field.key, e.target.value)}
                        placeholder={(field as any).placeholder || field.hint || `Enter your ${field.label.toLowerCase()}`}
                      />
                    )}
                  </div>
                ))}
              </div>
            </div>
          </>
        ) : activeTab === 'resume' ? (
          /* Resume Tab - Mercor-style structured resume */
          <div className="flex-1 overflow-y-auto p-8 bg-white">
            <ResumeTab
              profileData={profileData}
              onFieldChange={handleFieldChange}
            />
          </div>
        ) : (
          /* Persona Tab - Portfolio Renderer */
          <div className="flex-1 overflow-y-auto bg-gray-50">
            <PortfolioRenderer
              profileData={profileData}
              sessionId={sessionId}
              userToken={userToken}
              manualTrigger={true}
              onError={(error) => {
                console.error('Portfolio generation error:', error);
              }}
              onCacheClear={() => {
                console.log('Portfolio cache was cleared');
              }}
            />
          </div>
        )}
      </div>

      {/* Purple FAB - Save button (bottom-right like Mercor) */}
      {isFormTab && (
        <button
          onClick={handleSave}
          disabled={isSaving}
          className="fixed bottom-8 right-8 w-14 h-14 bg-gradient-to-br from-indigo-500 to-violet-500 hover:from-indigo-600 hover:to-violet-600 text-white rounded-full shadow-lg flex items-center justify-center transition-all disabled:opacity-50 z-50"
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
