// frontend/components/portfolio/templates/EngineerTemplate.tsx

import React from 'react';
import { PortfolioData } from '../PortfolioRenderer';
import CircularProgress from '../../ui/CircularProgress';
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
    <div className="engineer-portfolio max-w-4xl mx-auto">
      {/* Clean Technical Header */}
      <div className="bg-white border-l-4 border-blue-600 p-8 mb-8">
        <div className="flex items-start justify-between">
          <div className="flex-1">
            <h1 className="text-3xl font-bold text-gray-900 mb-2">
              {profileData.current_role || 'Software Engineer'}
            </h1>
            {profileData.current_company && (
              <div className="flex items-center text-lg text-gray-600 mb-4">
                <CodeBracketIcon className="w-5 h-5 mr-2" />
                <span>{profileData.current_company}</span>
                {profileData.years_experience && (
                  <span className="ml-4 px-3 py-1 bg-blue-50 text-blue-700 rounded-full text-sm font-medium">
                    {profileData.years_experience} years experience
                  </span>
                )}
              </div>
            )}
            
            {portfolioData.professional_summary && (
              <p className="text-gray-700 text-lg leading-relaxed">
                {portfolioData.professional_summary}
              </p>
            )}
          </div>
        </div>
      </div>

      {/* Strategic Portfolio Sections */}
      {portfolioData.sections && portfolioData.sections.map((section, index) => {
        if (section.title === "Skill Fluidity Map" && section.data?.skill_matrix) {
          return (
            <div key={index} className="bg-white border border-gray-200 mb-8">
              <div className="border-l-4 border-emerald-500 p-6">
                <div className="flex items-center mb-4">
                  <div className="w-10 h-10 bg-emerald-100 rounded-lg flex items-center justify-center mr-4">
                    <span className="text-emerald-600 text-lg">🔄</span>
                  </div>
                  <div>
                    <h2 className="text-xl font-bold text-gray-900">Skill Fluidity Map</h2>
                    <p className="text-gray-600 text-sm">How my technical skills translate across contexts</p>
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
              <div className="border-l-4 border-blue-500 p-6">
                <div className="flex items-center mb-4">
                  <div className="w-10 h-10 bg-blue-100 rounded-lg flex items-center justify-center mr-4">
                    <span className="text-blue-600 text-lg">🎯</span>
                  </div>
                  <div>
                    <h2 className="text-xl font-bold text-gray-900">Industry Fit Matrix</h2>
                    <p className="text-gray-600 text-sm">Where my technical profile creates unique value</p>
                  </div>
                </div>
                
                <div className="mt-6 grid gap-4">
                  {section.data.industry_matrix.map((industry: any, idx: number) => (
                    <div key={idx} className="bg-gradient-to-r from-gray-50 to-blue-50 rounded-lg p-5 border border-gray-100">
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
              <div className="border-l-4 border-purple-500 p-6">
                <div className="flex items-center mb-4">
                  <div className="w-10 h-10 bg-purple-100 rounded-lg flex items-center justify-center mr-4">
                    <span className="text-purple-600 text-lg">🧠</span>
                  </div>
                  <div>
                    <h2 className="text-xl font-bold text-gray-900">Leadership DNA</h2>
                    <p className="text-gray-600 text-sm">Core leadership characteristics and technical capabilities</p>
                  </div>
                </div>
                
                <div className="mt-6 grid gap-6">
                  {section.data.personality && (
                    <div className="bg-purple-50 rounded-lg p-5 border border-purple-100">
                      <h3 className="text-sm font-bold text-purple-900 uppercase tracking-wide mb-2">Personality Profile</h3>
                      <p className="text-gray-800 font-medium text-lg">{section.data.personality}</p>
                    </div>
                  )}

                  {section.data.superpowers && section.data.superpowers.length > 0 && (
                    <div className="bg-gradient-to-r from-green-50 to-emerald-50 rounded-lg p-5 border border-green-100">
                      <h3 className="text-sm font-bold text-green-900 uppercase tracking-wide mb-4">Tech Leadership Superpowers</h3>
                      <div className="space-y-3">
                        {section.data.superpowers.map((power: string, idx: number) => (
                          <div key={idx} className="flex items-start">
                            <div className="w-2 h-2 bg-green-500 rounded-full mt-2 mr-3 flex-shrink-0"></div>
                            <p className="text-gray-700 leading-relaxed">{power}</p>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}

                  {section.data.growth_edge && section.data.growth_edge.length > 0 && (
                    <div className="bg-gradient-to-r from-amber-50 to-orange-50 rounded-lg p-5 border border-amber-100">
                      <h3 className="text-sm font-bold text-amber-900 uppercase tracking-wide mb-4">Growth Edge</h3>
                      <div className="space-y-3">
                        {section.data.growth_edge.map((edge: string, idx: number) => (
                          <div key={idx} className="flex items-start">
                            <div className="w-2 h-2 bg-amber-500 rounded-full mt-2 mr-3 flex-shrink-0"></div>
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
              <div className="border-l-4 border-indigo-500 p-6">
                <div className="flex items-center mb-4">
                  <div className="w-10 h-10 bg-indigo-100 rounded-lg flex items-center justify-center mr-4">
                    <span className="text-indigo-600 text-lg">💎</span>
                  </div>
                  <div>
                    <h2 className="text-xl font-bold text-gray-900">Hidden Assets</h2>
                    <p className="text-gray-600 text-sm">Unique tech differentiators that make me stand out</p>
                  </div>
                </div>
                
                <div className="mt-6 grid gap-4">
                  {section.data.hidden_assets.map((asset: any, idx: number) => (
                    <div key={idx} className="bg-gradient-to-r from-indigo-50 to-purple-50 rounded-lg p-5 border border-indigo-100">
                      <div className="flex items-start">
                        <div className="w-3 h-3 bg-indigo-500 rounded-full mt-1.5 mr-4 flex-shrink-0"></div>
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
              <div className="border-l-4 border-orange-500 p-6">
                <div className="flex items-center mb-4">
                  <div className="w-10 h-10 bg-orange-100 rounded-lg flex items-center justify-center mr-4">
                    <span className="text-orange-600 text-lg">🚀</span>
                  </div>
                  <div>
                    <h2 className="text-xl font-bold text-gray-900">Aspirational Path</h2>
                    <p className="text-gray-600 text-sm">Technical career progression roadmap</p>
                  </div>
                </div>
                
                {/* Career Path Visualization */}
                {section.data.career_path && (
                  <div className="mt-6 mb-8">
                    <div className="bg-gradient-to-br from-orange-50 to-red-50 rounded-lg p-6 border border-orange-100">
                      <h3 className="text-sm font-bold text-orange-900 uppercase tracking-wide mb-4">Career Progression</h3>
                      <div className="flex flex-col items-center space-y-4">
                        {section.data.career_path.split(' → ').map((role: string, idx: number, array: string[]) => (
                          <div key={idx} className="text-center">
                            <div className="bg-white rounded-lg px-6 py-4 border border-orange-200 shadow-sm">
                              <div className="font-bold text-gray-900 text-lg">{role.split(' (')[0]}</div>
                              {role.includes('(') && (
                                <div className="text-orange-600 text-sm font-medium mt-1">
                                  {role.match(/\(([^)]+)\)/)?.[1]}
                                </div>
                              )}
                            </div>
                            {idx < array.length - 1 && (
                              <div className="mt-3 mb-3">
                                <div className="w-0.5 h-6 bg-orange-300 mx-auto"></div>
                                <div className="text-orange-600 text-lg font-bold">↓</div>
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
                    <h3 className="text-sm font-bold text-gray-900 uppercase tracking-wide mb-4">Tech Accelerators</h3>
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

        return null;
      })}

      {/* Legacy sections - hide but keep for fallback */}
      <div style={{display: 'none'}}>
        {/* Technical Skills Grid */}
        {(profileData.skills || profileData.certifications) && (
          <div className="bg-white rounded-lg shadow-sm border border-gray-200 p-6 mb-6">
            <div className="flex items-center mb-4">
              <CpuChipIcon className="w-6 h-6 text-indigo-600 mr-3" />
              <h3 className="text-lg font-semibold text-gray-900">
                Technical Stack (Hidden)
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
                Project Experience (Hidden)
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
      </div>

    </div>
  );
};

export default EngineerTemplate;