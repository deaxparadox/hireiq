// frontend/components/companies/CompaniesPanel.tsx

import React, { useState } from 'react';
import { X, Star, ExternalLink, MapPin, Building, Users, ChevronRight, Sparkles, History, ChevronDown, RotateCcw } from 'lucide-react';
import { useAuth } from '../../hooks/useAuth';

interface Company {
  id?: string;
  name: string;
  industry: string;
  location?: string;
  company_type?: string;
  size?: string;
  description?: string;
  website?: string;
  employee_count?: string;
  founded?: number;
  match_reasons?: string[];
  relevance_score?: number;
  source?: string;
  // 8-Category Company Display System
  // Application Experience
  response_quality_score?: number;
  application_ease_score?: number;
  candidate_respect_score?: number;
  response_time_score?: number;
  // Interview Experience  
  fair_treatment_score?: number;
  communication_score?: number;
  // Work Life Balance
  flexibility?: string;  // 'high' | 'medium' | 'low'
  // Working Language
  working_language?: string[] | string; // ['English', 'Dutch'] or 'English'
  // Compensation & Benefits (JSONB fields)
  salary_ranges?: any;
  employee_benefits?: any;
  perks?: string[];
  // Job Stability
  financial_health_score?: number;
  funding_status?: any;
  recent_layoffs?: any;
  // Career Growth
  career_growth?: string;
  learning_development?: string;
  // Company Reputation
  review_scores?: any;
  overall_application_score?: number;
  _score_confidence?: 'actual' | 'estimated';
  // New World-Class Display Metrics
  display_metrics?: {
    overall_score: {
      score: number;
      grade: string;
      label: string;
      indicator: string;
      display: string;
      confidence?: string;
    };
    application_experience: {
      score: number;
      indicator: string;
      display: string;
      confidence?: string;
    };
    interview_experience: {
      score: number;
      stars: string;
      display: string;
      confidence?: string;
    };
    compensation: {
      range: string;
      indicator: string;
      level: string;
      confidence?: string;
    };
    benefits: {
      highlights: string[];
      count: number;
      confidence?: string;
    };
    job_stability: {
      status: string;
      indicator: string;
      confidence: string;
      score?: number;
    };
    career_growth: {
      score: number;
      stars: string;
      description: string;
      confidence?: string;
    };
    work_life_balance: {
      level: string;
      indicator: string;
      confidence?: string;
    };
    working_language: {
      languages: string[];
      confidence?: string;
    };
    company_reputation: {
      score: number;
      stars: string;
      display: string;
      platform_count?: number;
      confidence?: string;
    };
  };
}

interface PanelData {
  action: string;
  companies: Company[];
  isNewSearch: boolean;
  newCompaniesCount?: number;
  previousCompaniesCount?: number;
  totalShown: number;
  searchQuery?: string;
  restoredAt?: Date;
  searchContext?: {
    intent: string;
    continuation: boolean;
    hasNewResults?: boolean;
    source?: string;
    query?: string;
    filters?: any;
  };
}

interface CompaniesPanelProps {
  isOpen: boolean;
  onClose: () => void;
  panelData: PanelData | null;
  chatId?: string;
}

// 8-Category Company Display Configuration
const CATEGORY_CONFIG = {
  application_experience: {
    title: '📝 Application Experience',
    fields: {
      response_quality_score: 'Response quality',
      application_ease_score: 'Process ease', 
      candidate_respect_score: 'Candidate respect',
      response_time_score: 'Response time'
    }
  },
  interview_experience: {
    title: '🎯 Interview Experience', 
    fields: {
      fair_treatment_score: 'Fair treatment',
      communication_score: 'Communication'
    }
  },
  compensation_benefits: {
    title: '💰 Compensation & Benefits',
    fields: {} // Handle separately as JSONB
  },
  job_stability: {
    title: '🏢 Job Stability',
    fields: {
      financial_health_score: 'Financial health'
    }
  },
  career_growth: {
    title: '📈 Career Growth', 
    fields: {} // Handle separately as text
  },
  company_reputation: {
    title: '⭐ Company Reputation',
    fields: {} // Handle separately as JSONB
  },
  work_life_balance: {
    title: '⚖️ Work-Life Balance',
    fields: {} // Handle separately as categorical
  },
  working_language: {
    title: '🗣️ Working Language',
    fields: {} // Handle separately as array/text
  }
};

