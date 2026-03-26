// frontend/components/opportunities/OpportunityDetailsSection.tsx

'use client';

import React from 'react';
import { ChevronDown, ChevronUp, ArrowRight, Users } from 'lucide-react';
import type { OpportunityDetailsSectionProps, Company } from './types';

// Environment variable fallback for graph enrich UI elements
const ENV_SHOW_GRAPH_ENRICH = process.env.NEXT_PUBLIC_SHOW_GRAPH_ENRICH === 'true';

export default function OpportunityDetailsSection({
  opportunity,
  isExpanded,
  onToggle,
  showGraphEnrich,
  compact = false,
}: OpportunityDetailsSectionProps) {
  // Use server-driven flag if provided, otherwise fall back to env var
  const shouldShowGraphEnrich = showGraphEnrich ?? ENV_SHOW_GRAPH_ENRICH;
  // Story 5: industry is optional; detect company by type first.
  const isCompany = opportunity.type === 'company' || 'industry' in opportunity;
  const company = isCompany ? (opportunity as Company) : null;

  // Check if there's any content to show in expanded section
  // Note: description is now shown in OpportunityValueSection, not here
  // Include whyYouFit/positioningAdvice so toggle shows when those sections have data
  const hasWhyYouFit = opportunity.whyYouFit || (isCompany && company?.match_reasons?.length);
  const hasPositioningAdvice = opportunity.positioningAdvice?.length || (isCompany && company?.positioning_advice?.length);

  const hasContent = isCompany
    ? (company?.featured_job || company?.funding_stage ||
      (shouldShowGraphEnrich && company?.career_intelligence?.career_paths?.length) ||
      hasWhyYouFit || hasPositioningAdvice)
    : false;

  if (!hasContent) {
    return null;
  }

  // Defensive title cleaning for featured job
  const cleanJobTitle = (title: string): string => {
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
  };

  const handleContactClick = (e: React.MouseEvent, url: string) => {
    e.stopPropagation();
    window.open(url, '_blank', 'noopener,noreferrer');
  };

  return (
    <div className={`transition-all duration-300 ${compact ? 'pt-1 pb-1' : 'pt-2 pb-2'}`}>
      {/* Centered Pill Toggle Button - SaaS Grade */}
      <div className="relative flex items-center justify-center">
        {/* Divider line */}
        <div className="absolute inset-0 flex items-center" aria-hidden="true">
          <div className="w-full border-t border-gray-200"></div>
        </div>

        {/* Button */}
        <button
          onClick={(e) => {
            e.stopPropagation();
            onToggle();
          }}
          className={`relative flex items-center gap-1 px-2 py-0.5 rounded-full border border-gray-200 bg-white 
    shadow-sm hover:shadow transition-all duration-200 group z-10
    ${compact ? 'text-[8px] px-2 py-0.5' : 'text-xs'}`}
          style={{ fontFamily: 'var(--font-family-card)', letterSpacing: '0.04em' }}
        >
          <span className="font-medium text-gray-600 group-hover:text-[var(--color-accent)] transition-colors cursor-pointer">
            {isExpanded ? 'Less' : 'View Insights'}
          </span>

          <ChevronDown
            className={`transition-all duration-200 text-gray-400 group-hover:text-[var(--color-accent)]
      ${isExpanded ? 'rotate-180' : ''}
      ${compact ? 'h-3 w-3' : 'h-3.5 w-3.5'}`}
            strokeWidth={2}
          />
        </button>
      </div>

      {/* Expanded content */}
      {isExpanded && (
        <div
          className={`animate-in fade-in slide-in-from-top-1 duration-300 ${compact ? 'mt-4 pb-1 space-y-4' : 'mt-5 pb-2 space-y-6'
            }`}
        >
          {/* Similar roles (graph enrich) - P→I→P adjacent roles */}
          {shouldShowGraphEnrich && isCompany && company?.career_intelligence?.career_paths &&
            company.career_intelligence.career_paths.length > 0 && (
              <div className={compact ? 'px-0.5' : 'px-1'}>
                <div className="flex items-center gap-1.5 mb-1.5 opacity-60">
                  <Users className={`${compact ? 'h-3 w-3' : 'h-3.5 w-3.5'} text-gray-400`} />
                  <span
                    className={`font-bold uppercase tracking-wider text-gray-500 ${compact ? 'text-[12px]' : 'text-[12px]'}`}
                    style={{ fontFamily: 'var(--font-family-card)' }}
                  >
                    Similar roles
                  </span>
                </div>
                <p
                  className={`text-gray-600 leading-relaxed ${compact ? 'text-[11px]' : 'text-[13px]'}`}
                  style={{ fontFamily: 'var(--font-family-card)' }}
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
                  className={`rounded-xl border border-gray-100 transition-all duration-300 shadow-sm ${compact ? 'p-3 bg-gray-50/50' : 'p-4 bg-gray-50/30'
                    }`}
                >
                  <div className="flex items-center gap-1.5 mb-2.5 opacity-60">
                    <span
                      className={`font-bold uppercase tracking-wider text-gray-500 ${compact ? 'text-[12px]' : 'text-[12px]'}`}
                      style={{ fontFamily: 'var(--font-family-card)' }}
                    >
                      Spotlight Role
                    </span>
                  </div>

                  <p
                    className={`font-bold text-gray-900 mb-1 leading-snug tracking-tight ${compact ? 'text-[14px]' : 'text-[15px]'}`}
                    style={{ fontFamily: 'var(--font-family-card)' }}
                  >
                    {cleanJobTitle(company.featured_job.title)}
                  </p>

                  {company.featured_job.salary && (
                    <p className={`text-gray-600 mb-3 ${compact ? 'text-[11px]' : 'text-[13px]'}`}>
                      {company.featured_job.salary}
                    </p>
                  )}

                  {company.featured_job.link && (
                    <a
                      href={company.featured_job.link}
                      target="_blank"
                      rel="noopener noreferrer"
                      onClick={(e) => e.stopPropagation()}
                      className="inline-flex items-center gap-1 text-[12px] font-bold text-[var(--color-accent)] hover:underline"
                    >
                      <span>Apply directly</span>
                      <ArrowRight className="w-3.5 h-3.5" />
                    </a>
                  )}
                </div>
              )}

              {/* Company info - Modernized block */}
              {company.funding_stage && (
                <div
                  className={`rounded-xl border transition-all duration-300 ${compact ? 'p-3 bg-[var(--color-accent-subtle)]/50 border-[var(--color-accent-light)]/50' : 'p-4 bg-[var(--color-accent-subtle)] border-[var(--color-accent-light)]'
                    }`}
                >
                  <div className="flex items-center gap-1.5 mb-2.5 opacity-80">
                    <span
                      className={`font-bold uppercase tracking-wider text-[var(--color-accent)] ${compact ? 'text-[12px]' : 'text-[12px]'}`}
                      style={{ fontFamily: 'var(--font-family-card)' }}
                    >
                      Company Profile
                    </span>
                  </div>
                  <div className="flex items-center gap-2">
                    <div className="w-7 h-7 rounded-lg bg-white shadow-sm flex items-center justify-center text-[var(--color-accent)]">
                      <span className="text-sm">💰</span>
                    </div>
                    <span
                      className={`font-semibold text-[var(--color-accent)] ${compact ? 'text-[11px]' : 'text-[13px]'}`}
                      style={{ fontFamily: 'var(--font-family-card)' }}
                    >
                      {company.funding_stage}
                    </span>
                  </div>
                </div>
              )}
            </>
          )}
        </div>
      )}
    </div>
  );
}
