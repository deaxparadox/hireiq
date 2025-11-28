// frontend/components/chat/InlineRecruiterCard.tsx

'use client';

import React, { useState } from 'react';
import {
  MapPin,
  ExternalLink,
  Globe,
  Mail,
  Phone,
  Linkedin,
  Building2,
  Users
} from 'lucide-react';

interface Recruiter {
  id: string;
  name: string;
  website?: string;
  logo_url?: string;
  description?: string;
  industries?: string[];
  countries?: string[];
  city?: string;
  email?: string;
  phone?: string;
  linkedin_url?: string;
  founded?: number;
  verified?: boolean;
}

interface InlineRecruiterCardProps {
  recruiter: Recruiter;
}

export default function InlineRecruiterCard({
  recruiter
}: InlineRecruiterCardProps) {
  const [isHovered, setIsHovered] = useState(false);
  const [isDescriptionExpanded, setIsDescriptionExpanded] = useState(false);

  const handleCardClick = () => {
    if (recruiter.website) {
      window.open(recruiter.website, '_blank', 'noopener,noreferrer');
    } else if (recruiter.linkedin_url) {
      window.open(recruiter.linkedin_url, '_blank', 'noopener,noreferrer');
    }
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' || e.key === ' ') {
      e.preventDefault();
      handleCardClick();
    }
  };

  const handleContactClick = (e: React.MouseEvent, url: string) => {
    e.stopPropagation();
    window.open(url, '_blank', 'noopener,noreferrer');
  };

  // Emerald/Teal gradient for recruiters (different from company indigo/violet)
  const getAccentColor = () => {
    return 'from-emerald-500 to-teal-600';
  };

  const getBadgeStyles = () => {
    return 'bg-emerald-50 text-emerald-700 ring-emerald-600/20';
  };

  const shouldTruncate = (recruiter.description?.length || 0) > 120;

  return (
    <div
      className={`
        group relative overflow-hidden rounded-xl
        border transition-all duration-300 ease-out
        ${isHovered
          ? 'border-emerald-200 shadow-lg shadow-emerald-100/50 -translate-y-0.5 bg-gradient-to-br from-white to-emerald-50/30'
          : 'border-stone-200 shadow-sm bg-white'
        }
      `}
      onMouseEnter={() => setIsHovered(true)}
      onMouseLeave={() => setIsHovered(false)}
      onClick={handleCardClick}
      onKeyDown={handleKeyDown}
      tabIndex={0}
      role="button"
      aria-label={`View ${recruiter.name} - Recruiter`}
    >
      {/* Left Accent Bar - Emerald/Teal gradient */}
      <div className={`absolute left-0 top-0 bottom-0 w-1 bg-gradient-to-b ${getAccentColor()}`} />

      {/* Card Content */}
      <div className="pl-4 pr-4 py-4">
        {/* Header Row */}
        <div className="flex items-start justify-between gap-3 mb-3">
          <div className="flex-1 min-w-0">
            {/* Recruiter Name with badge */}
            <div className="flex items-center gap-2 mb-1">
              <div className="flex-shrink-0 w-5 h-5 rounded bg-gradient-to-br from-emerald-500 to-teal-600 flex items-center justify-center">
                <Users className="w-3 h-3 text-white" />
              </div>
              <h3 className="text-[15px] font-semibold text-gray-900 truncate">
                {recruiter.name}
              </h3>
              {(recruiter.website || recruiter.linkedin_url) && (
                <ExternalLink className={`w-3.5 h-3.5 flex-shrink-0 transition-opacity duration-200 ${isHovered ? 'text-gray-400 opacity-100' : 'opacity-0'}`} />
              )}
            </div>

            {/* Meta Row: City/Location */}
            <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-[13px] text-stone-500">
              <span className="font-medium text-emerald-700">Recruiter</span>
              {recruiter.city && (
                <span className="flex items-center gap-1">
                  <MapPin className="w-3 h-3" />
                  {recruiter.city}
                </span>
              )}
              {recruiter.founded && (
                <span className="flex items-center gap-1">
                  <Building2 className="w-3 h-3" />
                  Est. {recruiter.founded}
                </span>
              )}
            </div>
          </div>
        </div>

        {/* Description */}
        {recruiter.description && (
          <div className="mb-3">
            <p className={`text-[13px] text-stone-600 leading-relaxed ${!isDescriptionExpanded && shouldTruncate ? 'line-clamp-2' : ''}`}>
              {recruiter.description}
            </p>
            {shouldTruncate && (
              <button
                onClick={(e) => {
                  e.stopPropagation();
                  setIsDescriptionExpanded(!isDescriptionExpanded);
                }}
                className="text-[12px] font-medium text-emerald-600 hover:text-emerald-700 mt-1 transition-colors"
              >
                {isDescriptionExpanded ? 'Show less' : 'Show more'}
              </button>
            )}
          </div>
        )}

        {/* Industry Badges */}
        {recruiter.industries && recruiter.industries.length > 0 && (
          <div className="flex flex-wrap gap-2 mb-3">
            {recruiter.industries.slice(0, 3).map((industry, index) => (
              <span
                key={index}
                className={`inline-flex items-center px-2.5 py-1 rounded-md text-[11px] font-medium ring-1 ring-inset ${getBadgeStyles()}`}
              >
                {industry}
              </span>
            ))}
            {recruiter.industries.length > 3 && (
              <span className="inline-flex items-center px-2.5 py-1 rounded-md text-[11px] font-medium text-stone-500 bg-stone-50 ring-1 ring-inset ring-stone-200">
                +{recruiter.industries.length - 3} more
              </span>
            )}
          </div>
        )}

        {/* Contact Info Row */}
        <div className="flex flex-wrap items-center gap-3 text-[12px]">
          {recruiter.email && (
            <button
              onClick={(e) => handleContactClick(e, `mailto:${recruiter.email}`)}
              className="flex items-center gap-1.5 text-stone-500 hover:text-emerald-600 transition-colors"
            >
              <Mail className="w-3.5 h-3.5" />
              <span className="hidden sm:inline">Email</span>
            </button>
          )}
          {recruiter.phone && (
            <button
              onClick={(e) => handleContactClick(e, `tel:${recruiter.phone}`)}
              className="flex items-center gap-1.5 text-stone-500 hover:text-emerald-600 transition-colors"
            >
              <Phone className="w-3.5 h-3.5" />
              <span className="hidden sm:inline">Call</span>
            </button>
          )}
          {recruiter.linkedin_url && (
            <button
              onClick={(e) => handleContactClick(e, recruiter.linkedin_url!)}
              className="flex items-center gap-1.5 text-stone-500 hover:text-blue-600 transition-colors"
            >
              <Linkedin className="w-3.5 h-3.5" />
              <span className="hidden sm:inline">LinkedIn</span>
            </button>
          )}
        </div>

        {/* Website CTA - visible on hover */}
        {recruiter.website && isHovered && (
          <div className="mt-3 pt-3 border-t border-stone-100">
            <div className="flex items-center gap-2 text-[12px] text-stone-500">
              <Globe className="w-3.5 h-3.5" />
              <span className="truncate">{recruiter.website.replace(/^https?:\/\//, '').replace(/\/$/, '')}</span>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
