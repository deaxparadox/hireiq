// frontend/components/profile/ProfileModal.tsx

import React, { useState, useEffect, useRef } from 'react';
import { 
  XMarkIcon, 
  UserCircleIcon, 
  SparklesIcon,
  CheckIcon,
  XCircleIcon,
  ExclamationTriangleIcon,
  DocumentTextIcon,
  LightBulbIcon,
} from '@heroicons/react/24/outline';
import PortfolioRenderer from '../portfolio/PortfolioRenderer';

interface ProfileModalProps {
  isOpen: boolean;
  onClose: () => void;
  sessionId: string;
  currentProfile?: Record<string, any>;
  onProfileUpdate?: (profile: Record<string, any>) => void;
  userToken?: string;
}

// All 29 fields for accurate completion calculation (including career priorities)
const ALL_PROFILE_FIELDS = [
  // Essential (12)
  'current_role', 'current_company', 'target_industry', 'target_company',
  'work_preferences', 'target_company_type', 'target_role', 'career_goal',
  'years_experience', 'skills', 'education', 'location',
  // Career Priorities (6)
  'purpose_culture_priority', 'diversity_inclusion_priority', 'career_growth_priority',
  'work_life_balance_priority', 'tech_stack_priority', 'location_flexibility_priority',
  // Soft Skills (4)
  'communication_style', 'teamwork_leadership', 'adaptability_creativity', 'personality_type',
  // Extended (7) - only fields that exist in database
  'project_experience', 'certifications', 'languages',
  'interests_hobbies', 'achievements', 'portfolio_links', 'published_works'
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
    title: "Essential Information",
    fields: [
      { key: 'career_goal', label: 'Career Goal', type: 'textarea', required: true, hint: 'Describe your long-term career aspirations and what you want to achieve professionally' },
      { key: 'target_role', label: 'Target Role', type: 'text', hint: 'The specific job title or position you are seeking (e.g., "Senior Software Engineer", "Product Manager")' },
      { key: 'target_industry', label: 'Target Industry', type: 'text', hint: 'The industry you want to work in (e.g., "Technology", "Healthcare", "Finance")' },
      { key: 'target_company', label: 'Target Company', type: 'text', hint: 'Specific companies you are interested in or company names (e.g., "Google", "Meta", "Early-stage startups")' },
      { key: 'target_company_type', label: 'Target Company Type', type: 'text', hint: 'Type and size of companies you prefer (e.g., "Fortune 500", "Startup", "Mid-size", "Remote-first")' },
      { key: 'location', label: 'Location', type: 'text', hint: 'Your preferred work location (e.g., "San Francisco, CA", "Remote", "New York City", "Europe")' },
      { key: 'work_preferences', label: 'Work Preferences', type: 'text', hint: 'Your work style and environment preferences (e.g., "Remote work", "Hybrid", "Collaborative teams", "Flexible hours")' },
      { key: 'current_role', label: 'Current Role', type: 'text', required: true, hint: 'Your current job title and what you do (e.g., "Software Engineer at ABC Corp", "Marketing Manager")' },
      { key: 'current_company', label: 'Current Company', type: 'text', hint: 'The name of your current employer or "Freelance", "Self-employed", "Between jobs"' },
      { key: 'years_experience', label: 'Years of Experience', type: 'text', hint: 'Total years of professional experience in your field (e.g., "5 years", "2-3 years", "Entry level")' },
      { key: 'education', label: 'Education', type: 'text', hint: 'Your highest degree and field of study (e.g., "BS Computer Science", "MBA", "Self-taught")' },
      { key: 'skills', label: 'Skills', type: 'text', hint: 'Key technical and professional skills, separated by commas (e.g., "Python, React, Project Management, Team Leadership")' }
    ]
  },
  softSkills: {
    title: "Power Skills",
    fields: [
      { key: 'communication_style', label: 'Communication Style', type: 'text', hint: 'How you communicate with others (e.g., "Direct and clear", "Collaborative", "Detail-oriented", "Persuasive")' },
      { key: 'teamwork_leadership', label: 'Teamwork & Leadership', type: 'text', hint: 'Your approach to working with teams and leading others (e.g., "Mentor junior developers", "Lead by example", "Cross-functional collaboration")' },
      { key: 'adaptability_creativity', label: 'Adaptability & Creativity', type: 'text', hint: 'How you handle change and approach creative problem-solving (e.g., "Quick to learn new technologies", "Innovative solutions", "Thrives in ambiguous situations")' },
      { key: 'personality_type', label: 'Personality Type', type: 'text', hint: 'Your personality characteristics that affect your work style (e.g., "ENFP", "Analytical thinker", "People-oriented", "Detail-focused")' }
    ]
  },
  extended: {
    title: "Extended Information",
    fields: [
      { key: 'project_experience', label: 'Project Experience', type: 'textarea', hint: 'Describe 2-3 key projects you have worked on, including your role, technologies used, and impact/results achieved' },
      { key: 'certifications', label: 'Certifications', type: 'text', hint: 'Professional certifications, separated by commas (e.g., "AWS Certified Solutions Architect", "PMP", "Google Analytics Certified")' },
      { key: 'languages', label: 'Languages', type: 'text', hint: 'Languages you speak and proficiency level, separated by commas (e.g., "English (Native)", "Spanish (Fluent)", "French (Conversational)")' },
      { key: 'interests_hobbies', label: 'Interests & Hobbies', type: 'text', hint: 'Personal interests that showcase your personality and skills (e.g., "Open source contributing", "Photography", "Marathon running", "Mentoring")' },
      { key: 'achievements', label: 'Achievements', type: 'textarea', hint: 'Notable accomplishments, awards, or recognition you have received in your career or education' },
      { key: 'portfolio_links', label: 'Portfolio Links', type: 'text', hint: 'URLs to your work, separated by commas (e.g., "https://github.com/username", "https://portfolio.com", "https://linkedin.com/in/profile")' },
      { key: 'published_works', label: 'Published Works', type: 'text', hint: 'Articles, papers, blog posts, or other published content you have created (include titles and where they were published)' }
    ]
  }
};

