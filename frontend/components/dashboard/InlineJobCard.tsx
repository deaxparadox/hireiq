// frontend/components/dashboard/InlineJobCard.tsx
// Individual job card displayed inline under a company with dual CTAs

import React, { memo, useMemo } from 'react';
import { MapPin, ExternalLink, Briefcase, Users } from 'lucide-react';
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
  posted_at?: string;       // ISO date - when job was originally posted
  first_seen_at?: string;   // ISO date - when our pipeline first ingested this listing
  last_seen_at?: string;    // ISO date - when PredictLeads last verified job is open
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

function InlineJobCard({
  job,
  companyName,
  isApplied = false,
  onConnectFirst,
  onApplyTrack,
  onTrackProgress,
  onFollowUpHelp,
}: InlineJobCardProps) {
  // Story 5: prefer structured location_data over legacy location text.
  const displayLocation = useMemo(() => {
    const first = job.location_data?.[0];
    const parts = [first?.city, first?.country].filter(Boolean);
    if (parts.length) return parts.join(', ');
    return job.location;
  }, [job.location, job.location_data]);

  const displaySalary = useMemo(() => job.salary || (
    typeof job.salary_min_usd === 'number' || typeof job.salary_max_usd === 'number'
      ? `$${job.salary_min_usd?.toLocaleString() || 0} - $${job.salary_max_usd?.toLocaleString() || 0}`
      : undefined
  ), [job.salary, job.salary_max_usd, job.salary_min_usd]);

  // Calculate job age in days. Prefer first_seen_at (when our pipeline
  // first ingested the listing) over posted_at, because PredictLeads
  // keeps re-crawling evergreen listings — a job whose posted_at is
  // from 2013 may legitimately have last_seen_at from yesterday, and
  // showing "Active for 4000 days" is the bug we were fixing. Fall
  // back to posted_at when first_seen_at isn't on the row (older jobs
  // ingested before that field was wired through to the API).
  const jobAgeDays = useMemo((): number | null => {
    const ageSource = job.first_seen_at || job.posted_at;
    if (!ageSource) return null;
    const ageDate = new Date(ageSource);
    return Math.floor((Date.now() - ageDate.getTime()) / (1000 * 60 * 60 * 24));
  }, [job.first_seen_at, job.posted_at]);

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
              className="font-bold text-[14px] text-foreground truncate tracking-tight font-card capitalize"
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
          <div className="h-1 w-1 rounded-full bg-emerald-500" />
          <span>Active for {jobAgeDays} {jobAgeDays === 1 ? 'day' : 'days'}</span>
        </div>
      )}
 
      {/* CTAs */}
      <div className="mt-4 mx-4 flex items-center gap-4">
        {isApplied ? (
          <Button
            variant="outline"
            size="sm"
            onClick={() => onApplyTrack(job)}
            className="flex-1 h-8 bg-emerald-50 border-emerald-200 text-emerald-700 hover:bg-emerald-100 hover:text-emerald-800 font-medium"
          >
            Track
          </Button>
        ) : (
          <>
            <Button
              variant="outline"
              size="sm"
              onClick={() => onConnectFirst(job)}
              className="flex-1 gap-1.5 font-medium"
            >
              <Users className="w-3 h-3 shrink-0" strokeWidth={1.2} />
              Connect First
            </Button>
            <Button
              variant="default"
              size="sm"
              onClick={() => onApplyTrack(job)}
              className="flex-1 gap-1.5 font-medium"
            >
              <Briefcase className="w-3 h-3 shrink-0" strokeWidth={1.2} />
              Apply & Track
            </Button>
          </>
        )}
      </div>
    </div>
  );
}

export default memo(InlineJobCard);
