// frontend/components/dashboard/KanbanShortlistPanel.tsx
// Child component for the Shortlist column in SavedCompaniesKanban

import React from 'react';
import { MapPin, ExternalLink, Search, Bookmark } from 'lucide-react';

interface ShortlistedJob {
  id: string;
  title: string;
  description: string;
  company: string;
  requirements?: string;
  location?: string;
  source_url?: string;
  application_url?: string;
  relevance_reason?: string;
  shortlist_id?: string;
}

interface KanbanShortlistPanelProps {
  shortlistedJobs: ShortlistedJob[];
  shortlistLoading: boolean;
  shortlistError: string | null;
  expandedShortlistDescriptions: Set<string>;
  companyCareerPages: Record<string, string>;
  onToggleDescription: (jobId: string) => void;
  onRemove: (jobId: string) => void;
  onClearAll: () => void;
  onRetry: () => void;
}

export default function KanbanShortlistPanel({
  shortlistedJobs,
  shortlistLoading,
  shortlistError,
  expandedShortlistDescriptions,
  companyCareerPages,
  onToggleDescription,
  onRemove,
  onClearAll,
  onRetry,
}: KanbanShortlistPanelProps) {
  return (
    <div className="flex-shrink-0 w-80">
      {/* Column Header */}
      <div className="rounded-t-lg border-t border-l border-r p-3 min-h-[56px] bg-green-50 border-green-200">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Bookmark className="w-4 h-4 text-green-600" />
            <h2 className="font-semibold text-gray-800">Shortlist</h2>
          </div>
          <div className="flex items-center gap-2">
            {shortlistedJobs.length > 0 && (
              <button
                onClick={onClearAll}
                className="text-xs cursor-pointer text-red-600 hover:text-red-700 px-2 py-1 border border-red-300 rounded hover:bg-red-50 transition-colors"
                title="Clear all shortlisted jobs"
              >
                Clear All
              </button>
            )}
            <span className="bg-white text-gray-600 text-sm px-2 py-1 rounded">
              {shortlistedJobs.length}
            </span>
          </div>
        </div>
      </div>

      {/* Column Content */}
      <div className="border-l border-r border-b rounded-b-lg bg-gray-50 h-[calc(100%-56px)] overflow-y-auto p-2">
        <div className="space-y-3">
          {shortlistLoading ? (
            <div className="flex items-center justify-center py-8">
              <div className="text-center">
                <div className="w-6 h-6 border-2 border-green-500 border-t-transparent rounded-full animate-spin mx-auto mb-2" />
                <p className="text-sm text-gray-600">Loading shortlist...</p>
              </div>
            </div>
          ) : shortlistError ? (
            <div className="text-center py-8 text-red-500">
              <p className="text-sm">{shortlistError}</p>
              <button
                onClick={onRetry}
                className="text-xs text-[var(--color-accent)] hover:text-[var(--color-accent-hover)] mt-2"
              >
                Retry
              </button>
            </div>
          ) : (
            shortlistedJobs.map(job => {
              const isExpanded = expandedShortlistDescriptions.has(job.id);
              const hasLongDescription = job.description && job.description.length > 150;

              return (
                <div
                  key={job.id}
                  className="bg-white rounded-lg border border-gray-200 p-4 hover:shadow-md transition-shadow hover:border-green-300"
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
                      onClick={() => onRemove(job.id)}
                      className="text-xs text-red-600 hover:text-red-700 px-2 py-1 rounded hover:bg-red-50 transition-colors flex-shrink-0"
                      title="Remove from shortlist"
                    >
                      ✕ Remove
                    </button>
                  </div>

                  {/* Job Details */}
                  {(job.description || job.requirements || job.location || job.relevance_reason || job.source_url) && (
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
                        <div className="bg-green-50 border border-green-200 rounded-md p-2">
                          <div className="text-xs font-medium text-green-700 mb-1">Why shortlisted:</div>
                          <div className="text-xs text-green-600">{job.relevance_reason}</div>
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
                          <div className="text-xs text-gray-600 leading-relaxed line-clamp-2">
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
                            className="inline-flex items-center gap-1 text-xs text-green-600 hover:text-green-700 font-medium"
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
                            className="inline-flex items-center gap-1 text-xs text-green-500 hover:text-green-600 font-medium"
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
                          className="text-xs text-green-600 hover:text-green-700 font-medium flex items-center"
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

          {!shortlistLoading && !shortlistError && shortlistedJobs.length === 0 && (
            <div className="pt-20">
              <div className="text-center text-gray-500">
                <div className="text-4xl mb-4">📋</div>
                <p className="font-bold text-gray-900 text-sm mb-1 leading-tight">No jobs shortlisted yet</p>
                <p className="text-xs text-gray-500 font-medium">Click "Shortlist" on jobs you're interested in</p>
                <p className="text-xs mt-1 text-green-600">💡 Jobs persist across sessions like a shopping cart</p>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
