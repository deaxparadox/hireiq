// frontend/components/dashboard/KanbanCompanyList.tsx
// MY COMPANIES panel - uses shared OpportunityCard for unified design across contexts

import React from 'react';
import { Heart, Users, Bell } from 'lucide-react';
import OpportunityCard from '../opportunities/OpportunityCard';
import { mapSavedCompanyToOpportunity, type SavedCompany } from '../opportunities/mappers';
import { isViewJobsDisabled } from '../opportunities/TierBadge';
import type { InlineJob } from './InlineJobCard';
import type { MatchingJob } from '../opportunities/types';

/**
 * Maps a saved MatchingJob (from tiering service) to InlineJob format (for display).
 * This avoids re-fetching jobs that were already matched during save.
 */
function mapMatchingJobToInlineJob(job: MatchingJob, companyName: string): InlineJob {
  return {
    id: job.id,
    title: job.title,
    description: '', // Not stored in matching_jobs (fetched separately if needed)
    company: companyName,
    requirements: job.required_skills?.join(', '),
    location: job.location,
    relevance_reason: job.relevance_reason,
    posted_at: job.posted_at,         // When job was originally posted
    last_seen_at: job.last_seen_at,   // When PredictLeads last verified
    // Fields not available in saved matching_jobs:
    // stable_job_url, application_url, salary
  };
}

interface KanbanCompanyListProps {
  companies: SavedCompany[];
  jobsLoading: string | null;
  // Jobs data per company
  companyJobs: Record<string, InlineJob[]>;
  expandedJobsCompanies: Set<string>;
  appliedJobs: Set<string>; // Track which jobs user has applied to
  onDeleteCompany: (companyId: string) => void;
  onFetchJobs: (company: SavedCompany) => void;
  onToggleJobs: (companyName: string) => void;
  onClearAll: () => void;
  // GTM Pipeline callbacks
  onConnectFirst: (company: SavedCompany, job: InlineJob) => void;
  onApplyTrack: (company: SavedCompany, job: InlineJob) => void;
  onConnectAnyway: (company: SavedCompany) => void;
  onSaveForAlerts: (company: SavedCompany) => void;
}

