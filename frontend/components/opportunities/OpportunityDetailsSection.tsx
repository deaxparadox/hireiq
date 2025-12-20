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
}: OpportunityDetailsSectionProps) {
  // Use server-driven flag if provided, otherwise fall back to env var
  const shouldShowGraphEnrich = showGraphEnrich ?? ENV_SHOW_GRAPH_ENRICH;
  const isCompany = 'industry' in opportunity;
  const company = isCompany ? (opportunity as Company) : null;

  // Check if there's any content to show
  const hasContent = isCompany
    ? (company?.description || company?.featured_job || company?.founded)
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
    <div className="pt-2.5 border-t-2 border-gray-100">
      {/* Toggle button - improved contrast */}
      <button
        onClick={(e) => {
          e.stopPropagation();
          onToggle();
        }}
        className="w-full flex items-center justify-between py-2.5 text-sm font-semibold text-gray-900 hover:text-indigo-700 transition-colors group"
      >
        <span className="flex items-center gap-2">
          {isExpanded
            ? 'Show less'
            : 'Show company details'
          }
        </span>
        {isExpanded ? (
          <ChevronUp className="w-4 h-4 text-gray-600 group-hover:text-indigo-700 transition-colors" />
        ) : (
          <ChevronDown className="w-4 h-4 text-gray-600 group-hover:text-indigo-700 transition-colors" />
        )}
      </button>

      {/* Expanded content */}
      {isExpanded && (
        <div className="mt-4 space-y-4 animate-in fade-in slide-in-from-top-1 duration-200">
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
                    <p className="text-xs font-semibold text-gray-500 uppercase tracking-wide">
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
                      className="inline-flex items-center gap-1.5 text-sm font-semibold text-blue-600 hover:text-blue-700 transition-colors"
                    >
                      <span>View role & apply</span>
                      <ArrowRight className="w-4 h-4" />
                    </a>
                  )}
                </div>
              )}

              {/* Company description */}
              {company.description && (
                <div>
                  <h4 className="text-sm font-semibold text-gray-900 mb-2">
                    About the company
                  </h4>
                  <p className="text-sm text-gray-700 leading-relaxed">
                    {company.description}
                  </p>
                </div>
              )}

              {/* Company info */}
              {(company.funding_stage || company.founded) && (
                <div className="p-4 rounded-xl bg-purple-50/40 border border-purple-100/60">
                  <h4 className="text-sm font-semibold text-purple-900 mb-3 flex items-center gap-2">
                    <span className="text-purple-600">✨</span>
                    Company info
                  </h4>
                  <div className="space-y-2">
                    {company.founded && (
                      <div className="flex items-center gap-2 text-sm text-purple-800/90">
                        <span>🚀</span>
                        <span>Founded in {company.founded}</span>
                      </div>
                    )}
                    {company.funding_stage && (
                      <div className="flex items-center gap-2 text-sm text-purple-800/90">
                        <span>💰</span>
                        <span>{company.funding_stage}</span>
                      </div>
                    )}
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
