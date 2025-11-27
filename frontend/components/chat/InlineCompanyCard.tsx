// frontend/components/chat/InlineCompanyCard.tsx

'use client';

import React, { useState } from 'react';
import {
  Building2,
  MapPin,
  Users,
  ExternalLink,
  Heart,
  TrendingUp,
  Briefcase,
  Sparkles,
  Target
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
  // Additional fields for signal badges
  funding_stage?: string;
  is_hiring?: boolean;
  active_job_count?: number;
  headcount_growth_rate?: string;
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
  const [saving, setSaving] = useState(false);
  const [isDescriptionExpanded, setIsDescriptionExpanded] = useState(false);

  const handleSave = async (e: React.MouseEvent) => {
    e.stopPropagation(); // Prevent card click when clicking save
    e.preventDefault();

    if (saving || !onSave) return;

    setSaving(true);
    try {
      await onSave(company);
    } finally {
      setSaving(false);
    }
  };

  const handleCardClick = () => {
    // TODO: Open company detail page in new tab when implemented
    if (company.website) {
      window.open(company.website, '_blank', 'noopener,noreferrer');
    }
  };

  // Strip emojis from text (backend might still send them)
  const stripEmojis = (text: string): string => {
    return text
      .replace(/[\u{1F300}-\u{1F9FF}]|[\u{2600}-\u{26FF}]|[\u{2700}-\u{27BF}]|[\u{1F600}-\u{1F64F}]|[\u{1F680}-\u{1F6FF}]/gu, '')
      .trim();
  };

  // Generate signal badges based on company data
  const getSignalBadges = () => {
    const badges: { label: string; color: string; icon?: React.ReactNode }[] = [];

    // Company type badge - always show if available
    if (company.company_type) {
      const type = company.company_type.toLowerCase();
      if (type.includes('startup')) {
        badges.push({ label: 'Startup', color: 'bg-purple-100 text-purple-700' });
      } else if (type.includes('enterprise') || type.includes('public')) {
        badges.push({ label: 'Enterprise', color: 'bg-blue-100 text-blue-700' });
      } else {
        badges.push({ label: company.company_type, color: 'bg-gray-100 text-gray-700' });
      }
    }

    // Size badge - use employee_count or size
    if (company.size) {
      const size = company.size.toLowerCase();
      if (size.includes('1-10') || size.includes('11-50') || size.includes('small')) {
        badges.push({ label: 'Small Team', color: 'bg-amber-100 text-amber-700' });
      } else if (size.includes('1000') || size.includes('enterprise') || size.includes('large')) {
        badges.push({ label: 'Large Company', color: 'bg-indigo-100 text-indigo-700' });
      }
    }

    // Funding stage badge
    if (company.funding_stage) {
      const stage = company.funding_stage.toLowerCase();
      if (stage.includes('seed') || stage.includes('series a')) {
        badges.push({ label: 'Early Stage', color: 'bg-orange-100 text-orange-700' });
      } else if (stage.includes('series b') || stage.includes('series c')) {
        badges.push({ label: 'Growth Stage', color: 'bg-green-100 text-green-700' });
      }
    }

    // Hiring badge
    if (company.active_job_count && company.active_job_count > 0) {
      badges.push({
        label: `${company.active_job_count} jobs`,
        color: 'bg-emerald-100 text-emerald-700',
        icon: <Briefcase className="w-3 h-3" />
      });
    }

    // Growth badge
    if (company.headcount_growth_rate) {
      const growth = parseFloat(company.headcount_growth_rate.replace('%', ''));
      if (growth > 20) {
        badges.push({
          label: 'Growing fast',
          color: 'bg-teal-100 text-teal-700',
          icon: <TrendingUp className="w-3 h-3" />
        });
      }
    }

    return badges;
  };

  const signalBadges = getSignalBadges();

  return (
    <div
      className={`
        relative bg-white border rounded-lg p-4
        transition-all duration-200 cursor-pointer
        ${isHovered ? 'border-blue-300 shadow-md' : 'border-gray-200 shadow-sm'}
      `}
      onMouseEnter={() => setIsHovered(true)}
      onMouseLeave={() => setIsHovered(false)}
      onClick={handleCardClick}
    >
      {/* Header: Company Name + Employee Count + Save Button */}
      <div className="flex items-start justify-between mb-1.5">
        <div className="flex items-center gap-2">
          <Building2 className="w-4 h-4 text-gray-500 flex-shrink-0" />
          <h3 className="text-base font-semibold text-gray-900">
            {company.name}
          </h3>
          {company.employee_count && (
            <span className="text-xs text-gray-500 flex items-center gap-1">
              <Users className="w-3 h-3" />
              {company.employee_count}
            </span>
          )}
        </div>

        {/* Save/Bookmark Button */}
        {onSave && (
          <button
            onClick={handleSave}
            disabled={saving}
            className={`
              p-1.5 rounded-full transition-colors flex-shrink-0
              ${isSaved
                ? 'text-red-500 hover:text-red-600 bg-red-50'
                : 'text-gray-400 hover:text-red-500 hover:bg-red-50'
              }
              ${saving ? 'opacity-50 cursor-not-allowed' : ''}
            `}
            title={isSaved ? 'Unsave company' : 'Save company'}
          >
            <Heart className={`w-4 h-4 ${isSaved ? 'fill-current' : ''}`} />
          </button>
        )}
      </div>

      {/* Tagline/Description - expandable with Show more */}
      {company.description && (
        <div className="mb-2">
          <p className={`text-sm text-gray-600 ${!isDescriptionExpanded ? 'line-clamp-2' : ''}`}>
            {company.description}
          </p>
          {company.description.length > 120 && (
            <button
              onClick={(e) => {
                e.stopPropagation();
                setIsDescriptionExpanded(!isDescriptionExpanded);
              }}
              className="text-xs text-blue-600 hover:text-blue-700 mt-1 font-medium"
            >
              {isDescriptionExpanded ? 'Show less' : 'Show more'}
            </button>
          )}
        </div>
      )}

      {/* Industry + Location Row */}
      <div className="flex flex-wrap items-center gap-2 mb-2 text-xs text-gray-600">
        <span className="font-medium text-blue-600">{company.industry}</span>
        {company.location && (
          <span className="flex items-center gap-1">
            <MapPin className="w-3 h-3" />
            {company.location}
          </span>
        )}
      </div>

      {/* Signal Badges - Wellfound style pills */}
      {signalBadges.length > 0 && (
        <div className="flex flex-wrap gap-1.5 mb-3">
          {signalBadges.map((badge, index) => (
            <span
              key={index}
              className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-xs font-medium ${badge.color}`}
            >
              {badge.icon}
              {badge.label}
            </span>
          ))}
        </div>
      )}

      {/* Why This Match - the compelling value proposition */}
      {company.match_reasons && company.match_reasons.length > 0 && (
        <div className="flex items-start gap-2 mb-2 p-2.5 bg-gradient-to-r from-blue-50 to-indigo-50 rounded-lg border border-blue-100">
          <Sparkles className="w-4 h-4 text-blue-600 flex-shrink-0 mt-0.5" />
          <div>
            <span className="text-[10px] font-semibold text-blue-500 uppercase tracking-wide">Why you'd thrive here</span>
            <p className="text-sm text-blue-800 leading-relaxed mt-0.5">
              {company.match_reasons[0]}
            </p>
          </div>
        </div>
      )}

      {/* Positioning Strategy - compelling, actionable advice */}
      {company.positioning_advice && company.positioning_advice.length > 0 && (
        <div className="p-3 bg-gradient-to-br from-emerald-50 to-teal-50 rounded-lg border border-emerald-100">
          <div className="flex items-center gap-2 mb-2">
            <div className="p-1 bg-emerald-100 rounded">
              <Target className="w-3.5 h-3.5 text-emerald-600" />
            </div>
            <span className="text-xs font-semibold text-emerald-800">How to get in</span>
          </div>
          <div className="space-y-2">
            {company.positioning_advice.slice(0, 2).map((tip, index) => (
              <p key={index} className="text-sm text-emerald-700 leading-relaxed pl-1 border-l-2 border-emerald-200">
                {stripEmojis(tip)}
              </p>
            ))}
          </div>
        </div>
      )}

      {/* Website Link Indicator - visible on hover */}
      {company.website && isHovered && (
        <div className="absolute top-3 right-10 transition-opacity">
          <ExternalLink className="w-4 h-4 text-gray-400" />
        </div>
      )}
    </div>
  );
}
