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
    source_url: job.source_url,       // LinkedIn/external URL from DB
  };
}

// Company status type (flow: interested → contacted → applied → ...)
type CompanyStatus = 'interested' | 'contacted' | 'applied' | 'interviewing' | 'offer' | 'rejected' | 'withdrawn' | 'accepted';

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
  // Phase 1 Tracking: Status change callback
  onStatusChange?: (companyId: string, newStatus: CompanyStatus) => void;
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
  onStatusChange,
}: KanbanCompanyListProps) {
  // Determine if a company can show jobs
  // TIER INVARIANT: Tier A (role matches) and Tier B (skills matches) show jobs.
  // Only Tier C (no matches / unverified) uses "Connect Anyway" workflow.
  const canShowJobs = (company: SavedCompany): boolean => {
    // Use the shared isViewJobsDisabled helper as single source of truth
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
      <div className="rounded-t-lg border-t border-l border-r p-3 min-h-[56px] bg-[var(--color-accent-subtle)] border-[var(--color-accent-light)]">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Heart className="w-4 h-4 text-[var(--color-accent)]" />
            <h3 className="font-semibold text-gray-800">Prospects</h3>
          </div>
          <div className="flex items-center gap-2">
            {companies.length > 0 && (
              <button
                onClick={onClearAll}
                className="text-xs text-red-600 hover:text-red-700 px-2 py-1 border border-red-300 rounded hover:bg-red-50 transition-colors"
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
      <div className="border-l border-r border-b rounded-b-lg bg-[var(--color-background)] flex-1 overflow-y-auto p-3">
        <div className="space-y-4">
          {companies.map(company => {
            const companyName = company.company_data.name;
            const showJobs = canShowJobs(company);

            // Use saved matching_jobs (source of truth for saved companies)
            // Saved jobs are MatchingJob format, need to map to InlineJob
            const savedMatchingJobs = company.company_data.matching_jobs || [];
            const mappedSavedJobs = savedMatchingJobs.map(
              (job: MatchingJob) => mapMatchingJobToInlineJob(job, companyName)
            );
            const fetchedJobs = companyJobs[companyName] || [];
            // Use saved jobs (already matched at save time), fallback to fetched if none saved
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
                  aria-label="Remove company"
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
                  // Phase 1 Tracking: Status dropdown + date badges
                  companyStatus={company.status}
                  contactedAt={company.contacted_at}
                  appliedAt={company.applied_at}
                  onStatusChange={onStatusChange ? (newStatus) => onStatusChange(company.id, newStatus) : undefined}
                />

                {/* Tier C fallback - shown when jobs section is disabled (no matches / unverified) */}
                {!showJobs && (
                  <div className="mt-2 p-3 bg-[var(--color-accent-subtle)] rounded-lg border border-[var(--color-accent-light)]">
                    <div className="flex items-center gap-2 text-xs text-[var(--color-accent)] mb-3">
                      <span className="text-[var(--color-accent)]">ℹ</span>
                      <span>
                        {company.company_data.tier === 'C'
                          ? 'No matching jobs for your profile'
                          : 'Jobs unavailable'}
                      </span>
                    </div>
                    <div className="flex items-center gap-2">
                      <button
                        onClick={() => onConnectAnyway(company)}
                        className="flex-1 text-xs bg-[var(--color-accent-light)] text-[var(--color-accent)] px-3 py-2 rounded-md hover:bg-[var(--color-accent-subtle)] transition-colors font-medium flex items-center justify-center gap-1"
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
