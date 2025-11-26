// frontend/components/chat/InlineCompanyCard.tsx

'use client';

import React, { useState } from 'react';
import { Building, MapPin, Users, ExternalLink, Heart } from 'lucide-react';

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
      {/* Header: Company Name and Save Button */}
      <div className="flex items-start justify-between mb-2">
        <div className="flex-1">
          <h3 className="text-base font-semibold text-gray-900 flex items-center gap-2">
            <Building className="w-4 h-4 text-gray-600" />
            {company.name}
          </h3>
        </div>

        {/* Save/Bookmark Button */}
        {onSave && (
          <button
            onClick={handleSave}
            disabled={saving}
            className={`
              p-1.5 rounded-full transition-colors
              ${isSaved
                ? 'text-red-500 hover:text-red-600 bg-red-50'
                : 'text-gray-400 hover:text-red-500 hover:bg-red-50'
              }
              ${saving ? 'opacity-50 cursor-not-allowed' : ''}
            `}
            title={isSaved ? 'Unsave company' : 'Save company'}
          >
            <Heart
              className={`w-4 h-4 ${isSaved ? 'fill-current' : ''}`}
            />
          </button>
        )}
      </div>

      {/* Industry and Location */}
      <div className="flex flex-wrap items-center gap-3 mb-2 text-sm text-gray-600">
        <span className="font-medium text-blue-600">{company.industry}</span>

        {company.location && (
          <span className="flex items-center gap-1">
            <MapPin className="w-3.5 h-3.5" />
            {company.location}
          </span>
        )}

        {company.company_type && (
          <span className="px-2 py-0.5 bg-gray-100 text-gray-700 rounded text-xs">
            {company.company_type}
          </span>
        )}

        {company.employee_count && (
          <span className="flex items-center gap-1 text-xs">
            <Users className="w-3.5 h-3.5" />
            {company.employee_count}
          </span>
        )}
      </div>

      {/* Description */}
      {company.description && (
        <p className="text-sm text-gray-700 mb-3 line-clamp-2">
          {company.description}
        </p>
      )}

      {/* Match Reasons (Why this match) */}
      {company.match_reasons && company.match_reasons.length > 0 && (
        <div className="mt-3 p-2.5 bg-blue-50 rounded-md border border-blue-100">
          <p className="text-xs text-blue-700 font-medium mb-1">
            💡 Why this match:
          </p>
          <p className="text-xs text-blue-600 leading-relaxed">
            {company.match_reasons[0]}
          </p>
        </div>
      )}

      {/* Positioning Advice (How to position yourself) */}
      {company.positioning_advice && company.positioning_advice.length > 0 && (
        <div className="mt-2 p-2.5 bg-green-50 rounded-md border border-green-100">
          <p className="text-xs text-green-700 font-medium mb-1.5">
            🎯 How to position yourself:
          </p>
          <ul className="space-y-1">
            {company.positioning_advice.slice(0, 3).map((tip, index) => (
              <li key={index} className="text-xs text-green-600 leading-relaxed">
                {tip}
              </li>
            ))}
          </ul>
        </div>
      )}

      {/* Website Link Indicator */}
      {company.website && (
        <div className="absolute top-3 right-12 opacity-0 group-hover:opacity-100 transition-opacity">
          <ExternalLink className="w-4 h-4 text-gray-400" />
        </div>
      )}
    </div>
  );
}
