// frontend/components/dashboard/KanbanJobsPanel.tsx
// Child component for the Jobs panel in SavedCompaniesKanban

import React from 'react';
import { MapPin, ExternalLink, Search, Briefcase, Plus } from 'lucide-react';

interface ParsedJob {
  id: string;
  title: string;
  description: string;
  company: string;
  requirements?: string;
  location?: string;
  source_url?: string;
  application_url?: string;
  relevance_reason?: string;
}

interface KanbanJobsPanelProps {
  expandedJobsCompany: string | null;
  parsedJobs: ParsedJob[];
  jobsLoading: string | null;
  expandedJobDescriptions: Set<string>;
  shortlistedJobs: ParsedJob[];
  companyCareerPages: Record<string, string>;
  onToggleDescription: (jobId: string) => void;
  onAddToShortlist: (job: ParsedJob) => void;
  onClose: () => void;
  onClear: () => void;
}

export default function KanbanJobsPanel({
  expandedJobsCompany,
  parsedJobs,
  jobsLoading,
  expandedJobDescriptions,
  shortlistedJobs,
  companyCareerPages,
  onToggleDescription,
  onAddToShortlist,
  onClose,
  onClear,
}: KanbanJobsPanelProps) {
  return (
    <div className="flex-1 mx-4">
      {/* Always show Jobs header */}
      <div className="rounded-t-lg border-t border-l border-r p-3 min-h-[56px] bg-orange-50 border-orange-200">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Briefcase className="w-4 h-4 text-orange-600" />
            <h3 className="font-semibold text-gray-800">
              {expandedJobsCompany ? `Jobs at ${expandedJobsCompany}` : 'Jobs'}
            </h3>
          </div>
          <div className="flex items-center gap-2">
            {expandedJobsCompany && parsedJobs.length > 0 && (
              <button
                onClick={onClear}
                className="text-xs cursor-pointer text-red-600 hover:text-red-700 px-2 py-1 border border-red-300 rounded hover:bg-red-50"
                title="Clear all jobs"
              >
                Clear All
              </button>
            )}
            {expandedJobsCompany && (
              <button
                onClick={onClose}
                className="text-gray-500 hover:text-gray-700 p-1"
              >
                <Plus className="w-4 h-4 rotate-45" />
              </button>
            )}
          </div>
        </div>
      </div>

      {expandedJobsCompany ? (
        <div className="border-l border-r border-b rounded-b-lg bg-gray-50 h-[calc(100%-56px)] overflow-y-auto p-2">
          <div className="space-y-3">
            {jobsLoading === expandedJobsCompany ? (
              <div className="flex items-center justify-center py-8">
                <div className="text-center">
                  <div className="w-6 h-6 border-2 border-[var(--color-accent)] border-t-transparent rounded-full animate-spin mx-auto mb-2" />
                  <p className="text-sm text-gray-600">Loading jobs...</p>
                </div>
              </div>
            ) : (
              parsedJobs.map(job => {
                const isExpanded = expandedJobDescriptions.has(job.id);
                const hasLongDescription = job.description && job.description.length > 150;
                const isShortlisted = shortlistedJobs.some(shortlistedJob => shortlistedJob.id === job.id);

                return (
                  <div
                    key={job.id}
                    className="bg-white rounded-lg border border-gray-200 p-4 hover:shadow-md transition-shadow hover:border-[var(--color-accent-light)]"
                  >
                    {/* Job Header */}
                    <div className="flex items-start justify-between mb-3">
                      <div className="flex-1 mr-2">
                        <p className="font-bold text-gray-900 text-sm mb-1 leading-tight">
                          {job.title}
                        </p>
                        <p className="text-xs text-gray-500 font-medium">
                          {job.company}
                        </p>
                      </div>
                      <button
                        className={`text-xs px-3 py-1.5 rounded-md transition-colors font-medium flex-shrink-0 ${
                          isShortlisted
                            ? 'bg-gray-100 text-gray-500 cursor-not-allowed'
                            : 'bg-green-100 text-green-700 hover:bg-green-200'
                        }`}
                        onClick={(e) => {
                          e.stopPropagation();
                          if (!isShortlisted) {
                            onAddToShortlist(job);
                          }
                        }}
                        disabled={isShortlisted}
                      >
                        {isShortlisted ? '✓ Shortlisted' : '+ Shortlist'}
                      </button>
                    </div>

                    {/* Job Details */}
                    {(job.description || job.requirements || job.location || job.relevance_reason) && (
                      <div className="border-t border-gray-100 pt-3 space-y-2">
                        {/* Location */}
                        {job.location && (
                          <div className="flex items-center gap-1 text-xs text-gray-500">
                            <MapPin className="w-3 h-3" />
                            <span className="font-medium">{job.location}</span>
                          </div>
                        )}

                        {/* Relevance Reason (from LLM) */}
                        {job.relevance_reason && (
                          <div className="bg-[var(--color-accent-subtle)] border border-[var(--color-accent-light)] rounded-md p-2">
                            <div className="text-xs font-medium text-[var(--color-accent)] mb-1">Why this matches your search:</div>
                            <div className="text-xs text-[var(--color-accent)]">{job.relevance_reason}</div>
                          </div>
                        )}

                        {/* Job Description */}
                        {job.description && (
                          <div>
                            <div className="text-xs font-medium text-gray-700 mb-1">Description:</div>
                            <div
                              className={`text-xs text-gray-600 leading-relaxed ${
                                isExpanded || !hasLongDescription
                                  ? ''
                                  : 'line-clamp-3'
                              }`}
                            >
                              {job.description}
                            </div>
                          </div>
                        )}

                        {/* Requirements */}
                        {job.requirements && (
                          <div>
                            <div className="text-xs font-medium text-gray-700 mb-1">Requirements:</div>
                            <div className="text-xs text-gray-600 leading-relaxed">
                              {job.requirements}
                            </div>
                          </div>
                        )}

                        {/* Job URL with stability-prioritized fallback logic */}
                        <div>
                          {companyCareerPages[job.company] ? (
                            <a
                              href={companyCareerPages[job.company]}
                              target="_blank"
                              rel="noopener noreferrer"
                              className="inline-flex items-center gap-1 text-xs text-[var(--color-accent)] hover:text-[var(--color-accent-hover)] font-medium"
                              onClick={(e) => e.stopPropagation()}
                              title="Browse all jobs at company career page"
                            >
                              <ExternalLink className="w-3 h-3" />
                              View {job.company} Careers
                            </a>
                          ) : (job.source_url || job.application_url) ? (
                            <a
                              href={job.source_url || job.application_url}
                              target="_blank"
                              rel="noopener noreferrer"
                              className="inline-flex items-center gap-1 text-xs text-[var(--color-accent)] hover:text-[var(--color-accent-hover)] font-medium"
                              onClick={(e) => e.stopPropagation()}
                              title="View specific job posting (may be unstable)"
                            >
                              <ExternalLink className="w-3 h-3" />
                              View Specific Posting
                            </a>
                          ) : (
                            <a
                              href={`https://www.google.com/search?q=${encodeURIComponent(`${job.title} ${job.company} jobs`)}`}
                              target="_blank"
                              rel="noopener noreferrer"
                              className="inline-flex items-center gap-1 text-xs text-gray-600 hover:text-gray-700 font-medium"
                              onClick={(e) => e.stopPropagation()}
                              title="Search for this job on Google"
                            >
                              <Search className="w-3 h-3" />
                              Search Jobs at {job.company}
                            </a>
                          )}
                        </div>

                        {/* Show More/Less Button (only for long descriptions) */}
                        {hasLongDescription && job.description && (
                          <button
                            onClick={(e) => {
                              e.stopPropagation();
                              onToggleDescription(job.id);
                            }}
                            className="text-xs text-[var(--color-accent)] hover:text-[var(--color-accent-hover)] font-medium flex items-center"
                          >
                            {isExpanded ? (
                              <>
                                <span>Show Less</span>
                                <span className="ml-1">↑</span>
                              </>
                            ) : (
                              <>
                                <span>Show More</span>
                                <span className="ml-1">↓</span>
                              </>
                            )}
                          </button>
                        )}
                      </div>
                    )}
                  </div>
                );
              })
            )}

            {!jobsLoading && parsedJobs.length === 0 && expandedJobsCompany && (
              <div className="text-center py-8 text-gray-500">
                <p className="text-sm">No jobs found for {expandedJobsCompany}</p>
              </div>
            )}
          </div>
        </div>
      ) : (
        <div className="border-l border-r border-b rounded-b-lg bg-gray-50 h-[calc(100%-56px)] overflow-y-auto p-2">
          <div className="pt-20">
            <div className="text-center text-gray-500">
              <div className="text-4xl mb-4">👔</div>
              <p className="font-bold text-gray-900 text-sm mb-1 leading-tight">Select a Company</p>
              <p className="text-xs text-gray-500 font-medium">Click "View Jobs" on any company to see available positions</p>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
