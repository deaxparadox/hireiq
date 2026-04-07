// frontend/components/dashboard/InlineJobCard.tsx
// Individual job card displayed inline under a company with dual CTAs

import React, { useState } from 'react';
import { MapPin, ExternalLink, ChevronDown, ChevronUp, Users, Briefcase } from 'lucide-react';

export interface InlineJob {
  id: string;
  title: string;
  description: string;
  company: string;
  categories?: string[];
  seniority?: string;
  onet_occupation?: string;
  location?: string;
  location_data?: Array<{ city?: string; country?: string; region?: string }>;
  source_url?: string;
  application_url?: string;
  relevance_reason?: string;
  salary?: string;
  salary_min_usd?: number;
  salary_max_usd?: number;
  posted_at?: string;      // ISO date - when job was originally posted
  last_seen_at?: string;   // ISO date - when PredictLeads last verified job is open
}

interface InlineJobCardProps {
  job: InlineJob;
  companyName: string;
  isApplied?: boolean;
  onConnectFirst: (job: InlineJob) => void;
  onApplyTrack: (job: InlineJob) => void;
  onTrackProgress?: (job: InlineJob) => void;
  onFollowUpHelp?: (job: InlineJob) => void;
}

export default function InlineJobCard({
  job,
  companyName,
  isApplied = false,
  onConnectFirst,
  onApplyTrack,
  onTrackProgress,
  onFollowUpHelp,
}: InlineJobCardProps) {
  const [isExpanded, setIsExpanded] = useState(false);

  const hasDetails = job.description || (job.categories && job.categories.length > 0) || job.relevance_reason;

  // Story 5: prefer structured location_data over legacy location text.
  const displayLocation = (() => {
    const first = job.location_data?.[0];
    const parts = [first?.city, first?.country].filter(Boolean);
    if (parts.length) return parts.join(', ');
    return job.location;
  })();

  const displaySalary = job.salary || (
    typeof job.salary_min_usd === 'number' || typeof job.salary_max_usd === 'number'
      ? `$${job.salary_min_usd?.toLocaleString() || 0} - $${job.salary_max_usd?.toLocaleString() || 0}`
      : undefined
  );

  // Calculate job age in days based on when it was originally posted
  const getJobAgeDays = (): number | null => {
    if (!job.posted_at) return null;
    const postedDate = new Date(job.posted_at);
    return Math.floor((Date.now() - postedDate.getTime()) / (1000 * 60 * 60 * 24));
  };
  const jobAgeDays = getJobAgeDays();

  return (
    <div className={`group/job border rounded-xl p-3.5 transition-all duration-300 ${
      isApplied
        ? 'bg-emerald-50/50 border-emerald-200 shadow-sm'
        : 'bg-white border-gray-100 hover:border-[var(--color-accent-light)] hover:shadow-md hover:-translate-y-0.5'
    }`}>
      {/* Job Header */}
      <div className="flex items-start justify-between gap-3">
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2 mb-1">
            <div className={`w-6 h-6 rounded-lg flex items-center justify-center ${isApplied ? 'bg-emerald-100 text-emerald-600' : 'bg-gray-50 text-[var(--color-accent)]'}`}>
              <Briefcase className="w-3.5 h-3.5" />
            </div>
            <p 
              className="font-bold text-[14px] text-gray-900 truncate tracking-tight"
              style={{ fontFamily: 'var(--font-family-card)' }}
            >
              {job.title}
            </p>
          </div>
 
          {/* Location & Salary */}
          <div className="flex items-center gap-3 ml-8 text-[11px] text-gray-500 font-medium">
            {job.location && (
              <span className="flex items-center gap-1">
                <MapPin className="w-3 h-3 opacity-70" />
                {job.location}
              </span>
            )}
            {job.salary && (
              <span className="text-emerald-600 bg-emerald-50 px-1.5 py-0.5 rounded-md border border-emerald-100/50">
                {job.salary}
              </span>
            )}
          </div>
        </div>
 
        {/* External Link */}
        {job.source_url && (
          <a
            href={job.source_url}
            target="_blank"
            rel="noopener noreferrer"
            className="text-gray-300 hover:text-[var(--color-accent)] p-1.5 transition-all hover:bg-gray-50 rounded-lg"
            onClick={(e) => e.stopPropagation()}
            title="View job posting"
          >
            <ExternalLink className="w-3.5 h-3.5" />
          </a>
        )}
      </div>
 
      {/* Applied State Badge */}
      {isApplied && (
        <div className="mt-3 ml-8 flex items-center gap-1.5 text-[11px] text-emerald-700 bg-white border border-emerald-100 px-2 py-1 rounded-full w-fit shadow-sm">
          <span className="text-emerald-500 font-bold">✓</span>
          <span className="font-semibold uppercase tracking-wider">Active Application</span>
        </div>
      )}
 
      {/* Job age info */}
      {jobAgeDays !== null && jobAgeDays > 0 && !isApplied && (
        <div className="mt-2.5 ml-8 flex items-center gap-1.5 text-[11px] text-gray-400">
          <div className="w-1 h-1 rounded-full bg-gray-300" />
          <span>Active for {jobAgeDays} {jobAgeDays === 1 ? 'day' : 'days'}</span>
        </div>
      )}
 
      {/* Expandable Details */}
      {hasDetails && (
        <div className="ml-8 mt-1.5">
          <button
            onClick={() => setIsExpanded(!isExpanded)}
            className="flex items-center gap-1 text-[11px] font-semibold text-[var(--color-accent)] hover:underline transition-all"
          >
            {isExpanded ? (
              <>
                <ChevronUp className="w-3 h-3" />
                <span>Collapse info</span>
              </>
            ) : (
              <>
                <ChevronDown className="w-3 h-3" />
                <span>Why it matches</span>
              </>
            )}
          </button>
 
          {isExpanded && (
            <div className="mt-2 space-y-2.5 text-[12px] text-gray-600 bg-gray-50/80 border border-gray-100 p-2.5 rounded-xl">
              {job.relevance_reason && (
                <div className="flex gap-2">
                  <div className="mt-1 flex-shrink-0 w-1 h-1 rounded-full bg-[var(--color-accent)] opacity-40" />
                  <p className="leading-relaxed">
                    <span className="font-bold text-gray-900">Match Reason: </span>
                    {job.relevance_reason}
                  </p>
                </div>
              )}
              {job.description && (
                <div className="flex gap-2 text-gray-500">
                  <div className="mt-1 flex-shrink-0 w-1 h-1 rounded-full bg-gray-300" />
                  <p className="line-clamp-3 leading-relaxed">
                    {job.description}
                  </p>
                </div>
              )}
            </div>
          )}
        </div>
      )}
 
      {/* CTAs */}
      <div className="mt-4 ml-8 flex items-center gap-2">
        {isApplied ? (
          <>
            <button
              onClick={() => onTrackProgress?.(job)}
              className="flex-1 text-[12px] bg-white border border-emerald-200 text-emerald-700 px-3 py-2 rounded-lg hover:bg-emerald-50 transition-colors font-bold shadow-sm"
            >
              Track Progress
            </button>
            <button
              onClick={() => onFollowUpHelp?.(job)}
              className="flex-1 text-[12px] bg-[var(--color-accent)] text-white px-3 py-2 rounded-lg hover:opacity-90 transition-colors font-bold flex items-center justify-center gap-1.5 shadow-sm"
            >
              <Users className="w-3.5 h-3.5" />
              Get Help
            </button>
          </>
        ) : (
          <>
            <button
              onClick={() => onConnectFirst(job)}
              className="flex-1 text-[12px] bg-white border border-gray-200 text-gray-700 px-3 py-2 rounded-xl hover:bg-gray-50 transition-colors font-bold shadow-sm"
            >
              Connect First
            </button>
            <button
              onClick={() => onApplyTrack(job)}
              className="flex-1 text-[12px] bg-[var(--color-accent)] text-white px-3 py-2 rounded-xl hover:opacity-90 transition-colors font-bold shadow-md"
            >
              Apply & Track
            </button>
          </>
        )}
      </div>
    </div>
  );
}
