// frontend/components/opportunities/OpportunityJobsSection.tsx
// Collapsible jobs section for OpportunityCard (kanban only)

'use client';

import React, { memo, useCallback, useMemo } from 'react';
import { Briefcase, ChevronDown, ChevronUp, Loader2, Users, Bell } from 'lucide-react';
import InlineJobCard, { InlineJob } from '../dashboard/InlineJobCard';
import { Button } from '@/components/ui/button';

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
  /** Tier C / jobs disabled: same Job Matches dropdown; expand to show message + Connect / Alert Me. */
  tierViewJobsDisabled?: boolean;
  /** Explainer when tierViewJobsDisabled */
  jobsTierBlockedMessage?: string;
  compact?: boolean;
}

function OpportunityJobsSection({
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
  const panelId = useMemo(() => `${companyName.replace(/\s+/g, '-').toLowerCase()}-jobs-panel`, [companyName]);
  const getAppliedJobKey = useCallback((job: InlineJob): string => job.db_job_id ?? job.id, []);

  const blockedHint =
    jobsTierBlockedMessage ?? 'No matching roles for your profile right now.';

  /** Collapsed row copy for Tier C — matches typical one-line summary */
  const tierBlockedSummary = 'No matching jobs for your profile';

  // Handle toggle click - fetch jobs if not already loaded (skipped when jobs list is disabled)
  const handleToggle = useCallback((e: React.MouseEvent) => {
    e.stopPropagation(); // Prevent card click

    if (
      !tierViewJobsDisabled &&
      !isExpanded &&
      jobCount === 0 &&
      !jobsLoading &&
      onFetchJobs
    ) {
      onFetchJobs();
    }

    onToggle?.();
  }, [isExpanded, jobCount, jobsLoading, onFetchJobs, onToggle, tierViewJobsDisabled]);

  return (
    <div
      className={`shrink-0 border-t border-border-light ${compact ? 'mt-1.5 pt-2.5' : 'mt-3 pt-4'}`}
      aria-label={tierViewJobsDisabled ? `${companyName}: ${blockedHint}` : undefined}
    >
      {/* Jobs Header - Always visible */}
      <Button
        variant="ghost"
        type="button"
        onClick={handleToggle}
        aria-expanded={isExpanded}
        aria-controls={panelId}
        className={`group flex w-full items-stretch justify-between text-left focus:outline-none focus:ring-1 focus:ring-ring h-auto p-0 hover:bg-transparent [&_svg]:size-auto ${
          compact ? 'min-h-[52px]' : 'min-h-[56px]'
        }`}
      >
        <div className="flex min-w-0 flex-1 items-center gap-2">
          <div
            className={`flex h-6 w-6 shrink-0 items-center justify-center rounded-lg bg-accent/50 text-primary ${
              compact ? 'scale-90' : ''
            }`}
          >
            <Briefcase className="h-3.5 w-3.5" />
          </div>
          <div className="flex min-w-0 flex-col">
            <span
              className={`font-bold uppercase tracking-wider text-primary font-card leading-none ${compact ? 'text-[9px]' : 'text-[10px]'}`}
            >
              Job Matches
            </span>
            <div
              className={
                compact
                  ? 'mt-0.5 flex min-h-[1rem] items-center'
                  : 'mt-1 flex min-h-[3rem] items-center'
              }
            >
              <span
                className={`line-clamp-2 w-full font-semibold leading-snug text-muted-foreground ${
                  compact ? 'text-[11px]' : 'text-[12px]'
                }`}
              >
                {tierViewJobsDisabled
                  ? tierBlockedSummary
                  : jobCount > 0
                    ? `${jobCount} Role${jobCount !== 1 ? 's' : ''} Available`
                    : jobsLoading
                      ? 'Discovering roles...'
                      : 'Browse openings'}
              </span>
            </div>
          </div>
        </div>

        <div className="flex shrink-0 items-center pr-3">
          <div className="flex h-7 w-7 items-center justify-center">
            {!tierViewJobsDisabled && jobsLoading ? (
              <Loader2 className="h-4 w-4 text-primary animate-spin opacity-50" />
            ) : (
              <div
                className={`rounded-full p-1 group-hover:bg-background bg-blue-200/50 hover:bg-blue-200/70 transition-colors ${isExpanded ? 'bg-background' : ''}`}
              >
                {isExpanded ? (
                  <ChevronUp className="h-3.5 w-3.5 text-muted-foreground" />
                ) : (
                  <ChevronDown className="h-3.5 w-3.5 text-muted-foreground" />
                )}
              </div>
            )}
          </div>
        </div>
      </Button>

      {/* Expanded: Tier C = message + CTAs; else jobs list / empty state */}
      {isExpanded && (
        <div id={panelId} className="mt-3 space-y-2">
          {tierViewJobsDisabled ? (
            <div className="space-y-3 pl-8">
              <p
                className={`leading-relaxed font-medium font-card text-muted-foreground ${compact ? 'text-[11px]' : 'text-[12px]'}`}
              >
                {blockedHint}
              </p>
              {(onConnectAnyway || onSaveForAlerts) && (
                <div className="grid grid-cols-2 gap-2 mt-1">
                  {onConnectAnyway && (
                    <Button
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation();
                        onConnectAnyway();
                      }}
                      className={`flex min-h-[40px] cursor-pointer items-center justify-center gap-1.5 rounded-full font-bold text-white shadow-sm hover:opacity-90 active:scale-95 sm:min-h-[44px] font-card bg-primary h-auto [&_svg]:size-auto ${
                        compact ? 'px-2 py-2 text-[10px]' : 'px-3 py-2.5 text-[11px]'
                      }`}
                    >
                      <Users className="h-3.5 w-3.5 shrink-0 opacity-90" aria-hidden />
                      <span className="truncate leading-tight uppercase tracking-wider">Connect</span>
                    </Button>
                  )}
                  {onSaveForAlerts && (
                    <Button
                      variant="outline"
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation();
                        onSaveForAlerts();
                      }}
                      className={`flex min-h-[40px] cursor-pointer items-center justify-center gap-1.5 rounded-full border font-bold shadow-sm hover:bg-background active:scale-95 sm:min-h-[44px] font-card border-landing-border text-landing-text bg-card h-auto [&_svg]:size-auto ${
                        compact ? 'px-2 py-2 text-[10px]' : 'px-3 py-2.5 text-[11px]'
                      }`}
                    >
                      <Bell className="h-3.5 w-3.5 shrink-0 opacity-80" aria-hidden />
                      <span className="truncate leading-tight uppercase tracking-wider">Alert Me</span>
                    </Button>
                  )}
                </div>
              )}
            </div>
          ) : jobsLoading ? (
            <div className="flex items-center justify-start py-4 pl-8 text-muted-foreground">
              <Loader2 className="w-4 h-4 animate-spin mr-2" />
              <span className="text-sm">Loading jobs...</span>
            </div>
          ) : jobCount === 0 ? (
            <div className="text-left py-4 pl-8">
              <p className="text-sm mb-3 text-muted-foreground">No matching jobs found right now</p>
              {(onConnectAnyway || onSaveForAlerts) && (
                <div className="flex items-center justify-start gap-2">
                  {onConnectAnyway && (
                    <Button
                      variant="ghost"
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation();
                        onConnectAnyway();
                      }}
                      className="text-xs cursor-pointer bg-primary-light text-primary px-3 py-1.5 rounded-md hover:bg-accent font-medium flex items-center gap-1 h-auto [&_svg]:size-auto"
                    >
                      <Users className="w-4 h-4" />
                      Connect Anyway
                    </Button>
                  )}
                  {onSaveForAlerts && (
                    <Button
                      variant="ghost"
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation();
                        onSaveForAlerts();
                      }}
                      className="text-xs cursor-pointer px-3 py-1.5 rounded-md font-medium flex items-center gap-1 bg-border-light text-secondary-foreground h-auto [&_svg]:size-auto"
                    >
                      <Bell className="w-4 h-4" />
                      Alert Me
                    </Button>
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
                isApplied={appliedJobs.has(getAppliedJobKey(job))}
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

export default memo(OpportunityJobsSection);
