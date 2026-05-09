// frontend/components/opportunities/OpportunityCard.tsx

'use client';

import React, { memo, useCallback, useMemo, useState } from 'react';
import { ExternalLink, Calendar } from 'lucide-react';
import OpportunityCardHeader from './OpportunityCardHeader';
import OpportunityValueSection from './OpportunityValueSection';
import OpportunityDetailsSection from './OpportunityDetailsSection';
import { Button } from '@/components/ui/button';
import OpportunityJobsSection from './OpportunityJobsSection';
import type { OpportunityCardProps, Company } from './types';

function OpportunityCard({
  opportunity,
  onSave,
  isSaved = false,
  onCardClick,
  showGraphEnrich,
  showMatchReasonsProminent = false,
  // Kanban-specific props
  showJobsSection = false,
  showSavedDate = false,
  savedDate,
  jobs,
  jobsLoading,
  appliedJobs,
  onFetchJobs,
  onToggleJobs,
  isJobsExpanded,
  onConnectFirst,
  onApplyTrack,
  onConnectAnyway,
  onSaveForAlerts,
  onDelete,
  // Phase 1 Tracking props
  companyStatus,
  contactedAt,
  appliedAt,
  onStatusChange,
  compact = false,
  tierViewJobsDisabled = false,
  jobsTierBlockedMessage,
  hideValueHeadings = false,
  isSelected = false,
}: OpportunityCardProps) {
  const [isExpanded, setIsExpanded] = useState(false);
  const [isSaving, setIsSaving] = useState(false);
  /** Matches grid: compact + prominent. Shortlist/Kanban: compact + saved — same value layout, without fixed stacked card height. */
  const prominentMatchValueSection = showMatchReasonsProminent || (compact && isSaved);
  const stackedCompact = compact && showMatchReasonsProminent;

  // Determine card type and get tier-based color scheme
  // Story 5: industry can be omitted; use type fallback for company detection.
  const isCompany = useMemo(() => opportunity.type === 'company' || 'industry' in opportunity, [opportunity]);
  const co = useMemo(() => isCompany ? (opportunity as Company) : undefined, [isCompany, opportunity]);
  const tierForTheme = co
    ? co.match_quality || (co.tier === 'C' ? 'explore' : co.tier)
    : undefined;

  // Extract "why you match" from various sources
  const whyYouFit = useMemo((): string | undefined => {
    if (opportunity.whyYouFit) {
      return opportunity.whyYouFit;
    }

    if (isCompany) {
      const company = opportunity as Company;
      if (company.match_reasons && company.match_reasons.length > 0) {
        return company.match_reasons[0];
      }
    }

    return undefined;
  }, [isCompany, opportunity]);

  // Extract "Why this works" (Week 3: E→P→I graph-based explanation)
  const whyThisWorks = useMemo((): string | undefined => {
    if (!isCompany) return undefined;
    const company = opportunity as Company;
    return company.why_this_works;
  }, [isCompany, opportunity]);

  // Extract industry fit data for graph enrich display
  // Priority: graph_why/graph_score (Week 1) > career_intelligence.industry_fit (legacy)
  const { explanation: industryFitExplanation, share: industryFitShare } = useMemo(() => {
    if (!isCompany) return { explanation: undefined, share: undefined };
    const company = opportunity as Company;

    // ============================================================
    // GRAPH RANKING FIELDS (Week 1: Ontology-Powered Ranking)
    // Use graph_score/graph_why directly if available
    // ============================================================
    if (company.graph_score !== undefined && company.graph_score > 0) {
      return {
        explanation: company.graph_why,
        share: company.graph_score,
      };
    }

    // Legacy fallback: career_intelligence.industry_fit
    const industryFit = company.career_intelligence?.industry_fit;
    return {
      explanation: industryFit?.explanation,
      share: industryFit?.employment_share ?? undefined,
    };
  }, [isCompany, opportunity]);

  // Handle save with loading state
  const handleSave = useCallback(async (opp: typeof opportunity) => {
    if (!onSave) return;

    setIsSaving(true);
    try {
      await onSave(opp);
    } finally {
      setIsSaving(false);
    }
  }, [onSave]);

  // Handle card click
  const handleCardClick = useCallback(() => {
    if (onCardClick) {
      onCardClick();
    } else if (opportunity.website) {
      window.open(opportunity.website, '_blank', 'noopener,noreferrer');
    }
  }, [onCardClick, opportunity.website]);

  const handleKeyDown = useCallback((e: React.KeyboardEvent) => {
    if (e.key === 'Enter' || e.key === ' ') {
      e.preventDefault();
      handleCardClick();
    }
  }, [handleCardClick]);

  const handleDetailsToggle = useCallback(() => {
    setIsExpanded(prev => !prev);
  }, []);

  const handleSaveCurrentOpportunity = useCallback(() => {
    void handleSave(opportunity);
  }, [handleSave, opportunity]);

  return (
    <div
      onClick={handleCardClick}
      onKeyDown={handleKeyDown}
      tabIndex={0}
      role="button"
      aria-label={`View ${opportunity.name} - Company`}
      className={`relative flex flex-col mt-2 overflow-hidden bg-card cursor-pointer transition-all duration-200 group hover:z-30 focus-within:z-30 focus:outline-none ${
        stackedCompact ? 'rounded-[8px]' : 'rounded-md'
      } border-2 ${
        isSelected
          ? 'z-20 -translate-y-0.5 border-primary ring-2 ring-primary/15 ring-offset-2 ring-offset-card [box-shadow:0_14px_36px_var(--color-accent-shadow-strong)]'
          : 'border-ui-border-cool [box-shadow:0_4px_18px_var(--color-panel-shadow-soft)] hover:-translate-y-0.5 hover:border-primary hover:[box-shadow:0_14px_34px_var(--color-accent-shadow-soft)]'
      } ${
        !isExpanded
          ? stackedCompact && !isSaved
            ? 'h-[340px] w-full min-w-0'
            : compact && isSaved
            // Shortlist (saved) cards: fixed collapsed height so every card
            // in the row matches, with the value section absorbing slack.
            // We avoid grid `stretch` here because that would make collapsed
            // siblings grow when one card is expanded to its full content.
            ? 'h-[360px] w-full min-w-0 [align-self:start]'
            : compact
            ? 'h-fit max-h-none w-full min-w-0 [align-self:start]'
            : 'min-h-[440px] h-full'
          : 'z-30 h-auto w-full min-w-0 self-start'
      }`}
    >
      {/* Internal delete button */}
      {onDelete && (
        <Button
          variant="ghost"
          size="icon"
          onClick={(e) => {
            e.stopPropagation();
            onDelete();
          }}
          aria-label="Remove company"
          className="absolute top-4 right-4 z-20 flex h-7 w-7 items-center justify-center rounded-full border border-ui-border-cool bg-card/95 text-muted-foreground opacity-0 shadow-sm transition-opacity hover:bg-destructive-light hover:text-destructive group-hover:opacity-100"
          title="Remove from list"
        >
          <span className="text-[14px] leading-none">✕</span>
        </Button>
      )}

      {/* Inner content */}
      <div
        className={`relative z-10 flex flex-col ${
          stackedCompact
            ? 'min-h-0 h-full flex-1 gap-5 p-5 sm:p-6'
            : compact
              ? 'h-fit w-full gap-2 p-3'
              : 'min-h-0 flex-1 gap-4 p-5 sm:p-6'
        }`}
      >

        {/* Header - includes status dropdown for saved companies */}
        <OpportunityCardHeader
          opportunity={opportunity}
          onSave={onSave ? handleSave : undefined}
          isSaved={isSaved}
          isSaving={isSaving}
          companyStatus={companyStatus}
          onStatusChange={onStatusChange}
          compact={compact}
          stackedCompact={stackedCompact}
        />

        {/* Value Section.
            On collapsed shortlist cards we wrap with flex-1 so the section
            absorbs the row-stretch slack: shorter "Why You Match" text gets
            empty space below it, taller text fills naturally, and the bottom
            sections (View Insights / Job Matches) stay aligned across cards. */}
        <div className={compact && isSaved && !isExpanded ? 'flex-1 min-h-0 flex flex-col' : 'contents'}>
          <OpportunityValueSection
            description={opportunity.description}
            whyYouFit={whyYouFit}
            tier={tierForTheme}
            isExpanded={isExpanded}
            industryFitExplanation={industryFitExplanation}
            industryFitShare={industryFitShare}
            showGraphEnrich={showGraphEnrich}
            showMatchReasonsProminent={prominentMatchValueSection}
            whyThisWorks={whyThisWorks}
            compact={compact}
            stackedCompact={stackedCompact}
            hideValueHeadings={hideValueHeadings}
          />
        </div>

        {/* Collapsible Details */}
        <OpportunityDetailsSection
          opportunity={opportunity}
          isExpanded={isExpanded}
          onToggle={handleDetailsToggle}
          showGraphEnrich={showGraphEnrich}
          compact={compact}
          stackedCompact={stackedCompact}
          isSaved={isSaved}
          onSaveClick={onSave ? handleSaveCurrentOpportunity : undefined}
          hideInsightsOpenRoles={isSaved && showJobsSection}
        />

        {/* Dates + Website Row (Kanban only) - Sticks to bottom */}
        {showSavedDate && (
          <div 
            className={`border-t border-dotted mt-auto space-y-3 border-border-light ${compact ? 'pt-3' : 'pt-4'}`}
          >
            {/* Activity badges row - shows contacted/applied dates with Kickers */}
            {(contactedAt || appliedAt) && companyStatus && companyStatus !== 'interested' && (
              <div className="flex items-center gap-3 flex-wrap">
                {contactedAt && (
                  <div className="flex flex-col">
                    <span
                      className="font-bold uppercase tracking-wider text-[10px] text-violet-400 mb-0.5 font-card"
                    >
                      Contacted
                    </span>
                    <span
                      className="text-[12px] text-violet-700 font-semibold font-card"
                    >
                      {new Date(contactedAt).toLocaleDateString(undefined, { month: 'short', day: 'numeric', year: 'numeric' })}
                    </span>
                  </div>
                )}
                {appliedAt && (
                  <div className="flex flex-col border-l pl-3 border-border-light">
                    <span
                      className="font-bold uppercase tracking-wider text-[10px] text-blue-400 mb-0.5 font-card"
                    >
                      Applied
                    </span>
                    <span
                      className="text-[12px] text-blue-700 font-semibold font-card"
                    >
                      {new Date(appliedAt).toLocaleDateString(undefined, { month: 'short', day: 'numeric', year: 'numeric' })}
                    </span>
                  </div>
                )}
              </div>
            )}

            {/* Saved Date + Website Row - Elegant Footer */}
            <div className={`flex items-center justify-between opacity-80 ${compact ? 'text-[10px]' : 'text-[12px]'}`}>
              <div className="flex items-center gap-1.5 font-medium text-muted-foreground">
                <Calendar className="w-3.5 h-3.5" />
                <span className="font-card">
                  {savedDate ? `Added ${new Date(savedDate).toLocaleDateString(undefined, { month: 'short', day: 'numeric' })}` : 'Added recently'}
                </span>
              </div>
              {opportunity.website && (
                <a
                  href={opportunity.website}
                  target="_blank"
                  rel="noopener noreferrer"
                  onClick={(e) => e.stopPropagation()}
                  className="flex items-center gap-1.5 text-blue-500 hover:text-blue-600 font-bold transition-colors group/link font-card"
                >
                  <span className="group-hover/link:underline underline-offset-2">Visit Website</span>
                  <ExternalLink className="w-4 h-4" />
                </a>
              )}
            </div>
          </div>
        )}

        {/* Jobs Section (Kanban only) */}
        {showJobsSection && (
          <OpportunityJobsSection
            companyName={opportunity.name}
            jobs={jobs}
            jobsLoading={jobsLoading}
            appliedJobs={appliedJobs}
            isExpanded={isJobsExpanded}
            onToggle={onToggleJobs}
            onFetchJobs={onFetchJobs}
            onConnectFirst={onConnectFirst}
            onApplyTrack={onApplyTrack}
            onConnectAnyway={onConnectAnyway}
            onSaveForAlerts={onSaveForAlerts}
            tierViewJobsDisabled={tierViewJobsDisabled}
            jobsTierBlockedMessage={jobsTierBlockedMessage}
            compact={compact}
          />
        )}
      </div>
    </div>
  );
}

export default memo(OpportunityCard);