// Helper function to calculate profile completion consistently
const calculateProfileCompletion = (profile: Record<string, any>): number => {
  const filledFields = ALL_PROFILE_FIELDS.filter(field => {
    const value = profile[field];
    if (!value) return false;
    if (Array.isArray(value)) return value.length > 0;
    if (typeof value === 'string') return value.trim().length > 0;
    return true;
  });
  
  const percentage = Math.round((filledFields.length / ALL_PROFILE_FIELDS.length) * 100);
  console.log(`📊 Profile completion: ${filledFields.length}/${ALL_PROFILE_FIELDS.length} = ${percentage}%`);
  return percentage;
};

// REMOVED: cleanSuggestionValue function - no longer needed

const ProfileModal: React.FC<ProfileModalProps> = ({
  isOpen,
  onClose,
  sessionId,
  currentProfile = {},
  onProfileUpdate,
  userToken
}) => {
  const [activeTab, setActiveTab] = useState<'fields' | 'present'>('fields');
  const [activeSection, setActiveSection] = useState<'careerPriorities' | 'essential' | 'softSkills' | 'extended'>('careerPriorities');
  const [profileData, setProfileData] = useState<Record<string, any>>({});
  const [isSaving, setIsSaving] = useState(false);
  const [profileCompletion, setProfileCompletion] = useState(0);

  // Section navigation helpers
  const sections = ['careerPriorities', 'essential', 'softSkills', 'extended'] as const;
  const currentSectionIndex = sections.indexOf(activeSection);
  const isFirstSection = currentSectionIndex === 0;
  const isLastSection = currentSectionIndex === sections.length - 1;
  

  // Initialize data when modal opens or props change
  useEffect(() => {
    console.log('📋 ProfileModal received:', {
      currentProfile,
      sessionId
    });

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

    console.log('🔧 DEBUG: Initial data with priorities:', {
      purpose_culture_priority: initialData.purpose_culture_priority,
      diversity_inclusion_priority: initialData.diversity_inclusion_priority,
      career_growth_priority: initialData.career_growth_priority,
      work_life_balance_priority: initialData.work_life_balance_priority,
      tech_stack_priority: initialData.tech_stack_priority,
      location_flexibility_priority: initialData.location_flexibility_priority,
    });

    setProfileData(initialData);

    // Calculate completion
    const completion = calculateProfileCompletion(initialData);
    setProfileCompletion(completion);
  }, [currentProfile]);

  // Recalculate completion when profile data changes
  useEffect(() => {
    const completion = calculateProfileCompletion(profileData);
    setProfileCompletion(completion);
  }, [profileData]);

  // REMOVED: Suggestion counting - no longer needed

  // Handle field change
  const handleFieldChange = (fieldKey: string, value: string) => {
    console.log(`✏️ Field changed: ${fieldKey} = ${value}`);

    // Convert rating fields to integers
    const finalValue = fieldKey.endsWith('_priority') ? parseInt(value, 10) : value;

    setProfileData(prev => ({
      ...prev,
      [fieldKey]: finalValue
    }));
  };

  // Section navigation handlers
  const handleNextSection = () => {
    if (!isLastSection) {
      setActiveSection(sections[currentSectionIndex + 1]);
    }
  };

  const handlePreviousSection = () => {
    if (!isFirstSection) {
      setActiveSection(sections[currentSectionIndex - 1]);
    }
  };

  // REMOVED: All suggestion management functions - no longer needed

  // Save profile
  const handleSave = async () => {
    console.log('💾 Saving profile - Full profileData:', profileData);
    console.log('🔧 DEBUG: Priority fields being saved:', {
      purpose_culture_priority: profileData.purpose_culture_priority,
      diversity_inclusion_priority: profileData.diversity_inclusion_priority,
      career_growth_priority: profileData.career_growth_priority,
      work_life_balance_priority: profileData.work_life_balance_priority,
      tech_stack_priority: profileData.tech_stack_priority,
      location_flexibility_priority: profileData.location_flexibility_priority,
    });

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
          console.error('❌ Failed to save profile');
          alert('Failed to save profile. Please try again.');
          return;
        }
        
        console.log('✅ Profile saved to database');

        // Clear portfolio cache since profile has changed
        if ((window as any).portfolioClearCache) {
          (window as any).portfolioClearCache();
          console.log('🗑️ Portfolio cache cleared after profile save');
        }

        // Notify parent
        if (onProfileUpdate) {
          onProfileUpdate(profileData);
        }

        alert('Profile saved successfully!');
      } else {
        console.log('⚠️ User not authenticated - saving locally only');
        if (onProfileUpdate) {
          onProfileUpdate(profileData);
        }
      }
    } catch (error) {
      console.error('❌ Error saving profile:', error);
      alert('An error occurred while saving. Please try again.');
    } finally {
      setIsSaving(false);
    }
  };


  if (!isOpen) return null;

  // Get section background color
  const getSectionBgColor = () => {
    switch (activeSection) {
      case 'careerPriorities': return 'bg-gradient-to-br from-blue-50 to-cyan-50';
      case 'essential': return 'bg-gradient-to-br from-cyan-50 to-teal-50';
      case 'softSkills': return 'bg-gradient-to-br from-purple-50 to-pink-50';
      case 'extended': return 'bg-gradient-to-br from-pink-50 to-rose-50';
      default: return 'bg-white';
    }
  };

  return (
    <div className="fixed inset-0 bg-white z-[100] flex flex-col">
        {/* Compact Header */}
        <div className="flex items-center justify-between px-6 py-3 border-b border-gray-200 bg-white">
          <div className="flex items-center gap-4 flex-1">
            <h2 className="text-xl font-bold text-gray-900 flex items-center gap-2">
              <UserCircleIcon className="w-6 h-6 text-blue-500" />
              Profile
            </h2>

            {/* Inline Progress - Only show in Fields tab */}
            {activeTab === 'fields' && (
              <div className="flex items-center gap-3 flex-1 max-w-md">
                <span className="text-xs text-gray-500 whitespace-nowrap">Step {currentSectionIndex + 1}/{sections.length}</span>
                <div className="flex-1 bg-gray-200 rounded-full h-2">
                  <div
                    className="bg-gradient-to-r from-blue-500 to-cyan-500 h-2 rounded-full transition-all duration-500"
                    style={{ width: `${profileCompletion}%` }}
                  />
                </div>
                <span className="text-sm font-semibold text-blue-600">{profileCompletion}%</span>
              </div>
            )}
          </div>

          <div className="flex items-center gap-3">
            <div className="flex bg-gray-100 rounded-md p-0.5">
              <button
                className={`px-3 py-1.5 rounded text-sm font-medium transition-colors ${
                  activeTab === 'fields'
                    ? 'bg-white text-blue-600 shadow-sm'
                    : 'text-gray-600 hover:text-gray-800'
                }`}
                onClick={() => setActiveTab('fields')}
              >
                Fields
              </button>
              <button
                className={`px-3 py-1.5 rounded text-sm font-medium transition-colors ${
                  activeTab === 'present'
                    ? 'bg-white text-blue-600 shadow-sm'
                    : 'text-gray-600 hover:text-gray-800'
                }`}
                onClick={() => setActiveTab('present')}
              >
                Persona
              </button>
            </div>

            <button
              onClick={onClose}
              className="p-1.5 hover:bg-gray-100 rounded-md transition-colors"
            >
              <XMarkIcon className="w-5 h-5 text-gray-500" />
            </button>
          </div>
        </div>

        {/* REMOVED: Tab navigation - now using step-by-step navigation */}

        {/* Modal Body */}
        <div className="flex-1 overflow-hidden">
          {activeTab === 'fields' ? (
            <div className={`h-full overflow-y-auto transition-colors duration-300 ${getSectionBgColor()}`}>
              <div className="max-w-4xl mx-auto px-8 py-10">
                <h3 className="text-4xl font-bold text-gray-900 mb-4">
                  {PROFILE_FIELDS[activeSection].title}
                </h3>
                <p className="text-lg text-gray-600 mb-8">
                  Fill in your professional information to help us match you with relevant opportunities
                </p>

                {activeSection === 'careerPriorities' && (
                  <p className="text-lg text-gray-600 mb-8">
                    {PROFILE_FIELDS.careerPriorities.description}
                  </p>
                )}

                <div className="space-y-8">
                {PROFILE_FIELDS[activeSection].fields.map((field) => {
                  return (
                    <div key={field.key} className="space-y-3 bg-white/70 backdrop-blur-sm p-6 rounded-xl shadow-sm">
                      <label className="block text-lg font-semibold text-gray-800">
                        {field.label}
                        {(field as any).required && <span className="text-red-500 ml-1">*</span>}
                      </label>
                      <p className="text-sm text-gray-600 leading-relaxed">{field.hint}</p>

                      {field.type === 'rating' ? (
                        <div className="flex items-center gap-5 mt-4">
                          <span className="text-sm text-gray-600 w-32">Not important</span>
                          <div className="flex-1">
                            <input
                              type="range"
                              min="1"
                              max="5"
                              step="1"
                              className="w-full h-3 bg-gray-200 rounded-lg appearance-none cursor-pointer accent-blue-600"
                              value={profileData[field.key] || 3}
                              onChange={(e) => handleFieldChange(field.key, e.target.value)}
                            />
                            <div className="flex justify-between text-xs text-gray-500 mt-2">
                              <span>1</span>
                              <span>2</span>
                              <span>3</span>
                              <span>4</span>
                              <span>5</span>
                            </div>
                          </div>
                          <span className="text-sm text-gray-600 w-32 text-right">Very important</span>
                          <div className="w-14 h-14 flex items-center justify-center bg-blue-600 text-white font-bold rounded-xl text-2xl shadow-md">
                            {profileData[field.key] || 3}
                          </div>
                        </div>
                      ) : field.type === 'textarea' ? (
                        <textarea
                          className="w-full px-4 py-3 text-base border-2 border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent resize-vertical min-h-[120px] placeholder-gray-400 transition-all"
                          value={profileData[field.key] || ''}
                          onChange={(e) => handleFieldChange(field.key, e.target.value)}
                          placeholder={field.hint || `Enter your ${field.label.toLowerCase()}`}
                        />
                      ) : (
                        <input
                          type="text"
                          className="w-full px-4 py-3 text-base border-2 border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent placeholder-gray-400 transition-all"
                          value={profileData[field.key] || ''}
                          onChange={(e) => handleFieldChange(field.key, e.target.value)}
                          placeholder={field.hint || `Enter your ${field.label.toLowerCase()}`}
                        />
                      )}
                    </div>
                  );
                })}
                </div>
              </div>
            </div>
          ) : (
            <div className="h-full overflow-y-auto">
              <PortfolioRenderer
                profileData={profileData}
                sessionId={sessionId}
                userToken={userToken}
                manualTrigger={true}
                onError={(error) => {
                  console.error('Portfolio generation error:', error);
                }}
                onCacheClear={(clearCacheFn: any) => {
                  // Store clearCache function reference for use when profile is saved
                  (window as any).portfolioClearCache = clearCacheFn;
                }}
              />
            </div>
          )}
        </div>

        {/* Compact Footer Navigation */}
        {activeTab === 'fields' && (
          <div className="border-t border-gray-200 px-6 py-3 bg-white">
            <div className="flex items-center justify-between max-w-4xl mx-auto">
              <button
                className={`px-4 py-2 text-sm font-medium rounded-md transition-all ${
                  isFirstSection
                    ? 'text-gray-400 cursor-not-allowed'
                    : 'text-gray-700 bg-gray-100 hover:bg-gray-200'
                }`}
                onClick={handlePreviousSection}
                disabled={isFirstSection}
              >
                ← Previous
              </button>

              <div className="flex items-center gap-1.5">
                {sections.map((section, index) => (
                  <div
                    key={section}
                    className={`w-2 h-2 rounded-full transition-all ${
                      index === currentSectionIndex
                        ? 'bg-blue-600 w-6'
                        : index < currentSectionIndex
                        ? 'bg-blue-400'
                        : 'bg-gray-300'
                    }`}
                  />
                ))}
              </div>

              {isLastSection ? (
                <button
                  className="px-4 py-2 text-sm bg-blue-600 text-white font-medium rounded-md hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed transition-all"
                  onClick={handleSave}
                  disabled={isSaving}
                >
                  {isSaving ? 'Saving...' : 'Save Profile'}
                </button>
              ) : (
                <button
                  className="px-4 py-2 text-sm bg-blue-600 text-white font-medium rounded-md hover:bg-blue-700 transition-all"
                  onClick={handleNextSection}
                >
                  Next →
                </button>
              )}
            </div>
          </div>
        )}
    </div>
  );
};

export default ProfileModal;