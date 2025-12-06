// frontend/components/chat/InlineCompanyCard.tsx

'use client';

import React, { useState } from 'react';
import {
  MapPin,
  Users,
  ExternalLink,
  Heart,
  TrendingUp,
  Briefcase,
  Lightbulb,
  Target,
  Loader2,
  Globe,
  ArrowRight,
  Building2
} from 'lucide-react';

interface Company {
  id?: string;
  name: string;
  industry: string;
  location?: string;
  company_type?: string;
  size?: string;
  description?: string;
  website?: string;
  employee_count?: string;
  founded?: number;
  match_reasons?: string[];
  positioning_advice?: string[];
  relevance_score?: number;
  source?: string;
  funding_stage?: string;
  is_hiring?: boolean;
  active_job_count?: number;
  headcount_growth_rate?: string;
  featured_job?: {
    title: string;
    description: string;
    link: string;
    source?: string;
    salary?: string;
    posted_date?: string;
  };
}

interface InlineCompanyCardProps {
  company: Company;
  onSave?: (company: Company) => void;
  isSaved?: boolean;
}

export default function InlineCompanyCard({
  company,
  onSave,
  isSaved = false
}: InlineCompanyCardProps) {
  const [isHovered, setIsHovered] = useState(false);
  const [isSaving, setIsSaving] = useState(false);
  const [isExpanded, setIsExpanded] = useState(false);

  const handleSave = async (e: React.MouseEvent) => {
    e.stopPropagation();
    e.preventDefault();

    if (isSaving || !onSave) return;

    setIsSaving(true);
    try {
      await onSave(company);
    } finally {
      setIsSaving(false);
    }
  };

  const handleCardClick = () => {
    if (company.website) {
      window.open(company.website, '_blank', 'noopener,noreferrer');
    }
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' || e.key === ' ') {
      e.preventDefault();
      handleCardClick();
    }
  };

  const getCompanyInitial = () => {
    return company.name.charAt(0).toUpperCase();
  };

  const getTimeSincePosted = () => {
    // Mock for now - could be calculated from featured_job.posted_date
    return '3d ago';
  };

  // Defensive title cleaning - backend should handle this, but this is a safety net
  const cleanJobTitle = (title: string): string => {
    if (!title) return '';

    let cleaned = title;

    // Remove "- Careers - Domain.com" pattern
    cleaned = cleaned.replace(/\s+-\s+Careers\s+-\s+[\w.-]+\s*$/i, '');

    // Remove "- Jobs - Domain.com" pattern
    cleaned = cleaned.replace(/\s+-\s+Jobs\s+-\s+[\w.-]+\s*$/i, '');

    // Remove trailing domain patterns
    cleaned = cleaned.replace(/\s+-\s+[\w-]+\.[\w.-]+\s*$/, '');

    // Fallback: if still has " - " with metadata keywords, take first part
    if (cleaned.includes(' - ')) {
      const parts = cleaned.split(' - ');
      const lastPart = parts[parts.length - 1].toLowerCase();
      if (lastPart.includes('careers') ||
          lastPart.includes('jobs') ||
          lastPart.includes('.com') ||
          lastPart.includes('.org') ||
          lastPart.includes('.io') ||
          lastPart.includes('employment') ||
          lastPart.includes('myworkday')) {
        return parts[0].trim();
      }
    }

    return cleaned.trim();
  };

  return (
    <div
      className={`
        group relative overflow-hidden rounded-2xl
        border transition-all duration-200 ease-out
        ${isHovered
          ? 'border-gray-300 shadow-md bg-white'
          : 'border-gray-200 shadow-sm bg-white'
        }
      `}
      onMouseEnter={() => setIsHovered(true)}
      onMouseLeave={() => setIsHovered(false)}
      onClick={handleCardClick}
      onKeyDown={handleKeyDown}
      tabIndex={0}
      role="button"
      aria-label={`View ${company.name} - ${company.industry}`}
    >
      {/* Card Content */}
      <div className="p-5">
        {/* Header with Avatar and Save Button */}
        <div className="flex items-start gap-4 mb-4">
          {/* Company Avatar */}
          <div className="flex-shrink-0 w-16 h-16 rounded-xl bg-gray-100 flex items-center justify-center border border-gray-200">
            <span className="text-2xl font-semibold text-gray-400">
              {getCompanyInitial()}
            </span>
          </div>

          {/* Company Info */}
          <div className="flex-1 min-w-0">
            {/* Company Name */}
            <h3 className="text-xl font-semibold text-gray-900 mb-1 truncate">
              {company.name}
            </h3>

            {/* Industry and Location */}
            <p className="text-[15px] text-gray-600 mb-0.5">
              {company.industry}
              {company.location && ` · ${company.location}`}
            </p>

            {/* Size and Type */}
            <p className="text-[15px] text-gray-500">
              {company.employee_count || company.size}
              {company.company_type && ` · ${company.company_type}`}
            </p>
          </div>

          {/* Save Button */}
          {onSave && (
            <button
              onClick={handleSave}
              disabled={isSaving}
              aria-label={isSaved ? 'Remove from saved' : 'Save company'}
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
                <Loader2 className="w-5 h-5 animate-spin" />
              ) : (
                <Heart className={`w-5 h-5 ${isSaved ? 'fill-current' : ''}`} />
              )}
            </button>
          )}
        </div>

        {/* Pill Badges Row */}
        <div className="flex flex-wrap items-center gap-2 mb-3">
          {/* Hiring Badge - Vibrant Green */}
          {company.active_job_count && company.active_job_count > 0 && (
            <span className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full bg-emerald-50 text-emerald-700 text-[13px] font-medium border border-emerald-100">
              <span className="w-1.5 h-1.5 rounded-full bg-emerald-500 animate-pulse"></span>
              Hiring · {company.active_job_count} {company.active_job_count === 1 ? 'role' : 'roles'}
            </span>
          )}

          {/* Language Badge - Soft Blue */}
          <span className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full bg-sky-50 text-sky-700 text-[13px] font-medium border border-sky-100">
            <Globe className="w-3.5 h-3.5" />
            English
          </span>

          {/* Company Type Badge - Warm Purple */}
          {company.company_type && (
            <span className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full bg-violet-50 text-violet-700 text-[13px] font-medium border border-violet-100">
              <Building2 className="w-3.5 h-3.5" />
              {company.company_type}
            </span>
          )}
        </div>

        {/* Work Style Badge - Amber/Orange */}
        {company.location && (
          <div className="mb-4 px-3 py-2 rounded-lg bg-amber-50/50 border border-amber-100/50">
            <span className="text-[14px] text-amber-800 font-medium">
              🏡 Hybrid · Remote OK within {company.location.split(',')[1]?.trim() || company.location}
            </span>
          </div>
        )}

        {/* Perks/Benefits Pills - Subtle Icons with Colors */}
        <div className="flex flex-wrap items-center gap-3 mb-5">
          {company.headcount_growth_rate && parseFloat(company.headcount_growth_rate.replace('%', '')) > 20 && (
            <span className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-teal-50 text-teal-700 text-[13px] font-medium border border-teal-100">
              <TrendingUp className="w-3.5 h-3.5" />
              Rapidly growing
            </span>
          )}
          {company.funding_stage && (
            <span className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-indigo-50 text-indigo-700 text-[13px] font-medium border border-indigo-100">
              <span>💼</span>
              {company.funding_stage}
            </span>
          )}
          <span className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-rose-50 text-rose-700 text-[13px] font-medium border border-rose-100">
            <span>⚖️</span>
            Work-life balance
          </span>
        </div>

        {/* Featured Job Role Card */}
        {company.featured_job && (
          <div className="mb-5 p-4 bg-gray-50/70 rounded-xl border border-gray-200">
            <div className="flex items-start justify-between mb-2">
              <p className="text-[11px] font-semibold text-gray-500 uppercase tracking-wide">
                Role for you
              </p>
              <span className="text-[13px] text-gray-500">
                {getTimeSincePosted()}
              </span>
            </div>

            <h4 className="text-[17px] font-semibold text-gray-900 mb-2 leading-snug">
              {cleanJobTitle(company.featured_job.title)}
            </h4>

            {company.featured_job.salary && (
              <p className="text-[14px] text-gray-600 mb-3">
                {company.featured_job.salary}
              </p>
            )}

            {company.featured_job.link && (
              <a
                href={company.featured_job.link}
                target="_blank"
                rel="noopener noreferrer"
                onClick={(e) => e.stopPropagation()}
                className="inline-flex items-center gap-1.5 text-[14px] font-semibold text-blue-600 hover:text-blue-700 transition-colors"
              >
                <span>View role & apply</span>
                <ArrowRight className="w-4 h-4" />
              </a>
            )}
          </div>
        )}

        {/* Why You'd Fit Section - Soft Blue Background */}
        {company.match_reasons && company.match_reasons.length > 0 && (
          <div className="mb-5 p-4 rounded-xl bg-blue-50/40 border border-blue-100/60">
            <h4 className="text-[15px] font-semibold text-blue-900 mb-3 flex items-center gap-2">
              <Lightbulb className="w-4 h-4 text-blue-600" />
              Why you'd fit
            </h4>
            <p className="text-[14px] text-blue-800/90 leading-relaxed">
              {company.match_reasons[0]}
            </p>
          </div>
        )}

        {/* How to Position Yourself Section */}
        {company.positioning_advice && company.positioning_advice.length > 0 && !isExpanded && (
          <button
            onClick={(e) => {
              e.stopPropagation();
              setIsExpanded(true);
            }}
            className="text-[14px] font-medium text-gray-600 hover:text-gray-900 transition-colors"
          >
            Show more
          </button>
        )}

        {/* Expanded Content */}
        {isExpanded && (
          <>
            {/* How to Position Yourself - Soft Green/Teal Background */}
            {company.positioning_advice && company.positioning_advice.length > 0 && (
              <div className="mb-5 p-4 rounded-xl bg-emerald-50/40 border border-emerald-100/60">
                <h4 className="text-[15px] font-semibold text-emerald-900 mb-4 flex items-center gap-2">
                  <Target className="w-4 h-4 text-emerald-600" />
                  How to position yourself
                </h4>
                <div className="space-y-3">
                  {company.positioning_advice.slice(0, 3).map((advice, index) => (
                    <div key={index} className="flex gap-3">
                      <span className="flex-shrink-0 w-6 h-6 rounded-full bg-emerald-100 flex items-center justify-center text-[13px] font-semibold text-emerald-700 border border-emerald-200">
                        {index + 1}
                      </span>
                      <p className="flex-1 text-[14px] text-emerald-800/90 leading-relaxed pt-0.5">
                        {advice.replace(/^[•\-]\s*/, '').replace(/[\u{1F300}-\u{1F9FF}]|[\u{2600}-\u{26FF}]|[\u{2700}-\u{27BF}]|[\u{1F600}-\u{1F64F}]|[\u{1F680}-\u{1F6FF}]/gu, '').trim()}
                      </p>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Company Description */}
            {company.description && (
              <div className="mb-5 pb-5 border-b border-gray-100">
                <h4 className="text-[15px] font-semibold text-gray-900 mb-3">
                  About the company
                </h4>
                <p className="text-[14px] text-gray-700 leading-relaxed">
                  {company.description}
                </p>
              </div>
            )}

            {/* Culture & Values - Soft Purple/Lavender Background */}
            {(company.headcount_growth_rate || company.funding_stage || company.founded) && (
              <div className="mb-5 p-4 rounded-xl bg-purple-50/40 border border-purple-100/60">
                <h4 className="text-[15px] font-semibold text-purple-900 mb-3 flex items-center gap-2">
                  <span className="text-purple-600">✨</span>
                  Culture & values
                </h4>
                <div className="space-y-2">
                  {company.headcount_growth_rate && (
                    <div className="flex items-center gap-2 text-[14px] text-purple-800/90">
                      <span>🌍</span>
                      <span>Growing team ({company.headcount_growth_rate} growth rate)</span>
                    </div>
                  )}
                  {company.founded && (
                    <div className="flex items-center gap-2 text-[14px] text-purple-800/90">
                      <span>🚀</span>
                      <span>Founded in {company.founded}</span>
                    </div>
                  )}
                </div>

                {/* Value Badges */}
                <div className="flex flex-wrap gap-2 mt-3">
                  <span className="px-3 py-1.5 rounded-full bg-purple-100 text-purple-700 text-[13px] font-medium border border-purple-200">
                    Direct feedback
                  </span>
                  <span className="px-3 py-1.5 rounded-full bg-purple-100 text-purple-700 text-[13px] font-medium border border-purple-200">
                    Innovation
                  </span>
                  <span className="px-3 py-1.5 rounded-full bg-purple-100 text-purple-700 text-[13px] font-medium border border-purple-200">
                    Work-life balance
                  </span>
                </div>
              </div>
            )}

            {/* Show Less Button */}
            <button
              onClick={(e) => {
                e.stopPropagation();
                setIsExpanded(false);
              }}
              className="text-[14px] font-medium text-gray-600 hover:text-gray-900 transition-colors"
            >
              Show less
            </button>
          </>
        )}
      </div>
    </div>
  );
}
