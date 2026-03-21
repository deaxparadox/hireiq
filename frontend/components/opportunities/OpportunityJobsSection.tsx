// frontend/components/opportunities/OpportunityJobsSection.tsx
// Collapsible jobs section for OpportunityCard (kanban only)

'use client';

import React from 'react';
import { Briefcase, ChevronDown, ChevronUp, Loader2, Users, Bell } from 'lucide-react';
import InlineJobCard, { InlineJob } from '../dashboard/InlineJobCard';

export interface OpportunityJobsSectionProps {
  companyName: string;
  jobs?: InlineJob[];
  jobsLoading?: boolean;
  appliedJobs?: Set<string>;
  isExpanded?: boolean;
  onToggle?: () => void;
  onFetchJobs?: () => void;
  onConnectFirst?: (job: InlineJob) => void;
  onApplyTrack?: (job: InlineJob) => void;
  // Fallback CTAs when no jobs found
  onConnectAnyway?: () => void;
  onSaveForAlerts?: () => void;
  /** Tier C / jobs disabled: show compact Jobs panel with CTAs only (no expand). */
  tierViewJobsDisabled?: boolean;
  /** Explainer when tierViewJobsDisabled */
  jobsTierBlockedMessage?: string;
  compact?: boolean;
}

export default function OpportunityJobsSection({
  companyName,
  jobs = [],
  jobsLoading = false,
  appliedJobs = new Set(),
  isExpanded = false,
  onToggle,
  onFetchJobs,
  onConnectFirst,
  onApplyTrack,
  onConnectAnyway,
  onSaveForAlerts,
  tierViewJobsDisabled = false,
  jobsTierBlockedMessage,
  compact = false,
}: OpportunityJobsSectionProps) {
  const jobCount = jobs.length;

  const blockedHint =
    jobsTierBlockedMessage ?? 'No matching roles for your profile right now.';

  // Tier C / jobs disabled: one border, no nested card or “Jobs” heading
  if (tierViewJobsDisabled) {
    return (
      <div
        className={`border-t border-gray-100 ${compact ? 'mt-1.5 pt-2' : 'mt-2 pt-2.5'}`}
        aria-label={`${companyName}: ${blockedHint}`}
      >
        <p
          className={`mb-2.5 leading-snug text-gray-500 ${compact ? 'text-[10px]' : 'text-[11px]'}`}
        >
          {blockedHint}
        </p>
        <div className="grid grid-cols-2 gap-1.5">
          {onConnectAnyway && (
            <button
              type="button"
              onClick={(e) => {
                e.stopPropagation();
                onConnectAnyway();
              }}
              className={`flex min-h-0 items-center justify-center gap-1 rounded-md font-medium text-white transition-opacity hover:opacity-90 ${
                compact ? 'px-2 py-1.5 text-[10px]' : 'px-2 py-2 text-xs'
              }`}
              style={{ backgroundColor: 'var(--color-accent)' }}
            >
              <Users className="h-3 w-3 shrink-0 opacity-90" aria-hidden />
              <span className="min-w-0 text-center leading-tight">Connect anyway</span>
            </button>
          )}
          {onSaveForAlerts && (
            <button
              type="button"
              onClick={(e) => {
                e.stopPropagation();
                onSaveForAlerts();
              }}
              className={`flex min-h-0 items-center justify-center gap-1 rounded-md border font-medium transition-colors ${
                compact ? 'px-2 py-1.5 text-[10px]' : 'px-2 py-2 text-xs'
              }`}
              style={{
                borderColor: 'var(--landing-border)',
                color: 'var(--landing-text)',
                backgroundColor: 'var(--color-card)',
              }}
            >
              <Bell className="h-3 w-3 shrink-0 opacity-80" aria-hidden />
              <span className="min-w-0 text-center leading-tight">Save for alerts</span>
            </button>
          )}
        </div>
      </div>
    );
  }

  // Handle toggle click - fetch jobs if not already loaded
  const handleToggle = (e: React.MouseEvent) => {
    e.stopPropagation(); // Prevent card click

    // If expanding and no jobs loaded yet, fetch them
    if (!isExpanded && jobCount === 0 && !jobsLoading && onFetchJobs) {
      onFetchJobs();
    }

    onToggle?.();
  };

  return (
    <div className={`border-t border-gray-100 ${compact ? 'mt-1.5 pt-2' : 'mt-3 pt-3'}`}>
      {/* Jobs Header - Always visible */}
      <button
        onClick={handleToggle}
        className="group flex w-full items-center justify-between text-left"
      >
        <div className="flex items-center gap-2">
          <Briefcase className="w-4 h-4 text-[var(--color-accent)]" />
          <span className={`font-medium text-gray-700 ${compact ? 'text-xs' : 'text-sm'}`}>
            {jobCount > 0 ? (
              <>
                {jobCount} matching job{jobCount !== 1 ? 's' : ''}
              </>
            ) : jobsLoading ? (
              'Loading jobs...'
            ) : (
              'View jobs'
            )}
          </span>
        </div>

        <div className="flex items-center gap-2">
          {jobsLoading ? (
            <Loader2 className="w-4 h-4 text-gray-400 animate-spin" />
          ) : (
            <span className="text-gray-400 group-hover:text-gray-600 transition-colors">
              {isExpanded ? (
                <ChevronUp className="w-4 h-4" />
              ) : (
                <ChevronDown className="w-4 h-4" />
              )}
            </span>
          )}
        </div>
      </button>

      {/* Jobs List - Only when expanded */}
      {isExpanded && (
        <div className="mt-3 space-y-2">
          {jobsLoading ? (
            <div className="flex items-center justify-center py-4 text-gray-500">
              <Loader2 className="w-5 h-5 animate-spin mr-2" />
              <span className="text-sm">Loading jobs...</span>
            </div>
          ) : jobCount === 0 ? (
            <div className="text-center py-4">
              <p className="text-sm text-gray-500 mb-3">No matching jobs found right now</p>
              {(onConnectAnyway || onSaveForAlerts) && (
                <div className="flex items-center justify-center gap-2">
                  {onConnectAnyway && (
                    <button
                      onClick={(e) => {
                        e.stopPropagation();
                        onConnectAnyway();
                      }}
                      className="text-xs bg-[var(--color-accent-light)] text-[var(--color-accent)] px-3 py-1.5 rounded-md hover:bg-[var(--color-accent-subtle)] transition-colors font-medium flex items-center gap-1"
                    >
                      <Users className="w-3 h-3" />
                      Connect Anyway
                    </button>
                  )}
                  {onSaveForAlerts && (
                    <button
                      onClick={(e) => {
                        e.stopPropagation();
                        onSaveForAlerts();
                      }}
                      className="text-xs bg-gray-100 text-gray-700 px-3 py-1.5 rounded-md hover:bg-gray-200 transition-colors font-medium flex items-center gap-1"
                    >
                      <Bell className="w-3 h-3" />
                      Alert Me
                    </button>
                  )}
                </div>
              )}
            </div>
          ) : (
            jobs.map((job) => (
              <InlineJobCard
                key={job.id}
                job={job}
                companyName={companyName}
                isApplied={appliedJobs.has(job.id)}
                onConnectFirst={(j) => onConnectFirst?.(j)}
                onApplyTrack={(j) => onApplyTrack?.(j)}
              />
            ))
          )}
        </div>
      )}
    </div>
  );
}
