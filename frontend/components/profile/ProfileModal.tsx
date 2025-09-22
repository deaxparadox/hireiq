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
  ArrowPathIcon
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

// All 27 fields for accurate completion calculation
const ALL_PROFILE_FIELDS = [
  // Essential (12)
  'current_role', 'current_company', 'target_industry', 'target_company',
  'work_preferences', 'target_company_type', 'target_role', 'career_goal',
  'years_experience', 'skills', 'education', 'location',
  // Soft Skills (4)
  'communication_style', 'teamwork_leadership', 'adaptability_creativity', 'personality_type',
  // Extended (11)
  'name', 'project_experience', 'certifications', 'languages',
  'interests_hobbies', 'achievements', 'portfolio_links', 'published_works',
  'references', 'motivation_drivers', 'problem_solving_approach'
];

// Field categorization for UI display
const PROFILE_FIELDS = {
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
      { key: 'name', label: 'Name', type: 'text', hint: 'Your full name as you would like it to appear professionally' },
      { key: 'project_experience', label: 'Project Experience', type: 'textarea', hint: 'Describe 2-3 key projects you have worked on, including your role, technologies used, and impact/results achieved' },
      { key: 'certifications', label: 'Certifications', type: 'text', hint: 'Professional certifications, separated by commas (e.g., "AWS Certified Solutions Architect", "PMP", "Google Analytics Certified")' },
      { key: 'languages', label: 'Languages', type: 'text', hint: 'Languages you speak and proficiency level, separated by commas (e.g., "English (Native)", "Spanish (Fluent)", "French (Conversational)")' },
      { key: 'interests_hobbies', label: 'Interests & Hobbies', type: 'text', hint: 'Personal interests that showcase your personality and skills (e.g., "Open source contributing", "Photography", "Marathon running", "Mentoring")' },
      { key: 'achievements', label: 'Achievements', type: 'textarea', hint: 'Notable accomplishments, awards, or recognition you have received in your career or education' },
      { key: 'portfolio_links', label: 'Portfolio Links', type: 'text', hint: 'URLs to your work, separated by commas (e.g., "https://github.com/username", "https://portfolio.com", "https://linkedin.com/in/profile")' },
      { key: 'published_works', label: 'Published Works', type: 'text', hint: 'Articles, papers, blog posts, or other published content you have created (include titles and where they were published)' },
      { key: 'references', label: 'References', type: 'textarea', hint: 'Professional references with their name, title, company, and contact information (or "Available upon request")' },
      { key: 'motivation_drivers', label: 'Motivation Drivers', type: 'text', hint: 'What motivates you at work (e.g., "Solving complex problems", "Making an impact", "Learning new technologies", "Helping others grow")' },
      { key: 'problem_solving_approach', label: 'Problem Solving Approach', type: 'text', hint: 'How you typically approach and solve problems (e.g., "Data-driven analysis", "Collaborative brainstorming", "Systematic debugging", "User-centric design thinking")' }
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
  const [activeSection, setActiveSection] = useState<'essential' | 'softSkills' | 'extended'>('essential');
  const [profileData, setProfileData] = useState<Record<string, any>>({});
  const [isSaving, setIsSaving] = useState(false);
  const [profileCompletion, setProfileCompletion] = useState(0);
  
  // Cache for portfolio data
  const [cachedPortfolioData, setCachedPortfolioData] = useState<any>(null);
  const portfolioGeneratedRef = useRef(false);
  const lastProfileHashRef = useRef<string>('');

  // Initialize data when modal opens or props change
  useEffect(() => {
    console.log('📋 ProfileModal received:', {
      currentProfile,
      sessionId
    });
    
    setProfileData(currentProfile || {});
    
    // Calculate completion
    const completion = calculateProfileCompletion(currentProfile || {});
    setProfileCompletion(completion);
  }, [currentProfile]);

  // Track profile changes for portfolio regeneration
  useEffect(() => {
    const profileHash = JSON.stringify(profileData);
    if (profileHash !== lastProfileHashRef.current) {
      console.log('📝 Profile data changed, clearing portfolio cache');
      setCachedPortfolioData(null);
      portfolioGeneratedRef.current = false;
      lastProfileHashRef.current = profileHash;
      
      // Recalculate completion
      const completion = calculateProfileCompletion(profileData);
      setProfileCompletion(completion);
    }
  }, [profileData]);

  // REMOVED: Suggestion counting - no longer needed

  // Handle field change
  const handleFieldChange = (fieldKey: string, value: string) => {
    console.log(`✏️ Field changed: ${fieldKey} = ${value}`);
    setProfileData(prev => ({
      ...prev,
      [fieldKey]: value
    }));
  };

  // REMOVED: All suggestion management functions - no longer needed

  // Save profile
  const handleSave = async () => {
    console.log('💾 Saving profile:', profileData);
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

  // Handle portfolio data generation callback
  const handlePortfolioGenerated = (data: any) => {
    console.log('🎨 Portfolio generated and cached');
    setCachedPortfolioData(data);
    portfolioGeneratedRef.current = true;
  };

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 bg-white z-[100] flex flex-col">
        {/* Header */}
        <div className="flex items-center justify-between p-6 border-b border-gray-200">
          <div>
            <h2 className="text-2xl font-bold text-gray-900 flex items-center gap-2">
              <UserCircleIcon className="w-6 h-6 text-blue-500" />
              Your Professional Profile
            </h2>
            <p className="text-gray-600 mt-1">Build your profile through conversation or manual input</p>
          </div>
          
          <div className="flex bg-gray-100 rounded-lg p-1">
            <button
              className={`px-4 py-2 rounded-md font-medium transition-colors ${
                activeTab === 'fields' 
                  ? 'bg-white text-blue-600 shadow-sm' 
                  : 'text-gray-600 hover:text-gray-800'
              }`}
              onClick={() => setActiveTab('fields')}
            >
              Fields
            </button>
            <button
              className={`px-4 py-2 rounded-md font-medium transition-colors ${
                activeTab === 'present' 
                  ? 'bg-white text-blue-600 shadow-sm' 
                  : 'text-gray-600 hover:text-gray-800'
              }`}
              onClick={() => setActiveTab('present')}
            >
              Present
            </button>
          </div>
          
          <button 
            onClick={onClose} 
            className="p-2 hover:bg-gray-100 rounded-lg transition-colors"
          >
            <XMarkIcon className="w-6 h-6 text-gray-500" />
          </button>
        </div>

        {/* Profile Completion - Only show in Fields tab */}
        {activeTab === 'fields' && (
          <div className="px-6 py-4 bg-gray-50 border-b border-gray-200">
            <div className="text-lg font-semibold text-gray-900 mb-2">Profile Completion</div>
            <div className="flex items-center justify-between mb-3">
              <span className="text-2xl font-bold text-blue-600">{profileCompletion}% Complete</span>
            </div>
            <div className="w-full bg-gray-200 rounded-full h-3 mb-4">
              <div 
                className="bg-blue-600 h-3 rounded-full transition-all duration-300" 
                style={{ width: `${profileCompletion}%` }} 
              />
            </div>
            <div className="grid grid-cols-3 gap-4">
              <div className="text-center">
                <span className="text-sm font-medium text-gray-600 block mb-1">Essential</span>
                <div className="w-full bg-gray-200 rounded-full h-2">
                  <div 
                    className="bg-green-500 h-2 rounded-full transition-all duration-300" 
                    style={{ width: `${profileCompletion}%` }} 
                  />
                </div>
              </div>
              <div className="text-center">
                <span className="text-sm font-medium text-gray-600 block mb-1">Soft Skills</span>
                <div className="w-full bg-gray-200 rounded-full h-2">
                  <div 
                    className="bg-yellow-500 h-2 rounded-full transition-all duration-300" 
                    style={{ width: `${profileCompletion}%` }} 
                  />
                </div>
              </div>
              <div className="text-center">
                <span className="text-sm font-medium text-gray-600 block mb-1">Extended</span>
                <div className="w-full bg-gray-200 rounded-full h-2">
                  <div 
                    className="bg-purple-500 h-2 rounded-full transition-all duration-300" 
                    style={{ width: `${profileCompletion}%` }} 
                  />
                </div>
              </div>
            </div>
          </div>
        )}

        {/* REMOVED: Suggestions section - no longer needed */}

        {/* Section Tabs */}
        {activeTab === 'fields' && (
          <div className="flex border-b border-gray-200 bg-white">
            <button
              className={`flex items-center gap-2 px-6 py-3 font-medium border-b-2 transition-colors ${
                activeSection === 'essential' 
                  ? 'text-blue-600 border-blue-600' 
                  : 'text-gray-600 border-transparent hover:text-gray-800 hover:border-gray-300'
              }`}
              onClick={() => setActiveSection('essential')}
            >
              <UserCircleIcon className="w-5 h-5" />
              Essential Info
            </button>
            <button
              className={`flex items-center gap-2 px-6 py-3 font-medium border-b-2 transition-colors ${
                activeSection === 'softSkills' 
                  ? 'text-blue-600 border-blue-600' 
                  : 'text-gray-600 border-transparent hover:text-gray-800 hover:border-gray-300'
              }`}
              onClick={() => setActiveSection('softSkills')}
            >
              <SparklesIcon className="w-5 h-5" />
              Power Skills
            </button>
            <button
              className={`flex items-center gap-2 px-6 py-3 font-medium border-b-2 transition-colors ${
                activeSection === 'extended' 
                  ? 'text-blue-600 border-blue-600' 
                  : 'text-gray-600 border-transparent hover:text-gray-800 hover:border-gray-300'
              }`}
              onClick={() => setActiveSection('extended')}
            >
              <DocumentTextIcon className="w-5 h-5" />
              Extended Info
            </button>
          </div>
        )}

        {/* Modal Body */}
        <div className="flex-1 overflow-hidden">
          {activeTab === 'fields' ? (
            <div className="h-full overflow-y-auto">
              <div className="p-6">
                <h3 className="text-xl font-semibold text-gray-900 mb-2">
                  {PROFILE_FIELDS[activeSection].title}
                </h3>
                <p className="text-gray-600 mb-6">
                  Fill in your professional information to help us match you with relevant opportunities
                </p>
                
                <div className="space-y-6">
                {PROFILE_FIELDS[activeSection].fields.map((field) => {
                  return (
                    <div key={field.key} className="space-y-2">
                      <label className="block text-sm font-medium text-gray-700">
                        {field.label}
                        {field.required && <span className="text-red-500 ml-1">*</span>}
                      </label>
                      
                      {field.type === 'textarea' ? (
                        <textarea
                          className="w-full px-3 py-2 !border-2 !border-gray-300 rounded-md focus:outline-none focus:!border-blue-500 resize-vertical min-h-[100px] placeholder-gray-400"
                          value={profileData[field.key] || ''}
                          onChange={(e) => handleFieldChange(field.key, e.target.value)}
                          placeholder={field.hint || `Enter your ${field.label.toLowerCase()}`}
                        />
                      ) : (
                        <input
                          type="text"
                          className="w-full px-3 py-2 border-2 border-gray-300 rounded-md focus:outline-none focus:border-blue-500 placeholder-gray-400"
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
                cachedData={cachedPortfolioData}
                onDataGenerated={handlePortfolioGenerated}
                profileCompletion={profileCompletion}
                onError={(error) => {
                  console.error('Portfolio generation error:', error);
                }}
              />
            </div>
          )}
        </div>

        {/* Footer */}
        <div className="border-t border-gray-200 p-6 bg-gray-50">
          <div className="flex justify-end gap-3">
            <button 
              className="px-4 py-2 text-gray-700 bg-white border border-gray-300 rounded-md hover:bg-gray-50 transition-colors"
              onClick={onClose}
            >
              Cancel
            </button>
            {activeTab === 'fields' && (
              <button
                className="px-4 py-2 bg-blue-600 text-white rounded-md hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
                onClick={handleSave}
                disabled={isSaving}
              >
                {isSaving ? 'Saving...' : 'Save Profile'}
              </button>
            )}
          </div>
        </div>
    </div>
  );
};

export default ProfileModal;