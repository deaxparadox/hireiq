// frontend/components/portfolio/templates/DynamicTemplate.tsx

import React from 'react';
import { PortfolioData } from '../PortfolioRenderer';

interface DynamicTemplateProps {
  portfolioData: PortfolioData;
  profileData: Record<string, any>;
  iconMap: Record<string, React.ComponentType<any>>;
}

const FIELD_CONFIG: Record<string, { label: string; type: string; category?: string }> = {
  // Professional Info
  current_role: { label: 'Current Position', type: 'text', category: 'professional' },
  current_company: { label: 'Company', type: 'text', category: 'professional' },
  years_experience: { label: 'Years of Experience', type: 'text', category: 'professional' },
  
  // Career Goals
  target_role: { label: 'Target Role', type: 'text', category: 'goals' },
  target_industry: { label: 'Target Industry', type: 'text', category: 'goals' },
  target_company: { label: 'Target Company', type: 'text', category: 'goals' },
  target_company_type: { label: 'Company Type', type: 'text', category: 'goals' },
  career_goal: { label: 'Career Vision', type: 'narrative', category: 'goals' },
  
  // Skills & Education
  skills: { label: 'Skills', type: 'badges', category: 'skills' },
  education: { label: 'Education', type: 'text', category: 'skills' },
  certifications: { label: 'Certifications', type: 'badges', category: 'skills' },
  languages: { label: 'Languages', type: 'badges', category: 'skills' },
  
  // Work Style
  work_preferences: { label: 'Work Preferences', type: 'text', category: 'style' },
  communication_style: { label: 'Communication Style', type: 'text', category: 'style' },
  teamwork_leadership: { label: 'Leadership Style', type: 'text', category: 'style' },
  adaptability_creativity: { label: 'Adaptability', type: 'text', category: 'style' },
  personality_type: { label: 'Personality Type', type: 'text', category: 'style' },
  
  // Experience
  project_experience: { label: 'Project Experience', type: 'narrative', category: 'experience' },
  achievements: { label: 'Achievements', type: 'narrative', category: 'experience' },
  
  // Additional
  location: { label: 'Location', type: 'text', category: 'additional' },
  interests_hobbies: { label: 'Interests', type: 'text', category: 'additional' },
  motivation_drivers: { label: 'Motivations', type: 'text', category: 'additional' },
  problem_solving_approach: { label: 'Problem Solving', type: 'text', category: 'additional' },
};

const DynamicTemplate: React.FC<DynamicTemplateProps> = ({
  portfolioData,
  profileData,
  iconMap
}) => {
  console.log('🔧 DynamicTemplate - Generating comprehensive view');
  
  // Group fields by category
  const groupedFields: Record<string, Array<{key: string, config: any}>> = {};
  
  Object.entries(profileData).forEach(([key, value]) => {
    if (value && FIELD_CONFIG[key]) {
      const config = FIELD_CONFIG[key];
      const category = config.category || 'other';
      if (!groupedFields[category]) {
        groupedFields[category] = [];
      }
      groupedFields[category].push({ key, config });
    }
  });

  // Render field value based on type
  const renderFieldValue = (fieldKey: string, value: any, config: any) => {
    if (!value) return null;

    switch (config.type) {
      case 'badges':
        const items = Array.isArray(value) ? value : [value];
        return (
          <div className="flex flex-wrap gap-2">
            {items.map((item: string, idx: number) => (
              <span key={idx} className="px-3 py-1 bg-indigo-100 text-indigo-800 rounded-full text-sm">
                {item}
              </span>
            ))}
          </div>
        );

      case 'narrative':
        return <p className="text-gray-700 whitespace-pre-wrap">{value}</p>;

      default:
        return <span className="text-gray-700">{value}</span>;
    }
  };

  const categoryTitles: Record<string, string> = {
    professional: 'Professional Experience',
    goals: 'Career Objectives',
    skills: 'Skills & Qualifications',
    style: 'Work Style & Personality',
    experience: 'Achievements & Projects',
    additional: 'Additional Information'
  };

  const categoryIcons: Record<string, string> = {
    professional: 'briefcase',
    goals: 'chart',
    skills: 'graduation',
    style: 'users',
    experience: 'star',
    additional: 'document'
  };

  return (
    <div className="dynamic-portfolio">
      {/* Professional Summary */}
      {portfolioData.professional_summary && (
        <div className="bg-gradient-to-r from-indigo-50 to-purple-50 rounded-lg p-6 mb-6">
          <h3 className="text-lg font-semibold text-gray-900 mb-3">Professional Summary</h3>
          <p className="text-gray-700 leading-relaxed">{portfolioData.professional_summary}</p>
        </div>
      )}

      {/* Render sections from portfolio data if available */}
      {portfolioData.sections && portfolioData.sections.length > 0 ? (
        portfolioData.sections.map((section, index) => {
          const IconComponent = section.icon ? iconMap[section.icon] : null;
          
          return (
            <div key={index} className="bg-white rounded-lg shadow-sm border border-gray-200 p-6 mb-6">
              <div className="flex items-center mb-4">
                {IconComponent && <IconComponent className="w-6 h-6 text-indigo-600 mr-3" />}
                <h3 className="text-lg font-semibold text-gray-900">{section.title}</h3>
              </div>
              
              {section.text && <p className="text-gray-600 mb-4">{section.text}</p>}
              
              <div className={section.layout === 'grid' ? 'grid grid-cols-1 md:grid-cols-2 gap-4' : 'space-y-4'}>
                {section.fields.map((fieldKey: string) => {
                  const value = profileData[fieldKey];
                  const config = FIELD_CONFIG[fieldKey];
                  if (!value) return null;
                  
                  return (
                    <div key={fieldKey}>
                      <label className="text-sm font-medium text-gray-600 block mb-1">
                        {config?.label || fieldKey}
                      </label>
                      {renderFieldValue(fieldKey, value, config || { type: 'text' })}
                    </div>
                  );
                })}
              </div>
            </div>
          );
        })
      ) : (
        // Fallback: Create sections from grouped fields
        Object.entries(groupedFields).map(([category, fields]) => {
          const IconComponent = categoryIcons[category] ? iconMap[categoryIcons[category]] : null;
          
          return (
            <div key={category} className="bg-white rounded-lg shadow-sm border border-gray-200 p-6 mb-6">
              <div className="flex items-center mb-4">
                {IconComponent && <IconComponent className="w-6 h-6 text-indigo-600 mr-3" />}
                <h3 className="text-lg font-semibold text-gray-900">
                  {categoryTitles[category] || category}
                </h3>
              </div>
              
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {fields.map(({ key, config }) => {
                  const value = profileData[key];
                  
                  return (
                    <div key={key} className={config.type === 'narrative' ? 'md:col-span-2' : ''}>
                      <label className="text-sm font-medium text-gray-600 block mb-1">
                        {config.label}
                      </label>
                      {renderFieldValue(key, value, config)}
                    </div>
                  );
                })}
              </div>
            </div>
          );
        })
      )}
    </div>
  );
};

export default DynamicTemplate;