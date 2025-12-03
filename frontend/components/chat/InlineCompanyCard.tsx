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
  Calendar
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
  const [isDescriptionExpanded, setIsDescriptionExpanded] = useState(false);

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

  const stripEmojis = (text: string): string => {
    return text
      .replace(/[\u{1F300}-\u{1F9FF}]|[\u{2600}-\u{26FF}]|[\u{2700}-\u{27BF}]|[\u{1F600}-\u{1F64F}]|[\u{1F680}-\u{1F6FF}]/gu, '')
      .trim();
  };

  // Get accent color based on company type/industry - using vibrant indigo-violet palette
  const getAccentColor = () => {
    const type = company.company_type?.toLowerCase() || '';
    const industry = company.industry?.toLowerCase() || '';

    if (type.includes('startup')) return 'from-violet-500 to-purple-600';
    if (type.includes('enterprise') || type.includes('public')) return 'from-indigo-500 to-blue-600';
    if (industry.includes('ai') || industry.includes('tech')) return 'from-indigo-500 to-violet-600';
    if (industry.includes('fintech') || industry.includes('finance')) return 'from-emerald-500 to-teal-600';
    if (industry.includes('health')) return 'from-rose-500 to-pink-600';
    if (industry.includes('semiconductor') || industry.includes('manufacturing')) return 'from-indigo-600 to-violet-700';
    return 'from-indigo-500 to-violet-600';
  };

  const getSignalBadges = () => {
    const badges: { label: string; variant: 'purple' | 'blue' | 'amber' | 'emerald' | 'teal' | 'gray'; icon?: React.ReactNode }[] = [];

    if (company.company_type) {
      const type = company.company_type.toLowerCase();
      if (type.includes('startup')) {
        badges.push({ label: 'Startup', variant: 'purple' });
      } else if (type.includes('enterprise') || type.includes('public')) {
        badges.push({ label: 'Enterprise', variant: 'blue' });
      }
    }

    if (company.funding_stage) {
      const stage = company.funding_stage.toLowerCase();
      if (stage.includes('seed') || stage.includes('series a')) {
        badges.push({ label: 'Early Stage', variant: 'amber' });
      } else if (stage.includes('series b') || stage.includes('series c')) {
        badges.push({ label: 'Growth Stage', variant: 'emerald' });
      }
    }

    if (company.active_job_count && company.active_job_count > 0) {
      badges.push({
        label: `${company.active_job_count} open roles`,
        variant: 'emerald',
        icon: <Briefcase className="w-3 h-3" />
      });
    }

    if (company.headcount_growth_rate) {
      const growth = parseFloat(company.headcount_growth_rate.replace('%', ''));
      if (growth > 20) {
        badges.push({
          label: 'Rapidly growing',
          variant: 'teal',
          icon: <TrendingUp className="w-3 h-3" />
        });
      }
    }

    return badges.slice(0, 3); // Max 3 badges
  };

  const getBadgeStyles = (variant: string) => {
    const styles: Record<string, string> = {
      purple: 'bg-purple-50 text-purple-700 ring-purple-600/20',
      blue: 'bg-blue-50 text-blue-700 ring-blue-600/20',
      amber: 'bg-amber-50 text-amber-700 ring-amber-600/20',
      emerald: 'bg-emerald-50 text-emerald-700 ring-emerald-600/20',
      teal: 'bg-teal-50 text-teal-700 ring-teal-600/20',
      gray: 'bg-gray-50 text-gray-700 ring-gray-600/20',
    };
    return styles[variant] || styles.gray;
  };

  const signalBadges = getSignalBadges();
  const shouldTruncate = (company.description?.length || 0) > 150;

  return (
    <div
      className={`
        group relative overflow-hidden rounded-xl
        border transition-all duration-300 ease-out
        ${isHovered
          ? 'border-indigo-200 shadow-lg shadow-indigo-100/50 -translate-y-0.5 bg-gradient-to-br from-white to-indigo-50/30'
          : 'border-stone-200 shadow-sm bg-white'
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
      {/* Left Accent Bar */}
      <div className={`absolute left-0 top-0 bottom-0 w-1 bg-gradient-to-b ${getAccentColor()}`} />

      {/* Card Content */}
      <div className="pl-4 pr-4 py-4">
        {/* Header Row */}
        <div className="flex items-start justify-between gap-3 mb-3">
          <div className="flex-1 min-w-0">
            {/* Company Name */}
            <div className="flex items-center gap-2 mb-1">
              <h3 className="text-[15px] font-semibold text-gray-900 truncate">
                {company.name}
              </h3>
              {company.website && (
                <ExternalLink className={`w-3.5 h-3.5 flex-shrink-0 transition-opacity duration-200 ${isHovered ? 'text-gray-400 opacity-100' : 'opacity-0'}`} />
              )}
            </div>

            {/* Meta Row: Industry, Location, Size */}
            <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-[13px] text-stone-500">
              <span className="font-medium text-stone-700">{company.industry}</span>
              {company.location && (
                <span className="flex items-center gap-1">
                  <MapPin className="w-3 h-3" />
                  {company.location}
                </span>
              )}
              {company.employee_count && (
                <span className="flex items-center gap-1">
                  <Users className="w-3 h-3" />
                  {company.employee_count}
                </span>
              )}
              {company.founded && (
                <span className="flex items-center gap-1">
                  <Calendar className="w-3 h-3" />
                  {company.founded}
                </span>
              )}
            </div>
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
                  ? 'bg-stone-100 text-stone-400 cursor-wait'
                  : isSaved
                  ? 'bg-rose-50 text-rose-500 hover:bg-rose-100'
                  : 'bg-stone-50 text-stone-400 hover:bg-stone-100 hover:text-rose-500'
                }
              `}
            >
              {isSaving ? (
                <Loader2 className="w-4 h-4 animate-spin" />
              ) : (
                <Heart className={`w-4 h-4 ${isSaved ? 'fill-current' : ''}`} />
              )}
            </button>
          )}
        </div>

        {/* Description */}
        {company.description && (
          <div className="mb-3">
            <p className={`text-[13px] text-stone-600 leading-relaxed ${!isDescriptionExpanded && shouldTruncate ? 'line-clamp-2' : ''}`}>
              {company.description}
            </p>
            {shouldTruncate && (
              <button
                onClick={(e) => {
                  e.stopPropagation();
                  setIsDescriptionExpanded(!isDescriptionExpanded);
                }}
                className="text-[12px] font-medium text-blue-600 hover:text-blue-700 mt-1 transition-colors"
              >
                {isDescriptionExpanded ? 'Show less' : 'Show more'}
              </button>
            )}
          </div>
        )}

        {/* Signal Badges */}
        {signalBadges.length > 0 && (
          <div className="flex flex-wrap gap-2 mb-4">
            {signalBadges.map((badge, index) => (
              <span
                key={index}
                className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md text-[11px] font-medium ring-1 ring-inset ${getBadgeStyles(badge.variant)}`}
              >
                {badge.icon}
                {badge.label}
              </span>
            ))}
          </div>
        )}

        {/* Featured Job Posting */}
        {company.featured_job && (
          <div className="mb-4 p-4 bg-gradient-to-r from-emerald-50 via-green-50 to-teal-50/50 rounded-lg border border-emerald-200/60">
            <div className="flex items-start gap-3">
              <div className="flex-shrink-0 w-7 h-7 rounded-lg bg-gradient-to-br from-emerald-500 to-teal-500 flex items-center justify-center shadow-sm">
                <Briefcase className="w-4 h-4 text-white" />
              </div>
              <div className="flex-1 min-w-0">
                <p className="text-[11px] font-semibold text-emerald-700 uppercase tracking-wide mb-1.5">
                  Matching Open Role
                </p>
                <h4 className="text-[14px] font-semibold text-gray-900 mb-2 leading-snug">
                  {company.featured_job.title}
                </h4>
                {company.featured_job.description && (
                  <p className="text-[13px] text-gray-700 leading-relaxed mb-3">
                    {company.featured_job.description}
                  </p>
                )}
                {company.featured_job.link && (
                  <a
                    href={company.featured_job.link}
                    target="_blank"
                    rel="noopener noreferrer"
                    onClick={(e) => e.stopPropagation()}
                    className="inline-flex items-center gap-1.5 text-[12px] font-medium text-emerald-600 hover:text-emerald-700 transition-colors"
                  >
                    <span>Apply on company website</span>
                    <ExternalLink className="w-3 h-3" />
                  </a>
                )}
              </div>
            </div>
          </div>
        )}

        {/* Match Reasons - Primary highlight with visible gradient */}
        {company.match_reasons && company.match_reasons.length > 0 && (
          <div className="mb-3 p-3 bg-gradient-to-r from-indigo-50 via-violet-50 to-purple-50/50 rounded-lg border border-indigo-200/60">
            <div className="flex gap-2.5">
              <div className="flex-shrink-0 w-6 h-6 rounded-md bg-gradient-to-br from-indigo-500 to-violet-500 flex items-center justify-center shadow-sm">
                <Lightbulb className="w-3.5 h-3.5 text-white" />
              </div>
              <div className="flex-1 min-w-0">
                <p className="text-[11px] font-semibold text-indigo-600 uppercase tracking-wide mb-1">
                  Why you'd thrive here
                </p>
                <p className="text-[13px] text-gray-700 leading-relaxed">
                  {company.match_reasons[0]}
                </p>
              </div>
            </div>
          </div>
        )}

        {/* Positioning Advice - Secondary, actionable */}
        {company.positioning_advice && company.positioning_advice.length > 0 && (
          <div className="p-3 bg-stone-50 rounded-lg border border-stone-100">
            <div className="flex items-center gap-2 mb-2.5">
              <div className="flex-shrink-0 w-5 h-5 rounded bg-stone-200 flex items-center justify-center">
                <Target className="w-3 h-3 text-stone-600" />
              </div>
              <p className="text-[11px] font-semibold text-stone-600 uppercase tracking-wide">
                How to get in
              </p>
            </div>
            <ul className="space-y-2">
              {company.positioning_advice.slice(0, 2).map((tip, index) => (
                <li key={index} className="flex gap-2 text-[13px] text-stone-600 leading-relaxed">
                  <span className="text-stone-400 select-none">•</span>
                  <span>{stripEmojis(tip)}</span>
                </li>
              ))}
            </ul>
          </div>
        )}

        {/* Website CTA - visible on hover */}
        {company.website && isHovered && (
          <div className="mt-3 pt-3 border-t border-stone-100">
            <div className="flex items-center gap-2 text-[12px] text-stone-500">
              <Globe className="w-3.5 h-3.5" />
              <span className="truncate">{company.website.replace(/^https?:\/\//, '').replace(/\/$/, '')}</span>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