// ScoreBar component
interface ScoreBarProps {
  label: string;
  score: number;
  maxScore?: number;
}

function ScoreBar({ label, score, maxScore = 5 }: ScoreBarProps) {
  const percentage = (score / maxScore) * 100;
  const colorClass = score >= 4.0 ? 'bg-green-500' : 
                     score >= 3.0 ? 'bg-yellow-500' : 'bg-red-500';
  
  return (
    <div className="flex items-center justify-between text-xs">
      <span className="text-gray-600 w-32 text-left">{label}:</span>
      <div className="flex items-center gap-2 flex-1">
        <div className="bg-gray-200 rounded-full h-2 flex-1 overflow-hidden">
          <div 
            className={`h-full rounded-full transition-all duration-300 ${colorClass}`}
            style={{ width: `${percentage}%` }}
          />
        </div>
        <span className="text-gray-700 font-medium w-8 text-right">{score.toFixed(1)}</span>
      </div>
    </div>
  );
}

// Clean category display components following existing patterns
function FlexibilityBadge({ flexibility }: { flexibility: string }) {
  const isHigh = flexibility === 'high';
  const isMedium = flexibility === 'medium';
  const badgeClass = isHigh 
    ? 'bg-green-100 text-green-700' 
    : isMedium 
    ? 'bg-yellow-100 text-yellow-700' 
    : 'bg-red-100 text-red-700';

  return (
    <span className={`px-2 py-1 rounded text-xs font-medium capitalize ${badgeClass}`}>
      {flexibility}
    </span>
  );
}

function LanguageTags({ workingLanguage }: { workingLanguage: string[] | string }) {
  const languages = Array.isArray(workingLanguage) ? workingLanguage : [workingLanguage];
  
  return (
    <div className="flex flex-wrap gap-1">
      {languages.map((lang, idx) => (
        <span key={idx} className="px-2 py-1 bg-blue-100 text-blue-700 rounded text-xs">
          {lang}
        </span>
      ))}
    </div>
  );
}

function SalaryInfo({ salaryRanges }: { salaryRanges: any }) {
  if (!salaryRanges || typeof salaryRanges !== 'object') return null;
  
  const roles = Object.keys(salaryRanges).slice(0, 2);
  
  return (
    <div className="space-y-1">
      {roles.map(role => {
        const range = salaryRanges[role];
        return (
          <div key={role} className="flex justify-between text-xs">
            <span className="text-gray-600 truncate">{role}:</span>
            <span className="text-gray-700 font-medium ml-2">
              {range.currency} {range.min?.toLocaleString()}-{range.max?.toLocaleString()}
            </span>
          </div>
        );
      })}
    </div>
  );
}

function ReviewInfo({ reviewScores }: { reviewScores: any }) {
  if (!reviewScores || typeof reviewScores !== 'object') return null;
  
  return (
    <div className="space-y-1">
      {Object.entries(reviewScores).slice(0, 3).map(([platform, score]) => (
        <div key={platform} className="flex justify-between text-xs">
          <span className="text-gray-600 capitalize">{platform}:</span>
          <span className="text-gray-700 font-medium">{score}/5</span>
        </div>
      ))}
    </div>
  );
}

