'use client';

import { useState, useEffect, useCallback, useMemo } from 'react';
import Link from 'next/link';
import { RefreshCw, Copy, Check, ExternalLink, Linkedin, X, Mail, Send } from 'lucide-react';
import { debugError } from '../../lib/debugLog';
import { apiClient, ApiError, isApiAbortError } from '@/lib/apiClient';
import { API_URL } from '@/lib/config';
import ErrorAlert from '../custom-ui/ErrorAlert';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Textarea } from '@/components/ui/textarea';
import { useRateLimitCooldown } from '@/hooks/useRateLimitCooldown';
import { useToast } from '@/components/ui/Toast';

interface EmailDraftPanelProps {
  /** When true, renders without its own card chrome (used inside the 3-column pipeline view). */
  embedded?: boolean;
  contact: {
    id: string;
    full_name: string;
    current_title?: string;
    contact_type: string;
    email?: string;
    linkedin_url?: string;
  };
  company: {
    company_id?: string;
    name: string;
    domain?: string;
    industry?: string;
    location?: string;
    match_quality: 'role_match' | 'skills_match' | 'explore';
    signals?: string[];
  };
  job?: {
    job_id: string;
    title: string;
    description?: string;
    role_domain?: string;
    team_name?: string;
    reports_to?: string;
  };
  onClose?: () => void;
  /** Called when email is successfully sent via platform. Use to refresh activities/status. */
  onEmailSent?: () => void;
}

type DraftState = 'idle' | 'loading' | 'ready' | 'error';
type Tone = 'direct' | 'warm';

interface CachedDraft {
  subject: string;
  body: string;
  usedSignals: string[];
}

// Helper to generate cache key
function getCacheKey(
  companyId: string | undefined,
  companyName: string,
  contactId: string,
  jobId: string | undefined,
  tone: Tone
): string {
  return `draft_${companyId || companyName}_${contactId}_${jobId || 'no-job'}_${tone}`;
}

// Helper to load from cache
function loadFromCache(cacheKey: string): CachedDraft | null {
  try {
    const cached = sessionStorage.getItem(cacheKey);
    if (cached) {
      return JSON.parse(cached) as CachedDraft;
    }
  } catch {
    // Ignore cache errors
  }
  return null;
}

// Helper to save to cache
function saveToCache(cacheKey: string, data: CachedDraft): void {
  try {
    sessionStorage.setItem(cacheKey, JSON.stringify(data));
  } catch {
    // Ignore cache errors (quota exceeded, etc.)
  }
}

