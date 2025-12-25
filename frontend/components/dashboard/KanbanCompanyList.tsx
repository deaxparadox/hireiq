// frontend/components/dashboard/KanbanCompanyList.tsx
// Child component for the Interested column in SavedCompaniesKanban

import React from 'react';
import { MapPin, ExternalLink, Heart } from 'lucide-react';
import TierBadge, { isViewJobsDisabled, type TierBadgeInput } from '../opportunities/TierBadge';

interface SavedCompany {
  id: string;
  company_id?: string;
  company_data: {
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
    positioning_advice?: string[];
    relevance_score?: number;
    source?: string;
    // Tier fields (from company_tiering_service)
    tier?: 'A' | 'B' | 'C';
    is_verified?: boolean;
    has_matching_jobs?: boolean;
    matching_job_count?: number;
    has_open_jobs?: boolean;
    origin?: 'chat' | 'matches';
  };
  chat_id: string;
  search_context: {
    query: string;
    intent: string;
    filters?: any;
  };
  status: 'interested' | 'applied' | 'interviewing' | 'offer' | 'rejected';
  source: 'db' | 'llm';
  saved_at: string;
  status_updated_at: string;
}

interface KanbanCompanyListProps {
  companies: SavedCompany[];
  expandedCompanyDescriptions: Set<string>;
  jobsLoading: string | null;
  onDeleteCompany: (companyId: string) => void;
  onViewJobs: (company: SavedCompany) => void;
  onToggleDescription: (companyId: string) => void;
  onClearAll: () => void;
}

