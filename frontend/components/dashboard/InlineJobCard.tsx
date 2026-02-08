// frontend/components/dashboard/InlineJobCard.tsx
// Individual job card displayed inline under a company with dual CTAs

import React, { useState } from 'react';
import { MapPin, ExternalLink, ChevronDown, ChevronUp, Users, Briefcase } from 'lucide-react';

export interface InlineJob {
  id: string;
  title: string;
  description: string;
  company: string;
  requirements?: string;
  location?: string;
  source_url?: string;
  application_url?: string;
  relevance_reason?: string;
  salary?: string;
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

  const hasDetails = job.description || job.requirements || job.relevance_reason;

  // Calculate job age in days based on when it was originally posted
  const getJobAgeDays = (): number | null => {
    if (!job.posted_at) return null;
    const postedDate = new Date(job.posted_at);
    return Math.floor((Date.now() - postedDate.getTime()) / (1000 * 60 * 60 * 24));
  };
  const jobAgeDays = getJobAgeDays();

  return (
    <div className={`border rounded-lg p-3 transition-all ${
      isApplied
        ? 'bg-green-50 border-green-200'
        : 'bg-white border-gray-200 hover:border-[var(--color-accent-light)]'
    }`}>
      {/* Job Header */}
      <div className="flex items-start justify-between gap-2">
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2">
            <Briefcase className="w-3.5 h-3.5 text-[var(--color-accent)] flex-shrink-0" />
            <h5 className="font-medium text-sm text-gray-900 truncate">
              {job.title}
            </h5>
          </div>

          {/* Location & Salary */}
          <div className="flex items-center gap-3 mt-1 text-xs text-gray-500">
            {job.location && (
              <span className="flex items-center gap-1">
                <MapPin className="w-3 h-3" />
                {job.location}
              </span>
            )}
            {job.salary && (
              <span className="text-green-600 font-medium">{job.salary}</span>
            )}
          </div>
        </div>

        {/* External Link */}
        {job.source_url && (
          <a
            href={job.source_url}
            target="_blank"
            rel="noopener noreferrer"
            className="text-gray-400 hover:text-[var(--color-accent)] p-1 transition-colors"
            onClick={(e) => e.stopPropagation()}
            title="View job posting"
          >
            <ExternalLink className="w-3.5 h-3.5" />
          </a>
        )}
      </div>

      {/* Applied State Badge */}
      {isApplied && (
        <div className="mt-2 flex items-center gap-1.5 text-xs text-green-700 bg-green-100 px-2 py-1 rounded-md w-fit">
          <span className="text-green-600">✓</span>
          <span className="font-medium">You're applying</span>
        </div>
      )}

      {/* Job age info - neutral, factual */}
      {jobAgeDays !== null && jobAgeDays > 0 && !isApplied && (
        <div className="mt-2 flex items-center gap-1.5 text-xs text-gray-500">
          <span>Posted {jobAgeDays} {jobAgeDays === 1 ? 'day' : 'days'} ago</span>
        </div>
      )}

      {/* Expandable Details */}
      {hasDetails && (
        <>
          <button
            onClick={() => setIsExpanded(!isExpanded)}
            className="mt-2 flex items-center gap-1 text-xs text-[var(--color-accent)] hover:text-[var(--color-accent-hover)] transition-colors"
          >
            {isExpanded ? (
              <>
                <ChevronUp className="w-3 h-3" />
                <span>Hide details</span>
              </>
            ) : (
              <>
                <ChevronDown className="w-3 h-3" />
                <span>Show details</span>
              </>
            )}
          </button>

          {isExpanded && (
            <div className="mt-2 space-y-2 text-xs text-gray-600 bg-gray-50 p-2 rounded">
              {job.relevance_reason && (
                <div>
                  <span className="font-medium text-[var(--color-accent)]">Why this fits: </span>
                  <span>{job.relevance_reason}</span>
                </div>
              )}
              {job.description && (
                <div>
                  <span className="font-medium text-gray-700">Description: </span>
                  <span className="line-clamp-3">{job.description}</span>
                </div>
              )}
              {job.requirements && (
                <div>
                  <span className="font-medium text-gray-700">Requirements: </span>
                  <span className="line-clamp-2">{job.requirements}</span>
                </div>
              )}
            </div>
          )}
        </>
      )}

      {/* CTAs */}
      <div className="mt-3 flex items-center gap-2">
        {isApplied ? (
          // Post-apply CTAs
          <>
            <button
              onClick={() => onTrackProgress?.(job)}
              className="flex-1 text-xs bg-green-100 text-green-700 px-3 py-1.5 rounded-md hover:bg-green-200 transition-colors font-medium"
            >
              Track Progress
            </button>
            <button
              onClick={() => onFollowUpHelp?.(job)}
              className="flex-1 text-xs bg-[var(--color-accent-light)] text-[var(--color-accent)] px-3 py-1.5 rounded-md hover:bg-[var(--color-accent-subtle)] transition-colors font-medium flex items-center justify-center gap-1"
            >
              <Users className="w-3 h-3" />
              Follow Up Help
            </button>
          </>
        ) : (
          // Pre-apply CTAs
          <>
            <button
              onClick={() => onConnectFirst(job)}
              className="flex-1 text-xs bg-[var(--color-accent-light)] text-[var(--color-accent)] px-3 py-1.5 rounded-md hover:bg-[var(--color-accent-subtle)] transition-colors font-medium flex items-center justify-center gap-1"
            >
              <Users className="w-3 h-3" />
              Connect First
            </button>
            <button
              onClick={() => onApplyTrack(job)}
              className="flex-1 text-xs bg-[var(--color-accent)] text-white px-3 py-1.5 rounded-md hover:bg-[var(--color-accent-hover)] transition-colors font-medium"
            >
              Apply & Track
            </button>
          </>
        )}
      </div>
    </div>
  );
}
