// frontend/components/companies/CompaniesPanel.tsx

import React, { useState } from 'react';
import { X, Star, ExternalLink, MapPin, Building, Users, ChevronRight, Sparkles, History } from 'lucide-react';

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
}

interface PanelData {
  action: string;
  companies: Company[];
  isNewSearch: boolean;
  newCompaniesCount?: number;
  previousCompaniesCount?: number;
  totalShown: number;
  searchContext?: {
    intent: string;
    continuation: boolean;
    hasNewResults?: boolean;
    source?: string;
  };
}

interface CompaniesPanelProps {
  isOpen: boolean;
  onClose: () => void;
  panelData: PanelData | null;
}

export default function CompaniesPanel({ 
  isOpen, 
  onClose, 
  panelData
}: CompaniesPanelProps) {
  const [savedCompanies, setSavedCompanies] = useState<Set<string>>(new Set());
  const [expandedCompany, setExpandedCompany] = useState<string | null>(null);

  const toggleSave = (companyName: string) => {
    setSavedCompanies(prev => {
      const newSet = new Set(prev);
      if (newSet.has(companyName)) {
        newSet.delete(companyName);
        console.log('⭐ Unsaved company:', companyName);
      } else {
        newSet.add(companyName);
        console.log('⭐ Saved company:', companyName);
      }
      return newSet;
    });
  };

  const toggleExpand = (companyName: string) => {
    setExpandedCompany(prev => prev === companyName ? null : companyName);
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
              onClick={() => toggleSave(company.name)}
              className={`
                p-2 rounded-lg transition-all duration-200
                ${isSaved 
                  ? 'bg-blue-100 text-blue-600 hover:bg-blue-200' 
                  : 'bg-gray-100 text-gray-400 hover:text-gray-600 hover:bg-gray-200'
                }
              `}
              aria-label={isSaved ? 'Unsave company' : 'Save company'}
            >
              <Star 
                className="w-4 h-4" 
                fill={isSaved ? 'currentColor' : 'none'}
              />
            </button>
          </div>

          <div className="space-y-2 text-sm">
            {company.location && (
              <div className="flex items-center gap-2 text-gray-600">
                <MapPin className="w-3.5 h-3.5 text-gray-400" />
                <span>{company.location}</span>
              </div>
            )}
            {company.company_type && (
              <div className="flex items-center gap-2 text-gray-600">
                <Building className="w-3.5 h-3.5 text-gray-400" />
                <span className="capitalize">{company.company_type}</span>
              </div>
            )}
            {(company.size || company.employee_count) && (
              <div className="flex items-center gap-2 text-gray-600">
                <Users className="w-3.5 h-3.5 text-gray-400" />
                <span className="capitalize">{company.size || company.employee_count}</span>
              </div>
            )}
          </div>

          {company.match_reasons && company.match_reasons.length > 0 && (
            <div className="mt-3 p-2 bg-blue-50 rounded-lg">
              <p className="text-xs text-blue-700 font-medium">Why this match:</p>
              <p className="text-xs text-blue-600 mt-1">{company.match_reasons[0]}</p>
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
        <div className="flex gap-3">
          <button 
            className="flex-1 py-2 px-4 bg-blue-600 text-white rounded-lg hover:bg-blue-700 transition-colors font-medium"
            onClick={() => {
              console.log('Load more companies clicked');
              // This should trigger "show me more" in the chat
            }}
          >
            Load More Companies
          </button>
          <button 
            onClick={onClose}
            className="py-2 px-4 bg-gray-200 text-gray-700 rounded-lg hover:bg-gray-300 transition-colors font-medium"
          >
            Close
          </button>
        </div>
      </div>
    </div>
  );
}