export default function KanbanCompanyList({
  companies,
  expandedCompanyDescriptions,
  jobsLoading,
  onDeleteCompany,
  onViewJobs,
  onToggleDescription,
  onClearAll,
}: KanbanCompanyListProps) {
  return (
    <div className="flex-shrink-0 w-80">
      {/* Column Header */}
      <div className="rounded-t-lg border-t border-l border-r p-3 min-h-[56px] bg-blue-50 border-blue-200">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Heart className="w-4 h-4 text-blue-600" />
            <h3 className="font-semibold text-gray-800">Interested</h3>
          </div>
          <div className="flex items-center gap-2">
            {companies.length > 0 && (
              <button
                onClick={onClearAll}
                className="text-xs text-red-600 hover:text-red-700 px-2 py-1 border border-red-300 rounded hover:bg-red-50"
                title="Clear all interested companies"
              >
                Clear All
              </button>
            )}
            <span className="bg-white text-gray-600 text-sm px-2 py-1 rounded">
              {companies.length}
            </span>
          </div>
        </div>
      </div>

      {/* Column Content */}
      <div className="border-l border-r border-b rounded-b-lg bg-gray-50 h-[calc(100%-56px)] overflow-y-auto p-2">
        <div className="space-y-3">
          {companies.map(company => (
            <div
              key={company.id}
              className="bg-white rounded-lg border border-gray-200 p-4 hover:shadow-md transition-shadow cursor-pointer"
            >
              <div className="flex items-start justify-between mb-2">
                <h4 className="font-semibold text-gray-900 text-sm">
                  {company.company_data.name}
                </h4>
                <div className="flex items-center gap-2">
                  {/* Tier-based hiring badge - uses shared TierBadge helper */}
                  <TierBadge
                    input={{
                      tier: company.company_data.tier,
                      is_verified: company.company_data.is_verified,
                      has_matching_jobs: company.company_data.has_matching_jobs,
                      matching_job_count: company.company_data.matching_job_count,
                      has_open_jobs: company.company_data.has_open_jobs,
                      // Use SavedCompany-level provenance fields (source at top level)
                      source: company.source,
                      company_id: company.company_id,
                    }}
                    size="xs"
                  />
                  <button
                    onClick={(e) => {
                      e.stopPropagation();
                      onDeleteCompany(company.id);
                    }}
                    className="text-xs text-red-600 hover:text-red-700 px-2 py-1 rounded hover:bg-red-50 flex-shrink-0"
                    title="Remove from interested"
                  >
                    ✕ Remove
                  </button>
                </div>
              </div>

              <p className="text-xs text-gray-600 mb-2">
                {company.company_data.industry}
              </p>

              {company.company_data.location && (
                <div className="flex items-center gap-1 text-xs text-gray-500 mb-2">
                  <MapPin className="w-3 h-3" />
                  {company.company_data.location}
                </div>
              )}

              {company.company_data.description && (
                <div className="mb-3">
                  <p className={`text-xs text-gray-600 ${
                    expandedCompanyDescriptions.has(company.id) ? '' : 'line-clamp-2'
                  }`}>
                    {company.company_data.description}
                  </p>
                  {company.company_data.description.length > 150 && (
                    <button
                      onClick={(e) => {
                        e.stopPropagation();
                        onToggleDescription(company.id);
                      }}
                      className="text-xs text-blue-600 hover:text-blue-700 mt-1"
                    >
                      {expandedCompanyDescriptions.has(company.id) ? 'Show less' : 'Show more'}
                    </button>
                  )}
                </div>
              )}

              {/* Why You Fit - match_reasons from enrichment */}
              {company.company_data.match_reasons && company.company_data.match_reasons.length > 0 && (
                <div className="mb-2 bg-blue-50 border border-blue-100 rounded p-2">
                  <div className="text-xs font-medium text-blue-700 mb-1">Why you fit:</div>
                  {company.company_data.match_reasons.slice(0, 2).map((reason, idx) => (
                    <div key={idx} className="text-xs text-blue-600 leading-relaxed">• {reason}</div>
                  ))}
                </div>
              )}

              {/* How to Position - positioning_advice from enrichment */}
              {company.company_data.positioning_advice && company.company_data.positioning_advice.length > 0 && (
                <div className="mb-2 bg-green-50 border border-green-100 rounded p-2">
                  <div className="text-xs font-medium text-green-700 mb-1">How to position:</div>
                  {company.company_data.positioning_advice.slice(0, 2).map((advice, idx) => (
                    <div key={idx} className="text-xs text-green-600 leading-relaxed">• {advice}</div>
                  ))}
                </div>
              )}

              <div className="flex items-center justify-between">
                <div className="text-xs text-gray-500">
                  Saved {new Date(company.saved_at).toLocaleDateString()}
                </div>

                <div className="flex items-center gap-2">
                  {/* View Jobs disabled for Tier C (unverified) - uses shared helper */}
                  {isViewJobsDisabled({
                    tier: company.company_data.tier,
                    is_verified: company.company_data.is_verified,
                    // Use SavedCompany-level provenance fields
                    source: company.source,
                    company_id: company.company_id,
                  }) ? (
                    <span
                      className="text-xs bg-gray-100 text-gray-400 px-2 py-1 rounded cursor-not-allowed"
                      title="Jobs unavailable for unverified companies"
                    >
                      No Jobs
                    </span>
                  ) : (
                    <button
                      onClick={(e) => {
                        e.stopPropagation();
                        onViewJobs(company);
                      }}
                      disabled={jobsLoading === company.company_data.name}
                      className="text-xs bg-blue-100 text-blue-700 px-2 py-1 rounded hover:bg-blue-200 disabled:opacity-50"
                    >
                      {jobsLoading === company.company_data.name ? 'Loading...' : 'View Jobs'}
                    </button>
                  )}

                  {company.company_data.website && (
                    <a
                      href={company.company_data.website}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="text-blue-600 hover:text-blue-700"
                      onClick={(e) => e.stopPropagation()}
                    >
                      <ExternalLink className="w-3 h-3" />
                    </a>
                  )}
                </div>
              </div>
            </div>
          ))}

          {companies.length === 0 && (
            <div className="text-center py-8 text-gray-500">
              <p className="text-sm">No companies in this stage</p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
