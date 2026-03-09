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
  /** When true, the parent renders the column header (keeps kanban columns consistent). */
  hideHeader?: boolean;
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
  hideHeader = false,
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
    <div className="flex flex-col min-h-0">
      {!hideHeader && (
        <div className="flex items-center justify-between shrink-0 pb-3">
          <h2 className="text-[14px] font-medium leading-none" style={{ color: 'var(--landing-text)' }}>Prospects</h2>
          <div className="flex items-center gap-2">
            {companies.length > 0 && (
              <button onClick={onClearAll} className="text-[14px] leading-none hover:opacity-80 transition-opacity" style={{ color: 'var(--landing-text-muted)' }} title="Remove all">Clear all</button>
            )}
            <span className="text-[14px] tabular-nums" style={{ color: 'var(--landing-text-muted)' }}>{companies.length}</span>
          </div>
        </div>
      )}

      {/* Parent column owns scrolling for a consistent kanban feel */}
      <div className="space-y-3">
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

                {/* Tier C fallback - minimal, keep actions clear */}
                {!showJobs && (
                  <div className="mt-2 p-3 rounded-lg border" style={{ backgroundColor: 'var(--color-accent-subtle)', borderColor: 'var(--color-border)' }}>
                    <p className="text-xs mb-3" style={{ color: 'var(--color-text-muted)' }}>
                      {company.company_data.tier === 'C' ? 'No matching jobs for your profile' : 'Jobs unavailable'}
                    </p>
                    <div className="flex items-center gap-2">
                      <button
                        onClick={() => onConnectAnyway(company)}
                        className="flex-1 text-xs px-3 py-2 rounded-md font-medium flex items-center justify-center gap-1 transition-colors"
                        style={{ backgroundColor: 'var(--color-accent-light)', color: 'var(--color-accent)' }}
                      >
                        <Users className="w-3.5 h-3.5" />
                        Connect anyway
                      </button>
                      <button
                        onClick={() => onSaveForAlerts(company)}
                        className="flex-1 text-xs px-3 py-2 rounded-md font-medium flex items-center justify-center gap-1 border transition-colors"
                        style={{ borderColor: 'var(--color-border)', color: 'var(--color-text-primary)' }}
                      >
                        <Bell className="w-3.5 h-3.5" />
                        Save for alerts
                      </button>
                    </div>
                  </div>
                )}
              </div>
            );
          })}

          {companies.length === 0 && (
            <div className="text-center py-12" style={{ color: 'var(--landing-text-muted)' }}>
              <Heart className="w-10 h-10 mx-auto mb-3 opacity-50" strokeWidth={1.2} />
              <p className="text-[14px] font-medium" style={{ color: 'var(--landing-text)' }}>Your shortlist is empty</p>
              <p className="text-[14px] mt-1 max-w-[260px] mx-auto leading-relaxed">
                Save companies from Explore or Matches to track them here.
              </p>
            </div>
          )}
      </div>
    </div>
  );
}

// Re-export SavedCompany type for consumers
export type { SavedCompany };
