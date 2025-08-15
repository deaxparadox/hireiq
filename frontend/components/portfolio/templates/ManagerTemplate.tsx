// frontend/components/portfolio/templates/ManagerTemplate.tsx

import React from 'react';
import { PortfolioData } from '../PortfolioRenderer';
import { 
  BriefcaseIcon, 
  UserGroupIcon,
  ChartBarIcon,
  AcademicCapIcon,
  LightBulbIcon,
  BuildingOfficeIcon,
  GlobeAltIcon,
  StarIcon,
  ClipboardDocumentListIcon,
  RocketLaunchIcon
} from '@heroicons/react/24/outline';

interface ManagerTemplateProps {
  portfolioData: PortfolioData;
  profileData: Record<string, any>;
  iconMap: Record<string, React.ComponentType<any>>;
}

const ManagerTemplate: React.FC<ManagerTemplateProps> = ({
  portfolioData,
  profileData
}) => {
  console.log('📊 Rendering ManagerTemplate with profile:', profileData);

  return (
    <div className="manager-portfolio">
      {/* Executive Summary Section */}
      <div className="bg-gradient-to-r from-indigo-600 to-purple-600 text-white rounded-lg p-8 mb-6">
        <div className="flex items-center mb-4">
          <BriefcaseIcon className="w-8 h-8 mr-3" />
          <div>
            <h2 className="text-2xl font-bold">
              {profileData.current_role || 'Project Manager'}
            </h2>
            {profileData.current_company && (
              <p className="text-indigo-100">
                {profileData.current_company} • {profileData.years_experience || '0'} years experience
              </p>
            )}
          </div>
        </div>
        
        {portfolioData.professional_summary && (
          <p className="text-white leading-relaxed mt-4">
            {portfolioData.professional_summary}
          </p>
        )}
      </div>

      {/* Leadership & Management Style */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6 mb-6">
        <div className="bg-white rounded-lg shadow-sm border border-gray-200 p-6">
          <div className="flex items-center mb-4">
            <UserGroupIcon className="w-6 h-6 text-indigo-600 mr-3" />
            <h3 className="text-lg font-semibold text-gray-900">Leadership Profile</h3>
          </div>
          
          <div className="space-y-3">
            {profileData.teamwork_leadership && (
              <div>
                <label className="text-sm font-medium text-gray-600">Leadership Style</label>
                <p className="text-gray-900 capitalize">{profileData.teamwork_leadership.replace('_', ' ')}</p>
              </div>
            )}
            
            {profileData.communication_style && (
              <div>
                <label className="text-sm font-medium text-gray-600">Communication</label>
                <p className="text-gray-900 capitalize">{profileData.communication_style}</p>
              </div>
            )}
            
            {profileData.adaptability_creativity && (
              <div>
                <label className="text-sm font-medium text-gray-600">Adaptability</label>
                <p className="text-gray-900 capitalize">{profileData.adaptability_creativity.replace('_', ' ')}</p>
              </div>
            )}
            
            {profileData.personality_type && (
              <div>
                <label className="text-sm font-medium text-gray-600">Personality Type</label>
                <p className="text-gray-900">{profileData.personality_type}</p>
              </div>
            )}
          </div>
        </div>

        {/* Skills & Competencies */}
        <div className="bg-white rounded-lg shadow-sm border border-gray-200 p-6">
          <div className="flex items-center mb-4">
            <StarIcon className="w-6 h-6 text-indigo-600 mr-3" />
            <h3 className="text-lg font-semibold text-gray-900">Core Competencies</h3>
          </div>
          
          {Array.isArray(profileData.skills) && profileData.skills.length > 0 ? (
            <div className="flex flex-wrap gap-2">
              {profileData.skills.map((skill: string, idx: number) => (
                <span 
                  key={idx}
                  className="px-3 py-1 bg-indigo-100 text-indigo-800 rounded-full text-sm font-medium"
                >
                  {skill}
                </span>
              ))}
            </div>
          ) : (
            <div className="space-y-2">
              <span className="block px-3 py-1 bg-gray-100 text-gray-700 rounded-full text-sm">Project Management</span>
              <span className="block px-3 py-1 bg-gray-100 text-gray-700 rounded-full text-sm">Team Leadership</span>
              <span className="block px-3 py-1 bg-gray-100 text-gray-700 rounded-full text-sm">Strategic Planning</span>
            </div>
          )}
          
          {Array.isArray(profileData.certifications) && profileData.certifications.length > 0 && (
            <div className="mt-4 pt-4 border-t">
              <label className="text-sm font-medium text-gray-600 block mb-2">Certifications</label>
              <div className="flex flex-wrap gap-2">
                {profileData.certifications.map((cert: string, idx: number) => (
                  <span 
                    key={idx}
                    className="px-3 py-1 bg-green-100 text-green-800 rounded-full text-sm"
                  >
                    ✓ {cert}
                  </span>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>

      {/* Career Trajectory */}
      <div className="bg-gradient-to-r from-purple-50 to-indigo-50 rounded-lg p-6 mb-6">
        <div className="flex items-center mb-4">
          <RocketLaunchIcon className="w-6 h-6 text-purple-600 mr-3" />
          <h3 className="text-lg font-semibold text-gray-900">Career Trajectory</h3>
        </div>
        
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          {profileData.target_role && (
            <div className="bg-white rounded-lg p-4">
              <label className="text-xs font-medium text-gray-600 uppercase tracking-wider">Target Role</label>
              <p className="text-gray-900 font-medium mt-1">{profileData.target_role}</p>
            </div>
          )}
          
          {profileData.target_industry && (
            <div className="bg-white rounded-lg p-4">
              <label className="text-xs font-medium text-gray-600 uppercase tracking-wider">Target Industry</label>
              <p className="text-gray-900 mt-1">{profileData.target_industry}</p>
            </div>
          )}
          
          {profileData.target_company && (
            <div className="bg-white rounded-lg p-4">
              <label className="text-xs font-medium text-gray-600 uppercase tracking-wider">Target Company</label>
              <p className="text-gray-900 mt-1">{profileData.target_company}</p>
            </div>
          )}
        </div>
        
        {profileData.career_goal && (
          <div className="mt-4 bg-white rounded-lg p-4">
            <label className="text-xs font-medium text-gray-600 uppercase tracking-wider">Career Vision</label>
            <p className="text-gray-700 mt-2">{profileData.career_goal}</p>
          </div>
        )}
      </div>

      {/* Experience & Background */}
      <div className="bg-white rounded-lg shadow-sm border border-gray-200 p-6 mb-6">
        <div className="flex items-center mb-4">
          <ClipboardDocumentListIcon className="w-6 h-6 text-indigo-600 mr-3" />
          <h3 className="text-lg font-semibold text-gray-900">Professional Background</h3>
        </div>
        
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          <div className="space-y-4">
            {profileData.project_experience && (
              <div>
                <label className="text-sm font-medium text-gray-600">Project Experience</label>
                <p className="text-gray-700 mt-1">{profileData.project_experience}</p>
              </div>
            )}
            
            {profileData.achievements && (
              <div>
                <label className="text-sm font-medium text-gray-600">Key Achievements</label>
                <p className="text-gray-700 mt-1">{profileData.achievements}</p>
              </div>
            )}
          </div>
          
          <div className="space-y-4">
            {profileData.education && (
              <div>
                <label className="text-sm font-medium text-gray-600">Education</label>
                <p className="text-gray-900">{profileData.education}</p>
              </div>
            )}
            
            {profileData.languages && profileData.languages.length > 0 && (
              <div>
                <label className="text-sm font-medium text-gray-600">Languages</label>
                <div className="flex flex-wrap gap-2 mt-1">
                  {Array.isArray(profileData.languages) ? profileData.languages.map((lang: string, idx: number) => (
                    <span key={idx} className="text-gray-700">{lang}</span>
                  )) : <span className="text-gray-700">English</span>}
                </div>
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Additional Information */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        {profileData.location && (
          <div className="bg-white rounded-lg p-4 border border-gray-200">
            <label className="text-xs font-medium text-gray-600 uppercase tracking-wider">Location</label>
            <p className="text-gray-900 mt-1">{profileData.location}</p>
          </div>
        )}
        
        {profileData.work_preferences && (
          <div className="bg-white rounded-lg p-4 border border-gray-200">
            <label className="text-xs font-medium text-gray-600 uppercase tracking-wider">Work Preference</label>
            <p className="text-gray-900 mt-1 capitalize">{profileData.work_preferences}</p>
          </div>
        )}
        
        {profileData.target_company_type && (
          <div className="bg-white rounded-lg p-4 border border-gray-200">
            <label className="text-xs font-medium text-gray-600 uppercase tracking-wider">Company Type</label>
            <p className="text-gray-900 mt-1 capitalize">{profileData.target_company_type}</p>
          </div>
        )}
      </div>

      {/* Interests & Motivations */}
      {(profileData.interests_hobbies || profileData.motivation_drivers) && (
        <div className="bg-gradient-to-r from-green-50 to-blue-50 rounded-lg p-6 mt-6">
          <div className="flex items-center mb-4">
            <LightBulbIcon className="w-6 h-6 text-green-600 mr-3" />
            <h3 className="text-lg font-semibold text-gray-900">Personal Insights</h3>
          </div>
          
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {profileData.interests_hobbies && (
              <div>
                <label className="text-sm font-medium text-gray-600">Interests</label>
                <p className="text-gray-700 mt-1">
                  {Array.isArray(profileData.interests_hobbies) 
                    ? profileData.interests_hobbies.join(', ')
                    : profileData.interests_hobbies}
                </p>
              </div>
            )}
            
            {profileData.motivation_drivers && (
              <div>
                <label className="text-sm font-medium text-gray-600">Motivations</label>
                <p className="text-gray-700 mt-1">{profileData.motivation_drivers}</p>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
};

export default ManagerTemplate;