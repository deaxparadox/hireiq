// frontend/components/opportunities/OpportunityDetailsSection.tsx

'use client';

import React from 'react';
import { ChevronDown, ChevronUp, Mail, Phone, Linkedin, Globe, ArrowRight, Users } from 'lucide-react';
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
  const isCompany = 'industry' in opportunity;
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
    <div className={`border-t border-gray-100 ${compact ? 'pt-1.5' : 'pt-2.5'}`}>
      {/* Toggle button - accent purple, card font */}
      <button
        onClick={(e) => {
          e.stopPropagation();
          onToggle();
        }}
        className={`w-full flex items-center justify-between font-medium text-[var(--color-accent)] hover:text-[var(--color-accent-hover)] transition-colors group ${
          compact ? 'py-1.5 text-xs' : 'py-2.5 text-sm'
        }`}
      >
        <span
          style={{ fontFamily: 'var(--font-family-card)' }}
          className="flex items-center gap-2"
        >
          {compact
            ? isExpanded
              ? 'Less'
              : 'Details'
            : isExpanded
              ? 'Show less'
              : 'Show company details'}
        </span>
        {isExpanded ? (
          <ChevronUp className={`text-[var(--color-accent)] group-hover:text-[var(--color-accent-hover)] transition-colors ${compact ? 'h-3.5 w-3.5' : 'h-4 w-4'}`} />
        ) : (
          <ChevronDown className={`text-[var(--color-accent)] group-hover:text-[var(--color-accent-hover)] transition-colors ${compact ? 'h-3.5 w-3.5' : 'h-4 w-4'}`} />
        )}
      </button>

      {/* Expanded content */}
      {isExpanded && (
        <div
          className={`animate-in fade-in slide-in-from-top-1 duration-200 ${
            compact ? 'mt-2 space-y-2' : 'mt-4 space-y-4'
          }`}
        >
          {/* Similar roles (graph enrich) - P→I→P adjacent roles */}
          {shouldShowGraphEnrich && isCompany && company?.career_intelligence?.career_paths &&
           company.career_intelligence.career_paths.length > 0 && (
            <div className="flex items-start gap-2 text-xs text-gray-600">
              <Users className="w-3.5 h-3.5 text-gray-400 mt-0.5 flex-shrink-0" />
              <div>
                <span className="font-medium text-gray-700">Similar roles: </span>
                <span>{company.career_intelligence.career_paths.slice(0, 3).join(', ')}</span>
              </div>
            </div>
          )}

          {/* Company-specific content */}
          {isCompany && company && (
            <>
              {/* Featured job */}
              {company.featured_job && (
                <div className="p-4 bg-gray-50/70 rounded-xl border border-gray-200">
                  <div className="flex items-start justify-between mb-2">
                    <p className="text-xs font-semibold text-gray-500 uppercase tracking-wide" style={{ fontFamily: 'var(--font-family-card)' }}>
                      Role for you
                    </p>
                  </div>

                  <h4 className="text-base font-semibold text-gray-900 mb-2 leading-snug">
                    {cleanJobTitle(company.featured_job.title)}
                  </h4>

                  {company.featured_job.salary && (
                    <p className="text-sm text-gray-600 mb-3">
                      {company.featured_job.salary}
                    </p>
                  )}

                  {company.featured_job.link && (
                    <a
                      href={company.featured_job.link}
                      target="_blank"
                      rel="noopener noreferrer"
                      onClick={(e) => e.stopPropagation()}
                      className="inline-flex items-center gap-1.5 text-sm font-semibold text-[var(--color-accent)] hover:text-[var(--color-accent-hover)] transition-colors"
                    >
                      <span>View role & apply</span>
                      <ArrowRight className="w-4 h-4" />
                    </a>
                  )}
                </div>
              )}

              {/* Company info */}
              {company.funding_stage && (
                <div className="p-4 rounded-xl bg-[var(--color-accent-subtle)] border border-[var(--color-accent-light)]">
                  <h4 className="text-sm font-semibold text-[var(--color-accent)] mb-3 flex items-center gap-2" style={{ fontFamily: 'var(--font-family-card)' }}>
                    <span className="text-[var(--color-accent)]">✨</span>
                    Company info
                  </h4>
                  <div className="space-y-2">
                    <div className="flex items-center gap-2 text-sm text-[var(--color-accent)]">
                      <span>💰</span>
                      <span>{company.funding_stage}</span>
                    </div>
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
