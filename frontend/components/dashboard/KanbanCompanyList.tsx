// frontend/components/dashboard/KanbanCompanyList.tsx
// MY COMPANIES panel - uses shared OpportunityCard for unified design across contexts

import React from 'react';
import { Heart } from 'lucide-react';
import OpportunityCard from '../opportunities/OpportunityCard';
import { mapSavedCompanyToOpportunity, type SavedCompany } from '../opportunities/mappers';
import { isViewJobsDisabled } from '../opportunities/TierBadge';
import type { InlineJob } from './InlineJobCard';
import type { MatchingJob } from '../opportunities/types';
import { Button } from '@/components/ui/button';

/**
 * Maps a saved MatchingJob (from tiering service) to InlineJob format (for display).
 * This avoids re-fetching jobs that were already matched during save.
 */
function mapMatchingJobToInlineJob(job: MatchingJob, companyName: string): InlineJob {
  return {
    id: job.id,
    db_job_id: job.id,
    company_id: job.company_id,
    title: job.title,
    description: job.description || '',
    company: companyName,
    categories: job.categories,
    seniority: job.seniority,
    onet_occupation: job.onet_occupation,
    location: job.location,
    location_data: job.location_data,
    salary: job.salary,
    salary_min_usd: job.salary_min_usd,
    salary_max_usd: job.salary_max_usd,
    relevance_reason: job.relevance_reason,
    posted_at: job.posted_at,         // When job was originally posted
    last_seen_at: job.last_seen_at,   // When PredictLeads last verified
    source_url: job.source_url,       // LinkedIn/external URL from DB
  };
}

// Company status type (flow: interested → contacted → applied → ...)
type CompanyStatus = 'interested' | 'contacted' | 'applied' | 'interviewing' | 'offer' | 'rejected' | 'withdrawn' | 'accepted';

function legacyTierLetter(t: string | undefined): 'A' | 'B' | 'C' | undefined {
  return t === 'A' || t === 'B' || t === 'C' ? t : undefined;
}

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
  /** When true, clicking the card opens Connect (first job if any, else Connect anyway). */
  openConnectOnCardClick?: boolean;
  /** Highlights the card that has the Connect panel open. */
  selectedCompanyId?: string | null;
  /** When true, prospect column is narrow (split with Connect) — use fewer, wider columns. */
  splitWithDetail?: boolean;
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
  openConnectOnCardClick = false,
  selectedCompanyId = null,
  splitWithDetail = false,
}: KanbanCompanyListProps) {
  // Determine if a company can show jobs
  // TIER INVARIANT: Tier A (role matches) and Tier B (skills matches) show jobs.
  // Only Tier C (no matches / unverified) uses "Connect Anyway" workflow.
  const canShowJobs = (company: SavedCompany): boolean => {
    if (!company?.company_data) return false;

    // Use the shared isViewJobsDisabled helper as single source of truth
    const disabled = isViewJobsDisabled({
      match_quality: company.company_data.match_quality,
      tier: legacyTierLetter(company.company_data.tier),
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
              <Button variant="ghost" onClick={onClearAll} className="text-[14px] leading-none hover:opacity-80 hover:bg-transparent h-auto p-0" style={{ color: 'var(--landing-text-muted)' }} title="Remove all">Clear all</Button>
            )}
            <span className="text-[14px] tabular-nums" style={{ color: 'var(--landing-text-muted)' }}>{companies.length}</span>
          </div>
        </div>
      )}

      {/* Fewer columns when split with Connect (half-width); full width uses denser grid */}
      <div
        className={`grid items-start gap-3 p-2 ${
          splitWithDetail ? 'grid-cols-1' : 'grid-cols-1 sm:grid-cols-2 lg:grid-cols-3'
        }`}
      >
          {companies.map(company => {
            if (!company?.company_data) return null;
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

            const isSelected = selectedCompanyId != null && selectedCompanyId === company.id;

            return (
              <OpportunityCard
                key={company.id}
                opportunity={opportunity}
                isSaved={true}
                isSelected={isSelected}
                compact={true}
                hideValueHeadings={true}
                onCardClick={() => {
                  if (openConnectOnCardClick) {
                    if (showJobs && jobs.length > 0) {
                      onConnectFirst(company, jobs[0]);
                    } else {
                      onConnectAnyway(company);
                    }
                  }
                }}
                showJobsSection={true}
                tierViewJobsDisabled={!showJobs}
                jobsTierBlockedMessage={
                  company.company_data.match_quality === 'explore'
                    ? 'No matching jobs for your profile'
                    : 'Jobs unavailable'
                }
                showSavedDate={false}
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
            );
          })}

          {companies.length === 0 && (
            <div className="col-span-full text-center py-12" style={{ color: 'var(--landing-text-muted)' }}>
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