export default function EmailDraftPanel({ embedded = false, contact, company, job, onClose, onEmailSent }: EmailDraftPanelProps) {
  const [subject, setSubject] = useState('');
  const [body, setBody] = useState('');
  const [draftState, setDraftState] = useState<DraftState>('idle');
  const [tone, setTone] = useState<Tone>('warm');
  const [usedSignals, setUsedSignals] = useState<string[]>([]);
  const [copied, setCopied] = useState(false);
  const [wordCount, setWordCount] = useState(0);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  // Phase 2A: Platform email sending state
  const [sending, setSending] = useState(false);
  const [sendError, setSendError] = useState<string | null>(null);
  const [sendSuccess, setSendSuccess] = useState(false);
  const [emailServiceAvailable, setEmailServiceAvailable] = useState<boolean | null>(null);

  const draftCooldown = useRateLimitCooldown();
  const toast = useToast();

  // Stable identifiers for dependencies
  const contactId = contact.id;
  const companyId = company.company_id;
  const companyName = company.name;
  const jobId = job?.job_id;

  // Current cache key (memoized)
  const cacheKey = useMemo(
    () => getCacheKey(companyId, companyName, contactId, jobId, tone),
    [companyId, companyName, contactId, jobId, tone]
  );

  // Apply cached data to state
  const applyCachedData = useCallback((data: CachedDraft) => {
    setSubject(data.subject);
    setBody(data.body);
    setUsedSignals(data.usedSignals || []);
    setWordCount(data.body.split(/\s+/).filter(Boolean).length);
    setDraftState('ready');
  }, []);

  // Generate draft from API
  const generateDraft = useCallback(async (toneOverride?: Tone, signal?: AbortSignal) => {
    const effectiveTone = toneOverride ?? tone;
    setDraftState('loading');
    setErrorMessage(null);
    setSendSuccess(false);
    setSendError(null);

    try {
      const data = await apiClient<{ subject: string; body: string; metadata: { used_signals?: string[] } }>('/engage/email-draft', {
        method: 'POST',
        signal,
        body: JSON.stringify({
          match_quality: company.match_quality,
          contact: {
            name: contact.full_name,
            title: contact.current_title,
            contact_type: contact.contact_type,
            email: contact.email,
            linkedin_url: contact.linkedin_url,
          },
          company: {
            company_id: company.company_id,
            name: company.name,
            domain: company.domain,
            industry: company.industry,
            location: company.location,
            signals: company.signals || [],
          },
          job: job ? {
            job_id: job.job_id,
            job_title: job.title,
            description: job.description,
            role_domain: job.role_domain,
            team_name: job.team_name,
            reports_to: job.reports_to,
          } : null,
          tone: effectiveTone,
        }),
      });
      const cachedData: CachedDraft = {
        subject: data.subject,
        body: data.body,
        usedSignals: data.metadata.used_signals || [],
      };

      // Update state
      applyCachedData(cachedData);

      // Cache the result
      const newCacheKey = getCacheKey(companyId, companyName, contactId, jobId, effectiveTone);
      saveToCache(newCacheKey, cachedData);

    } catch (err) {
      if (isApiAbortError(err)) return;
      debugError('Email draft error:', err);
      const cooldownSeconds = draftCooldown.handleApiError(err);
      if (cooldownSeconds !== null) {
        const message = draftCooldown.buildToastMessage('email draft', cooldownSeconds);
        setErrorMessage(message);
        toast.warning('Slow down for a moment', message);
        setDraftState('error');
        return;
      }
      setErrorMessage(err instanceof ApiError ? err.message : err instanceof Error ? err.message : 'Failed to generate draft');
      setDraftState('error');
    }
  }, [contact, company, job, tone, applyCachedData, companyId, companyName, contactId, jobId, draftCooldown, toast]);

  // Load from cache or generate on mount
  useEffect(() => {
    const cached = loadFromCache(cacheKey);
    if (cached) {
      applyCachedData(cached);
    } else {
      const controller = new AbortController();
      generateDraft(undefined, controller.signal);
      return () => controller.abort();
    }
    // Only run on mount or when cache key changes
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [cacheKey]);

  const handleToneChange = useCallback((newTone: Tone) => {
    if (newTone === tone) return;

    setSendSuccess(false);
    setSendError(null);
    setTone(newTone);

    // Check cache for this tone
    const newCacheKey = getCacheKey(companyId, companyName, contactId, jobId, newTone);
    const cached = loadFromCache(newCacheKey);

    if (cached) {
      applyCachedData(cached);
    } else {
      generateDraft(newTone);
    }
  }, [tone, companyId, companyName, contactId, jobId, applyCachedData, generateDraft]);

  const handleSend = () => {
    const encodedSubject = encodeURIComponent(subject);
    const encodedBody = encodeURIComponent(body);
    const mailto = `mailto:${contact.email || ''}?subject=${encodedSubject}&body=${encodedBody}`;
    window.location.href = mailto;
  };

  const handleCopy = async () => {
    const emailText = `Subject: ${subject}\n\n${body}`;
    try {
      await navigator.clipboard.writeText(emailText);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch (err) {
      debugError('Failed to copy:', err);
    }
  };

  const handleOpenLinkedIn = () => {
    if (contact.linkedin_url) {
      window.open(contact.linkedin_url, '_blank', 'noopener,noreferrer');
    }
  };

  const handleBodyChange = (e: React.ChangeEvent<HTMLTextAreaElement>) => {
    const newBody = e.target.value;
    setBody(newBody);
    setWordCount(newBody.split(/\s+/).filter(Boolean).length);
  };

  // Check if email service is available on mount
  useEffect(() => {
    const controller = new AbortController();
    const checkEmailService = async () => {
      try {
        const data = await apiClient<{ configured?: boolean }>('/emails/status', {
          signal: controller.signal,
        });
        setEmailServiceAvailable(Boolean(data.configured));
      } catch (err) {
        if (isApiAbortError(err)) return;
        setEmailServiceAvailable(false);
      }
    };
    checkEmailService();
    return () => controller.abort();
  }, []);

  // Phase 2A: Send email via platform (Resend)
  const handleSendViaApi = async () => {
    if (!contact.email || !subject || !body) return;

    setSending(true);
    setSendError(null);
    setSendSuccess(false);

    try {
      await apiClient('/emails/send', {
        method: 'POST',
        body: JSON.stringify({
          to_email: contact.email,
          subject: subject,
          body_html: body.replace(/\n/g, '<br>'),
          contact_id: contact.id,
          company_id: company.company_id,
        }),
      });

      setSendSuccess(true);
      // Notify parent to refresh activities/status
      onEmailSent?.();

      // Fire-and-forget — company_name in metadata, not top-level
      apiClient('/tracking/activities', {
        method: 'POST',
        body: JSON.stringify({
          activity_type: 'email_sent',
          company_id: company.company_id ?? null,
          metadata: {
            company_name: company.name ?? '',
            contact_name: contact.full_name ?? '',
            contact_email: contact.email ?? '',
            subject_line: subject ?? '',
          },
        }),
      }).catch(e => debugError('email_sent activity log failed:', e));

      // Fire-and-forget — 3-day follow-up reminder
      const followUpDate = new Date();
      followUpDate.setDate(followUpDate.getDate() + 3);
      apiClient('/tracking/reminders', {
        method: 'POST',
        body: JSON.stringify({
          reminder_type: 'follow_up_email',
          title: `Follow up with ${contact.full_name} at ${company.name}`,
          due_at: followUpDate.toISOString(),
          company_id: company.company_id ?? null,
          contact_id: contact.id,
          metadata: {
            company_name: company.name ?? '',
            contact_name: contact.full_name ?? '',
            contact_id: contact.id,
            original_subject: subject ?? '',
            follow_up_number: 1,
          },
        }),
      }).catch(e => debugError('follow-up reminder creation failed:', e));

    } catch (err) {
      setSendError(err instanceof ApiError ? err.message : err instanceof Error ? err.message : 'Failed to send');
    } finally {
      setSending(false);
    }
  };

  const contentPadding = embedded ? '' : 'p-4';

  const content = (
      <div className={`${contentPadding} space-y-4`}>
        {draftState === 'loading' ? (
          <div className="flex items-center justify-center py-8">
            <div className="flex items-center gap-2">
              <div className="flex items-center gap-1" aria-hidden="true">
                <span className="h-1.5 w-1.5 rounded-full bg-primary animate-pulse [animation-delay:0ms]" />
                <span className="h-1.5 w-1.5 rounded-full bg-primary animate-pulse [animation-delay:150ms]" />
                <span className="h-1.5 w-1.5 rounded-full bg-primary animate-pulse [animation-delay:300ms]" />
              </div>
              <span className="text-sm text-primary">Generating draft...</span>
            </div>
          </div>
        ) : draftState === 'error' ? (
          <div className="text-center py-6">
            <ErrorAlert message={errorMessage || 'Failed to generate'} className="mb-2" />
            <Button
              variant="link"
              onClick={() => generateDraft()}
              disabled={draftCooldown.isOnCooldown}
              className="text-primary hover:text-primary-hover text-sm underline h-auto p-0 disabled:no-underline"
            >
              {draftCooldown.formatLabel('Try again')}
            </Button>
          </div>
        ) : (
          <>
            {/* Subject */}
            <div>
              <label htmlFor="email-subject" className="block text-xs font-medium text-muted-foreground mb-1">Subject</label>
              <Input
                id="email-subject"
                type="text"
                value={subject}
                onChange={(e) => setSubject(e.target.value)}
                className="border-border text-sm h-auto py-2"
                maxLength={60}
                placeholder="Email subject..."
              />
              <div className="text-right text-xs text-muted-foreground mt-0.5">{subject.length}/60</div>
            </div>

            {/* Body */}
            <div>
              <label htmlFor="email-body" className="block text-xs font-medium text-muted-foreground mb-1">Message</label>
              <Textarea
                id="email-body"
                value={body}
                onChange={handleBodyChange}
                rows={8}
                className="border-border text-sm resize-none"
                placeholder="Email body..."
              />
              <div className="text-right text-xs text-muted-foreground">{wordCount} words</div>
            </div>

            {/* Personalization signals */}
            {usedSignals.length > 0 && (
              <div className="bg-accent rounded-md p-3 border border-primary-light">
                <p className="text-xs font-medium text-primary mb-2">Why this works:</p>
                <div className="flex flex-wrap gap-1.5">
                  {usedSignals.map((signal, i) => (
                    <span
                      key={i}
                      className="text-xs bg-card text-primary px-2 py-0.5 rounded border border-primary-light"
                    >
                      {signal}
                    </span>
                  ))}
                </div>
              </div>
            )}

            {/* Tone toggles and regenerate */}
            <div className="flex flex-wrap gap-2">
              <Button
                variant="outline"
                onClick={() => handleToneChange('direct')}
                disabled={draftCooldown.isOnCooldown}
                className={`text-xs px-3 py-1.5 h-auto rounded-full ${
                  tone === 'direct'
                    ? 'bg-primary text-white border-primary hover:bg-primary/90 hover:text-white'
                    : 'bg-card text-secondary-foreground border-border hover:bg-muted'
                }`}
              >
                More direct
              </Button>
              <Button
                variant="outline"
                onClick={() => handleToneChange('warm')}
                disabled={draftCooldown.isOnCooldown}
                className={`text-xs px-3 py-1.5 h-auto rounded-full ${
                  tone === 'warm'
                    ? 'bg-primary text-white border-primary hover:bg-primary/90 hover:text-white'
                    : 'bg-card text-secondary-foreground border-border hover:bg-muted'
                }`}
              >
                More warm
              </Button>
              <Button
                variant="outline"
                onClick={() => generateDraft()}
                disabled={draftCooldown.isOnCooldown}
                className="text-xs px-3 py-1.5 h-auto rounded-full bg-card text-secondary-foreground border-border hover:bg-muted gap-1.5"
              >
                <RefreshCw className="w-3 h-3" />
                {draftCooldown.formatLabel('Regenerate')}
              </Button>
            </div>

            {/* Actions */}
            <div className="flex gap-2 pt-2 border-t border-border-light">
              <Button
                variant="outline"
                onClick={handleCopy}
                className="flex-1 min-h-[40px] sm:min-h-[44px] h-auto rounded-xl px-3 py-2 text-[12px] font-bold shadow-sm border-border hover:bg-muted [&_svg]:size-auto"
              >
                {copied ? (
                  <>
                    <Check className="w-4 h-4 text-green-500" />
                    <span className="text-green-600">Copied!</span>
                  </>
                ) : (
                  <>
                    <Copy className="w-4 h-4 text-muted-foreground" />
                    <span>Copy</span>
                  </>
                )}
              </Button>

              {contact.email ? (
                <>
                  {/* Phase 2A: Platform send button (primary when available) */}
                  {emailServiceAvailable && !sendSuccess ? (
                    <Button
                      onClick={handleSendViaApi}
                      disabled={sending || !subject || !body}
                      className="flex-1 min-h-[40px] sm:min-h-[44px] h-auto rounded-xl px-3 py-2 text-[12px] font-bold shadow-sm hover:bg-primary-hover [&_svg]:size-auto"
                    >
                      {sending ? (
                        <>
                          <RefreshCw className="w-4 h-4 animate-spin" />
                          <span>Sending...</span>
                        </>
                      ) : (
                        <>
                          <Send className="w-4 h-4" />
                          <span>Send Email</span>
                        </>
                      )}
                    </Button>
                  ) : sendSuccess ? (
                    <div className="flex-1 flex min-h-[40px] sm:min-h-[44px] items-center justify-center gap-2 rounded-xl bg-green-100 px-3 py-2 text-[12px] font-bold text-green-700 shadow-sm">
                      <Check className="w-4 h-4" />
                      <span>Sent!</span>
                    </div>
                  ) : (
                    /* Fallback: mailto link when email service unavailable */
                    <Button
                      onClick={handleSend}
                      className="flex-1 min-h-[40px] sm:min-h-[44px] h-auto rounded-xl px-3 py-1.5 text-[11px] font-bold shadow-sm hover:bg-primary-hover [&_svg]:size-auto"
                    >
                      <ExternalLink className="w-4 h-4" />
                      <span>Open Mail</span>
                    </Button>
                  )}
                </>
              ) : (
                <Button
                  onClick={handleOpenLinkedIn}
                  disabled={!contact.linkedin_url}
                  className="flex-1 min-h-[40px] sm:min-h-[44px] h-auto rounded-xl px-3 py-1.5 text-[11px] font-bold shadow-sm hover:bg-primary-hover [&_svg]:size-auto"
                >
                  <Linkedin className="w-4 h-4" />
                  Open LinkedIn
                </Button>
              )}
            </div>

            {/* Send error message */}
            {sendError && (
              <ErrorAlert message={sendError} icon className="rounded-md px-3 py-2 text-xs" />
            )}

            {/* Success message with tracked info + audit-G3 deep-link to /app/emails */}
            {sendSuccess && (
              <div className="flex flex-wrap items-center gap-2 text-green-700 text-xs bg-green-50 px-3 py-2 rounded-md">
                <Check className="w-4 h-4 flex-shrink-0" aria-hidden />
                <span>Email sent and tracked! Activity logged.</span>
                <Link
                  href="/app/emails"
                  className="ml-auto inline-flex items-center gap-1 text-green-700 underline hover:text-green-800"
                >
                  View all sent emails
                </Link>
              </div>
            )}

            {/* No email note */}
            {!contact.email && (
              <p className="text-xs text-muted-foreground text-center">
                No email available. Copy the text and send via LinkedIn.
              </p>
            )}

            {/* Mailto fallback when platform send is available */}
            {contact.email && emailServiceAvailable && !sendSuccess && (
              <Button
                variant="link"
                onClick={handleSend}
                className="w-full text-xs text-muted-foreground hover:text-secondary-foreground underline h-auto p-0"
              >
                Or open in your email client
              </Button>
            )}
          </>
        )}
      </div>
  );

  if (embedded) {
    // Embedded mode avoids duplicate headers inside the column shell.
    return (
      <div className="space-y-3">
        <div className="flex items-start justify-between gap-3">
          <p className="text-xs text-muted-foreground">
            To: <span className="text-foreground font-medium">{contact.full_name}</span> · {company.name}
          </p>
        </div>
        {content}
      </div>
    );
  }

  return (
    <div className="bg-card rounded-lg border border-border shadow-sm">
      {/* Header */}
      <div className="flex justify-between items-start px-4 py-3 border-b border-border-light">
        <div>
          <div className="flex items-center gap-2">
            <Mail className="w-4 h-4 text-primary" />
            <h3 className="font-semibold text-foreground text-sm">Engage</h3>
          </div>
          <p className="text-xs text-muted-foreground mt-0.5">
            To: {contact.full_name} at {company.name}
          </p>
        </div>
        {onClose && (
          <Button
            variant="ghost"
            size="icon"
            onClick={onClose}
            className="h-auto w-auto p-1 text-muted-foreground hover:text-secondary-foreground hover:bg-muted"
          >
            <X className="w-4 h-4" />
          </Button>
        )}
      </div>

      {content}
    </div>
  );
}
