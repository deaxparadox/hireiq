// frontend/components/portfolio/templates/DynamicTemplate.tsx

import React from 'react';
import { PortfolioData } from '../PortfolioRenderer';
import CircularProgress from '../../ui/CircularProgress';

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
  // Template render (gated logging in PortfolioRenderer)
  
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
              <span key={idx} className="px-3 py-1 bg-[var(--color-accent-light)] text-[var(--color-accent)] rounded-full text-sm">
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
    <div className="dynamic-portfolio max-w-4xl mx-auto">
      {/* Professional Summary */}
      {portfolioData.professional_summary && (
        <div className="bg-white border-l-4 border-[var(--color-accent)] p-8 mb-8">
          <div className="flex items-start justify-between">
            <div className="flex-1">
              <h1 className="text-3xl font-bold text-gray-900 mb-2">Professional Profile</h1>
              <p className="text-gray-700 text-lg leading-relaxed">{portfolioData.professional_summary}</p>
            </div>
          </div>
        </div>
      )}

      {/* Render strategic sections from portfolio data if available */}
      {portfolioData.sections && portfolioData.sections.length > 0 && (
        portfolioData.sections.map((section, index) => {
          // Handle strategic sections with data
          if (section.title === "Skill Fluidity Map" && section.data?.skill_matrix) {
            return (
              <div key={index} className="bg-white border border-gray-200 mb-8">
                <div className="border-l-4 border-[var(--color-accent)] p-6">
                  <div className="flex items-center mb-4">
                    <div className="w-10 h-10 bg-[var(--color-accent-light)] rounded-lg flex items-center justify-center mr-4">
                      <span className="text-[var(--color-accent)] text-lg">🔄</span>
                    </div>
                    <div>
                      <h2 className="text-xl font-bold text-gray-900">Skill Fluidity Map</h2>
                      <p className="text-gray-600 text-sm">How my skills translate across different contexts</p>
                    </div>
                  </div>
                  
                  <div className="mt-6">
                    {/* Table Headers */}
                    <div className="grid grid-cols-1 md:grid-cols-4 gap-6 mb-4 px-5">
                      <div className="text-xs font-bold text-gray-600 uppercase tracking-wider">Core Skill</div>
                      <div className="text-xs font-bold text-gray-600 uppercase tracking-wider">Proof & Impact</div>
                      <div className="text-xs font-bold text-gray-600 uppercase tracking-wider">→ Transferable Trait</div>
                      <div className="text-xs font-bold text-gray-600 uppercase tracking-wider">→ Applies To</div>
                    </div>
                    
                    {/* Skills Grid */}
                    <div className="grid gap-4">
                      {section.data.skill_matrix.map((skill: any, idx: number) => (
                        <div key={idx} className="bg-gray-50 rounded-lg p-5">
                          <div className="grid grid-cols-1 md:grid-cols-4 gap-6">
                            <div className="md:col-span-1">
                              <h4 className="font-bold text-gray-900 leading-relaxed">{skill.skill}</h4>
                            </div>
                            <div className="md:col-span-1">
                              <p className="text-gray-700 leading-relaxed">{skill.proof_impact || skill.impact}</p>
                            </div>
                            <div className="md:col-span-1">
                              <p className="text-gray-700 font-medium leading-relaxed">{skill.transferable_trait}</p>
                            </div>
                            <div className="md:col-span-1">
                              <p className="text-gray-700 leading-relaxed">{skill.applies_to}</p>
                            </div>
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                </div>
              </div>
            );
          }

          if (section.title === "Industry Fit Matrix" && section.data?.industry_matrix) {
            return (
              <div key={index} className="bg-white border border-gray-200 mb-8">
                <div className="border-l-4 border-[var(--color-accent)] p-6">
                  <div className="flex items-center mb-4">
                    <div className="w-10 h-10 bg-[var(--color-accent-light)] rounded-lg flex items-center justify-center mr-4">
                      <span className="text-[var(--color-accent)] text-lg">🎯</span>
                    </div>
                    <div>
                      <h2 className="text-xl font-bold text-gray-900">Industry Fit Matrix</h2>
                      <p className="text-gray-600 text-sm">Where my profile creates unique value</p>
                    </div>
                  </div>
                  
                  <div className="mt-6 grid gap-4">
                    {section.data.industry_matrix.map((industry: any, idx: number) => (
                      <div key={idx} className="bg-gradient-to-r from-gray-50 to-[var(--color-accent-subtle)] rounded-lg p-5 border border-gray-100">
                        <div className="flex items-start justify-between mb-3">
                          <h3 className="text-lg font-bold text-gray-900">{industry.industry}</h3>
                          <div className="flex items-center space-x-3">
                            <CircularProgress
                              percentage={(industry.stars / 5) * 100}
                              size={50}
                              strokeWidth={4}
                              showPercentage={true}
                            />
                            <span className="text-sm font-medium text-gray-600">
                              {industry.stars}/5 fit
                            </span>
                          </div>
                        </div>
                        <p className="text-gray-700 leading-relaxed">{industry.value_prop}</p>
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            );
          }

          if (section.title === "Leadership DNA" && section.data) {
            return (
              <div key={index} className="bg-white border border-gray-200 mb-8">
                <div className="border-l-4 border-[var(--color-accent)] p-6">
                  <div className="flex items-center mb-4">
                    <div className="w-10 h-10 bg-[var(--color-accent-light)] rounded-lg flex items-center justify-center mr-4">
                      <span className="text-[var(--color-accent)] text-lg">🧠</span>
                    </div>
                    <div>
                      <h2 className="text-xl font-bold text-gray-900">Leadership DNA</h2>
                      <p className="text-gray-600 text-sm">Core leadership characteristics and capabilities</p>
                    </div>
                  </div>
                  
                  <div className="mt-6 grid gap-6">
                    {section.data.personality && (
                      <div className="bg-[var(--color-accent-subtle)] rounded-lg p-5 border border-[var(--color-accent-light)]">
                        <h3 className="text-sm font-bold text-[var(--color-accent)] uppercase tracking-wide mb-2">Personality Profile</h3>
                        <p className="text-gray-800 font-medium text-lg">{section.data.personality}</p>
                      </div>
                    )}

                    {section.data.superpowers && section.data.superpowers.length > 0 && (
                      <div className="bg-gradient-to-r from-[var(--color-accent-subtle)] to-[var(--color-accent-subtle)] rounded-lg p-5 border border-[var(--color-accent-light)]">
                        <h3 className="text-sm font-bold text-[var(--color-accent)] uppercase tracking-wide mb-4">Leadership Superpowers</h3>
                        <div className="space-y-3">
                          {section.data.superpowers.map((power: string, idx: number) => (
                            <div key={idx} className="flex items-start">
                              <div className="w-2 h-2 bg-[var(--color-accent)] rounded-full mt-2 mr-3 flex-shrink-0"></div>
                              <p className="text-gray-700 leading-relaxed">{power}</p>
                            </div>
                          ))}
                        </div>
                      </div>
                    )}

                    {section.data.growth_edge && section.data.growth_edge.length > 0 && (
                      <div className="bg-gradient-to-r from-[var(--color-accent-subtle)] to-[var(--color-accent-subtle)] rounded-lg p-5 border border-[var(--color-accent-light)]">
                        <h3 className="text-sm font-bold text-[var(--color-accent)] uppercase tracking-wide mb-4">Growth Edge</h3>
                        <div className="space-y-3">
                          {section.data.growth_edge.map((edge: string, idx: number) => (
                            <div key={idx} className="flex items-start">
                              <div className="w-2 h-2 bg-[var(--color-accent)] rounded-full mt-2 mr-3 flex-shrink-0"></div>
                              <p className="text-gray-700 leading-relaxed">{edge}</p>
                            </div>
                          ))}
                        </div>
                      </div>
                    )}
                  </div>
                </div>
              </div>
            );
          }

          if (section.title === "Hidden Assets" && section.data?.hidden_assets) {
            return (
              <div key={index} className="bg-white border border-gray-200 mb-8">
                <div className="border-l-4 border-[var(--color-accent)] p-6">
                  <div className="flex items-center mb-4">
                    <div className="w-10 h-10 bg-[var(--color-accent-light)] rounded-lg flex items-center justify-center mr-4">
                      <span className="text-[var(--color-accent)] text-lg">💎</span>
                    </div>
                    <div>
                      <h2 className="text-xl font-bold text-gray-900">Hidden Assets</h2>
                      <p className="text-gray-600 text-sm">Underrated strengths that make me stand out</p>
                    </div>
                  </div>
                  
                  <div className="mt-6 grid gap-4">
                    {section.data.hidden_assets.map((asset: any, idx: number) => (
                      <div key={idx} className="bg-gradient-to-r from-[var(--color-accent-subtle)] to-[var(--color-accent-subtle)] rounded-lg p-5 border border-[var(--color-accent-light)]">
                        <div className="flex items-start">
                          <div className="w-3 h-3 bg-[var(--color-accent)] rounded-full mt-1.5 mr-4 flex-shrink-0"></div>
                          <div className="flex-1">
                            <h4 className="font-bold text-gray-900 mb-2">{asset.asset}</h4>
                            <p className="text-gray-700 leading-relaxed">{asset.value}</p>
                          </div>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            );
          }

          if (section.title === "Aspirational Path" && section.data) {
            return (
              <div key={index} className="bg-white border border-gray-200 mb-8">
                <div className="border-l-4 border-[var(--color-accent)] p-6">
                  <div className="flex items-center mb-4">
                    <div className="w-10 h-10 bg-[var(--color-accent-light)] rounded-lg flex items-center justify-center mr-4">
                      <span className="text-[var(--color-accent)] text-lg">🚀</span>
                    </div>
                    <div>
                      <h2 className="text-xl font-bold text-gray-900">Aspirational Path</h2>
                      <p className="text-gray-600 text-sm">Strategic career progression pathway</p>
                    </div>
                  </div>
                  
                  {/* Career Path Visualization */}
                  {section.data.career_path && (
                    <div className="mt-6 mb-8">
                      <div className="bg-gradient-to-br from-[var(--color-accent-subtle)] to-[var(--color-accent-subtle)] rounded-lg p-6 border border-[var(--color-accent-light)]">
                        <h3 className="text-sm font-bold text-[var(--color-accent)] uppercase tracking-wide mb-4">Career Progression</h3>
                        <div className="flex flex-col items-center space-y-4">
                          {section.data.career_path.split(' → ').map((role: string, idx: number, array: string[]) => (
                            <div key={idx} className="text-center">
                              <div className="bg-white rounded-lg px-6 py-4 border border-[var(--color-accent-light)] shadow-sm">
                                <div className="font-bold text-gray-900 text-lg">{role.split(' (')[0]}</div>
                                {role.includes('(') && (
                                  <div className="text-[var(--color-accent)] text-sm font-medium mt-1">
                                    {role.match(/\(([^)]+)\)/)?.[1]}
                                  </div>
                                )}
                              </div>
                              {idx < array.length - 1 && (
                                <div className="mt-3 mb-3">
                                  <div className="w-0.5 h-6 bg-[var(--color-accent-light)] mx-auto"></div>
                                  <div className="text-[var(--color-accent)] text-lg font-bold">↓</div>
                                </div>
                              )}
                            </div>
                          ))}
                        </div>
                      </div>
                    </div>
                  )}

                  {/* Accelerators */}
                  {section.data.accelerators && section.data.accelerators.length > 0 && (
                    <div>
                      <h3 className="text-sm font-bold text-gray-900 uppercase tracking-wide mb-4">Accelerators to Close the Gap</h3>
                      <div className="grid gap-3">
                        {section.data.accelerators.map((accelerator: any, idx: number) => (
                          <div key={idx} className="bg-gray-50 rounded-lg p-4 border border-gray-100">
                            <div className="flex items-start">
                              <span className="text-2xl mr-4 flex-shrink-0">{accelerator.status}</span>
                              <div className="flex-1">
                                <p className="font-medium text-gray-900 leading-relaxed">{accelerator.action}</p>
                                {accelerator.note && (
                                  <p className="text-gray-600 text-sm mt-2 italic">({accelerator.note})</p>
                                )}
                              </div>
                            </div>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}
                </div>
              </div>
            );
          }

          // Fallback to legacy section rendering if not a strategic section
          const IconComponent = section.icon ? iconMap[section.icon] : null;

          return (
            <div key={index} className="bg-white rounded-lg shadow-sm border border-gray-200 p-6 mb-6">
              <div className="flex items-center mb-4">
                {IconComponent && <IconComponent className="w-6 h-6 text-[var(--color-accent)] mr-3" />}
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
      )}

      {/* Empty State Placeholders for Missing Sections */}
      {(() => {
        const sectionTitles = portfolioData.sections?.map(s => s.title) || [];
        const hasSkillMap = sectionTitles.includes("Skill Fluidity Map") &&
          portfolioData.sections?.find(s => s.title === "Skill Fluidity Map")?.data?.skill_matrix;
        const hasIndustryMatrix = sectionTitles.includes("Industry Fit Matrix") &&
          portfolioData.sections?.find(s => s.title === "Industry Fit Matrix")?.data?.industry_matrix;
        const hasAspirations = sectionTitles.includes("Aspirational Path") &&
          portfolioData.sections?.find(s => s.title === "Aspirational Path")?.data;

        return (
          <>
            {/* Skill Fluidity Map Placeholder */}
            {!hasSkillMap && (
              <div className="bg-white border border-gray-200 mb-8 opacity-60">
                <div className="border-l-4 border-[var(--color-accent-light)] p-6">
                  <div className="flex items-center mb-4">
                    <div className="w-10 h-10 bg-[var(--color-accent-subtle)] rounded-lg flex items-center justify-center mr-4">
                      <span className="text-[var(--color-accent-light)] text-lg">🔄</span>
                    </div>
                    <div>
                      <h2 className="text-xl font-bold text-gray-400">Skill Fluidity Map</h2>
                      <p className="text-gray-400 text-sm">How your skills translate across different contexts</p>
                    </div>
                  </div>
                  <div className="bg-[var(--color-accent-subtle)] border border-[var(--color-accent-light)] rounded-lg p-4 mt-4">
                    <p className="text-[var(--color-accent)] text-sm">
                      <span className="font-semibold">Complete your profile to unlock:</span> Add your <span className="font-medium">skills</span>, <span className="font-medium">current role</span>, and <span className="font-medium">project experience</span> in the Essential Info and Extended Info tabs.
                    </p>
                  </div>
                </div>
              </div>
            )}

            {/* Industry Fit Matrix Placeholder */}
            {!hasIndustryMatrix && (
              <div className="bg-white border border-gray-200 mb-8 opacity-60">
                <div className="border-l-4 border-[var(--color-accent-light)] p-6">
                  <div className="flex items-center mb-4">
                    <div className="w-10 h-10 bg-[var(--color-accent-subtle)] rounded-lg flex items-center justify-center mr-4">
                      <span className="text-[var(--color-accent-light)] text-lg">🎯</span>
                    </div>
                    <div>
                      <h2 className="text-xl font-bold text-gray-400">Industry Fit Matrix</h2>
                      <p className="text-gray-400 text-sm">Where your profile creates unique value</p>
                    </div>
                  </div>
                  <div className="bg-[var(--color-accent-subtle)] border border-[var(--color-accent-light)] rounded-lg p-4 mt-4">
                    <p className="text-[var(--color-accent)] text-sm">
                      <span className="font-semibold">Complete your profile to unlock:</span> Add your <span className="font-medium">target industry</span>, <span className="font-medium">target role</span>, and <span className="font-medium">years of experience</span> in the Essential Info tab.
                    </p>
                  </div>
                </div>
              </div>
            )}

            {/* Aspirational Path Placeholder */}
            {!hasAspirations && (
              <div className="bg-white border border-gray-200 mb-8 opacity-60">
                <div className="border-l-4 border-[var(--color-accent-light)] p-6">
                  <div className="flex items-center mb-4">
                    <div className="w-10 h-10 bg-[var(--color-accent-subtle)] rounded-lg flex items-center justify-center mr-4">
                      <span className="text-[var(--color-accent-light)] text-lg">🚀</span>
                    </div>
                    <div>
                      <h2 className="text-xl font-bold text-gray-400">Aspirational Path</h2>
                      <p className="text-gray-400 text-sm">Strategic career progression pathway</p>
                    </div>
                  </div>
                  <div className="bg-[var(--color-accent-subtle)] border border-[var(--color-accent-light)] rounded-lg p-4 mt-4">
                    <p className="text-[var(--color-accent)] text-sm">
                      <span className="font-semibold">Complete your profile to unlock:</span> Add your <span className="font-medium">career goal</span>, <span className="font-medium">target role</span>, and <span className="font-medium">current role</span> in the Essential Info tab.
                    </p>
                  </div>
                </div>
              </div>
            )}
          </>
        );
      })()}
    </div>
  );
};

export default DynamicTemplate;