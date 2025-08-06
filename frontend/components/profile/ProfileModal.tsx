import React, { useState, useEffect } from 'react';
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

interface ProfileModalProps {
  isOpen: boolean;
  onClose: () => void;
  sessionId: string;
  currentProfile?: Record<string, any>;
  pendingSuggestions?: any[];
  onProfileUpdate?: (profile: Record<string, any>) => void;
  userToken?: string;
}

// Field categorization as per requirements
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
      { key: 'project_experience', label: 'Project Experience', type: 'textarea' },
      { key: 'certifications', label: 'Certifications', type: 'text', hint: 'Comma-separated list' },
      { key: 'languages', label: 'Languages', type: 'text', hint: 'Comma-separated list' },
      { key: 'interests_hobbies', label: 'Interests & Hobbies', type: 'text' },
      { key: 'achievements', label: 'Achievements', type: 'textarea' }
    ]
  }
};

// Helper function to format suggestion values for display
const cleanSuggestionValue = (value: any, fieldKey: string): string => {
  // For arrays, join with comma
  if (Array.isArray(value)) {
    return value.join(', ');
  }
  
  // For strings, return as-is
  if (typeof value === 'string') {
    return value;
  }
  
  // For other types, convert to string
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
  const [dynamicProfile, setDynamicProfile] = useState<string>('');
  const [isGenerating, setIsGenerating] = useState(false);
  const [isSaving, setIsSaving] = useState(false);
  const [localSuggestions, setLocalSuggestions] = useState<any[]>([]);
  const [profileCoherenceWarning, setProfileCoherenceWarning] = useState<string>('');

  // Initialize profile data with what's passed from parent - no fetching here
  useEffect(() => {
    console.log('📋 ProfileModal received:', {
      currentProfile,
      pendingSuggestions,
      sessionId
    });
    
    // Just use what parent provides - parent is responsible for fetching
    setProfileData(currentProfile || {});
    setLocalSuggestions(pendingSuggestions || []);
    
    // Check profile coherence
    checkProfileCoherence(currentProfile || {}, pendingSuggestions || []);
  }, [currentProfile, pendingSuggestions]);
  
  // REMOVED the fetching useEffect - parent handles this now

  // Check if profile data is coherent
  const checkProfileCoherence = (profile: Record<string, any>, suggestions: any[]) => {
    const warnings: string[] = [];
    
    // Create a preview of what the profile would look like with suggestions
    const previewProfile = { ...profile };
    suggestions.forEach(s => {
      previewProfile[s.field] = s.suggested_value;
    });
    
    // Check for mismatches
    if (previewProfile.current_company && previewProfile.target_industry) {
      // Tech companies shouldn't be in welding industry, etc.
      const techCompanies = ['google', 'microsoft', 'facebook', 'amazon', 'apple'];
      const isTechCompany = techCompanies.some(c => 
        previewProfile.current_company?.toLowerCase().includes(c)
      );
      
      if (isTechCompany && previewProfile.target_industry?.toLowerCase().includes('weld')) {
        warnings.push('Target industry seems misaligned with current company');
      }
    }
    
    if (previewProfile.current_role && previewProfile.career_goal) {
      // Check if career goal is a step backward
      const seniorityLevels = ['junior', 'mid', 'senior', 'lead', 'principal', 'director', 'vp'];
      const currentLevel = seniorityLevels.findIndex(l => 
        previewProfile.current_role?.toLowerCase().includes(l)
      );
      const targetLevel = seniorityLevels.findIndex(l => 
        previewProfile.career_goal?.toLowerCase().includes(l)
      );
      
      if (currentLevel > targetLevel && currentLevel !== -1 && targetLevel !== -1) {
        warnings.push('Career goal appears to be a step backward from current role');
      }
    }
    
    if (warnings.length > 0) {
      setProfileCoherenceWarning(warnings.join('. '));
    } else {
      setProfileCoherenceWarning('');
    }
  };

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

  // Accept a suggestion - DO NOT update profile data until backend confirms
  const acceptSuggestion = async (suggestion: any) => {
    console.log('✅ Accepting suggestion:', suggestion);
    
    const fieldKey = suggestion.field;
    
    // Remove from suggestions list
    setLocalSuggestions(prev => {
      const updated = prev.filter(s => s.id !== suggestion.id);
      // Recheck coherence with updated suggestions
      checkProfileCoherence(profileData, updated);
      return updated;
    });
    
    // Call API to approve suggestion if user is authenticated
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
          
          // ONLY NOW update the profile data after backend confirms
          const value = cleanSuggestionValue(suggestion.suggested_value, fieldKey);
          setProfileData(prev => ({
            ...prev,
            [fieldKey]: value
          }));
        } else {
          // If backend fails, restore the suggestion
          console.error('❌ Backend failed to approve suggestion');
          setLocalSuggestions(prev => [...prev, suggestion]);
        }
      } catch (error) {
        console.error('Failed to approve suggestion:', error);
        // Restore suggestion on error
        setLocalSuggestions(prev => [...prev, suggestion]);
      }
    }
  };

  // Reject a suggestion - Keep profile data unchanged
  const rejectSuggestion = async (suggestion: any) => {
    console.log('❌ Rejecting suggestion:', suggestion);
    
    // Remove from suggestions list
    setLocalSuggestions(prev => {
      const updated = prev.filter(s => s.id !== suggestion.id);
      // Recheck coherence with updated suggestions
      checkProfileCoherence(profileData, updated);
      return updated;
    });
    
    // Call API to reject suggestion if user is authenticated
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
            approved: false
          })
        });
        
        if (response.ok) {
          console.log('✅ Suggestion rejected in backend');
        }
      } catch (error) {
        console.error('Failed to reject suggestion:', error);
      }
    }
  };

  // Accept all suggestions - DO NOT update immediately
  const acceptAllSuggestions = async () => {
    console.log('✅ Accepting all suggestions');
    
    if (!userToken) {
      console.warn('Cannot accept suggestions without authentication');
      return;
    }
    
    // Store suggestions to process
    const suggestionsToProcess = [...localSuggestions];
    
    // Clear suggestions from UI optimistically
    setLocalSuggestions([]);
    
    // Process each suggestion through the backend
    const updatedFields: Record<string, any> = {};
    
    for (const suggestion of suggestionsToProcess) {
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
          const value = cleanSuggestionValue(suggestion.suggested_value, suggestion.field);
          updatedFields[suggestion.field] = value;
        }
      } catch (error) {
        console.error(`Failed to approve suggestion ${suggestion.id}:`, error);
      }
    }
    
    // Update profile data with all successfully approved suggestions
    if (Object.keys(updatedFields).length > 0) {
      setProfileData(prev => ({
        ...prev,
        ...updatedFields
      }));
      console.log('✅ Profile updated with approved suggestions:', updatedFields);
    }
    
    // Clear coherence warning since user accepted all
    setProfileCoherenceWarning('');
  };

  // Generate dynamic profile
  const generateDynamicProfile = async (switchToPresent = true) => {
    console.log('🎨 Generating dynamic profile with data:', profileData);
    setIsGenerating(true);
    
    try {
      const response = await fetch('http://localhost:8000/profile/generate-dynamic', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          ...(userToken && { 'Authorization': `Bearer ${userToken}` })
        },
        body: JSON.stringify({
          profile: profileData,
          session_id: sessionId
        })
      });
      
      if (response.ok) {
        const data = await response.json();
        console.log('✅ Dynamic profile generated');
        setDynamicProfile(data.dynamic_profile);
        
        // Only switch to Present tab if requested
        if (switchToPresent) {
          setActiveTab('present');
        }
      }
    } catch (error) {
      console.error('Failed to generate dynamic profile:', error);
    } finally {
      setIsGenerating(false);
    }
  };

  // Save profile
  const handleSave = async () => {
    console.log('💾 Saving profile:', profileData);
    setIsSaving(true);
    
    try {
      // First, save to database if user is authenticated
      if (userToken) {
        console.log('📡 Saving profile to database...');
        
        // Save profile to database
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
          console.error('❌ Failed to save profile to database');
          alert('Failed to save profile. Please try again.');
          setIsSaving(false);
          return;
        }
        
        console.log('✅ Profile saved to database');
        
        // Clear all pending suggestions after successful save
        setLocalSuggestions([]);
        console.log('🧹 Cleared pending suggestions after save');
        
        // Notify parent with the saved profile data
        if (onProfileUpdate) {
          onProfileUpdate(profileData);
        }
        
        // Show success message
        alert('Profile saved successfully!');
      } else {
        // For unauthenticated users, just update local state
        console.log('⚠️ User not authenticated - saving locally only');
      }
      
      // Notify parent component of the update
      if (onProfileUpdate) {
        onProfileUpdate(profileData);
      }
      
      // Generate dynamic profile and switch to Present tab
      await generateDynamicProfile(true);
      
    } catch (error) {
      console.error('❌ Error saving profile:', error);
      alert('An error occurred while saving. Please try again.');
    } finally {
      setIsSaving(false);
    }
  };

  // Calculate profile completion
  const calculateCompletion = () => {
    const allFields = [
      ...PROFILE_FIELDS.essential.fields,
      ...PROFILE_FIELDS.softSkills.fields,
      ...PROFILE_FIELDS.extended.fields
    ];
    
    const filledFields = allFields.filter(field => 
      profileData[field.key] && profileData[field.key].toString().trim()
    );
    
    return Math.round((filledFields.length / allFields.length) * 100);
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

        {/* Profile Completion */}
        <div className="profile-completion">
          <div className="completion-title">Profile Completion</div>
          <div className="completion-percentages">
            <span className="overall-percentage">{calculateCompletion()}% Complete</span>
          </div>
          <div className="progress-bar">
            <div className="progress-fill" style={{ width: `${calculateCompletion()}%` }} />
          </div>
        </div>

        {/* Profile Coherence Warning */}
        {profileCoherenceWarning && (
          <div className="coherence-warning">
            <ExclamationTriangleIcon className="warning-icon" />
            <div className="warning-content">
              <div className="warning-title">Profile Coherence Check</div>
              <div className="warning-message">{profileCoherenceWarning}</div>
              <div className="warning-hint">
                Review suggestions carefully to ensure your profile remains consistent.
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
                <button className="btn-decline-all" onClick={() => {
                  console.log('❌ Declining all suggestions');
                  setLocalSuggestions([]);
                  setProfileCoherenceWarning('');
                }}>
                  <XMarkIcon className="btn-icon-small" />
                  Decline All
                </button>
              </div>
            </div>
            
            <div className="suggestions-list">
              {localSuggestions.map((suggestion) => {
                const currentValue = profileData[suggestion.field];
                const suggestedValue = cleanSuggestionValue(suggestion.suggested_value, suggestion.field);
                
                return (
                  <div key={suggestion.id} className="suggestion-item">
                    <div className="suggestion-content">
                      <div className="suggestion-field-info">
                        <span className="suggestion-field">{suggestion.field}:</span>
                        <div className="suggestion-values">
                          {currentValue && (
                            <span className="current-value">
                              Current: {Array.isArray(currentValue) ? currentValue.join(', ') : currentValue}
                            </span>
                          )}
                          <span className="suggestion-arrow">→</span>
                          <span className="suggested-value">
                            New: {suggestedValue}
                          </span>
                        </div>
                      </div>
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
                );
              })}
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
                  // Check if there's a suggestion for this field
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
                          placeholder=""
                        />
                      ) : (
                        <input
                          type="text"
                          className={`field-input ${suggestion ? 'has-suggestion' : ''}`}
                          value={profileData[field.key] || ''}
                          onChange={(e) => handleFieldChange(field.key, e.target.value)}
                          placeholder=""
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
              <div className="present-header">
                <h3 className="present-title">Your Professional Narrative</h3>
                <p className="present-subtitle">
                  AI-generated professional profile based on your information
                </p>
              </div>
              
              {/* Profile Summary for Coherence Check */}
              <div className="profile-summary">
                <h4 className="summary-title">Current Profile Overview</h4>
                <div className="summary-grid">
                  <div className="summary-item">
                    <span className="summary-label">Current:</span>
                    <span className="summary-value">
                      {profileData.current_role || 'Not specified'} at {profileData.current_company || 'Not specified'}
                    </span>
                  </div>
                  <div className="summary-item">
                    <span className="summary-label">Target:</span>
                    <span className="summary-value">
                      {profileData.career_goal || 'Not specified'} in {profileData.target_industry || 'Not specified'}
                    </span>
                  </div>
                  <div className="summary-item">
                    <span className="summary-label">Experience:</span>
                    <span className="summary-value">
                      {profileData.years_experience ? `${profileData.years_experience} years` : 'Not specified'}
                    </span>
                  </div>
                  <div className="summary-item">
                    <span className="summary-label">Location:</span>
                    <span className="summary-value">
                      {profileData.location || 'Not specified'}
                    </span>
                  </div>
                  <div className="summary-item">
                    <span className="summary-label">Work Style:</span>
                    <span className="summary-value">
                      {profileData.work_preferences || 'Not specified'}
                    </span>
                  </div>
                  <div className="summary-item">
                    <span className="summary-label">Key Skills:</span>
                    <span className="summary-value">
                      {Array.isArray(profileData.skills) && profileData.skills.length > 0 
                        ? profileData.skills.slice(0, 3).join(', ') 
                        : 'Not specified'}
                    </span>
                  </div>
                </div>
              </div>
              
              {dynamicProfile ? (
                <div className="dynamic-profile-content">
                  {dynamicProfile.split('\n\n').map((paragraph, index) => (
                    <p key={index} className="profile-paragraph">
                      {paragraph}
                    </p>
                  ))}
                </div>
              ) : (
                <div className="generate-profile-prompt">
                  <SparklesIcon className="large-icon" />
                  <p>Generate your professional narrative from your profile data</p>
                  <button
                    className="generate-btn"
                    onClick={() => generateDynamicProfile(true)}
                    disabled={isGenerating || calculateCompletion() < 20}
                  >
                    {isGenerating ? 'Generating...' : 'Generate Profile'}
                  </button>
                  {calculateCompletion() < 20 && (
                    <p className="field-hint">
                      Please fill at least 20% of your profile to generate a narrative
                    </p>
                  )}
                </div>
              )}
            </div>
          )}
        </div>

        {/* Footer */}
        <div className="modal-footer">
          <div className="footer-left">
            {profileCoherenceWarning && (
              <button 
                className="btn-refresh"
                onClick={() => {
                  if (confirm('This will clear all pending suggestions and reload your profile. Continue?')) {
                    setLocalSuggestions([]);
                    setProfileCoherenceWarning('');
                    // Optionally refresh from database
                    setProfileData(currentProfile);
                  }
                }}
                title="Refresh profile to resolve coherence issues"
              >
                <ArrowPathIcon className="btn-icon-small" />
                Refresh Profile
              </button>
            )}
          </div>
          <div className="footer-right">
            <button className="btn-cancel" onClick={onClose}>
              Cancel
            </button>
            <button
              className="btn-save"
              onClick={handleSave}
              disabled={isSaving}
            >
              {isSaving ? 'Saving...' : 'Save Profile'}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};

export default ProfileModal;