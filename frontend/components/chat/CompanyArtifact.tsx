"use client";

import React from 'react';
import { Building2, Calendar, Search, ExternalLink } from 'lucide-react';

interface Company {
  name: string;
  industry: string;
  location?: string;
  company_type?: string;
  description?: string;
  website?: string;
  employee_count?: string;
}

interface Artifact {
  type: 'company_results';
  companies: Company[];
  searchQuery?: string;
  timestamp: Date | string;
  created_by_intent: string; // REQUIRED: Intent that created this artifact
}

interface CompanyArtifactProps {
  artifact: Artifact;
  onClick: () => void;
}

const CompanyArtifact: React.FC<CompanyArtifactProps> = ({ artifact, onClick }) => {
  const { companies, searchQuery, timestamp } = artifact;
  const companyCount = companies.length;
  
  const formatTime = (date: Date | string) => {
    try {
      // Convert to Date object if it's a string
      const dateObj = typeof date === 'string' ? new Date(date) : date;
      
      // Check if the date is valid
      if (isNaN(dateObj.getTime())) {
        return 'Invalid time';
      }
      
      return new Intl.DateTimeFormat('en-US', {
        hour: 'numeric',
        minute: '2-digit',
        hour12: true
      }).format(dateObj);
    } catch (error) {
      console.error('Error formatting time:', error);
      return 'Unknown time';
    }
  };

  const getCompanyPreview = () => {
    if (companyCount === 0) return 'No companies found';
    if (companyCount === 1) return companies[0].name;
    if (companyCount === 2) return `${companies[0].name} and ${companies[1].name}`;
    return `${companies[0].name}, ${companies[1].name} and ${companyCount - 2} more`;
  };

  return (
    <div 
      onClick={onClick}
      className="mt-3 p-4 border border-gray-200 rounded-lg bg-gray-50 hover:bg-gray-100 hover:border-gray-300 cursor-pointer transition-all duration-200 group"
    >
      {/* Header */}
      <div className="flex items-center justify-between mb-2">
        <div className="flex items-center gap-2">
          <Building2 className="w-4 h-4 text-blue-600" />
          <span className="font-medium text-gray-900">Company Results</span>
          <ExternalLink className="w-3 h-3 text-gray-400 group-hover:text-gray-600 transition-colors" />
        </div>
        <div className="flex items-center gap-1 text-xs text-gray-500">
          <Calendar className="w-3 h-3" />
          <span>{formatTime(timestamp)}</span>
        </div>
      </div>

      {/* Content */}
      <div className="space-y-2">
        {/* Company count and preview */}
        <div className="text-sm text-gray-700">
          <span className="font-medium text-blue-600">{companyCount}</span> companies found
          {companyCount > 0 && (
            <span className="text-gray-500 ml-1">· {getCompanyPreview()}</span>
          )}
        </div>

        {/* Search query */}
        {searchQuery && (
          <div className="flex items-center gap-1 text-xs text-gray-500">
            <Search className="w-3 h-3" />
            <span className="italic">"{searchQuery}"</span>
          </div>
        )}

        {/* Industries preview */}
        {companyCount > 0 && (
          <div className="text-xs text-gray-500">
            Industries: {[...new Set(companies.slice(0, 3).map(c => c.industry))].join(', ')}
            {companyCount > 3 && '...'}
          </div>
        )}
      </div>

      {/* Click hint */}
      <div className="mt-2 pt-2 border-t border-gray-200 text-xs text-gray-400">
        Click to view in company panel
      </div>
    </div>
  );
};

export default CompanyArtifact;