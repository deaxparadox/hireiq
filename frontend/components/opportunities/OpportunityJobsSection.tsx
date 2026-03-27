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
        className={`border-t border-gray-100 mt-auto ${compact ? 'pt-3' : 'pt-4'}`}
        aria-label={`${companyName}: ${blockedHint}`}
      >
        <div className="flex items-center gap-1.5 mb-2.5 opacity-60">
          <Briefcase className={`${compact ? 'h-3 w-3' : 'h-3.5 w-3.5'} text-gray-400`} />
          <span 
            className={`font-bold uppercase tracking-wider text-gray-400 ${compact ? 'text-[9px]' : 'text-[10px]'}`}
            style={{ fontFamily: 'var(--font-family-card)' }}
          >
            Job Matches
          </span>
        </div>
        <p
          className={`mb-2 leading-relaxed text-gray-500 font-medium italic ${compact ? 'text-[11px] min-h-[40px]' : 'text-[12px] min-h-[44px]'}`}
          style={{ fontFamily: 'var(--font-family-card)' }}
        >
          {blockedHint}
        </p>
        <div className="grid grid-cols-2 gap-2">
          {onConnectAnyway && (
            <button
              type="button"
              onClick={(e) => {
                e.stopPropagation();
                onConnectAnyway();
              }}
              className={`flex min-h-0 cursor-pointer items-center justify-center gap-1.5 rounded-lg font-bold text-white transition-all shadow-sm hover:opacity-90 active:scale-95 ${
                compact ? 'px-2 py-2 text-[10px]' : 'px-3 py-2.5 text-[11px]'
              }`}
              style={{ backgroundColor: 'var(--color-accent)', fontFamily: 'var(--font-family-card)' }}
            >
              <Users className="h-3.5 w-3.5 shrink-0 opacity-90" aria-hidden />
              <span className="truncate leading-tight uppercase tracking-wider">Connect</span>
            </button>
          )}
          {onSaveForAlerts && (
            <button
              type="button"
              onClick={(e) => {
                e.stopPropagation();
                onSaveForAlerts();
              }}
              className={`flex min-h-0 cursor-pointer items-center justify-center gap-1.5 rounded-lg border font-bold transition-all shadow-sm hover:bg-gray-50 active:scale-95 ${
                compact ? 'px-2 py-2 text-[10px]' : 'px-3 py-2.5 text-[11px]'
              }`}
              style={{
                borderColor: 'var(--landing-border)',
                color: 'var(--landing-text)',
                backgroundColor: 'var(--color-card)',
                fontFamily: 'var(--font-family-card)'
              }}
            >
              <Bell className="h-3.5 w-3.5 shrink-0 opacity-80" aria-hidden />
              <span className="truncate leading-tight uppercase tracking-wider">Alert Me</span>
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
    <div className={`border-t border-gray-100 mt-auto ${compact ? 'pt-3' : 'pt-4'}`}>
      {/* Jobs Header - Always visible */}
      <button
        onClick={handleToggle}
        className="group flex w-full items-center justify-between text-left focus:outline-none"
      >
        <div className="flex items-center gap-2">
          <div className={`w-6 h-6 rounded-lg bg-[var(--color-accent-subtle)]/50 flex items-center justify-center text-[var(--color-accent)] ${compact ? 'scale-90' : ''}`}>
            <Briefcase className="w-3.5 h-3.5" />
          </div>
          <div className="flex flex-col">
            <span 
              className={`font-bold uppercase tracking-wider text-[var(--color-accent)] ${compact ? 'text-[9px]' : 'text-[10px]'}`}
              style={{ fontFamily: 'var(--font-family-card)' }}
            >
              Job Matches
            </span>
            <span className={`font-semibold text-gray-500 leading-none ${compact ? 'text-[11px] mt-0.5' : 'text-[12px] mt-1'}`}>
              {jobCount > 0 ? (
                <>
                  {jobCount} Role{jobCount !== 1 ? 's' : ''} Available
                </>
              ) : jobsLoading ? (
                'Discovering roles...'
              ) : (
                'Browse openings'
              )}
            </span>
          </div>
        </div>

        <div className="flex items-center gap-2">
          {jobsLoading ? (
            <Loader2 className="w-4 h-4 text-[var(--color-accent)] animate-spin opacity-50" />
          ) : (
            <div className={`rounded-full p-1 group-hover:bg-gray-50 transition-colors ${isExpanded ? 'bg-gray-50' : ''}`}>
              {isExpanded ? (
                <ChevronUp className="w-3.5 h-3.5 text-gray-400" />
              ) : (
                <ChevronDown className="w-3.5 h-3.5 text-gray-400" />
              )}
            </div>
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
                      className="text-xs cursor-pointer bg-[var(--color-accent-light)] text-[var(--color-accent)] px-3 py-1.5 rounded-md hover:bg-[var(--color-accent-subtle)] transition-colors font-medium flex items-center gap-1"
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
                      className="text-xs cursor-pointer bg-gray-100 text-gray-700 px-3 py-1.5 rounded-md hover:bg-gray-200 transition-colors font-medium flex items-center gap-1"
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
