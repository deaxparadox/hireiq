// frontend/components/opportunities/OpportunityCardHeader.tsx

'use client';

import React, { memo, useCallback, useMemo } from 'react';
import { Users, Heart, Loader2, MapPin, Briefcase } from 'lucide-react';
import type { OpportunityCardHeaderProps, Company } from './types';
import TierBadge, { getTierBadgeConfig, type TierBadgeInput } from './TierBadge';
import StatusDropdown from './StatusDropdown';
import { deriveIndustryDisplay } from './industryTranslator';
import { Button } from '@/components/ui/button';

function OpportunityCardHeader({
  opportunity,
  onSave,
  isSaved = false,
  isSaving = false,
  companyStatus,
  onStatusChange,
  compact = false,
  stackedCompact = false,
}: OpportunityCardHeaderProps) {
  // Story 5: industry is optional; detect company by type first.
  const isCompany = useMemo(() => opportunity.type === 'company' || 'industry' in opportunity, [opportunity]);
  const company = useMemo(() => isCompany ? (opportunity as Company) : null, [isCompany, opportunity]);

  const handleSave = useCallback(async (e: React.MouseEvent) => {
    e.stopPropagation();
    e.preventDefault();

    if (isSaving || !onSave) return;
    await onSave(opportunity);
  }, [isSaving, onSave, opportunity]);

  const companyInitial = useMemo(() => {
    return opportunity.name.charAt(0).toUpperCase();
  }, [opportunity.name]);

  // Story 5: render location from structured location_data first, then fallback.
  const displayLocation = useMemo((): string | undefined => {
    if (!company) return undefined;
    const first = company.location_data?.[0];
    const parts = [first?.city, first?.country].filter(Boolean);
    if (parts.length) return parts.join(', ');
    return company.location;
  }, [company]);

  // Get hiring status badge based on tier - uses shared TierBadge helper
  const hiringBadge = useMemo(() => {
    if (!isCompany || !company) return null;

    // ============================================================
    // TIER BADGE INPUT (2026-01-22)
    // ============================================================
    // All these fields must be passed to TierBadge for correct display:
    // - tier: Determines badge color (A=green, B=orange, C=blue)
    // - tier_reason: Detailed reason shown in tooltip
    // - role_match_job_count: Tier A badge shows "X role matches"
    // - skills_match_job_count: Tier B badge shows "X skill matches"
    // ============================================================
    const tierInput: TierBadgeInput = {
      match_quality: company.match_quality,
      tier: company.tier,
      is_verified: company.is_verified,
      has_matching_jobs: company.has_matching_jobs,
      matching_job_count: company.matching_job_count,
      has_open_jobs: company.has_open_jobs,
      source: company.source,
      company_id: company.company_id,
      // Career Intelligence Matching - these drive the badge label
      tier_reason: company.tier_reason,              // Tooltip: "1 job using Python, Node.js"
      role_match_job_count: company.role_match_job_count,   // Tier A: "15 role matches"
      skills_match_job_count: company.skills_match_job_count, // Tier B: "1 skill match"
      tier_c_fallback: company.tier_c_fallback,
    };

    // Check if we have tier data
    const config = getTierBadgeConfig(tierInput);
    if (config.label) {
      return <TierBadge key="tier-badge" input={tierInput} size="xs" />;
    }

    // Story 5: open_job_count is the runtime job-count field from new schema.
    if (company.open_job_count && company.open_job_count > 0) {
      return (
        <span
          key="hiring"
          className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md bg-emerald-50 text-emerald-700 text-xs font-medium border border-emerald-100 font-card"
        >
          <span className="w-1.5 h-1.5 rounded-full bg-emerald-500 animate-pulse"></span>
          Hiring · {company.open_job_count}
        </span>
      );
    }

    return null;
  }, [company, isCompany]);

  // Industry/focus tags (compact pills)
  const industryTags = useMemo(() => {
    const tags: React.ReactElement[] = [];

    if (isCompany && company) {
      // Hiring badge based on tier
      if (hiringBadge) {
        tags.push(hiringBadge);
      }

    }
    return tags;
  }, [company, hiringBadge, isCompany]);

  // Work-style & lifestyle badges (separate row)
  const lifestyleBadges = useMemo(() => {
    const badges: React.ReactElement[] = [];

    if (isCompany && company) {
      // Story 5: surface salary_range runtime field in lifestyle row.
      if (company.salary_range) {
        badges.push(
          <span
            key="salary-range"
            className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md bg-amber-50 text-amber-700 text-xs font-medium border border-amber-100 font-card"
          >
            {company.salary_range}
          </span>
        );
      }

    }

    return badges.slice(0, 3); // Max 3 lifestyle badges
  }, [company, isCompany]);

  return (
    <div className={`flex items-start ${stackedCompact ? 'gap-3' : compact ? 'gap-2' : 'gap-3'}`}>
      {/* Avatar/Icon */}
      <div
        className={`flex-shrink-0 flex items-center justify-center bg-background border border-border ${
          stackedCompact
            ? 'w-10 h-10 rounded-full'
            : compact
              ? 'w-9 h-9 rounded-lg'
              : 'w-10 h-10 rounded-lg'
        }`}
      >
        {isCompany ? (
          <span
            className={`font-bold font-card text-muted-foreground ${compact ? 'text-base' : 'text-lg'}`}
          >
            {companyInitial}
          </span>
        ) : (
          <Users className={`text-emerald-600 ${compact ? 'w-4 h-4' : 'w-5 h-5'}`} />
        )}
      </div>

      {/* Content */}
      <div className={`flex-1 min-w-0 ${stackedCompact ? 'min-h-[110px]' : compact ? 'min-h-[84px]' : 'min-h-[96px]'}`}>
        {/* Name and meta - compact */}
        <p
          className={`font-bold truncate leading-tight mb-0.5 font-card text-foreground ${
            stackedCompact ? 'text-[16px]' : compact ? 'text-[15px]' : 'text-lg'
          }`}
        >
          {opportunity.name}
        </p>

        {/* Meta row - industry and location stacked for better readability */}
        <div
          className={`flex flex-col gap-0.5 mb-1.5 text-secondary-foreground ${
            stackedCompact ? 'text-[11px] mb-2' : compact ? 'text-[11px]' : 'text-xs'
          }`}
        >
          {isCompany && company ? (
            <>
              <span className="inline-flex items-center gap-1">
                <Briefcase className="w-3 h-3 flex-shrink-0 text-muted-foreground" />
                <span className="truncate">{deriveIndustryDisplay(company.industry, company.categories)}</span>
              </span>
              {displayLocation && (
                <span className="inline-flex items-center gap-1">
                  <MapPin className="w-3 h-3 flex-shrink-0 text-muted-foreground" />
                  <span className="truncate">{displayLocation}</span>
                </span>
              )}
            </>
          ) : null}
        </div>

        {/* Industry/focus tags — min height so Tier A/B single-line pills align with Tier C wrapped badges */}
        <div
          className={`flex flex-wrap content-start items-start gap-1.5 ${
            stackedCompact ? 'mb-0 min-h-[32px]' : compact ? 'mb-1 min-h-[52px]' : 'mb-2'
          }`}
        >
          {compact ? industryTags.slice(0, 2) : industryTags}
        </div>

        {/* Work-style & lifestyle badges */}
        {isCompany && !compact && (
          <div className="flex flex-wrap items-center gap-1.5">
            {lifestyleBadges}
          </div>
        )}
      </div>

      {/* Status dropdown - shown for saved companies in Kanban (always visible in header) */}
      {companyStatus && onStatusChange && (
        <div className="flex-shrink-0" onClick={(e) => e.stopPropagation()}>
          <StatusDropdown
            status={companyStatus}
            onChange={onStatusChange}
            size="xs"
          />
        </div>
      )}

      {/* Save button - only enabled for verified companies (has company_id) */}
      {onSave && (() => {
        // Gate by company_id presence (hard capability flag), not tier label
        const canSave = Boolean(company?.company_id);

        if (!canSave) {
          // Show disabled heart with tooltip for Tier C companies
          return (
            <div className="relative group flex-shrink-0 -mt-1">
              <Button
                variant="ghost"
                size="icon"
                disabled
                aria-label="Save available for verified companies"
                className="h-8 w-8 rounded-lg cursor-not-allowed bg-transparent text-border shadow-none [&_svg]:size-auto"
              >
                <Heart className="h-4 w-4" />
              </Button>
              {/* Tooltip */}
              <div className="absolute right-0 top-full mt-1 px-2 py-1 text-white text-xs rounded whitespace-nowrap opacity-0 group-hover:opacity-100 transition-opacity z-10 pointer-events-none bg-foreground">
                Save available for verified companies
              </div>
            </div>
          );
        }

        // Show normal save button for verified companies (Tier A/B)
        return (
          <Button
            variant="ghost"
            size="icon"
            onClick={handleSave}
            disabled={isSaving}
            aria-label={isSaved ? 'Remove from saved' : 'Save'}
            className={`
              flex-shrink-0 -mt-1 h-8 w-8 rounded-lg p-1 cursor-pointer bg-transparent shadow-none [&_svg]:size-auto
              ${isSaving
                ? 'text-muted-foreground cursor-wait'
                : isSaved
                ? 'text-rose-500 hover:bg-rose-50 hover:text-rose-600'
                : 'text-muted-foreground hover:bg-muted hover:text-rose-500'
              }
            `}
          >
            {isSaving ? (
              <Loader2 className="h-4 w-4 animate-spin" />
            ) : (
              <Heart className={`h-4 w-4 ${isSaved ? 'fill-current' : ''}`} />
            )}
          </Button>
        );
      })()}
    </div>
  );
}

export default memo(OpportunityCardHeader);
