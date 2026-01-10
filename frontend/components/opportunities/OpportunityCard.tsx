// frontend/components/opportunities/OpportunityCard.tsx

'use client';

import React, { useState } from 'react';
import { ExternalLink, Calendar } from 'lucide-react';
import OpportunityCardHeader from './OpportunityCardHeader';
import OpportunityValueSection from './OpportunityValueSection';
import OpportunityDetailsSection from './OpportunityDetailsSection';
import OpportunityJobsSection from './OpportunityJobsSection';
import type { OpportunityCardProps, Company } from './types';

export default function OpportunityCard({
  opportunity,
  onSave,
  isSaved = false,
  onCardClick,
  showGraphEnrich,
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
}: OpportunityCardProps) {
  const [isExpanded, setIsExpanded] = useState(false);
  const [isHovered, setIsHovered] = useState(false);
  const [isSaving, setIsSaving] = useState(false);

  // Determine card type and tier-based accent color
  const isCompany = 'industry' in opportunity;
  const tier = isCompany ? (opportunity as Company).tier : undefined;

  // Color based on tier: A=green (go), B=amber (caution), C=gray (unverified)
  const getTierAccentColor = () => {
    switch (tier) {
      case 'A': return 'green';
      case 'B': return 'amber';
      case 'C': return 'slate';
      default: return 'indigo'; // Fallback for no tier info
    }
  };
  const accentColor = getTierAccentColor();

  // Extract "why you'd fit" from various sources
  // NOTE: No longer falls back to description since description is now shown separately
  const getWhyYouFit = (): string | undefined => {
    if (opportunity.whyYouFit) {
      return opportunity.whyYouFit;
    }

    // For companies, try match_reasons first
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

    // For companies, check legacy positioning_advice field
    if (isCompany) {
      const company = opportunity as Company;
      return company.positioning_advice;
    }

    return undefined;
  };

  const whyYouFit = getWhyYouFit();
  const positioningAdvice = getPositioningAdvice();

  // Extract industry fit data for graph enrich display
  const getIndustryFitData = () => {
    if (!isCompany) return { explanation: undefined, share: undefined };
    const company = opportunity as Company;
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

  // Dynamic border and shadow colors based on tier
  const getBorderClass = () => {
    if (!isHovered) return 'border-gray-100/60 shadow-sm';
    switch (accentColor) {
      case 'green': return 'border-green-100 shadow-lg shadow-green-50';
      case 'amber': return 'border-amber-100 shadow-lg shadow-amber-50';
      case 'slate': return 'border-slate-200 shadow-lg shadow-slate-50';
      default: return 'border-indigo-100 shadow-lg shadow-indigo-50';
    }
  };
  const borderClass = getBorderClass();

  // Accent bar color based on tier
  const getAccentBarClass = () => {
    switch (accentColor) {
      case 'green': return 'bg-green-500';   // Tier A
      case 'amber': return 'bg-amber-500';   // Tier B
      case 'slate': return 'bg-slate-400';   // Tier C
      default: return 'bg-indigo-500';       // Fallback
    }
  };
  const accentBarClass = getAccentBarClass();

  return (
    <div
      className={`
        group relative overflow-hidden rounded-2xl border transition-all duration-200 ease-out
        bg-white p-5 space-y-3 ${borderClass}
      `}
      onMouseEnter={() => setIsHovered(true)}
      onMouseLeave={() => setIsHovered(false)}
      onClick={handleCardClick}
      onKeyDown={handleKeyDown}
      tabIndex={0}
      role="button"
      aria-label={`View ${opportunity.name} - Company`}
    >
      {/* Left accent bar */}
      <div className={`absolute left-0 top-0 bottom-0 w-0.5 ${accentBarClass}`} />

      {/* Header */}
      <OpportunityCardHeader
        opportunity={opportunity}
        accentColor={accentColor}
        onSave={onSave ? handleSave : undefined}
        isSaved={isSaved}
        isSaving={isSaving}
        showGraphEnrich={showGraphEnrich}
      />

      {/* Value Section */}
      <OpportunityValueSection
        description={opportunity.description}
        whyYouFit={whyYouFit}
        positioningAdvice={positioningAdvice}
        accentColor={accentColor}
        isExpanded={isExpanded}
        industryFitExplanation={industryFitExplanation}
        industryFitShare={industryFitShare}
        showGraphEnrich={showGraphEnrich}
      />

      {/* Collapsible Details */}
      <OpportunityDetailsSection
        opportunity={opportunity}
        isExpanded={isExpanded}
        onToggle={() => setIsExpanded(!isExpanded)}
        showGraphEnrich={showGraphEnrich}
      />

      {/* Saved Date + Website Row (Kanban only) */}
      {showSavedDate && (
        <div className="flex items-center justify-between text-xs text-gray-500 pt-2 border-t border-gray-100">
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
        />
      )}
    </div>
  );
}
