// frontend/components/opportunities/OpportunityDetailsSection.tsx

'use client';

import React, { memo, useCallback, useMemo } from 'react';
import { ChevronDown, ArrowRight, Users, Briefcase, Building2, FileText, Heart } from 'lucide-react';
import type { OpportunityDetailsSectionProps, Company } from './types';
import { Button } from '@/components/ui/button';

// Environment variable fallback for graph enrich UI elements
const ENV_SHOW_GRAPH_ENRICH = process.env.NEXT_PUBLIC_SHOW_GRAPH_ENRICH === 'true';

function OpportunityDetailsSection({
  opportunity,
  isExpanded,
  onToggle,
  showGraphEnrich,
  compact = false,
  stackedCompact = false,
  isSaved = false,
  onSaveClick,
  hideInsightsOpenRoles = false,
}: OpportunityDetailsSectionProps) {
  // Use server-driven flag if provided, otherwise fall back to env var
  const shouldShowGraphEnrich = showGraphEnrich ?? ENV_SHOW_GRAPH_ENRICH;
  // Story 5: industry is optional; detect company by type first.
  const isCompany = useMemo(() => opportunity.type === 'company' || 'industry' in opportunity, [opportunity]);
  const company = useMemo(() => isCompany ? (opportunity as Company) : null, [isCompany, opportunity]);

  // Check if there's any content to show in expanded section
  // Note: description is now shown in OpportunityValueSection, not here
  const hasWhyYouFit = useMemo(
    () => opportunity.whyYouFit || (isCompany && company?.match_reasons?.length),
    [company?.match_reasons?.length, isCompany, opportunity.whyYouFit]
  );

  const hasOpenRolesInInsights =
    !hideInsightsOpenRoles &&
    !!company?.matching_jobs &&
    company.matching_jobs.length > 0;
  const hasSnapshot = !!(
    company &&
    (company.employees_min || company.employees_max || company.founded_year)
  );
  const hasAbout = Boolean(opportunity.description);

  const hasContent = useMemo(
    () =>
      isCompany
        ? stackedCompact ||
          Boolean(company?.featured_job) ||
          (shouldShowGraphEnrich &&
            Boolean(company?.career_intelligence?.career_paths?.length)) ||
          hasWhyYouFit ||
          hasOpenRolesInInsights ||
          hasSnapshot ||
          hasAbout
        : false,
    [
      company,
      hasAbout,
      hasOpenRolesInInsights,
      hasSnapshot,
      hasWhyYouFit,
      isCompany,
      shouldShowGraphEnrich,
      stackedCompact,
    ]
  );

  if (!hasContent) {
    return null;
  }

  // Defensive title cleaning for featured job
  const cleanJobTitle = useCallback((title: string): string => {
    if (!title) return '';

    let cleaned = title;
    cleaned = cleaned.replace(/\s+-\s+Careers\s+-\s+[\w.-]+\s*$/i, '');
    cleaned = cleaned.replace(/\s+-\s+Jobs\s+-\s+[\w.-]+\s*$/i, '');
    cleaned = cleaned.replace(/\s+-\s+[\w-]+\.[\w.-]+\s*$/, '');

    if (cleaned.includes(' - ')) {
      const parts = cleaned.split(' - ');
      const lastPart = parts[parts.length - 1].toLowerCase();
      if (lastPart.includes('careers') || lastPart.includes('jobs') ||
        lastPart.includes('.com') || lastPart.includes('.org') ||
        lastPart.includes('.io') || lastPart.includes('employment') ||
        lastPart.includes('myworkday')) {
        return parts[0].trim();
      }
    }

    return cleaned.trim();
  }, []);

  const handleContactClick = useCallback((e: React.MouseEvent, url: string) => {
    e.stopPropagation();
    window.open(url, '_blank', 'noopener,noreferrer');
  }, []);

  return (
    <div
      className={`transition-all duration-300 ${
        stackedCompact ? 'mt-auto flex flex-col pb-2' : compact ? 'pt-1 pb-1' : 'pt-2 pb-2'
      }`}
    >
      {/* Centered Pill Toggle Button - SaaS Grade */}
      <div className={stackedCompact ? 'relative flex w-full items-center justify-center' : 'relative flex items-center justify-center'}>
        <div className="absolute inset-0 flex items-center" aria-hidden="true">
          <div className={`w-full border-t ${stackedCompact ? 'border-border-light' : 'border-border'}`}></div>
        </div>

        {/* Button */}
        <Button
          variant="outline"
          onClick={(e) => {
            e.stopPropagation();
            onToggle();
          }}
          className={`relative flex items-center rounded-full border border-border bg-card opacity-100
    shadow-sm hover:bg-card hover:opacity-100 hover:shadow group z-10 font-card h-auto cursor-pointer [&_svg]:size-auto
    ${
      stackedCompact
        ? 'gap-1 px-3 py-1 text-[10px] tracking-[0.03em]'
        : compact
          ? 'gap-1 px-2.5 py-1 text-[11px] tracking-[0.04em]'
          : 'gap-1 px-2 py-0.5 text-[11px] tracking-[0.04em]'
    }`}
        >
          <span className="font-medium group-hover:text-primary transition-colors text-secondary-foreground">
            {isExpanded ? 'Hide Insights' : 'View Insights'}
          </span>

          <ChevronDown
            className={`transition-all duration-200 text-muted-foreground group-hover:text-primary
      ${isExpanded ? 'rotate-180' : ''}
      ${stackedCompact ? 'h-2.5 w-2.5' : compact ? 'h-3 w-3' : 'h-3.5 w-3.5'}`}
            strokeWidth={2}
          />
        </Button>
      </div>

      {/* Expanded content */}
      {isExpanded && (
        <div
          className={`animate-in fade-in slide-in-from-top-1 duration-300 ${compact ? 'mt-4 pb-1 space-y-4' : 'mt-5 pb-2 space-y-6'
            }`}
        >
          {/* Company insight sections: Open Roles, Company Snapshot, About */}
          {isCompany && company && (
            <>
              {/* Open Roles — from matching_jobs (omitted on shortlist when Job matches panel lists roles) */}
              {!hideInsightsOpenRoles &&
                company.matching_jobs &&
                company.matching_jobs.length > 0 && (
                <div className="px-0.5">
                  <div className="flex items-center gap-1.5 mb-1.5 opacity-60">
                    <Briefcase className="h-3 w-3 text-muted-foreground" />
                    <span className="font-bold uppercase tracking-wider text-[12px] font-card text-muted-foreground">
                      Open Roles
                    </span>
                  </div>
                  <p className="text-[13px] leading-relaxed font-card text-secondary-foreground">
                    {company.matching_jobs.slice(0, 2).map(j => j.title).join(', ')}
                    {company.matching_jobs.length > 2 && `, +${company.matching_jobs.length - 2} more`}
                  </p>
                </div>
              )}

              {/* Company Snapshot — employees + founded */}
              {(company.employees_min || company.employees_max || company.founded_year) && (
                <div className="px-0.5">
                  <div className="flex items-center gap-1.5 mb-1.5 opacity-60">
                    <Building2 className="h-3 w-3 text-muted-foreground" />
                    <span className="font-bold uppercase tracking-wider text-[12px] font-card text-muted-foreground">
                      Company Snapshot
                    </span>
                  </div>
                  <p className="text-[13px] leading-relaxed font-card text-secondary-foreground">
                    {(() => {
                      const parts: string[] = [];
                      if (company.employees_min || company.employees_max) {
                        const min = company.employees_min;
                        const max = company.employees_max;
                        if (min && max) parts.push(`${min}-${max} employees`);
                        else if (max) parts.push(`Up to ${max} employees`);
                        else if (min) parts.push(`${min}+ employees`);
                      }
                      if (company.founded_year) parts.push(`Founded ${company.founded_year}`);
                      return parts.join(' \u00B7 ');
                    })()}
                  </p>
                </div>
              )}

              {/* About — company description (moved from ValueSection) */}
              {(opportunity.description) && (
                <div className="px-0.5">
                  <div className="flex items-center gap-1.5 mb-1.5 opacity-60">
                    <FileText className="h-3 w-3 text-muted-foreground" />
                    <span className="font-bold uppercase tracking-wider text-[12px] font-card text-muted-foreground">
                      About
                    </span>
                  </div>
                  <p className="text-[13px] leading-relaxed font-card text-secondary-foreground line-clamp-3">
                    {opportunity.description}
                  </p>
                </div>
              )}
            </>
          )}

          {/* Similar roles (graph enrich) - P→I→P adjacent roles */}
          {shouldShowGraphEnrich && isCompany && company?.career_intelligence?.career_paths &&
            company.career_intelligence.career_paths.length > 0 && (
              <div className={compact ? 'px-0.5' : 'px-1'}>
                <div className="flex items-center gap-1.5 mb-1.5 opacity-60">
                  <Users className={`text-muted-foreground ${compact ? 'h-3 w-3' : 'h-3.5 w-3.5'}`} />
                  <span
                    className={`font-bold uppercase tracking-wider font-card text-muted-foreground ${compact ? 'text-[12px]' : 'text-[12px]'}`}
                  >
                    Similar roles
                  </span>
                </div>
                <p
                  className={`leading-relaxed font-card text-secondary-foreground ${compact ? 'text-[11px]' : 'text-[13px]'}`}
                >
                  {company.career_intelligence.career_paths.slice(0, 3).join(', ')}
                </p>
              </div>
            )}

          {/* Company-specific content */}
          {isCompany && company && (
            <>
              {/* Featured job - Spotlight Design */}
              {company.featured_job && (
                <div
                  className={`rounded-xl transition-all duration-300 shadow-sm border border-border-light bg-background ${compact ? 'p-3' : 'p-4'
                    }`}
                >
                  <div className="flex items-center gap-1.5 mb-2.5 opacity-60">
                    <span
                      className={`font-bold uppercase tracking-wider font-card text-muted-foreground ${compact ? 'text-[12px]' : 'text-[12px]'}`}
                    >
                      Spotlight Role
                    </span>
                  </div>

                  <p
                    className={`font-bold mb-1 leading-snug tracking-tight font-card text-foreground ${compact ? 'text-[14px]' : 'text-[15px]'}`}
                  >
                    {cleanJobTitle(company.featured_job.title)}
                  </p>

                  {company.featured_job.salary && (
                    <p className={`mb-3 text-secondary-foreground ${compact ? 'text-[11px]' : 'text-[13px]'}`}>
                      {company.featured_job.salary}
                    </p>
                  )}

                  {company.featured_job.link && (
                    <a
                      href={company.featured_job.link}
                      target="_blank"
                      rel="noopener noreferrer"
                      onClick={(e) => e.stopPropagation()}
                      className="inline-flex items-center gap-1 text-[12px] font-bold text-primary hover:underline"
                    >
                      <span>Apply directly</span>
                      <ArrowRight className="w-3.5 h-3.5" />
                    </a>
                  )}
                </div>
              )}
            </>
          )}

          {/* Save CTA — stackedCompact only, unsaved cards */}
          {stackedCompact && !isSaved && onSaveClick && (
            <button
              onClick={(e) => {
                e.stopPropagation();
                onSaveClick();
              }}
              className="flex w-full items-center justify-center gap-1.5 rounded-full border border-border bg-card px-4 py-2 text-[12px] font-medium text-secondary-foreground transition-colors hover:border-primary/30 hover:text-primary font-card cursor-pointer"
            >
              <Heart className="h-3.5 w-3.5 text-rose-500" />
              <span>Save to shortlist to apply &amp; connect</span>
            </button>
          )}
        </div>
      )}
    </div>
  );
}

export default memo(OpportunityDetailsSection);
