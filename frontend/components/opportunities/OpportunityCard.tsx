// frontend/components/opportunities/OpportunityCard.tsx

'use client';

import React, { useState } from 'react';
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
}: OpportunityCardProps) {
  const [isExpanded, setIsExpanded] = useState(false);
  const [isHovered, setIsHovered] = useState(false);
  const [isSaving, setIsSaving] = useState(false);

  // Determine card type and get tier-based color scheme
  const isCompany = 'industry' in opportunity;
  const tier = isCompany ? (opportunity as Company).tier : undefined;
  const colorScheme = getTierColorScheme(tier);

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

  // Dynamic border class - uses color scheme on hover
  const borderClass = isHovered
    ? `${colorScheme.cardBorder} shadow-lg`
    : 'border-gray-100/60 shadow-sm';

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
      {/* Left accent bar - color from tier theme */}
      <div className={`absolute left-0 top-0 bottom-0 w-0.5 ${colorScheme.accentBar}`} />

      {/* Header - includes status dropdown for saved companies */}
      <OpportunityCardHeader
        opportunity={opportunity}
        onSave={onSave ? handleSave : undefined}
        isSaved={isSaved}
        isSaving={isSaving}
        showGraphEnrich={showGraphEnrich}
        companyStatus={companyStatus}
        onStatusChange={onStatusChange}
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
      />

      {/* Collapsible Details */}
      <OpportunityDetailsSection
        opportunity={opportunity}
        isExpanded={isExpanded}
        onToggle={() => setIsExpanded(!isExpanded)}
        showGraphEnrich={showGraphEnrich}
      />

      {/* Dates + Website Row (Kanban only) */}
      {showSavedDate && (
        <div className="pt-2 border-t border-gray-100 space-y-2">
          {/* Activity badges row - shows contacted/applied dates */}
          {(contactedAt || appliedAt) && companyStatus && companyStatus !== 'interested' && (
            <div className="flex items-center gap-2 flex-wrap">
              {/* Contacted Date Badge - shown when contacted */}
              {contactedAt && (
                <div className="flex items-center gap-1 text-xs text-violet-600 bg-violet-50 px-2 py-0.5 rounded">
                  <span>📧</span>
                  <span>Contacted {new Date(contactedAt).toLocaleDateString()}</span>
                </div>
              )}
              {/* Applied Date Badge - shown when applied */}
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
        />
      )}
    </div>
  );
}
