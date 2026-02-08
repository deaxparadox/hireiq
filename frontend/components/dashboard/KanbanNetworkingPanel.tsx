// frontend/components/dashboard/KanbanNetworkingPanel.tsx
// CONNECT & ENGAGE panel - shows networking guidance for the GTM Pipeline

import React from 'react';
import { Users, MessageSquare, Linkedin, Mail, Copy, CheckCircle } from 'lucide-react';
import type { InlineJob } from './InlineJobCard';
import { debugError } from '../../lib/debugLog';
import { SuggestedContacts, Contact } from '../contacts';

// Extract domain from website URL (e.g., "https://synthesia.io" -> "synthesia.io")
function extractDomain(websiteUrl?: string): string | undefined {
  if (!websiteUrl) return undefined;
  try {
    const url = new URL(websiteUrl);
    return url.hostname.replace(/^www\./, '');
  } catch {
    // If URL parsing fails, try simple extraction
    return websiteUrl.replace(/^https?:\/\//, '').replace(/^www\./, '').split('/')[0];
  }
}

interface SavedCompany {
  id: string;
  company_id?: string;
  company_data: {
    name: string;
    industry: string;
    location?: string;
    tier?: 'A' | 'B' | 'C';
    [key: string]: any;
  };
  [key: string]: any;
}

interface NetworkingGuidance {
  job_id: string;
  job_title: string;
  company: string;
  industry: string;
  networking_guidance: {
    target_connections: string[];
    target_roles: string[];
    connection_strategies: string[];
    industry_events: string[];
  };
}

interface NetworkingContext {
  company: SavedCompany | null;
  job: InlineJob | null;
  isSpeculative: boolean;
}

interface KanbanNetworkingPanelProps {
  networkingGuidance: NetworkingGuidance[];
  connectEngageLoading: boolean;
  connectEngageError: string | null;
  expandedTips: Set<string>;
  shortlistedJobsCount: number;
  currentContext?: NetworkingContext | null;
  // FIX #5: User location for external recruiter locality
  userLocation?: string;
  // FIX #4: Additional job context
  targetFunction?: string;
  onToggleTips: (jobId: string) => void;
  onRemove: (jobId: string) => void;
  onClearAll: () => void;
  onGenerate: () => void;
  onRetry: () => void;
  // Email draft callback
  onDraftEmail?: (contact: Contact) => void;
}

export default function KanbanNetworkingPanel({
  networkingGuidance,
  connectEngageLoading,
  connectEngageError,
  expandedTips,
  shortlistedJobsCount,
  currentContext,
  userLocation,
  targetFunction,
  onToggleTips,
  onRemove,
  onClearAll,
  onGenerate,
  onRetry,
  onDraftEmail,
}: KanbanNetworkingPanelProps) {
  const [copiedId, setCopiedId] = React.useState<string | null>(null);

  // Copy text to clipboard
  const copyToClipboard = async (text: string, id: string) => {
    try {
      await navigator.clipboard.writeText(text);
      setCopiedId(id);
      setTimeout(() => setCopiedId(null), 2000);
    } catch (err) {
      debugError('Failed to copy:', err);
    }
  };

  // Generate LinkedIn message template
  const generateLinkedInMessage = (guidance: NetworkingGuidance, personName?: string): string => {
    const isSpeculative = guidance.job_title === 'General Networking';

    if (isSpeculative) {
      return `Hi${personName ? ` ${personName}` : ''},

I came across ${guidance.company} and was really impressed by your work in ${guidance.industry}. I'm currently exploring opportunities in this space and would love to learn more about your experience and the company culture.

Would you be open to a brief chat sometime?

Best regards`;
    }

    return `Hi${personName ? ` ${personName}` : ''},

I noticed ${guidance.company} is hiring for ${guidance.job_title}. I've been following the company's work in ${guidance.industry} and I'm really excited about the opportunity.

I'd love to learn more about the role and the team. Would you have 15 minutes for a quick chat?

Best regards`;
  };

  return (
    <div className="flex-1 min-w-[350px] max-w-[450px] flex flex-col">
      {/* Column Header */}
      <div className="rounded-t-lg border-t border-l border-r p-3 min-h-[56px] bg-[var(--color-accent-subtle)] border-[var(--color-accent-light)]">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Users className="w-4 h-4 text-[var(--color-accent)]" />
            <h3 className="font-semibold text-gray-800">Connect</h3>
          </div>
          <div className="flex items-center gap-2">
            {networkingGuidance.length > 0 && (
              <button
                onClick={onClearAll}
                className="text-xs text-red-600 hover:text-red-700 px-2 py-1 border border-red-300 rounded hover:bg-red-50"
                title="Clear networking guidance"
              >
                Clear
              </button>
            )}
          </div>
        </div>
      </div>

      {/* Column Content */}
      <div className="border-l border-r border-b rounded-b-lg bg-[var(--color-background)] flex-1 overflow-y-auto p-3">
        <div className="space-y-3">
          {/* ALWAYS show context header and contacts when a company is selected */}
          {currentContext?.company && (
            <>
              {/* Context Header */}
              <div className="bg-[var(--color-accent-light)] border border-[var(--color-accent-light)] rounded-lg p-3">
                <div className="text-xs font-medium text-[var(--color-accent)] mb-1">
                  {currentContext.isSpeculative ? 'Speculative Networking' : 'For Role'}
                </div>
                <div className="text-sm font-semibold text-[var(--color-text-primary)]">
                  {currentContext.job?.title || 'General Networking'} @ {currentContext.company.company_data.name}
                </div>
              </div>

              {/* Suggested Contacts - shown immediately when company selected */}
              <SuggestedContacts
                companyName={currentContext.company.company_data.name}
                companyId={currentContext.company.company_id}
                companyDomain={extractDomain(currentContext.company.company_data.website)}
                tier={currentContext.company.company_data.tier || 'B'}
                // FIX #4: Job context for Tier A precision
                jobId={currentContext.job?.id}
                targetRole={currentContext.job?.title}
                targetFunction={targetFunction || currentContext.company.company_data.industry}
                // FIX #5: User location for external recruiter locality
                userLocation={userLocation}
                industry={currentContext.company.company_data.industry}
                // Tier C startup detection - pass employee count if available
                employeeCount={currentContext.company.company_data.employee_count}
                isStartup={currentContext.company.company_data.is_startup}
                // Email draft callback
                onDraftEmail={onDraftEmail}
              />
            </>
          )}

          {connectEngageLoading ? (
            <div className="flex items-center justify-center py-8">
              <div className="text-center">
                <div className="w-6 h-6 border-2 border-[var(--color-accent)] border-t-transparent rounded-full animate-spin mx-auto mb-2" />
                <p className="text-xs text-gray-500">Loading networking tips...</p>
              </div>
            </div>
          ) : connectEngageError ? (
            <div className="text-center py-12 text-red-500">
              <p className="text-sm">{connectEngageError}</p>
              <button
                onClick={onRetry}
                className="text-xs text-[var(--color-accent)] hover:text-[var(--color-accent-hover)] mt-2 underline"
              >
                Try again
              </button>
            </div>
          ) : networkingGuidance.length > 0 ? (
            <>
              {/* Networking Guidance Cards */}
              {networkingGuidance.map(guidance => (
                <div
                  key={guidance.job_id}
                  className="bg-white rounded-lg border border-gray-200 overflow-hidden hover:shadow-md transition-shadow"
                >
                  {/* Job Header */}
                  <div className="p-4 border-b border-gray-100">
                    <div className="flex items-start justify-between">
                      <div className="flex-1 mr-2">
                        <h4 className="font-semibold text-gray-900 text-sm mb-1">
                          {guidance.job_title}
                        </h4>
                        <p className="text-xs text-gray-500">
                          {guidance.company} • {guidance.industry}
                        </p>
                      </div>
                      <button
                        onClick={() => onRemove(guidance.job_id)}
                        className="text-xs text-gray-400 hover:text-red-600 p-1"
                        title="Remove"
                      >
                        ✕
                      </button>
                    </div>
                  </div>

                  {/* Networking Guidance Content */}
                  <div className="p-4 space-y-4">
                    {/* People to Reach Out To */}
                    {guidance.networking_guidance.target_connections &&
                     guidance.networking_guidance.target_connections.length > 0 && (
                      <div>
                        <div className="flex items-center gap-2 text-xs font-medium text-gray-700 mb-2">
                          <Users className="w-3.5 h-3.5 text-green-600" />
                          <span>People to reach out to</span>
                        </div>
                        <div className="space-y-2">
                          {guidance.networking_guidance.target_connections.map((connection, index) => {
                            const copyId = `${guidance.job_id}-connection-${index}`;
                            const message = generateLinkedInMessage(guidance, connection.split(' ')[0]);

                            return (
                              <div
                                key={index}
                                className="bg-green-50 border border-green-100 rounded-lg p-3"
                              >
                                <div className="text-sm text-gray-800 font-medium mb-2">
                                  {connection}
                                </div>
                                <button
                                  onClick={() => copyToClipboard(message, copyId)}
                                  aria-label="Copy to clipboard"
                                  className="flex items-center gap-1.5 text-xs text-green-700 hover:text-green-800 bg-white px-2 py-1 rounded border border-green-200 hover:bg-green-50 transition-colors"
                                >
                                  {copiedId === copyId ? (
                                    <>
                                      <CheckCircle className="w-3 h-3" />
                                      <span>Copied!</span>
                                    </>
                                  ) : (
                                    <>
                                      <Linkedin className="w-3 h-3" />
                                      <span>Copy LinkedIn Message</span>
                                    </>
                                  )}
                                </button>
                              </div>
                            );
                          })}
                        </div>
                      </div>
                    )}

                    {/* Recruiters/Target Roles */}
                    {guidance.networking_guidance.target_roles &&
                     guidance.networking_guidance.target_roles.length > 0 && (
                      <div>
                        <div className="flex items-center gap-2 text-xs font-medium text-gray-700 mb-2">
                          <Mail className="w-3.5 h-3.5 text-[var(--color-accent)]" />
                          <span>Recruiters & HR contacts</span>
                        </div>
                        <div className="space-y-2">
                          {guidance.networking_guidance.target_roles.map((recruiter, index) => (
                            <div
                              key={index}
                              className="bg-[var(--color-accent-subtle)] border border-[var(--color-accent-light)] rounded-lg p-3"
                            >
                              <div className="text-sm text-gray-800">
                                {recruiter}
                              </div>
                            </div>
                          ))}
                        </div>
                      </div>
                    )}

                    {/* Industry Events */}
                    {guidance.networking_guidance.industry_events &&
                     guidance.networking_guidance.industry_events.length > 0 && (
                      <div>
                        <div className="flex items-center gap-2 text-xs font-medium text-gray-700 mb-2">
                          <MessageSquare className="w-3.5 h-3.5 text-[var(--color-accent)]" />
                          <span>Upcoming events</span>
                        </div>
                        <div className="space-y-1">
                          {guidance.networking_guidance.industry_events.map((event, index) => (
                            <div
                              key={index}
                              className="text-xs text-gray-700 bg-[var(--color-accent-subtle)] px-3 py-2 rounded-lg"
                            >
                              {event}
                            </div>
                          ))}
                        </div>
                      </div>
                    )}

                    {/* Tips (Collapsible) */}
                    {guidance.networking_guidance.connection_strategies &&
                     guidance.networking_guidance.connection_strategies.length > 0 && (
                      <div className="border-t border-gray-100 pt-3">
                        <button
                          onClick={() => onToggleTips(guidance.job_id)}
                          className="flex items-center justify-between w-full text-xs font-medium text-gray-600 hover:text-[var(--color-accent)]"
                        >
                          <span className="flex items-center gap-1.5">
                            <span>💡</span>
                            <span>Tips & Strategies</span>
                          </span>
                          <span className="text-gray-400">
                            {expandedTips.has(guidance.job_id) ? '−' : '+'}
                          </span>
                        </button>
                        {expandedTips.has(guidance.job_id) && (
                          <div className="mt-2 space-y-1">
                            {guidance.networking_guidance.connection_strategies.map((tip, index) => (
                              <div
                                key={index}
                                className="text-xs text-gray-600 bg-gray-50 px-3 py-2 rounded"
                              >
                                • {tip}
                              </div>
                            ))}
                          </div>
                        )}
                      </div>
                    )}
                  </div>
                </div>
              ))}
            </>
          ) : currentContext?.company ? (
            /* Company selected but no guidance yet - just show a prompt */
            <div className="text-center py-4 text-gray-500">
              <p className="text-xs">Full networking strategies will appear here</p>
            </div>
          ) : (
            /* Empty State - no company selected */
            <div className="flex flex-col items-center justify-center py-16 text-center">
              <div className="w-16 h-16 bg-[var(--color-accent-light)] rounded-full flex items-center justify-center mb-4">
                <Users className="w-8 h-8 text-[var(--color-accent)]" />
              </div>
              <h4 className="font-semibold text-gray-800 mb-2">Connect & Engage</h4>
              <p className="text-sm text-gray-500 max-w-xs">
                Click <span className="font-medium text-[var(--color-accent)]">[Connect First]</span> on any job
                or <span className="font-medium text-[var(--color-accent)]">[Connect Anyway]</span> on any company
                to get personalized networking guidance.
              </p>

              <div className="mt-6 text-xs text-gray-400">
                <p className="mb-2">We'll help you find:</p>
                <ul className="space-y-1">
                  <li>👤 People to reach out to</li>
                  <li>📝 Message templates</li>
                  <li>💡 Tips for standing out</li>
                </ul>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