// New Cohesive Display Components
function ScoreDisplay({ score, label, indicator }: { score: number; label?: string; indicator: string }) {
  const percentage = (score / 5) * 100;
  const colorClass = {
    'green': 'bg-green-500',
    'blue': 'bg-blue-500', 
    'yellow': 'bg-yellow-500',
    'red': 'bg-red-500',
    'gray': 'bg-gray-400'
  }[indicator] || 'bg-gray-400';
  
  return (
    <div className="flex items-center gap-3 min-w-0 flex-1">
      <div className="flex-1 bg-gray-200 rounded-full h-2 overflow-hidden">
        <div 
          className={`h-full rounded-full transition-all duration-300 ${colorClass}`}
          style={{ width: `${percentage}%` }}
        />
      </div>
      <div className="flex items-center gap-1 min-w-0">
        <span className="text-sm font-medium text-gray-900 whitespace-nowrap">
          {label || `${score.toFixed(1)}/5`}
        </span>
        <div className={`w-2 h-2 rounded-full flex-shrink-0 ${colorClass}`} />
      </div>
    </div>
  );
}

function ColorIndicator({ indicator }: { indicator: string }) {
  const colorClass = {
    'green': 'bg-green-500',
    'blue': 'bg-blue-500', 
    'yellow': 'bg-yellow-500',
    'red': 'bg-red-500',
    'gray': 'bg-gray-400'
  }[indicator] || 'bg-gray-400';
  
  return <div className={`w-2 h-2 rounded-full ${colorClass}`} />;
}

function StatusBadge({ status, indicator }: { status: string; indicator: string }) {
  const colorClasses = {
    'green': 'bg-green-100 text-green-700 border-green-200',
    'blue': 'bg-blue-100 text-blue-700 border-blue-200',
    'yellow': 'bg-yellow-100 text-yellow-700 border-yellow-200', 
    'red': 'bg-red-100 text-red-700 border-red-200',
    'gray': 'bg-gray-100 text-gray-700 border-gray-200'
  }[indicator] || 'bg-gray-100 text-gray-700 border-gray-200';
  
  return (
    <span className={`px-2 py-1 rounded text-xs font-medium border ${colorClasses}`}>
      {status}
    </span>
  );
}

function BenefitTags({ benefits }: { benefits: string[] }) {
  return (
    <div className="flex flex-wrap gap-1">
      {benefits.slice(0, 3).map((benefit, idx) => (
        <span key={idx} className="px-2 py-1 bg-green-100 text-green-700 rounded text-xs">
          {benefit}
        </span>
      ))}
      {benefits.length > 3 && (
        <span className="px-2 py-1 bg-gray-100 text-gray-600 rounded text-xs">
          +{benefits.length - 3} more
        </span>
      )}
    </div>
  );
}

function CompensationDisplay({ range, indicator }: { range: string; indicator: string }) {
  return (
    <div className="flex items-center gap-2">
      <span className="font-medium text-gray-900">{range}</span>
      <ColorIndicator indicator={indicator} />
    </div>
  );
}

