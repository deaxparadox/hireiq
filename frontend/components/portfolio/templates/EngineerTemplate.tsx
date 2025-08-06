// frontend/components/portfolio/templates/EngineerTemplate.tsx

import React from 'react';
import { PortfolioData } from '../PortfolioRenderer';
import { 
  CodeBracketIcon, 
  CommandLineIcon,
  CpuChipIcon,
  ServerIcon 
} from '@heroicons/react/24/outline';

interface EngineerTemplateProps {
  portfolioData: PortfolioData;
  profileData: Record<string, any>;
  iconMap: Record<string, React.ComponentType<any>>;
}

const EngineerTemplate: React.FC<EngineerTemplateProps> = ({
  portfolioData,
  profileData
}) => {
  console.log('💻 Rendering EngineerTemplate');

  return (
    <div className="engineer-portfolio">
      {/* Hero Section with Summary */}
      <div className="bg-gradient-to-r from-blue-600 to-indigo-600 text-white rounded-lg p-8 mb-6">
        <div className="flex items-center mb-4">
          <CodeBracketIcon className="w-8 h-8 mr-3" />
          <h2 className="text-2xl font-bold">
            {profileData.current_role || 'Software Engineer'}
          </h2>
        </div>
        
        {profileData.current_company && (
          <p className="text-blue-100 mb-4">
            @ {profileData.current_company} • {profileData.years_experience || '0'} years experience
          </p>
        )}
        
        {portfolioData.professional_summary && (
          <p className="text-white leading-relaxed">
            {portfolioData.professional_summary}
          </p>
        )}
      </div>

      {/* Technical Skills Grid */}
      {(profileData.skills || profileData.certifications) && (
        <div className="bg-white rounded-lg shadow-sm border border-gray-200 p-6 mb-6">
          <div className="flex items-center mb-4">
            <CpuChipIcon className="w-6 h-6 text-indigo-600 mr-3" />
            <h3 className="text-lg font-semibold text-gray-900">
              Technical Stack
            </h3>
          </div>
          
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {profileData.skills && (
              <div>
                <h4 className="text-sm font-medium text-gray-600 mb-2">Skills</h4>
                <div className="flex flex-wrap gap-2">
                  {(Array.isArray(profileData.skills) ? profileData.skills : [profileData.skills])
                    .map((skill: string, idx: number) => (
                      <span 
                        key={idx}
                        className="px-3 py-1 bg-blue-100 text-blue-800 rounded-md text-sm font-medium"
                      >
                        {skill}
                      </span>
                    ))}
                </div>
              </div>
            )}
            
            {profileData.certifications && (
              <div>
                <h4 className="text-sm font-medium text-gray-600 mb-2">Certifications</h4>
                <div className="flex flex-wrap gap-2">
                  {(Array.isArray(profileData.certifications) ? profileData.certifications : [profileData.certifications])
                    .map((cert: string, idx: number) => (
                      <span 
                        key={idx}
                        className="px-3 py-1 bg-green-100 text-green-800 rounded-md text-sm font-medium"
                      >
                        ✓ {cert}
                      </span>
                    ))}
                </div>
              </div>
            )}
          </div>
        </div>
      )}

      {/* Projects & Experience */}
      {profileData.project_experience && (
        <div className="bg-white rounded-lg shadow-sm border border-gray-200 p-6 mb-6">
          <div className="flex items-center mb-4">
            <CommandLineIcon className="w-6 h-6 text-indigo-600 mr-3" />
            <h3 className="text-lg font-semibold text-gray-900">
              Project Experience
            </h3>
          </div>
          
          <div className="prose prose-sm max-w-none text-gray-700">
            {profileData.project_experience}
          </div>
          
          {profileData.portfolio_links && (
            <div className="mt-4 pt-4 border-t border-gray-200">
              <h4 className="text-sm font-medium text-gray-600 mb-2">Portfolio Links</h4>
              <div className="space-y-1">
                {(Array.isArray(profileData.portfolio_links) ? profileData.portfolio_links : [profileData.portfolio_links])
                  .map((link: string, idx: number) => (
                    <a 
                      key={idx}
                      href={link}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="text-indigo-600 hover:underline text-sm block"
                    >
                      🔗 {link}
                    </a>
                  ))}
              </div>
            </div>
          )}
        </div>
      )}

      {/* Career Goals */}
      {(profileData.career_goal || profileData.target_role) && (
        <div className="bg-gradient-to-r from-purple-50 to-indigo-50 rounded-lg p-6 mb-6">
          <div className="flex items-center mb-4">
            <ServerIcon className="w-6 h-6 text-purple-600 mr-3" />
            <h3 className="text-lg font-semibold text-gray-900">
              Career Objectives
            </h3>
          </div>
          
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {profileData.target_role && (
              <div>
                <label className="text-sm font-medium text-gray-600">Target Role</label>
                <p className="text-gray-900 font-medium">{profileData.target_role}</p>
              </div>
            )}
            
            {profileData.target_industry && (
              <div>
                <label className="text-sm font-medium text-gray-600">Target Industry</label>
                <p className="text-gray-900">{profileData.target_industry}</p>
              </div>
            )}
          </div>
          
          {profileData.career_goal && (
            <div className="mt-4">
              <label className="text-sm font-medium text-gray-600">Career Vision</label>
              <p className="text-gray-700 mt-1">{profileData.career_goal}</p>
            </div>
          )}
        </div>
      )}

      {/* Additional Info Grid */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        {profileData.education && (
          <div className="bg-white rounded-lg p-4 border border-gray-200">
            <label className="text-xs font-medium text-gray-600 uppercase tracking-wider">
              Education
            </label>
            <p className="text-gray-900 mt-1">{profileData.education}</p>
          </div>
        )}
        
        {profileData.location && (
          <div className="bg-white rounded-lg p-4 border border-gray-200">
            <label className="text-xs font-medium text-gray-600 uppercase tracking-wider">
              Location
            </label>
            <p className="text-gray-900 mt-1">{profileData.location}</p>
          </div>
        )}
        
        {profileData.work_preferences && (
          <div className="bg-white rounded-lg p-4 border border-gray-200">
            <label className="text-xs font-medium text-gray-600 uppercase tracking-wider">
              Work Style
            </label>
            <p className="text-gray-900 mt-1">{profileData.work_preferences}</p>
          </div>
        )}
      </div>
    </div>
  );
};

export default EngineerTemplate;