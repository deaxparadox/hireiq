// frontend/components/opportunities/OpportunityCard.tsx

'use client';

import React, { useState } from 'react';
import OpportunityCardHeader from './OpportunityCardHeader';
import OpportunityValueSection from './OpportunityValueSection';
import OpportunityDetailsSection from './OpportunityDetailsSection';
import type { OpportunityCardProps, Company } from './types';

export default function OpportunityCard({
  opportunity,
  onSave,
  isSaved = false,
  onCardClick,
  showGraphEnrich,
}: OpportunityCardProps) {
  const [isExpanded, setIsExpanded] = useState(false);
  const [isHovered, setIsHovered] = useState(false);
  const [isSaving, setIsSaving] = useState(false);

  // Determine card type and accent color
  const isCompany = 'industry' in opportunity;
  const accentColor = isCompany ? 'indigo' : 'emerald';

  // Extract "why you'd fit" from various sources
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

    // Fallback to truncated description
    if (opportunity.description && opportunity.description.length > 100) {
      return opportunity.description.slice(0, 150) + '...';
    }

    return opportunity.description;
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

  // Dynamic border and shadow colors based on type
  const borderClass = isHovered
    ? accentColor === 'indigo'
      ? 'border-indigo-100 shadow-lg shadow-indigo-50'
      : 'border-emerald-100 shadow-lg shadow-emerald-50'
    : 'border-gray-100/60 shadow-sm';

  const accentBarClass = accentColor === 'indigo' ? 'bg-indigo-500' : 'bg-emerald-500';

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
      aria-label={`View ${opportunity.name} - ${isCompany ? 'Company' : 'Recruiter'}`}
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
        whyYouFit={whyYouFit}
        positioningAdvice={positioningAdvice}
        accentColor={accentColor}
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
    </div>
  );
}
