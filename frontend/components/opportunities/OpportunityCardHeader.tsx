// frontend/components/opportunities/OpportunityCardHeader.tsx

'use client';

import React from 'react';
import { Users, Heart, Loader2, MapPin, Briefcase } from 'lucide-react';
import type { OpportunityCardHeaderProps, Company } from './types';
import TierBadge, { getTierBadgeConfig, type TierBadgeInput } from './TierBadge';
import IndustryFitBadge, { type IndustryFitBadgeInput } from './IndustryFitBadge';
import StatusDropdown from './StatusDropdown';
import IntentGradeBadge from '@/components/signals/IntentGradeBadge';
import { deriveIndustryDisplay } from './industryTranslator';
import { Button } from '@/components/ui/button';

// Environment variable fallback for graph enrich UI elements
const ENV_SHOW_GRAPH_ENRICH = process.env.NEXT_PUBLIC_SHOW_GRAPH_ENRICH === 'true';

export default function OpportunityCardHeader({
  opportunity,
  onSave,
  isSaved = false,
  isSaving = false,
  showGraphEnrich,
  companyStatus,
  onStatusChange,
  compact = false,
}: OpportunityCardHeaderProps) {
  // Use server-driven flag if provided, otherwise fall back to env var
  const shouldShowGraphEnrich = showGraphEnrich ?? ENV_SHOW_GRAPH_ENRICH;
  // Story 5: industry is optional; detect company by type first.
  const isCompany = opportunity.type === 'company' || 'industry' in opportunity;
  const company = isCompany ? (opportunity as Company) : null;

  const handleSave = async (e: React.MouseEvent) => {
    e.stopPropagation();
    e.preventDefault();

    if (isSaving || !onSave) return;
    await onSave(opportunity);
  };

  const getCompanyInitial = () => {
    return opportunity.name.charAt(0).toUpperCase();
  };

  // Story 5: render location from structured location_data first, then fallback.
  const getDisplayLocation = (): string | undefined => {
    if (!company) return undefined;
    const first = company.location_data?.[0];
    const parts = [first?.city, first?.country].filter(Boolean);
    if (parts.length) return parts.join(', ');
    return company.location;
  };

  // Get hiring status badge based on tier - uses shared TierBadge helper
  const getHiringBadge = () => {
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
  };

  // Industry/focus tags (compact pills)
  const getIndustryTags = () => {
    const tags: React.ReactElement[] = [];

    if (isCompany && company) {
      // Hiring badge based on tier
      const hiringBadge = getHiringBadge();
      if (hiringBadge) {
        tags.push(hiringBadge);
      }

      // ============================================================
      // INDUSTRY FIT BADGE (Week 1: Ontology-Powered Ranking)
      // Shows P→I employment share when graph_score > 0
      // Gated by shouldShowGraphEnrich feature flag
      // ============================================================
      if (shouldShowGraphEnrich && company.graph_score && company.graph_score > 0) {
        const industryFitInput: IndustryFitBadgeInput = {
          graph_score: company.graph_score,
          graph_why: company.graph_why,
        };
        tags.push(
          <IndustryFitBadge key="industry-fit" input={industryFitInput} size="xs" />
        );
      }

      // HS-2: Intent grade badge (only for A/B/C — D/F hidden)
      if (company.intent_grade) {
        tags.push(
          <IntentGradeBadge
            key="intent-grade"
            grade={company.intent_grade}
            score={company.intent_score}
            signals={company.intent_signals}
            size="xs"
          />
        );
      }

    }
    return tags;
  };

  // Work-style & lifestyle badges (separate row)
  const getLifestyleBadges = () => {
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
  };

  return (
    <div className={`flex items-start ${compact ? 'gap-2' : 'gap-3'}`}>
      {/* Avatar/Icon */}
      <div
        className={`flex-shrink-0 rounded-lg flex items-center justify-center bg-background border border-border ${
          compact ? 'w-9 h-9' : 'w-10 h-10'
        }`}
      >
        {isCompany ? (
          <span
            className={`font-bold font-card text-muted-foreground ${compact ? 'text-base' : 'text-lg'}`}
          >
            {getCompanyInitial()}
          </span>
        ) : (
          <Users className={`text-emerald-600 ${compact ? 'w-4 h-4' : 'w-5 h-5'}`} />
        )}
      </div>

      {/* Content */}
      <div className={`flex-1 min-w-0 ${compact ? 'min-h-[84px]' : 'min-h-[96px]'}`}>
        {/* Name and meta - compact */}
        <p
          className={`font-bold truncate leading-tight mb-0.5 font-card text-foreground ${
            compact ? 'text-[15px]' : 'text-lg'
          }`}
        >
          {opportunity.name}
        </p>

        {/* Meta row - industry and location stacked for better readability */}
        <div
          className={`flex flex-col gap-0.5 mb-1.5 text-secondary-foreground ${
            compact ? 'text-[11px]' : 'text-xs'
          }`}
        >
          {isCompany && company ? (
            <>
              <span className="inline-flex items-center gap-1">
                <Briefcase className="w-3 h-3 flex-shrink-0 text-muted-foreground" />
                <span className="truncate">{deriveIndustryDisplay(company.industry, company.categories)}</span>
              </span>
              {getDisplayLocation() && (
                <span className="inline-flex items-center gap-1">
                  <MapPin className="w-3 h-3 flex-shrink-0 text-muted-foreground" />
                  <span className="truncate">{getDisplayLocation()}</span>
                </span>
              )}
            </>
          ) : null}
        </div>

        {/* Industry/focus tags — min height so Tier A/B single-line pills align with Tier C wrapped badges */}
        <div
          className={`flex flex-wrap content-start items-start gap-1.5 ${compact ? 'mb-1 min-h-[52px]' : 'mb-2'}`}
        >
          {compact ? getIndustryTags().slice(0, 2) : getIndustryTags()}
        </div>

        {/* Work-style & lifestyle badges */}
        {isCompany && !compact && (
          <div className="flex flex-wrap items-center gap-1.5">
            {getLifestyleBadges()}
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
            <div className="relative group flex-shrink-0">
              <Button
                variant="ghost"
                size="icon"
                disabled
                aria-label="Save available for verified companies"
                className="p-2 rounded-lg cursor-not-allowed bg-background text-border h-auto w-auto [&_svg]:size-auto"
              >
                <Heart className="w-4 h-4" />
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
              flex-shrink-0 p-2 rounded-lg cursor-pointer h-auto w-auto [&_svg]:size-auto
              ${isSaving
                ? 'bg-border-light text-muted-foreground cursor-wait'
                : isSaved
                ? 'bg-rose-50 text-rose-500 hover:bg-rose-100'
                : 'bg-background text-muted-foreground hover:bg-border-light hover:text-rose-500'
              }
            `}
          >
            {isSaving ? (
              <Loader2 className="w-4 h-4 animate-spin" />
            ) : (
              <Heart className={`w-4 h-4 ${isSaved ? 'fill-current' : ''}`} />
            )}
          </Button>
        );
      })()}
    </div>
  );
}
