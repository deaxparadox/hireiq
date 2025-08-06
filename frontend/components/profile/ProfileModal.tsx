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
import '../../styles/ProfileModal.css';
import PortfolioRenderer from '../portfolio/PortfolioRenderer';

interface ProfileModalProps {
  isOpen: boolean;
  onClose: () => void;
  sessionId: string;
  currentProfile?: Record<string, any>;
  pendingSuggestions?: any[];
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
      { key: 'current_role', label: 'Current Role', type: 'text', required: true },
      { key: 'current_company', label: 'Current Company', type: 'text' },
      { key: 'target_industry', label: 'Target Industry', type: 'text' },
      { key: 'target_company', label: 'Target Company', type: 'text' },
      { key: 'work_preferences', label: 'Work Preferences', type: 'text' },
      { key: 'target_company_type', label: 'Target Company Type', type: 'text' },
      { key: 'target_role', label: 'Target Role', type: 'text' },
      { key: 'career_goal', label: 'Career Goal', type: 'textarea', required: true },
      { key: 'years_experience', label: 'Years of Experience', type: 'text' },
      { key: 'skills', label: 'Skills', type: 'text', hint: 'Comma-separated list' },
      { key: 'education', label: 'Education', type: 'text' },
      { key: 'location', label: 'Location', type: 'text' }
    ]
  },
  softSkills: {
    title: "Soft Skills",
    fields: [
      { key: 'communication_style', label: 'Communication Style', type: 'text' },
      { key: 'teamwork_leadership', label: 'Teamwork & Leadership', type: 'text' },
      { key: 'adaptability_creativity', label: 'Adaptability & Creativity', type: 'text' },
      { key: 'personality_type', label: 'Personality Type', type: 'text' }
    ]
  },
  extended: {
    title: "Extended Information",
    fields: [
      { key: 'name', label: 'Name', type: 'text' },
      { key: 'project_experience', label: 'Project Experience', type: 'textarea' },
      { key: 'certifications', label: 'Certifications', type: 'text', hint: 'Comma-separated list' },
      { key: 'languages', label: 'Languages', type: 'text', hint: 'Comma-separated list' },
      { key: 'interests_hobbies', label: 'Interests & Hobbies', type: 'text' },
      { key: 'achievements', label: 'Achievements', type: 'textarea' },
      { key: 'portfolio_links', label: 'Portfolio Links', type: 'text', hint: 'Comma-separated URLs' },
      { key: 'published_works', label: 'Published Works', type: 'text' },
      { key: 'references', label: 'References', type: 'textarea' },
      { key: 'motivation_drivers', label: 'Motivation Drivers', type: 'text' },
      { key: 'problem_solving_approach', label: 'Problem Solving Approach', type: 'text' }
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

// Helper function to format suggestion values
const cleanSuggestionValue = (value: any, fieldKey: string): string => {
  if (Array.isArray(value)) {
    return value.join(', ');
  }
  if (typeof value === 'string') {
    return value;
  }
  return String(value || '');
};

const ProfileModal: React.FC<ProfileModalProps> = ({
  isOpen,
  onClose,
  sessionId,
  currentProfile = {},
  pendingSuggestions = [],
  onProfileUpdate,
  userToken
}) => {
  const [activeTab, setActiveTab] = useState<'fields' | 'present'>('fields');
  const [activeSection, setActiveSection] = useState<'essential' | 'softSkills' | 'extended'>('essential');
  const [profileData, setProfileData] = useState<Record<string, any>>({});
  const [isSaving, setIsSaving] = useState(false);
  const [localSuggestions, setLocalSuggestions] = useState<any[]>([]);
  const [profileCompletion, setProfileCompletion] = useState(0);
  
  // Cache for portfolio data
  const [cachedPortfolioData, setCachedPortfolioData] = useState<any>(null);
  const portfolioGeneratedRef = useRef(false);
  const lastProfileHashRef = useRef<string>('');

  // Initialize data when modal opens or props change
  useEffect(() => {
    console.log('📋 ProfileModal received:', {
      currentProfile,
      pendingSuggestions,
      sessionId
    });
    
    setProfileData(currentProfile || {});
    setLocalSuggestions(pendingSuggestions || []);
    
    // Calculate completion
    const completion = calculateProfileCompletion(currentProfile || {});
    setProfileCompletion(completion);
  }, [currentProfile, pendingSuggestions]);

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

  // Count suggestions per section
  const getSectionSuggestionCount = (sectionKey: string) => {
    const sectionFields = PROFILE_FIELDS[sectionKey as keyof typeof PROFILE_FIELDS].fields;
    return localSuggestions.filter(s => 
      sectionFields.some(f => f.key === s.field)
    ).length;
  };

  // Handle field change
  const handleFieldChange = (fieldKey: string, value: string) => {
    console.log(`✏️ Field changed: ${fieldKey} = ${value}`);
    setProfileData(prev => ({
      ...prev,
      [fieldKey]: value
    }));
  };

  // Accept a suggestion
  const acceptSuggestion = async (suggestion: any) => {
    console.log('✅ Accepting suggestion:', suggestion);
    
    const fieldKey = suggestion.field;
    const value = cleanSuggestionValue(suggestion.suggested_value, fieldKey);
    
    // Update profile data immediately
    setProfileData(prev => ({
      ...prev,
      [fieldKey]: value
    }));
    
    // Remove from suggestions list
    setLocalSuggestions(prev => prev.filter(s => s.id !== suggestion.id));
    
    // Call API if authenticated
    if (userToken) {
      try {
        const response = await fetch('http://localhost:8000/profile/approve-suggestion', {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            'Authorization': `Bearer ${userToken}`
          },
          body: JSON.stringify({
            session_id: sessionId,
            suggestion_id: suggestion.id,
            approved: true
          })
        });
        
        if (response.ok) {
          console.log('✅ Suggestion approved in backend');
        } else {
          console.error('⚠️ Backend failed to approve suggestion');
        }
      } catch (error) {
        console.error('Failed to approve suggestion:', error);
      }
    }
  };

  // Reject a suggestion
  const rejectSuggestion = async (suggestion: any) => {
    console.log('❌ Rejecting suggestion:', suggestion);
    
    // Remove from suggestions list
    setLocalSuggestions(prev => prev.filter(s => s.id !== suggestion.id));
    
    // Call API if authenticated
    if (userToken) {
      try {
        await fetch('http://localhost:8000/profile/approve-suggestion', {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            'Authorization': `Bearer ${userToken}`
          },
          body: JSON.stringify({
            session_id: sessionId,
            suggestion_id: suggestion.id,
            approved: false
          })
        });
      } catch (error) {
        console.error('Failed to reject suggestion:', error);
      }
    }
  };

  // Accept all suggestions
  const acceptAllSuggestions = async () => {
    console.log('✅ Accepting all suggestions');
    
    const updatedFields: Record<string, any> = {};
    
    // Apply all suggestions to profile
    for (const suggestion of localSuggestions) {
      const value = cleanSuggestionValue(suggestion.suggested_value, suggestion.field);
      updatedFields[suggestion.field] = value;
      
      // Call API if authenticated
      if (userToken) {
        try {
          await fetch('http://localhost:8000/profile/approve-suggestion', {
            method: 'POST',
            headers: {
              'Content-Type': 'application/json',
              'Authorization': `Bearer ${userToken}`
            },
            body: JSON.stringify({
              session_id: sessionId,
              suggestion_id: suggestion.id,
              approved: true
            })
          });
        } catch (error) {
          console.error(`Failed to approve suggestion ${suggestion.id}:`, error);
        }
      }
    }
    
    // Update profile data
    setProfileData(prev => ({
      ...prev,
      ...updatedFields
    }));
    
    // Clear suggestions
    setLocalSuggestions([]);
    
    console.log('✅ All suggestions accepted');
  };

  // Decline all suggestions
  const declineAllSuggestions = () => {
    console.log('❌ Declining all suggestions');
    setLocalSuggestions([]);
  };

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
        
        // Clear suggestions after save
        setLocalSuggestions([]);
        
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
    <div className="profile-modal-overlay">
      <div className="profile-modal">
        {/* Header */}
        <div className="modal-header">
          <div>
            <h2 className="modal-title">Your Professional Profile</h2>
            <p className="modal-subtitle">Build your profile through conversation or manual input</p>
          </div>
          
          <div className="modal-tabs">
            <button
              className={`modal-tab ${activeTab === 'fields' ? 'active' : ''}`}
              onClick={() => setActiveTab('fields')}
            >
              Fields
            </button>
            <button
              className={`modal-tab ${activeTab === 'present' ? 'active' : ''}`}
              onClick={() => setActiveTab('present')}
            >
              Present
            </button>
          </div>
          
          <button onClick={onClose} className="modal-close">
            <XMarkIcon className="close-icon" />
          </button>
        </div>

        {/* Profile Completion - Only show in Fields tab */}
        {activeTab === 'fields' && (
          <div className="profile-completion">
            <div className="completion-title">Profile Completion</div>
            <div className="completion-percentages">
              <span className="overall-percentage">{profileCompletion}% Complete</span>
            </div>
            <div className="progress-bar">
              <div className="progress-fill" style={{ width: `${profileCompletion}%` }} />
            </div>
            <div className="completion-bars">
              <div className="completion-section">
                <span className="section-label">Essential</span>
                <div className="progress-bar">
                  <div className="progress-fill" style={{ width: `${profileCompletion}%` }} />
                </div>
              </div>
              <div className="completion-section">
                <span className="section-label">Soft Skills</span>
                <div className="progress-bar">
                  <div className="progress-fill" style={{ width: `${profileCompletion}%` }} />
                </div>
              </div>
              <div className="completion-section">
                <span className="section-label">Extended</span>
                <div className="progress-bar">
                  <div className="progress-fill" style={{ width: `${profileCompletion}%` }} />
                </div>
              </div>
            </div>
          </div>
        )}

        {/* Suggestions Section */}
        {localSuggestions.length > 0 && activeTab === 'fields' && (
          <div className="suggestions-section">
            <div className="suggestions-header">
              <div className="suggestions-title-row">
                <LightBulbIcon className="suggestions-icon" />
                <span className="suggestions-title">AI Suggestions</span>
                <span className="suggestions-count">{localSuggestions.length}</span>
              </div>
              
              <div className="suggestions-actions">
                <button className="btn-accept-all" onClick={acceptAllSuggestions}>
                  <CheckIcon className="btn-icon-small" />
                  Accept All
                </button>
                <button className="btn-decline-all" onClick={declineAllSuggestions}>
                  <XMarkIcon className="btn-icon-small" />
                  Decline All
                </button>
              </div>
            </div>
            
            <div className="suggestions-list">
              {localSuggestions.map((suggestion) => (
                <div key={suggestion.id} className="suggestion-item">
                  <div className="suggestion-content">
                    <span className="suggestion-field">{suggestion.field}:</span>
                    <span className="suggestion-value">
                      {cleanSuggestionValue(suggestion.suggested_value, suggestion.field)}
                    </span>
                  </div>
                  
                  <div className="suggestion-actions">
                    <button
                      className="suggestion-btn-accept"
                      onClick={() => acceptSuggestion(suggestion)}
                      title="Accept suggestion"
                    >
                      <CheckIcon className="btn-icon-small" />
                    </button>
                    <button
                      className="suggestion-btn-reject"
                      onClick={() => rejectSuggestion(suggestion)}
                      title="Reject suggestion"
                    >
                      <XCircleIcon className="btn-icon-small" />
                    </button>
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Section Tabs */}
        {activeTab === 'fields' && (
          <div className="section-tabs">
            <button
              className={`section-tab ${activeSection === 'essential' ? 'active' : ''}`}
              onClick={() => setActiveSection('essential')}
            >
              <UserCircleIcon className="tab-icon" />
              Essential Info
              {getSectionSuggestionCount('essential') > 0 && (
                <span className="suggestion-badge">{getSectionSuggestionCount('essential')}</span>
              )}
            </button>
            <button
              className={`section-tab ${activeSection === 'softSkills' ? 'active' : ''}`}
              onClick={() => setActiveSection('softSkills')}
            >
              <SparklesIcon className="tab-icon" />
              Soft Skills
              {getSectionSuggestionCount('softSkills') > 0 && (
                <span className="suggestion-badge">{getSectionSuggestionCount('softSkills')}</span>
              )}
            </button>
            <button
              className={`section-tab ${activeSection === 'extended' ? 'active' : ''}`}
              onClick={() => setActiveSection('extended')}
            >
              <DocumentTextIcon className="tab-icon" />
              Extended Info
              {getSectionSuggestionCount('extended') > 0 && (
                <span className="suggestion-badge">{getSectionSuggestionCount('extended')}</span>
              )}
            </button>
          </div>
        )}

        {/* Modal Body */}
        <div className="modal-body">
          {activeTab === 'fields' ? (
            <div className="section-content">
              <h3 className="section-title">
                {PROFILE_FIELDS[activeSection].title}
              </h3>
              <p className="section-subtitle">
                Fill in your professional information or let AI extract it from conversation
              </p>
              
              <div className="fields-container">
                {PROFILE_FIELDS[activeSection].fields.map((field) => {
                  const suggestion = localSuggestions.find(s => s.field === field.key);
                  
                  return (
                    <div key={field.key} className="profile-field">
                      <label className="field-label">
                        {field.label}
                        {field.required && <span className="required-indicator"> *</span>}
                      </label>
                      
                      {field.type === 'textarea' ? (
                        <textarea
                          className={`field-input field-textarea ${suggestion ? 'has-suggestion' : ''}`}
                          value={profileData[field.key] || ''}
                          onChange={(e) => handleFieldChange(field.key, e.target.value)}
                          placeholder={suggestion ? `Suggestion: ${cleanSuggestionValue(suggestion.suggested_value, field.key)}` : ''}
                        />
                      ) : (
                        <input
                          type="text"
                          className={`field-input ${suggestion ? 'has-suggestion' : ''}`}
                          value={profileData[field.key] || ''}
                          onChange={(e) => handleFieldChange(field.key, e.target.value)}
                          placeholder={suggestion ? `Suggestion: ${cleanSuggestionValue(suggestion.suggested_value, field.key)}` : ''}
                        />
                      )}
                      
                      {field.hint && (
                        <span className="field-hint">{field.hint}</span>
                      )}
                    </div>
                  );
                })}
              </div>
            </div>
          ) : (
            <div className="present-view">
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
        <div className="modal-footer">
          <button className="btn-cancel" onClick={onClose}>
            Cancel
          </button>
          {activeTab === 'fields' && (
            <button
              className="btn-save"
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