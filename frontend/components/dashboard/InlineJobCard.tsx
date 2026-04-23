// frontend/components/dashboard/InlineJobCard.tsx
// Individual job card displayed inline under a company with dual CTAs

import React, { useState } from 'react';
import { MapPin, ExternalLink, ChevronDown, ChevronUp, Briefcase, Users } from 'lucide-react';
import { Button } from '@/components/ui/button';

export interface InlineJob {
  id: string;
  db_job_id?: string;
  company_id?: string;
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
        : 'bg-card border-border-light hover:border-primary-light hover:shadow-md hover:-translate-y-0.5'
    }`}>
      {/* Job Header */}
      <div className="flex items-start justify-between gap-3">
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2 mb-1">
            <div className={`w-6 h-6 rounded-lg flex items-center justify-center ${isApplied ? 'bg-emerald-100 text-emerald-600' : 'bg-muted text-primary'}`}>
              <Briefcase className="w-3.5 h-3.5" />
            </div>
            <p 
              className="font-bold text-[14px] text-foreground truncate tracking-tight font-card"
            >
              {job.title}
            </p>
          </div>
 
          {/* Location & Salary */}
          <div className="flex items-center gap-3 ml-8 text-[11px] text-muted-foreground font-medium">
            {displayLocation && (
              <span className="flex items-center gap-1">
                <MapPin className="w-3 h-3 opacity-70" />
                {displayLocation}
              </span>
            )}
            {displaySalary && (
              <span className="text-emerald-600 bg-emerald-50 px-1.5 py-0.5 rounded-md border border-emerald-100/50">
                {displaySalary}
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
            className="text-muted-foreground hover:text-primary p-1.5 transition-all hover:bg-muted rounded-lg"
            onClick={(e) => e.stopPropagation()}
            title="View job posting"
          >
            <ExternalLink className="w-3.5 h-3.5" />
          </a>
        )}
      </div>
 
      {/* Applied State Badge */}
      {isApplied && (
        <div className="mt-3 ml-8 flex items-center gap-1.5 text-[11px] text-emerald-700 bg-card border border-emerald-100 px-2 py-1 rounded-full w-fit shadow-sm">
          <span className="text-emerald-500 font-bold">✓</span>
          <span className="font-semibold uppercase tracking-wider">Active Application</span>
        </div>
      )}
 
      {/* Job age info */}
      {jobAgeDays !== null && jobAgeDays > 0 && !isApplied && (
        <div className="mt-2.5 ml-8 flex items-center gap-1.5 text-[11px] text-muted-foreground">
          <div className="w-1 h-1 rounded-full bg-border" />
          <span>Active for {jobAgeDays} {jobAgeDays === 1 ? 'day' : 'days'}</span>
        </div>
      )}
 
      {/* Expandable Details */}
      {hasDetails && (
        <div className="ml-8 mt-1.5">
          <Button
            variant="outline"
            onClick={() => setIsExpanded(!isExpanded)}
            className={`relative flex h-auto items-center gap-1 rounded-full bg-card px-2 py-0.5 text-[8px] font-medium text-primary shadow-sm hover:bg-card hover:text-primary hover:shadow [&_svg]:size-auto ${
              isExpanded ? 'border-[0.75px] border-primary/30' : 'border-[0.75px] border-border'
            }`}
          >
            {isExpanded ? (
              <>
                <ChevronUp className="h-3 w-3 text-primary  text-sm" />
                <span>Collapse info</span>
              </>
            ) : (
              <>
                <ChevronDown className="h-3 w-3 text-primary text-sm" />
                <span>Why it matches</span>
              </>
            )}
          </Button>
 
          {isExpanded && (
            <div className="mt-2 space-y-2.5 text-[12px] text-secondary-foreground bg-muted/80 border border-border-light p-2.5 rounded-xl">
              {job.relevance_reason && (
                <div className="flex gap-2">
                  <div className="mt-1 flex-shrink-0 w-1 h-1 rounded-full bg-primary opacity-40" />
                  <p className="leading-relaxed">
                    <span className="font-bold text-foreground">Match Reason: </span>
                    {job.relevance_reason}
                  </p>
                </div>
              )}
              {job.description && (
                <div className="flex gap-2 text-muted-foreground">
                  <div className="mt-1 flex-shrink-0 w-1 h-1 rounded-full bg-border" />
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
          <Button
            variant="outline"
            onClick={() => onApplyTrack(job)}
            className="flex-1 text-[12px] bg-emerald-50 border-emerald-200 text-emerald-700 px-3 py-2 rounded-lg hover:bg-emerald-100 font-bold shadow-sm h-auto"
          >
            Track
          </Button>
        ) : (
          <>
            <Button
              variant="outline"
              onClick={() => onConnectFirst(job)}
              className="flex-1 gap-1 text-[11px] bg-card border-border text-secondary-foreground px-3 py-1.5 rounded-xl hover:bg-muted font-semibold shadow-sm h-auto [&_svg]:size-auto"
            >
              <Users className="w-2 h-2 opacity-85 shrink-0" strokeWidth={1.4} />
              Connect First
            </Button>
            <Button
              onClick={() => onApplyTrack(job)}
              className="flex-1 gap-1 text-[11px] bg-primary text-white px-3 py-1.5 rounded-xl hover:opacity-90 font-semibold shadow-md h-auto [&_svg]:size-auto"
            >
              <Briefcase className="w-2 h-2 opacity-90 shrink-0" strokeWidth={1.4} />
              Apply & Track
            </Button>
          </>
        )}
      </div>
    </div>
  );
}
