// frontend/components/opportunities/OpportunityCard.tsx

'use client';

import React, { useState, useRef, useCallback } from 'react';
import { ExternalLink, Calendar, Briefcase } from 'lucide-react';
import { motion, useMotionValue, useMotionTemplate } from 'framer-motion';
import OpportunityCardHeader from './OpportunityCardHeader';
import OpportunityValueSection from './OpportunityValueSection';
import OpportunityDetailsSection from './OpportunityDetailsSection';
import OpportunityJobsSection from './OpportunityJobsSection';
import { getTierColorScheme } from './tierTheme';
import type { OpportunityCardProps, Company } from './types';

export default function OpportunityCard({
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
  const cardRef = useRef<HTMLDivElement>(null);

  // Spotlight mouse tracking with motion values (high performance)
  const mouseX = useMotionValue(0);
  const mouseY = useMotionValue(0);

  const handleMouseMove = ({ currentTarget, clientX, clientY }: React.MouseEvent) => {
    const { left, top } = currentTarget.getBoundingClientRect();
    mouseX.set(clientX - left);
    mouseY.set(clientY - top);
  };

  // Determine card type and get tier-based color scheme
  // Story 5: industry can be omitted; use type fallback for company detection.
  const isCompany = opportunity.type === 'company' || 'industry' in opportunity;
  const co = isCompany ? (opportunity as Company) : undefined;
  const tierForTheme = co
    ? co.match_quality || (co.tier === 'C' ? 'explore' : co.tier)
    : undefined;
  const colorScheme = getTierColorScheme(tierForTheme);

  // Extract "why you'd fit" from various sources
  const getWhyYouFit = (): string | undefined => {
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
  };

  // Extract positioning advice
  const getPositioningAdvice = (): string[] | undefined => {
    if (opportunity.positioningAdvice) {
      return opportunity.positioningAdvice;
    }

    if (isCompany) {
      const company = opportunity as Company;
      return company.positioning_advice;
    }

    return undefined;
  };

  const whyYouFit = getWhyYouFit();
  const positioningAdvice = getPositioningAdvice();

  // Extract "Why this works" (Week 3: E→P→I graph-based explanation)
  const getWhyThisWorks = (): string | undefined => {
    if (!isCompany) return undefined;
    const company = opportunity as Company;
    return company.why_this_works;
  };
  const whyThisWorks = getWhyThisWorks();

  // Extract industry fit data for graph enrich display
  // Priority: graph_why/graph_score (Week 1) > career_intelligence.industry_fit (legacy)
  const getIndustryFitData = () => {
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
  };
  const { explanation: industryFitExplanation, share: industryFitShare } = getIndustryFitData();

  // Handle save with loading state
  const handleSave = async (opp: typeof opportunity) => {
    if (!onSave) return;

    setIsSaving(true);
    try {
      await onSave(opp);
    } finally {
      setIsSaving(false);
    }
  };

  // Handle card click
  const handleCardClick = () => {
    if (onCardClick) {
      onCardClick();
    } else if (opportunity.website) {
      window.open(opportunity.website, '_blank', 'noopener,noreferrer');
    }
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' || e.key === ' ') {
      e.preventDefault();
      handleCardClick();
    }
  };

  return (
    <div
      ref={cardRef}
      onMouseMove={handleMouseMove}
      onClick={handleCardClick}
      onKeyDown={handleKeyDown}
      tabIndex={0}
      role="button"
      aria-label={`View ${opportunity.name} - Company`}
      className={`relative flex flex-col rounded-2xl p-[2px] cursor-pointer transition-all duration-300 group hover:z-50 focus-within:z-50 ${
        isSelected ? 'ring-2 ring-[var(--color-accent)] ring-offset-2 ring-offset-white shadow-xl translate-y-[-1px] z-20' : 'hover:shadow-md'
      } ${
        !isExpanded
          ? compact
            ? 'h-fit max-h-none w-full min-w-0 [align-self:start]'
            : 'min-h-[440px] h-full'
          : 'z-30 h-auto w-full min-w-0 self-start'
      }`}
      style={{
        backgroundColor: 'var(--color-border-light)', // Subtle base border
      }}
    >
      {/* 
        Spotlight Gradient Border 
        - Only visible on hover
        - Follows mouse with a radial mask 
        - Uses the darker, richer tier colors
      */}
      <motion.div
        className={`absolute inset-0 z-0 rounded-2xl bg-gradient-to-br ${colorScheme.glowGradient} opacity-0 transition-opacity duration-300 group-hover:opacity-100`}
        style={{
          maskImage: useMotionTemplate`radial-gradient(120px circle at ${mouseX}px ${mouseY}px, black 0%, transparent 100%)`,
          WebkitMaskImage: useMotionTemplate`radial-gradient(120px circle at ${mouseX}px ${mouseY}px, black 0%, transparent 100%)`,
        }}
      />

      {/* Static Subtle Border Overlay - provides a very faint baseline color */}
      <div
        className={`absolute inset-0 z-0 rounded-2xl bg-gradient-to-br ${colorScheme.glowGradient} opacity-[0.04]`}
      />

      {/* Internal Delete Button - SaaS Grade */}
      {onDelete && (
        <button
          onClick={(e) => {
            e.stopPropagation();
            onDelete();
          }}
          aria-label="Remove company"
          className="absolute top-3 right-4 z-30 flex h-6 w-6 items-center justify-center rounded-full bg-white/90 text-gray-400 opacity-0 shadow-sm transition-all hover:bg-red-50 hover:text-red-600 group-hover:opacity-100"
          title="Remove from list"
        >
          <span className="text-[14px] leading-none">✕</span>
        </button>
      )}

      {/* Inner white card — all card content lives here */}
      <div
        className={`relative z-10 flex flex-col rounded-[14px] bg-white ${
          compact ? 'h-fit w-full gap-1 p-2.5' : 'min-h-0 flex-1 gap-3 p-5'
        }`}
      >

        {/* Header - includes status dropdown for saved companies */}
        <OpportunityCardHeader
          opportunity={opportunity}
          onSave={onSave ? handleSave : undefined}
          isSaved={isSaved}
          isSaving={isSaving}
          showGraphEnrich={showGraphEnrich}
          companyStatus={companyStatus}
          onStatusChange={onStatusChange}
          compact={compact}
        />

        {/* Value Section */}
        <OpportunityValueSection
          description={opportunity.description}
          whyYouFit={whyYouFit}
          positioningAdvice={positioningAdvice}
          tier={tierForTheme}
          isExpanded={isExpanded}
          industryFitExplanation={industryFitExplanation}
          industryFitShare={industryFitShare}
          showGraphEnrich={showGraphEnrich}
          showMatchReasonsProminent={showMatchReasonsProminent}
          whyThisWorks={whyThisWorks}
          compact={compact}
          hideValueHeadings={hideValueHeadings}
        />

        {/* Collapsible Details */}
        <OpportunityDetailsSection
          opportunity={opportunity}
          isExpanded={isExpanded}
          onToggle={() => setIsExpanded(!isExpanded)}
          showGraphEnrich={showGraphEnrich}
          compact={compact}
        />

        {/* Dates + Website Row (Kanban only) - Sticks to bottom */}
        {showSavedDate && (
          <div 
            className={`border-t border-dotted mt-auto space-y-3 ${compact ? 'pt-3' : 'pt-4'}`} 
            style={{ borderColor: 'var(--color-border-light)' }}
          >
            {/* Activity badges row - shows contacted/applied dates with Kickers */}
            {(contactedAt || appliedAt) && companyStatus && companyStatus !== 'interested' && (
              <div className="flex items-center gap-3 flex-wrap">
                {contactedAt && (
                  <div className="flex flex-col">
                    <span 
                      className="font-bold uppercase tracking-wider text-[10px] text-violet-400 mb-0.5"
                      style={{ fontFamily: 'var(--font-family-card)' }}
                    >
                      Contacted
                    </span>
                    <span 
                      className="text-[12px] text-violet-700 font-semibold"
                      style={{ fontFamily: 'var(--font-family-card)' }}
                    >
                      {new Date(contactedAt).toLocaleDateString(undefined, { month: 'short', day: 'numeric', year: 'numeric' })}
                    </span>
                  </div>
                )}
                {appliedAt && (
                  <div className="flex flex-col border-l border-gray-100 pl-3">
                    <span 
                      className="font-bold uppercase tracking-wider text-[10px] text-blue-400 mb-0.5"
                      style={{ fontFamily: 'var(--font-family-card)' }}
                    >
                      Applied
                    </span>
                    <span 
                      className="text-[12px] text-blue-700 font-semibold"
                      style={{ fontFamily: 'var(--font-family-card)' }}
                    >
                      {new Date(appliedAt).toLocaleDateString(undefined, { month: 'short', day: 'numeric', year: 'numeric' })}
                    </span>
                  </div>
                )}
              </div>
            )}

            {/* Saved Date + Website Row - Elegant Footer */}
            <div className={`flex items-center justify-between opacity-80 ${compact ? 'text-[10px]' : 'text-[12px]'}`}>
              <div className="flex items-center gap-1.5 text-gray-400 font-medium">
                <Calendar className="w-3.5 h-3.5" />
                <span style={{ fontFamily: 'var(--font-family-card)' }}>
                  {savedDate ? `Added ${new Date(savedDate).toLocaleDateString(undefined, { month: 'short', day: 'numeric' })}` : 'Added recently'}
                </span>
              </div>
              {opportunity.website && (
                <a
                  href={opportunity.website}
                  target="_blank"
                  rel="noopener noreferrer"
                  onClick={(e) => e.stopPropagation()}
                  className="flex items-center gap-1.5 text-blue-500 hover:text-blue-600 font-bold transition-colors group/link"
                  style={{ fontFamily: 'var(--font-family-card)' }}
                >
                  <span className="group-hover/link:underline underline-offset-2">Visit Website</span>
                  <ExternalLink className="w-3 h-3" />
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