export default function CompaniesPanel({ 
  isOpen, 
  onClose, 
  panelData,
  chatId
}: CompaniesPanelProps) {
  const [savedCompanies, setSavedCompanies] = useState<Set<string>>(new Set());
  const [expandedCompany, setExpandedCompany] = useState<string | null>(null);
  const [expandedScores, setExpandedScores] = useState<Set<string>>(new Set());
  const [savingCompanies, setSavingCompanies] = useState<Set<string>>(new Set());
  const { session } = useAuth();

  const toggleSave = async (company: Company) => {
    const companyName = company.name;
    const isSaved = savedCompanies.has(companyName);
    
    // If unsaving, call the delete API
    if (isSaved) {
      if (!session?.access_token) {
        alert('Please log in to manage saved companies');
        return;
      }
      
      if (!chatId) {
        alert('Chat session not available. Please start a new conversation.');
        return;
      }
      
      setSavingCompanies(prev => new Set(prev).add(companyName));
      
      try {
        console.log('🗑️ FRONTEND DEBUG: Unsaving company details:');
        console.log('  Company name:', company.name);
        console.log('  Company source:', company.source);
        console.log('  Company id field:', company.id);
        console.log('  Chat ID:', chatId);
        
        const deleteData = {
          company_name: company.name,
          chat_id: chatId,
          source: company.source || 'llm_generated',
          company_id: company.source === 'database' ? company.id : null
        };
        
        console.log('🗑️ FRONTEND DEBUG: Delete data:', deleteData);
        
        const response = await fetch('http://localhost:8000/api/companies/saved/remove', {
          method: 'DELETE',
          headers: {
            'Content-Type': 'application/json',
            'Authorization': `Bearer ${session.access_token}`
          },
          body: JSON.stringify(deleteData)
        });
        
        if (response.ok) {
          const result = await response.json();
          console.log('✅ Company unsaved successfully:', result);
          
          // Update UI - remove from saved companies
          setSavedCompanies(prev => {
            const newSet = new Set(prev);
            newSet.delete(companyName);
            return newSet;
          });
          
          console.log(`🎉 ${result.message}`);
        } else {
          const error = await response.json();
          console.error('❌ Failed to unsave company:', error);
          alert(`Failed to unsave company: ${error.detail || 'Unknown error'}`);
        }
      } catch (error) {
        console.error('❌ Error unsaving company:', error);
        alert('Failed to unsave company. Please try again.');
      } finally {
        setSavingCompanies(prev => {
          const newSet = new Set(prev);
          newSet.delete(companyName);
          return newSet;
        });
      }
      return;
    }
    
    // For saving, call the backend API
    if (!session?.access_token) {
      alert('Please log in to save companies');
      return;
    }
    
    if (!chatId) {
      alert('Chat session not available. Please start a new conversation.');
      return;
    }
    
    setSavingCompanies(prev => new Set(prev).add(companyName));
    
    try {
      // DEBUGGING: Log company source and ID details
      console.log('🔍 FRONTEND DEBUG: Company save details:');
      console.log('  Company name:', company.name);
      console.log('  Company source:', company.source);
      console.log('  Company id field:', company.id);
      console.log('  Company id type:', typeof company.id);
      console.log('  Is LLM generated?', company.source === 'llm_generated');
      console.log('  Is Database?', company.source === 'database');
      console.log('  All company keys:', Object.keys(company));
      
      const saveData = {
        company_data: {
          id: company.id,
          name: company.name,
          industry: company.industry,
          location: company.location,
          company_type: company.company_type,
          size: company.size,
          description: company.description,
          website: company.website,
          employee_count: company.employee_count,
          founded: company.founded,
          match_reasons: company.match_reasons,
          relevance_score: company.relevance_score,
          source: company.source
        },
        chat_id: chatId,
        search_context: {
          query: panelData?.searchContext?.query || 'Unknown',
          intent: panelData?.searchContext?.intent || 'search_companies',
          filters: panelData?.searchContext?.filters || {}
        },
        status: 'interested',
        source: company.source === 'llm_generated' ? 'llm' : 'db',
        company_id: company.source === 'llm_generated' ? null : company.id
      };
      
      console.log('💾 FRONTEND DEBUG: Final save data:', saveData);
      console.log('💾 FRONTEND DEBUG: Calculated source:', saveData.source);
      console.log('💾 FRONTEND DEBUG: Calculated company_id:', saveData.company_id);
      
      const response = await fetch('http://localhost:8000/api/companies/save', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${session.access_token}`
        },
        body: JSON.stringify(saveData)
      });
      
      if (response.ok) {
        const result = await response.json();
        console.log('✅ Company saved successfully:', result);
        
        // Update UI
        setSavedCompanies(prev => new Set(prev).add(companyName));
        
        // Show success message
        // You could add a toast notification here
        console.log(`🎉 ${result.message}`);
      } else {
        const error = await response.json();
        console.error('❌ Failed to save company:', error);
        alert(`Failed to save company: ${error.detail || 'Unknown error'}`);
      }
    } catch (error) {
      console.error('❌ Error saving company:', error);
      alert('Failed to save company. Please try again.');
    } finally {
      setSavingCompanies(prev => {
        const newSet = new Set(prev);
        newSet.delete(companyName);
        return newSet;
      });
    }
  };

  const toggleExpand = (companyName: string) => {
    setExpandedCompany(prev => prev === companyName ? null : companyName);
  };

  const toggleScoreExpansion = (companyName: string) => {
    setExpandedScores(prev => {
      const newSet = new Set(prev);
      if (newSet.has(companyName)) {
        newSet.delete(companyName);
      } else {
        newSet.add(companyName);
      }
      return newSet;
    });
  };

  if (!panelData) return null;

  const companies = panelData.companies || [];
  const newCompaniesCount = panelData.newCompaniesCount || 0;
  const previousCompaniesCount = panelData.previousCompaniesCount || 0;
  const isContinuation = panelData.searchContext?.continuation || false;
  const source = panelData.searchContext?.source || 'unknown';

  // Render a single company card
  const renderCompanyCard = (company: Company, index: number, isNew: boolean = true, section: string = 'main') => {
    const isExpanded = expandedCompany === company.name;
    const isSaved = savedCompanies.has(company.name);
    
    // Create a unique key that includes section to avoid duplicates
    const uniqueKey = `${section}-${company.id || company.name}-${index}`;
    
    return (
      <div
        key={uniqueKey}
        className={`
          bg-white rounded-lg border transition-all duration-200
          ${isSaved ? 'border-blue-300 shadow-md' : 'border-gray-200 hover:border-gray-300 hover:shadow-sm'}
          ${isNew && isContinuation ? 'ring-1 ring-green-200' : ''}
        `}
      >
        <div className="p-4">
          <div className="flex items-start justify-between mb-2">
            <div className="flex-1">
              <h3 className="font-semibold text-gray-900 text-lg flex items-center gap-2 flex-wrap">
                {company.name}
                {isSaved && <span className="text-xs bg-blue-100 text-blue-700 px-2 py-1 rounded">Saved</span>}
                {isNew && isContinuation && <span className="text-xs bg-green-100 text-green-700 px-2 py-1 rounded">New</span>}
                {company.source === 'llm_generated' && (
                  <span className="text-xs bg-purple-100 text-purple-700 px-2 py-1 rounded">AI Generated</span>
                )}
              </h3>
              <p className="text-sm text-gray-600 mt-1">{company.industry}</p>
            </div>
            <button
              onClick={() => toggleSave(company)}
              disabled={savingCompanies.has(company.name)}
              className={`
                p-2 rounded-lg transition-all duration-200 relative
                ${isSaved 
                  ? 'bg-blue-100 text-blue-600 hover:bg-blue-200' 
                  : 'bg-gray-100 text-gray-400 hover:text-gray-600 hover:bg-gray-200'
                }
                ${savingCompanies.has(company.name) ? 'opacity-50 cursor-wait' : ''}
              `}
              aria-label={isSaved ? 'Unsave company' : 'Save company'}
            >
              {savingCompanies.has(company.name) ? (
                <div className="w-4 h-4 border-2 border-current border-t-transparent rounded-full animate-spin" />
              ) : (
                <Star 
                  className="w-4 h-4" 
                  fill={isSaved ? 'currentColor' : 'none'}
                />
              )}
            </button>
          </div>

          <div className="text-sm text-gray-500 mt-0.5">
            {[
              company.location,
              company.company_type,
              company.size || company.employee_count
            ].filter(Boolean).join(' | ')}
          </div>

          {company.match_reasons && company.match_reasons.length > 0 && (
            <div className="mt-3 p-2 bg-blue-50 rounded-lg">
              <p className="text-xs text-blue-700 font-medium">Why this match:</p>
              <p className="text-xs text-blue-600 mt-1">{company.match_reasons[0]}</p>
            </div>
          )}

          {/* Improved Company Overview - Clean & Focused */}
          {(company.display_metrics || company.overall_application_score) && (
            <div className="mt-3 bg-gray-50 rounded-lg p-3">

              {/* Key Highlights - Top 3 Most Important Categories */}
              <div className="grid grid-cols-3 gap-3 mb-3">
                {/* Compensation */}
                {company.display_metrics?.compensation && (
                  <div className="text-center">
                    <div className="text-xs text-gray-600 mb-1">💰 Salary</div>
                    <div className="text-sm font-medium text-gray-900">
                      {company.display_metrics.compensation.range}
                    </div>
                    <div className={`w-1.5 h-1.5 rounded-full mx-auto mt-1 ${
                      company.display_metrics.compensation.indicator === 'green' ? 'bg-green-500' :
                      company.display_metrics.compensation.indicator === 'yellow' ? 'bg-yellow-500' :
                      company.display_metrics.compensation.indicator === 'red' ? 'bg-red-500' :
                      'bg-gray-400'
                    }`} />
                  </div>
                )}

                {/* Work-Life Balance */}
                {company.display_metrics?.work_life_balance && (
                  <div className="text-center">
                    <div className="text-xs text-gray-600 mb-1">⚖️ Balance</div>
                    <div className="text-sm font-medium text-gray-900">
                      {company.display_metrics.work_life_balance.level.replace(' Flexibility', '').replace(' Work', '')}
                    </div>
                    <div className={`w-1.5 h-1.5 rounded-full mx-auto mt-1 ${
                      company.display_metrics.work_life_balance.indicator === 'green' ? 'bg-green-500' :
                      company.display_metrics.work_life_balance.indicator === 'blue' ? 'bg-blue-500' :
                      company.display_metrics.work_life_balance.indicator === 'yellow' ? 'bg-yellow-500' :
                      'bg-red-500'
                    }`} />
                  </div>
                )}

                {/* Job Stability */}
                {company.display_metrics?.job_stability && (
                  <div className="text-center">
                    <div className="text-xs text-gray-600 mb-1">🏢 Stability</div>
                    <div className="text-sm font-medium text-gray-900">
                      {company.display_metrics.job_stability.status}
                    </div>
                    <div className={`w-1.5 h-1.5 rounded-full mx-auto mt-1 ${
                      company.display_metrics.job_stability.indicator === 'green' ? 'bg-green-500' :
                      company.display_metrics.job_stability.indicator === 'blue' ? 'bg-blue-500' :
                      company.display_metrics.job_stability.indicator === 'yellow' ? 'bg-yellow-500' :
                      'bg-red-500'
                    }`} />
                  </div>
                )}
              </div>

              {/* Expand/Collapse for Full Details */}
              <div 
                className="flex items-center justify-center cursor-pointer pt-2 border-t border-gray-200"
                onClick={() => toggleScoreExpansion(company.name)}
              >
                <span className="text-xs text-gray-500 mr-1">
                  {expandedScores.has(company.name) ? 'Show Less' : 'Show All Details'}
                </span>
                <ChevronDown className={`w-3 h-3 text-gray-500 transition-transform ${
                  expandedScores.has(company.name) ? 'rotate-180' : ''
                }`} />
              </div>
              
              {expandedScores.has(company.name) && (
                <div className="mt-3 pt-3 border-t border-gray-200">
                  {company.display_metrics ? (
                    <div className="space-y-4">
                      {/* Application & Interview Experience */}
                      <div className="bg-white rounded-lg p-3 border border-gray-100">
                        <div className="text-sm font-semibold text-gray-700 mb-2">Application Process</div>
                        <div className="grid grid-cols-2 gap-3">
                          <div className="flex items-center gap-2">
                            <span className="text-xs text-gray-600">📝 Application</span>
                            <div className="flex items-center gap-1">
                              <span className="text-sm font-medium">{company.display_metrics.application_experience.score.toFixed(1)}</span>
                              <div className={`w-1.5 h-1.5 rounded-full ${
                                company.display_metrics.application_experience.indicator === 'green' ? 'bg-green-500' :
                                company.display_metrics.application_experience.indicator === 'yellow' ? 'bg-yellow-500' :
                                company.display_metrics.application_experience.indicator === 'blue' ? 'bg-blue-500' :
                                'bg-red-500'
                              }`} />
                            </div>
                          </div>
                          <div className="flex items-center gap-2">
                            <span className="text-xs text-gray-600">🎯 Interview</span>
                            <div className="flex items-center gap-1">
                              <span className="text-sm font-medium">{company.display_metrics.interview_experience.score.toFixed(1)}</span>
                              <div className={`w-1.5 h-1.5 rounded-full bg-blue-500`} />
                            </div>
                          </div>
                        </div>
                      </div>

                      {/* Benefits & Growth */}
                      <div className="bg-white rounded-lg p-3 border border-gray-100">
                        <div className="text-sm font-semibold text-gray-700 mb-2">Benefits & Development</div>
                        
                        {/* Benefits */}
                        <div className="mb-3">
                          <div className="text-xs text-gray-600 mb-1">🎁 Benefits ({company.display_metrics.benefits.count} total)</div>
                          <div className="flex flex-wrap gap-1">
                            {company.display_metrics.benefits.highlights.slice(0, 3).map((benefit, idx) => (
                              <span key={idx} className="px-2 py-1 bg-green-100 text-green-700 rounded text-xs">
                                {benefit}
                              </span>
                            ))}
                            {company.display_metrics.benefits.count > 3 && (
                              <span className="px-2 py-1 bg-gray-100 text-gray-600 rounded text-xs">
                                +{company.display_metrics.benefits.count - 3} more
                              </span>
                            )}
                          </div>
                        </div>

                        {/* Career Growth */}
                        <div>
                          <div className="text-xs text-gray-600 mb-1">📈 Career Growth</div>
                          <div className="flex items-center gap-2">
                            <span className="text-sm font-medium">{company.display_metrics.career_growth.description}</span>
                            <span className="text-xs text-gray-500">({company.display_metrics.career_growth.score.toFixed(1)}/5)</span>
                          </div>
                        </div>
                      </div>

                      {/* Working Environment */}
                      <div className="bg-white rounded-lg p-3 border border-gray-100">
                        <div className="text-sm font-semibold text-gray-700 mb-2">Work Environment</div>
                        <div className="space-y-2">
                          {/* Languages */}
                          <div>
                            <span className="text-xs text-gray-600">🗣️ Languages: </span>
                            <span className="text-sm font-medium">
                              {company.display_metrics.working_language.languages.join(', ')}
                            </span>
                          </div>
                          
                          {/* Company Reputation */}
                          <div>
                            <span className="text-xs text-gray-600">⭐ Employee Reviews: </span>
                            <span className="text-sm font-medium">
                              {company.display_metrics.company_reputation.display}
                            </span>
                            {company.display_metrics.company_reputation.platform_count && (
                              <span className="text-xs text-gray-500 ml-1">
                                ({company.display_metrics.company_reputation.platform_count} platforms)
                              </span>
                            )}
                          </div>
                        </div>
                      </div>

                    </div>
                  ) : (
                    /* Fallback to old display format for backward compatibility */
                    <div className="text-center text-gray-500 py-4">
                      <p className="text-sm">Detailed metrics coming soon</p>
                      {company.overall_application_score && (
                        <p className="text-xs mt-1">Overall Score: {company.overall_application_score.toFixed(1)}/5</p>
                      )}
                    </div>
                  )}
                </div>
              )}
            </div>
          )}

          {company.description && (
            <div className="mt-3">
              <p className={`text-sm text-gray-600 ${!isExpanded ? 'line-clamp-2' : ''}`}>
                {company.description}
              </p>
              {company.description.length > 100 && (
                <button
                  onClick={() => toggleExpand(company.name)}
                  className="text-xs text-blue-600 hover:text-blue-700 mt-1 font-medium"
                >
                  {isExpanded ? 'Show less' : 'Show more'}
                </button>
              )}
            </div>
          )}

          <div className="flex items-center gap-3 mt-3 pt-3 border-t border-gray-100">
            {company.website && (
              <a
                href={company.website}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex items-center gap-1.5 text-sm text-blue-600 hover:text-blue-700 font-medium transition-colors"
              >
                <ExternalLink className="w-3.5 h-3.5" />
                Visit website
              </a>
            )}
            <button className="inline-flex items-center gap-1.5 text-sm text-gray-600 hover:text-gray-800 font-medium transition-colors">
              <ChevronRight className="w-3.5 h-3.5" />
              Learn more
            </button>
          </div>
        </div>
      </div>
    );
  };

  return (
    <div className="h-full w-full bg-white flex flex-col">
      {/* Header - Fixed */}
      <div className="flex items-center justify-between p-5 border-b bg-gradient-to-r from-blue-50 to-indigo-50">
        <div>
          <h2 className="text-xl font-semibold text-gray-900 flex items-center gap-2">
            <Sparkles className="w-5 h-5 text-blue-500" />
            Company Results
          </h2>
          <p className="text-sm text-gray-600 mt-1">
            Found {companies.length} {companies.length === 1 ? 'company' : 'companies'} matching your interests
            {source === 'llm_fallback' && ' (AI Generated)'}
          </p>
        </div>
        <button
          onClick={onClose}
          className="p-2 hover:bg-white/50 rounded-lg transition-all duration-200"
          aria-label="Close panel"
        >
          <X className="w-5 h-5 text-gray-500" />
        </button>
      </div>

      {/* Restored from artifact indicator */}
      {panelData && !panelData.isNewSearch && panelData.restoredAt && (
        <div className="px-5 py-3 bg-amber-50 border-b border-amber-100">
          <p className="text-sm text-amber-700 font-medium flex items-center gap-2">
            <RotateCcw className="w-4 h-4" />
            Restored from chat artifact
            {panelData.searchQuery && (
              <span className="text-amber-600 font-normal">· "{panelData.searchQuery}"</span>
            )}
          </p>
        </div>
      )}

      {/* Saved indicator */}
      {savedCompanies.size > 0 && (
        <div className="px-5 py-3 bg-blue-50 border-b border-blue-100">
          <p className="text-sm text-blue-700 font-medium flex items-center gap-2">
            <Star className="w-4 h-4 fill-current" />
            {savedCompanies.size} {savedCompanies.size === 1 ? 'company' : 'companies'} saved
          </p>
        </div>
      )}

      {/* Companies List - Scrollable with custom scrollbar */}
      <div className="flex-1 overflow-y-auto p-5 scrollbar-thin scrollbar-thumb-gray-300 scrollbar-track-gray-100">
        {companies.length === 0 ? (
          <div className="text-center py-8 text-gray-500">
            <p>No companies to display</p>
          </div>
        ) : (
          <>
            {isContinuation && newCompaniesCount > 0 && previousCompaniesCount > 0 ? (
              <>
                <div className="mb-6">
                  <h3 className="text-sm font-semibold text-gray-700 mb-3 flex items-center gap-2">
                    <Sparkles className="w-4 h-4 text-green-500" />
                    New Results ({newCompaniesCount})
                  </h3>
                  <div className="space-y-4">
                    {companies.slice(0, newCompaniesCount).map((company, index) => 
                      renderCompanyCard(company, index, true, 'new')
                    )}
                  </div>
                </div>
                
                <div className="border-t border-gray-200 my-6" />
                
                <div>
                  <h3 className="text-sm font-semibold text-gray-500 mb-3 flex items-center gap-2">
                    <History className="w-4 h-4 text-gray-400" />
                    Previously Shown ({previousCompaniesCount})
                  </h3>
                  <div className="space-y-4">
                    {companies.slice(newCompaniesCount).map((company, index) => 
                      renderCompanyCard(company, index + newCompaniesCount, false, 'previous')
                    )}
                  </div>
                </div>
              </>
            ) : (
              <div className="space-y-4">
                {companies.map((company, index) => 
                  renderCompanyCard(company, index, true, 'all')
                )}
              </div>
            )}
          </>
        )}
      </div>

      {/* Footer - Fixed */}
      <div className="p-4 border-t bg-gray-50">
        <button 
          className="w-full py-3 px-4 bg-blue-600 text-white rounded-lg hover:bg-blue-700 transition-colors font-medium"
          onClick={() => {
            console.log('Load more companies clicked');
            // This should trigger "show me more" in the chat
          }}
        >
          Load More Companies
        </button>
      </div>
    </div>
  );
}