export default function KanbanCompanyList({
  companies,
  jobsLoading,
  companyJobs,
  expandedJobsCompanies,
  appliedJobs,
  onDeleteCompany,
  onFetchJobs,
  onToggleJobs,
  onClearAll,
  onConnectFirst,
  onApplyTrack,
  onConnectAnyway,
  onSaveForAlerts,
}: KanbanCompanyListProps) {
  // Determine if a company can show jobs (Tier A or has jobs)
  const canShowJobs = (company: SavedCompany): boolean => {
    const tier = company.company_data.tier;
    const hasMatchingJobs = company.company_data.has_matching_jobs;
    const matchingJobCount = company.company_data.matching_job_count || 0;

    // Tier A always can show jobs
    if (tier === 'A') return true;

    // Tier B with matching jobs can show them
    if (tier === 'B' && (hasMatchingJobs || matchingJobCount > 0)) return true;

    // Check if jobs are disabled via the shared helper
    const disabled = isViewJobsDisabled({
      tier: company.company_data.tier,
      is_verified: company.company_data.is_verified,
      source: company.source,
      company_id: company.company_id,
    });

    return !disabled;
  };

  return (
    <div className="flex-1 min-w-[400px] max-w-[500px] flex flex-col">
      {/* Column Header */}
      <div className="rounded-t-lg border-t border-l border-r p-3 min-h-[56px] bg-blue-50 border-blue-200">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Heart className="w-4 h-4 text-blue-600" />
            <h3 className="font-semibold text-gray-800">My Companies</h3>
          </div>
          <div className="flex items-center gap-2">
            {companies.length > 0 && (
              <button
                onClick={onClearAll}
                className="text-xs text-red-600 hover:text-red-700 px-2 py-1 border border-red-300 rounded hover:bg-red-50"
                title="Clear all companies"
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
      <div className="border-l border-r border-b rounded-b-lg bg-gray-50 flex-1 overflow-y-auto p-3">
        <div className="space-y-4">
          {companies.map(company => {
            const companyName = company.company_data.name;
            const showJobs = canShowJobs(company);

            // Use saved matching_jobs first, fall back to fetched jobs
            // Saved jobs are MatchingJob format, need to map to InlineJob
            const savedMatchingJobs = company.company_data.matching_jobs || [];
            const mappedSavedJobs = savedMatchingJobs.map(
              (job: MatchingJob) => mapMatchingJobToInlineJob(job, companyName)
            );
            const fetchedJobs = companyJobs[companyName] || [];
            // Prefer saved jobs (already matched) over fetched jobs (re-queried)
            const jobs = mappedSavedJobs.length > 0 ? mappedSavedJobs : fetchedJobs;

            const isJobsExpanded = expandedJobsCompanies.has(companyName);
            const isLoadingJobs = jobsLoading === companyName;

            // Map SavedCompany to Opportunity format
            const opportunity = mapSavedCompanyToOpportunity(company);

            return (
              <div key={company.id} className="relative">
                {/* Delete button positioned in top-right corner */}
                <button
                  onClick={(e) => {
                    e.stopPropagation();
                    onDeleteCompany(company.id);
                  }}
                  className="absolute top-3 right-3 z-10 text-xs text-red-600 hover:text-red-700 px-2 py-1 rounded hover:bg-red-50 bg-white/80"
                  title="Remove from list"
                >
                  ✕
                </button>

                {/* Use shared OpportunityCard with kanban-specific props */}
                <OpportunityCard
                  opportunity={opportunity}
                  isSaved={true}
                  onCardClick={() => {
                    // Clicking card in kanban doesn't navigate away
                  }}
                  // Kanban-specific features
                  showJobsSection={showJobs}
                  showSavedDate={true}
                  savedDate={company.saved_at}
                  jobs={jobs}
                  jobsLoading={isLoadingJobs}
                  appliedJobs={appliedJobs}
                  isJobsExpanded={isJobsExpanded}
                  onFetchJobs={() => onFetchJobs(company)}
                  onToggleJobs={() => onToggleJobs(companyName)}
                  onConnectFirst={(job) => onConnectFirst(company, job)}
                  onApplyTrack={(job) => onApplyTrack(company, job)}
                  onConnectAnyway={() => onConnectAnyway(company)}
                  onSaveForAlerts={() => onSaveForAlerts(company)}
                  onDelete={() => onDeleteCompany(company.id)}
                />

                {/* Tier B/C fallback - shown when jobs section is disabled */}
                {!showJobs && (
                  <div className="mt-2 p-3 bg-amber-50 rounded-lg border border-amber-200">
                    <div className="flex items-center gap-2 text-xs text-amber-700 mb-3">
                      <span className="text-amber-600">⚠</span>
                      <span>
                        {company.company_data.tier === 'C'
                          ? 'Unverified company - jobs unavailable'
                          : 'No matching jobs right now'}
                      </span>
                    </div>
                    <div className="flex items-center gap-2">
                      <button
                        onClick={() => onConnectAnyway(company)}
                        className="flex-1 text-xs bg-purple-100 text-purple-700 px-3 py-2 rounded-md hover:bg-purple-200 transition-colors font-medium flex items-center justify-center gap-1"
                      >
                        <Users className="w-3.5 h-3.5" />
                        Connect Anyway
                      </button>
                      <button
                        onClick={() => onSaveForAlerts(company)}
                        className="flex-1 text-xs bg-white text-gray-700 px-3 py-2 rounded-md hover:bg-gray-100 transition-colors font-medium flex items-center justify-center gap-1 border border-gray-300"
                      >
                        <Bell className="w-3.5 h-3.5" />
                        Save for Job Alerts
                      </button>
                    </div>
                  </div>
                )}
              </div>
            );
          })}

          {companies.length === 0 && (
            <div className="text-center py-12 text-gray-500">
              <Heart className="w-12 h-12 mx-auto mb-3 text-gray-300" />
              <p className="text-sm font-medium">No companies saved yet</p>
              <p className="text-xs mt-1">Save companies from chat to track them here</p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

// Re-export SavedCompany type for consumers
export type { SavedCompany };
