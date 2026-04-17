// frontend/components/dashboard/KanbanNetworkingPanel.tsx
// CONNECT & ENGAGE panel - shows networking guidance for the GTM Pipeline

import React from 'react';
import { Users, MessageSquare, Linkedin, Mail, Copy, CheckCircle } from 'lucide-react';
import type { InlineJob } from './InlineJobCard';
import { debugError } from '../../lib/debugLog';
import { SuggestedContacts, Contact } from '../contacts';
import { matchQualityFromCompanyData } from '@/lib/matchQuality';
import { Button } from '@/components/ui/button';
import ErrorAlert from '../custom-ui/ErrorAlert';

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
    industry?: string;
    location?: string;
    match_quality?: 'role_match' | 'skills_match' | 'explore';
    tier?: string;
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
  /** When true, the parent renders the column header (keeps kanban columns consistent). */
  hideHeader?: boolean;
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
  hideHeader = false,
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
    <div className="flex flex-col min-h-0 w-full min-w-0">
      {!hideHeader && (
        <div className="flex items-center justify-between shrink-0 pb-3">
          <h2 className="text-[13px] font-medium leading-none text-foreground">Connect</h2>
          {networkingGuidance.length > 0 && (
            <Button variant="ghost" onClick={onClearAll} className="text-[14px] leading-none hover:opacity-80 hover:bg-transparent h-auto p-0" style={{ color: 'var(--landing-text-muted)' }} title="Clear">Clear</Button>
          )}
        </div>
      )}

      {/* Parent column owns scrolling; w-full min-w-0 so cards use full column width */}
      <div className="space-y-3 w-full min-w-0">
          {/* ALWAYS show context header and contacts when a company is selected */}
          {currentContext?.company && (
            <>
              {/* Context Header - minimal */}
              <div className="rounded-lg p-3 border border-border" style={{ backgroundColor: 'var(--color-accent-light)' }}>
                <div className="text-xs font-medium mb-1 text-muted-foreground">
                  {currentContext.isSpeculative ? 'Speculative' : 'For role'}
                </div>
                <div className="text-sm font-semibold text-foreground">
                  {currentContext.job?.title || 'General'} · {currentContext.company.company_data.name}
                </div>
              </div>

              {/* Suggested Contacts - shown immediately when company selected */}
              <SuggestedContacts
                companyName={currentContext.company.company_data.name}
                companyId={currentContext.company.company_id}
                companyDomain={extractDomain(currentContext.company.company_data.website)}
                matchQuality={matchQualityFromCompanyData(currentContext.company.company_data)}
                jobId={currentContext.job?.id}
                targetRole={currentContext.job?.title}
                targetFunction={targetFunction || currentContext.company.company_data.industry || 'General'}
                // FIX #5: User location for external recruiter locality
                userLocation={userLocation}
                industry={currentContext.company.company_data.industry || 'Various'}
                isStartup={currentContext.company.company_data.is_startup}
                // Email draft callback
                onDraftEmail={onDraftEmail}
              />
            </>
          )}

          {connectEngageLoading ? (
            <div className="flex items-center justify-center py-8">
              <div className="text-center">
                <div className="w-6 h-6 border-2 border-primary border-t-transparent rounded-full animate-spin mx-auto mb-2" />
                <p className="text-xs text-gray-500">Loading networking tips...</p>
              </div>
            </div>
          ) : connectEngageError ? (
            <div className="text-center py-12">
              <ErrorAlert message={connectEngageError} className="mb-2" />
              <Button
                variant="link"
                onClick={onRetry}
                className="text-xs text-primary hover:text-primary-hover mt-2 underline h-auto p-0"
              >
                Try again
              </Button>
            </div>
          ) : networkingGuidance.length > 0 ? (
            <>
              {/* Networking Guidance Cards */}
              {networkingGuidance.map(guidance => (
                <div
                  key={guidance.job_id}
                  className="rounded-lg overflow-hidden border border-border bg-card transition-shadow"
                >
                  <div className="p-4 border-b border-border">
                    <div className="flex items-start justify-between">
                      <div className="flex-1 mr-2">
                        <p className="font-semibold text-sm mb-1 text-foreground">
                          {guidance.job_title}
                        </p>
                        <p className="text-xs text-muted-foreground">
                          {guidance.company} · {guidance.industry}
                        </p>
                      </div>
                      <Button
                        variant="ghost"
                        size="icon"
                        onClick={() => onRemove(guidance.job_id)}
                        className="text-xs p-1 hover:text-red-600 text-muted-foreground hover:bg-transparent h-auto w-auto"
                        title="Remove"
                      >
                        ✕
                      </Button>
                    </div>
                  </div>

                  {/* Networking Guidance Content */}
                  <div className="p-4 space-y-4">
                    {/* People to Reach Out To */}
                    {guidance.networking_guidance.target_connections &&
                     guidance.networking_guidance.target_connections.length > 0 && (
                      <div>
                        <div className="flex items-center gap-2 text-xs font-medium mb-2 text-foreground">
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
                                <Button
                                  variant="outline"
                                  onClick={() => copyToClipboard(message, copyId)}
                                  aria-label="Copy to clipboard"
                                  className="flex items-center gap-1.5 text-xs text-green-700 hover:text-green-800 bg-white px-2 py-1 rounded border-green-200 hover:bg-green-50 h-auto [&_svg]:size-auto"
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
                                </Button>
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
                        <div className="flex items-center gap-2 text-xs font-medium mb-2 text-foreground">
                          <Mail className="w-3.5 h-3.5 text-primary" />
                          <span>Recruiters & HR</span>
                        </div>
                        <div className="space-y-2">
                          {guidance.networking_guidance.target_roles.map((recruiter, index) => (
                            <div
                              key={index}
                              className="rounded-lg p-3 border border-border bg-accent"
                            >
                              <div className="text-sm text-foreground">{recruiter}</div>
                            </div>
                          ))}
                        </div>
                      </div>
                    )}

                    {/* Industry Events */}
                    {guidance.networking_guidance.industry_events &&
                     guidance.networking_guidance.industry_events.length > 0 && (
                      <div>
                        <div className="flex items-center gap-2 text-xs font-medium mb-2 text-foreground">
                          <MessageSquare className="w-3.5 h-3.5 text-primary" />
                          <span>Upcoming events</span>
                        </div>
                        <div className="space-y-1">
                          {guidance.networking_guidance.industry_events.map((event, index) => (
                            <div
                              key={index}
                              className="text-xs px-3 py-2 rounded-lg text-secondary-foreground bg-accent"
                            >
                              {event}
                            </div>
                          ))}
                        </div>
                      </div>
                    )}

                    {guidance.networking_guidance.connection_strategies &&
                     guidance.networking_guidance.connection_strategies.length > 0 && (
                      <div className="border-t border-border pt-3">
                        <Button
                          variant="ghost"
                          onClick={() => onToggleTips(guidance.job_id)}
                          className="flex items-center justify-between w-full text-xs font-medium h-auto p-0 hover:bg-transparent"
                          style={{ color: 'var(--color-text-secondary)' }}
                        >
                          <span className="flex items-center gap-1.5">💡 Tips & strategies</span>
                          <span className="text-muted-foreground">{expandedTips.has(guidance.job_id) ? '−' : '+'}</span>
                        </Button>
                        {expandedTips.has(guidance.job_id) && (
                          <div className="mt-2 space-y-1">
                            {guidance.networking_guidance.connection_strategies.map((tip, index) => (
                              <div key={index} className="text-xs px-3 py-2 rounded" style={{ color: 'var(--color-text-secondary)', backgroundColor: 'var(--color-border-light)' }}>
                                · {tip}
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
            <div className="text-center py-4 text-muted-foreground">
              <p className="text-xs">Networking strategies will appear here.</p>
            </div>
          ) : (
            <div className="flex flex-col items-center justify-center py-12 text-center">
              <div className="w-14 h-14 rounded-full flex items-center justify-center mb-3 bg-muted">
                <Users className="w-7 h-7 text-foreground" />
              </div>
              <p className="text-sm font-semibold mb-2 text-foreground">Connect</p>
              <p className="text-sm max-w-xs text-muted-foreground">
                Use <span className="text-foreground font-medium">Connect first</span> on a job or <span className="text-foreground font-medium">Connect anyway</span> on a company to see guidance here.
              </p>
              <p className="mt-4 text-xs text-muted-foreground">
                People to reach out to · Message templates · Tips
              </p>
            </div>
          )}
      </div>
    </div>
  );
}
