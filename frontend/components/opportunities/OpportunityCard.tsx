// frontend/components/opportunities/OpportunityCard.tsx

'use client';

import React, { useState, useRef, useCallback } from 'react';
import { ExternalLink, Calendar, Briefcase } from 'lucide-react';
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
}: OpportunityCardProps) {
  const [isExpanded, setIsExpanded] = useState(false);
  const [isSaving, setIsSaving] = useState(false);
  const [glowVisible, setGlowVisible] = useState(false);
  const [glowPosition, setGlowPosition] = useState({ x: 0, y: 0 });
  const cardRef = useRef<HTMLDivElement>(null);

  // Mouse-tracking for glow effect
  const handleMouseMove = useCallback((e: React.MouseEvent) => {
    if (!cardRef.current) return;
    const bounds = cardRef.current.getBoundingClientRect();
    setGlowPosition({
      x: e.clientX - bounds.left,
      y: e.clientY - bounds.top,
    });
  }, []);

  // Determine card type and get tier-based color scheme
  const isCompany = 'industry' in opportunity;
  const tier = isCompany ? (opportunity as Company).tier : undefined;
  const colorScheme = getTierColorScheme(tier);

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
      onMouseEnter={() => setGlowVisible(true)}
      onMouseLeave={() => setGlowVisible(false)}
      onClick={handleCardClick}
      onKeyDown={handleKeyDown}
      tabIndex={0}
      role="button"
      aria-label={`View ${opportunity.name} - Company`}
      className="relative h-full min-h-0 flex flex-col rounded-2xl p-[2px] overflow-hidden cursor-pointer transition-shadow duration-500 group"
      style={{
        boxShadow: glowVisible
          ? `0 8px 40px ${colorScheme.glowShadow}, 0 2px 8px rgba(0,0,0,0.06)`
          : '0 1px 3px rgba(0,0,0,0.04), 0 6px 24px rgba(0,0,0,0.06)',
      }}
    >
      {/* Animated gradient blob — follows mouse cursor (desktop only) */}
      <div
        className={`pointer-events-none absolute z-0 transition-opacity duration-500 blur-2xl bg-gradient-to-r ${colorScheme.glowGradient} hidden md:block`}
        style={{
          width: 280,
          height: 280,
          top: glowPosition.y - 140,
          left: glowPosition.x - 140,
          opacity: glowVisible ? 0.6 : 0,
          borderRadius: '50%',
        }}
      />

      {/* Static gradient border — always subtly visible, intensifies on hover */}
      <div
        className={`absolute inset-0 z-0 rounded-2xl bg-gradient-to-br ${colorScheme.glowGradient} transition-opacity duration-500`}
        style={{ opacity: glowVisible ? colorScheme.glowHoverOpacity : colorScheme.glowStaticOpacity }}
      />

      {/* Inner white card — all card content lives here */}
      <div
        className={`relative z-10 flex h-full min-h-0 flex-col overflow-hidden rounded-[14px] bg-white ${
          compact ? 'gap-1 p-2.5' : 'gap-3 p-5'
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
          tier={tier}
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

        {/* Dates + Website Row (Kanban only) */}
        {showSavedDate && (
          <div className="pt-2 border-t space-y-2" style={{ borderColor: 'var(--color-border-light)' }}>
            {/* Activity badges row - shows contacted/applied dates */}
            {(contactedAt || appliedAt) && companyStatus && companyStatus !== 'interested' && (
              <div className="flex items-center gap-2 flex-wrap">
                {contactedAt && (
                  <div className="flex items-center gap-1 text-xs text-violet-600 bg-violet-50 px-2 py-0.5 rounded">
                    <span>📧</span>
                    <span>Contacted {new Date(contactedAt).toLocaleDateString()}</span>
                  </div>
                )}
                {appliedAt && (
                  <div className="flex items-center gap-1 text-xs text-blue-600 bg-blue-50 px-2 py-0.5 rounded">
                    <Briefcase className="w-3 h-3" />
                    <span>Applied {new Date(appliedAt).toLocaleDateString()}</span>
                  </div>
                )}
              </div>
            )}

            {/* Saved Date + Website Row */}
            <div className="flex items-center justify-between text-xs text-gray-500">
              <div className="flex items-center gap-1.5">
                <Calendar className="w-3.5 h-3.5" />
                <span>
                  Saved {savedDate ? new Date(savedDate).toLocaleDateString() : 'recently'}
                </span>
              </div>
              {opportunity.website && (
                <a
                  href={opportunity.website}
                  target="_blank"
                  rel="noopener noreferrer"
                  onClick={(e) => e.stopPropagation()}
                  className="flex items-center gap-1 text-blue-600 hover:text-blue-700 hover:underline"
                >
                  <ExternalLink className="w-3.5 h-3.5" />
                  Website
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
