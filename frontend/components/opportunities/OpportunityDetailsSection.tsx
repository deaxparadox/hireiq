// frontend/components/opportunities/OpportunityDetailsSection.tsx

'use client';

import React from 'react';
import { ChevronDown, ChevronUp, Mail, Phone, Linkedin, Globe, ArrowRight } from 'lucide-react';
import type { OpportunityDetailsSectionProps, Company, Recruiter } from './types';

export default function OpportunityDetailsSection({
  opportunity,
  isExpanded,
  onToggle,
}: OpportunityDetailsSectionProps) {
  const isCompany = 'industry' in opportunity;
  const company = isCompany ? (opportunity as Company) : null;
  const recruiter = !isCompany ? (opportunity as Recruiter) : null;

  // Check if there's any content to show
  const hasContent = isCompany
    ? (company?.description || company?.featured_job || company?.founded || company?.headcount_growth_rate)
    : (recruiter?.description || recruiter?.industries || recruiter?.email || recruiter?.phone || recruiter?.linkedin_url);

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
            : `Show ${isCompany ? 'company' : 'recruiter'} details`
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

              {/* Culture & values */}
              {(company.headcount_growth_rate || company.funding_stage || company.founded) && (
                <div className="p-4 rounded-xl bg-purple-50/40 border border-purple-100/60">
                  <h4 className="text-sm font-semibold text-purple-900 mb-3 flex items-center gap-2">
                    <span className="text-purple-600">✨</span>
                    Culture & values
                  </h4>
                  <div className="space-y-2">
                    {company.headcount_growth_rate && (
                      <div className="flex items-center gap-2 text-sm text-purple-800/90">
                        <span>🌍</span>
                        <span>Growing team ({company.headcount_growth_rate} growth rate)</span>
                      </div>
                    )}
                    {company.founded && (
                      <div className="flex items-center gap-2 text-sm text-purple-800/90">
                        <span>🚀</span>
                        <span>Founded in {company.founded}</span>
                      </div>
                    )}
                  </div>
                </div>
              )}
            </>
          )}

          {/* Recruiter-specific content */}
          {!isCompany && recruiter && (
            <>
              {/* Recruiter description */}
              {recruiter.description && (
                <div>
                  <h4 className="text-sm font-semibold text-gray-900 mb-2">
                    About the recruiter
                  </h4>
                  <p className="text-sm text-gray-700 leading-relaxed">
                    {recruiter.description}
                  </p>
                </div>
              )}

              {/* Industries served */}
              {recruiter.industries && recruiter.industries.length > 0 && (
                <div>
                  <h4 className="text-sm font-semibold text-gray-900 mb-2">
                    Industries served
                  </h4>
                  <div className="flex flex-wrap gap-2">
                    {recruiter.industries.map((industry, index) => (
                      <span
                        key={index}
                        className="inline-flex items-center px-2.5 py-1 rounded-md text-xs font-medium bg-emerald-50 text-emerald-700 ring-1 ring-inset ring-emerald-600/20"
                      >
                        {industry}
                      </span>
                    ))}
                  </div>
                </div>
              )}

              {/* Contact information */}
              {(recruiter.email || recruiter.phone || recruiter.linkedin_url) && (
                <div>
                  <h4 className="text-sm font-semibold text-gray-900 mb-3">
                    Contact information
                  </h4>
                  <div className="flex flex-wrap items-center gap-3">
                    {recruiter.email && (
                      <button
                        onClick={(e) => handleContactClick(e, `mailto:${recruiter.email}`)}
                        className="flex items-center gap-2 px-3 py-2 text-sm text-gray-700 bg-gray-50 hover:bg-gray-100 rounded-lg transition-colors border border-gray-200"
                      >
                        <Mail className="w-4 h-4" />
                        <span>Email</span>
                      </button>
                    )}
                    {recruiter.phone && (
                      <button
                        onClick={(e) => handleContactClick(e, `tel:${recruiter.phone}`)}
                        className="flex items-center gap-2 px-3 py-2 text-sm text-gray-700 bg-gray-50 hover:bg-gray-100 rounded-lg transition-colors border border-gray-200"
                      >
                        <Phone className="w-4 h-4" />
                        <span>Call</span>
                      </button>
                    )}
                    {recruiter.linkedin_url && (
                      <button
                        onClick={(e) => handleContactClick(e, recruiter.linkedin_url!)}
                        className="flex items-center gap-2 px-3 py-2 text-sm text-blue-700 bg-blue-50 hover:bg-blue-100 rounded-lg transition-colors border border-blue-200"
                      >
                        <Linkedin className="w-4 h-4" />
                        <span>LinkedIn</span>
                      </button>
                    )}
                  </div>
                </div>
              )}

              {/* Website */}
              {recruiter.website && (
                <div className="flex items-center gap-2 text-sm text-gray-500">
                  <Globe className="w-4 h-4" />
                  <span className="truncate">{recruiter.website.replace(/^https?:\/\//, '').replace(/\/$/, '')}</span>
                </div>
              )}
            </>
          )}
        </div>
      )}
    </div>
  );
}
