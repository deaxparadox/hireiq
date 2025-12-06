// frontend/components/opportunities/OpportunityCardHeader.tsx

'use client';

import React from 'react';
import { Building2, Users, Heart, Loader2, MapPin, Briefcase } from 'lucide-react';
import type { OpportunityCardHeaderProps, Company, Recruiter } from './types';

export default function OpportunityCardHeader({
  opportunity,
  accentColor,
  onSave,
  isSaved = false,
  isSaving = false,
}: OpportunityCardHeaderProps) {
  const isCompany = 'industry' in opportunity;
  const company = isCompany ? (opportunity as Company) : null;
  const recruiter = !isCompany ? (opportunity as Recruiter) : null;

  const handleSave = async (e: React.MouseEvent) => {
    e.stopPropagation();
    e.preventDefault();

    if (isSaving || !onSave) return;
    await onSave(opportunity);
  };

  const getCompanyInitial = () => {
    return opportunity.name.charAt(0).toUpperCase();
  };

  // Industry/focus tags (compact pills)
  const getIndustryTags = () => {
    const tags: JSX.Element[] = [];

    if (isCompany && company) {
      // Hiring badge if applicable
      if (company.active_job_count && company.active_job_count > 0) {
        tags.push(
          <span
            key="hiring"
            className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md bg-emerald-50 text-emerald-700 text-xs font-medium border border-emerald-100"
          >
            <span className="w-1.5 h-1.5 rounded-full bg-emerald-500 animate-pulse"></span>
            Hiring · {company.active_job_count}
          </span>
        );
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
    } else if (recruiter) {
      // Recruiter industry tags
      if (recruiter.industries && recruiter.industries.length > 0) {
        recruiter.industries.slice(0, 2).forEach((industry, index) => {
          tags.push(
            <span
              key={`industry-${index}`}
              className="inline-flex items-center px-2 py-0.5 rounded-md bg-emerald-50 text-emerald-700 text-xs font-medium border border-emerald-100"
            >
              {industry}
            </span>
          );
        });
      }
    }

    return tags;
  };

  // Work-style & lifestyle badges (separate row)
  const getLifestyleBadges = () => {
    const badges: JSX.Element[] = [];

    if (isCompany && company) {
      // Work setup badge (Hybrid/Remote/On-site)
      if (company.location) {
        // Infer work style - you can add this field to Company interface if available
        badges.push(
          <span
            key="workstyle"
            className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md bg-amber-50 text-amber-700 text-xs font-medium border border-amber-100"
          >
            🏡 Hybrid
          </span>
        );
      }

      // Work-life balance
      badges.push(
        <span
          key="balance"
          className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md bg-rose-50 text-rose-700 text-xs font-medium border border-rose-100"
        >
          ⚖️ Work-life balance
        </span>
      );

      // Fast growing (if applicable)
      if (company.headcount_growth_rate && parseFloat(company.headcount_growth_rate.replace('%', '')) > 20) {
        badges.push(
          <span
            key="growth"
            className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md bg-teal-50 text-teal-700 text-xs font-medium border border-teal-100"
          >
            📈 Fast growing
          </span>
        );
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
          ) : recruiter ? (
            <>
              <span className="inline-flex items-center gap-0.5 font-medium text-emerald-700">
                <Users className="w-3 h-3" />
                Recruiter
              </span>
              {recruiter.city && (
                <>
                  <span>·</span>
                  <span className="inline-flex items-center gap-0.5 truncate">
                    <MapPin className="w-3 h-3" />
                    {recruiter.city}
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

      {/* Save button */}
      {onSave && (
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
      )}
    </div>
  );
}
