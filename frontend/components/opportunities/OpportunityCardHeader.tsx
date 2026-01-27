// frontend/components/opportunities/OpportunityCardHeader.tsx

'use client';

import React from 'react';
import { Building2, Users, Heart, Loader2, MapPin, Briefcase } from 'lucide-react';
import type { OpportunityCardHeaderProps, Company } from './types';
import TierBadge, { getTierBadgeConfig, type TierBadgeInput } from './TierBadge';
import StatusDropdown from './StatusDropdown';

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
}: OpportunityCardHeaderProps) {
  // Use server-driven flag if provided, otherwise fall back to env var
  const shouldShowGraphEnrich = showGraphEnrich ?? ENV_SHOW_GRAPH_ENRICH;
  const isCompany = 'industry' in opportunity;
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
    };

    // Check if we have tier data
    const config = getTierBadgeConfig(tierInput);
    if (config.label) {
      return <TierBadge key="tier-badge" input={tierInput} size="xs" />;
    }

    // TODO: Remove this legacy fallback once all companies have tier fields
    // This is a temporary safety net for companies without tiering data
    if (company.active_job_count && company.active_job_count > 0) {
      return (
        <span
          key="hiring"
          className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md bg-emerald-50 text-emerald-700 text-xs font-medium border border-emerald-100"
        >
          <span className="w-1.5 h-1.5 rounded-full bg-emerald-500 animate-pulse"></span>
          Hiring · {company.active_job_count}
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

      // Company type
      if (company.company_type) {
        tags.push(
          <span
            key="type"
            className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md bg-gray-50 text-gray-700 text-xs font-medium border border-gray-200"
          >
            {company.company_type}
          </span>
        );
      }
    }

    return tags;
  };

  // Work-style & lifestyle badges (separate row)
  const getLifestyleBadges = () => {
    const badges: React.ReactElement[] = [];

    if (isCompany && company) {
      // Work setup badge (Hybrid/Remote/On-site/Flexible) - data-driven
      if (company.work_env_type) {
        const workStyle = company.work_env_type === 'hybrid' ? '🏡 Hybrid'
                        : company.work_env_type === 'remote' ? '🌍 Remote'
                        : company.work_env_type === 'onsite' ? '🏢 On-site'
                        : company.work_env_type === 'flexible' ? '🔄 Flexible'
                        : null;

        if (workStyle) {
          badges.push(
            <span
              key="workstyle"
              className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md bg-amber-50 text-amber-700 text-xs font-medium border border-amber-100"
            >
              {workStyle}
            </span>
          );
        }
      }

      // Industry Fit badge (from graph enrich) - only if employment_share > 0
      // Shows what percentage of professionals in this role work in this industry
      if (shouldShowGraphEnrich) {
        const employmentShare = company.career_intelligence?.industry_fit?.employment_share;
        if (employmentShare && employmentShare > 0) {
          badges.push(
            <span
              key="industry-fit"
              className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md bg-indigo-50 text-indigo-700 text-xs font-medium border border-indigo-100"
            >
              Industry fit: {Math.round(employmentShare * 100)}%
            </span>
          );
        }
      }

    }

    return badges.slice(0, 3); // Max 3 lifestyle badges
  };

  return (
    <div className="flex items-start gap-3">
      {/* Avatar/Icon */}
      <div className="flex-shrink-0 w-10 h-10 rounded-lg bg-gray-50 border border-gray-200 flex items-center justify-center">
        {isCompany ? (
          <span className="text-lg font-semibold text-gray-500">
            {getCompanyInitial()}
          </span>
        ) : (
          <Users className="w-5 h-5 text-emerald-600" />
        )}
      </div>

      {/* Content */}
      <div className="flex-1 min-w-0">
        {/* Name and meta - compact */}
        <h3 className="text-base font-semibold text-gray-900 truncate leading-tight mb-0.5">
          {opportunity.name}
        </h3>

        {/* Meta row - tighter spacing */}
        <div className="flex items-center gap-1.5 text-xs text-gray-600 mb-1.5">
          {isCompany && company ? (
            <>
              <span className="inline-flex items-center gap-0.5 font-medium text-indigo-700">
                <Building2 className="w-3 h-3" />
                Company
              </span>
              <span>·</span>
              <span className="truncate">{company.industry}</span>
              {company.location && (
                <>
                  <span>·</span>
                  <span className="inline-flex items-center gap-0.5 truncate">
                    <MapPin className="w-3 h-3" />
                    {company.location}
                  </span>
                </>
              )}
            </>
          ) : null}
        </div>

        {/* Industry/focus tags - close to title */}
        <div className="flex flex-wrap items-center gap-1.5 mb-2">
          {getIndustryTags()}
        </div>

        {/* Work-style & lifestyle badges */}
        {isCompany && (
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
            size="sm"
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
              <button
                disabled
                aria-label="Save available for verified companies"
                className="p-2 rounded-lg bg-gray-50 text-gray-300 cursor-not-allowed"
              >
                <Heart className="w-4 h-4" />
              </button>
              {/* Tooltip */}
              <div className="absolute right-0 top-full mt-1 px-2 py-1 bg-gray-800 text-white text-xs rounded whitespace-nowrap opacity-0 group-hover:opacity-100 transition-opacity z-10 pointer-events-none">
                Save available for verified companies
              </div>
            </div>
          );
        }

        // Show normal save button for verified companies (Tier A/B)
        return (
          <button
            onClick={handleSave}
            disabled={isSaving}
            aria-label={isSaved ? 'Remove from saved' : 'Save'}
            className={`
              flex-shrink-0 p-2 rounded-lg transition-all duration-200
              ${isSaving
                ? 'bg-gray-100 text-gray-400 cursor-wait'
                : isSaved
                ? 'bg-rose-50 text-rose-500 hover:bg-rose-100'
                : 'bg-gray-50 text-gray-400 hover:bg-gray-100 hover:text-rose-500'
              }
            `}
          >
            {isSaving ? (
              <Loader2 className="w-4 h-4 animate-spin" />
            ) : (
              <Heart className={`w-4 h-4 ${isSaved ? 'fill-current' : ''}`} />
            )}
          </button>
        );
      })()}
    </div>
  );
}
