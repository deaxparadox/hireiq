// frontend/components/companies/CompaniesPanel.tsx

import React, { useState } from 'react';
import { X, Star, ExternalLink, MapPin, Building, Users, ChevronRight } from 'lucide-react';

interface Company {
  name: string;
  industry: string;
  location?: string;
  company_type?: string;
  description?: string;
  website?: string;
  employee_count?: string;
}

interface CompaniesPanelProps {
  isOpen: boolean;
  onClose: () => void;
  companies: Company[];
  isNewSearch?: boolean;
}

export default function CompaniesPanel({ 
  isOpen, 
  onClose, 
  companies,
  isNewSearch = true 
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

  // Don't render anything if not open
  if (!isOpen) return null;

  return (
    <>
      {/* REMOVED THE BACKDROP - No more dark overlay! */}
      
      {/* Panel with its own shadow */}
      <div className="fixed top-0 right-0 h-full w-[450px] bg-white shadow-2xl z-50 flex flex-col border-l border-gray-200">
        
        {/* Header */}
        <div className="flex items-center justify-between p-5 border-b bg-gradient-to-r from-blue-50 to-indigo-50">
          <div>
            <h2 className="text-xl font-semibold text-gray-900">
              🔍 Company Results
            </h2>
            <p className="text-sm text-gray-600 mt-1">
              Found {companies.length} {companies.length === 1 ? 'company' : 'companies'} matching your interests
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

        {/* Saved companies indicator */}
        {savedCompanies.size > 0 && (
          <div className="px-5 py-3 bg-blue-50 border-b border-blue-100">
            <p className="text-sm text-blue-700 font-medium">
              ⭐ {savedCompanies.size} {savedCompanies.size === 1 ? 'company' : 'companies'} saved
            </p>
          </div>
        )}

        {/* Company List */}
        <div className="flex-1 overflow-y-auto p-5 space-y-4">
          {companies.length === 0 ? (
            <div className="text-center py-8 text-gray-500">
              <p>No companies to display</p>
            </div>
          ) : (
            companies.map((company, index) => {
              const isExpanded = expandedCompany === company.name;
              const isSaved = savedCompanies.has(company.name);
              
              return (
                <div
                  key={`${company.name}-${index}`}
                  className={`
                    bg-white rounded-lg border transition-all duration-200
                    ${isSaved ? 'border-blue-300 shadow-md' : 'border-gray-200 hover:border-gray-300 hover:shadow-sm'}
                  `}
                >
                  {/* Company Header */}
                  <div className="p-4">
                    <div className="flex items-start justify-between mb-2">
                      <div className="flex-1">
                        <h3 className="font-semibold text-gray-900 text-lg flex items-center gap-2">
                          {company.name}
                          {isSaved && <span className="text-xs bg-blue-100 text-blue-700 px-2 py-1 rounded">Saved</span>}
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

                    {/* Company Quick Info */}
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
                          <span>{company.company_type}</span>
                        </div>
                      )}
                      {company.employee_count && (
                        <div className="flex items-center gap-2 text-gray-600">
                          <Users className="w-3.5 h-3.5 text-gray-400" />
                          <span>{company.employee_count} employees</span>
                        </div>
                      )}
                    </div>

                    {/* Description */}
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

                    {/* Actions */}
                    <div className="flex items-center gap-3 mt-3 pt-3 border-t border-gray-100">
                      {company.website && (
                        <a
                          href={company.website}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="inline-flex items-center gap-1.5 text-sm text-blue-600 hover:text-blue-700 font-medium"
                        >
                          <ExternalLink className="w-3.5 h-3.5" />
                          Visit website
                        </a>
                      )}
                      <button className="inline-flex items-center gap-1.5 text-sm text-gray-600 hover:text-gray-800 font-medium">
                        <ChevronRight className="w-3.5 h-3.5" />
                        Learn more
                      </button>
                    </div>
                  </div>
                </div>
              );
            })
          )}
        </div>

        {/* Footer Actions */}
        <div className="p-4 border-t bg-gray-50">
          <div className="flex gap-3">
            <button className="flex-1 py-2 px-4 bg-blue-600 text-white rounded-lg hover:bg-blue-700 transition-colors font-medium">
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
    </>
  );
}