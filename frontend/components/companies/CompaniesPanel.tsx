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
  // Application Experience Scores
  application_seen_score?: number;
  response_quality_score?: number;
  application_ease_score?: number;
  candidate_respect_score?: number;
  fair_treatment_score?: number;
  communication_score?: number;
  interview_experience_score?: number;
  response_time_score?: number;
  overall_application_score?: number;
  _score_confidence?: 'actual' | 'estimated';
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

// Score configuration
const SCORE_LABELS: Record<string, string> = {
  application_seen_score: 'Application seen',
  response_quality_score: 'Response quality',
  application_ease_score: 'Process ease',
  candidate_respect_score: 'Candidate respect',
  fair_treatment_score: 'Fair treatment',
  communication_score: 'Communication',
  interview_experience_score: 'Interview experience',
  response_time_score: 'Response time'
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
    
    // If unsaving, just update UI (you could add DELETE endpoint later)
    if (isSaved) {
      setSavedCompanies(prev => {
        const newSet = new Set(prev);
        newSet.delete(companyName);
        return newSet;
      });
      console.log('⭐ Unsaved company:', companyName);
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

          {/* Application Experience Scores Section */}
          {company.overall_application_score && (
            <div className="mt-3 bg-gray-50 rounded-lg p-3">
              <div 
                className="flex items-center justify-between cursor-pointer"
                onClick={() => toggleScoreExpansion(company.name)}
              >
                <div className="flex items-center gap-2">
                  <span className="text-sm font-medium text-gray-700">
                    📊 Application Experience: {company.overall_application_score.toFixed(1)}/5
                  </span>
                  <span className={`text-xs px-2 py-1 rounded ${
                    company._score_confidence === 'actual' 
                      ? 'bg-green-100 text-green-700' 
                      : 'bg-blue-100 text-blue-700'
                  }`}>
                    {company._score_confidence === 'actual' ? 'Real Data' : 'Estimated'}
                  </span>
                </div>
                <ChevronDown className={`w-4 h-4 text-gray-500 transition-transform ${
                  expandedScores.has(company.name) ? 'rotate-180' : ''
                }`} />
              </div>
              
              {expandedScores.has(company.name) && (
                <div className="mt-3 space-y-2">
                  {Object.entries(SCORE_LABELS).map(([scoreKey, label]) => {
                    const scoreValue = company[scoreKey as keyof Company] as number;
                    return scoreValue ? (
                      <ScoreBar 
                        key={scoreKey}
                        label={label}
                        score={scoreValue}
                      />
                    ) : null;
                  })}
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