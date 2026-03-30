'use client';

import { useState, useEffect, useCallback, useMemo } from 'react';
import { RefreshCw, Copy, Check, ExternalLink, Linkedin, X, Mail, Send, AlertCircle } from 'lucide-react';
import { debugError } from '../../lib/debugLog';
import { API_URL } from '@/lib/config';
import { getAuthHeaders } from '@/lib/authHeaders';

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
  const generateDraft = useCallback(async (toneOverride?: Tone) => {
    const effectiveTone = toneOverride ?? tone;
    setDraftState('loading');
    setErrorMessage(null);

    const apiBase = API_URL;

    try {
      const response = await fetch(`${apiBase}/api/engage/email-draft`, {
        method: 'POST',
        headers: getAuthHeaders({ 'Content-Type': 'application/json' }),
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

      if (!response.ok) {
        const errorData = await response.json().catch(() => ({}));
        throw new Error(errorData.detail || 'Failed to generate draft');
      }

      const data = await response.json();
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
      debugError('Email draft error:', err);
      setErrorMessage(err instanceof Error ? err.message : 'Failed to generate draft');
      setDraftState('error');
    }
  }, [contact, company, job, tone, applyCachedData, companyId, companyName, contactId, jobId]);

  // Load from cache or generate on mount
  useEffect(() => {
    const cached = loadFromCache(cacheKey);
    if (cached) {
      applyCachedData(cached);
    } else {
      generateDraft();
    }
    // Only run on mount or when cache key changes
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [cacheKey]);

  const handleToneChange = useCallback((newTone: Tone) => {
    if (newTone === tone) return;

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
    const checkEmailService = async () => {
      const apiBase = API_URL;
      try {
        const response = await fetch(`${apiBase}/api/emails/status`, {
          headers: getAuthHeaders(),
        });
        if (response.ok) {
          const data = await response.json();
          setEmailServiceAvailable(data.configured);
        } else {
          setEmailServiceAvailable(false);
        }
      } catch {
        setEmailServiceAvailable(false);
      }
    };
    checkEmailService();
  }, []);

  // Phase 2A: Send email via platform (Resend)
  const handleSendViaApi = async () => {
    if (!contact.email || !subject || !body) return;

    setSending(true);
    setSendError(null);
    setSendSuccess(false);

    const apiBase = API_URL;

    try {
      const response = await fetch(`${apiBase}/api/emails/send`, {
        method: 'POST',
        headers: getAuthHeaders({ 'Content-Type': 'application/json' }),
        body: JSON.stringify({
          to_email: contact.email,
          subject: subject,
          body_html: body.replace(/\n/g, '<br>'),
          contact_id: contact.id,
          company_id: company.company_id,
        }),
      });

      if (!response.ok) {
        const data = await response.json().catch(() => ({}));
        throw new Error(data.detail || 'Failed to send email');
      }

      setSendSuccess(true);
      // Notify parent to refresh activities/status
      onEmailSent?.();

    } catch (err) {
      setSendError(err instanceof Error ? err.message : 'Failed to send');
    } finally {
      setSending(false);
    }
  };

  const contentPadding = embedded ? '' : 'p-4';

  const content = (
      <div className={`${contentPadding} space-y-4`}>
        {draftState === 'loading' ? (
          <div className="flex items-center justify-center py-8">
            <RefreshCw className="w-5 h-5 animate-spin text-[var(--color-accent)]" />
            <span className="ml-2 text-sm text-gray-600">Generating draft...</span>
          </div>
        ) : draftState === 'error' ? (
          <div className="text-center py-6">
            <p className="text-red-500 text-sm mb-2">{errorMessage || 'Failed to generate'}</p>
            <button
              onClick={() => generateDraft()}
              className="text-[var(--color-accent)] hover:text-[var(--color-accent-hover)] text-sm underline"
            >
              Try again
            </button>
          </div>
        ) : (
          <>
            {/* Subject */}
            <div>
              <label className="block text-xs font-medium text-gray-500 mb-1">Subject</label>
              <input
                type="text"
                value={subject}
                onChange={(e) => setSubject(e.target.value)}
                className="w-full px-3 py-2 border border-gray-200 rounded-md text-sm focus:ring-2 focus:ring-[var(--color-accent)] focus:border-[var(--color-accent)] outline-none"
                maxLength={60}
                placeholder="Email subject..."
              />
              <div className="text-right text-xs text-gray-400 mt-0.5">{subject.length}/60</div>
            </div>

            {/* Body */}
            <div>
              <label className="block text-xs font-medium text-gray-500 mb-1">Message</label>
              <textarea
                value={body}
                onChange={handleBodyChange}
                rows={8}
                className="w-full px-3 py-2 border border-gray-200 rounded-md text-sm focus:ring-2 focus:ring-[var(--color-accent)] focus:border-[var(--color-accent)] outline-none resize-none"
                placeholder="Email body..."
              />
              <div className="text-right text-xs text-gray-400">{wordCount} words</div>
            </div>

            {/* Personalization signals */}
            {usedSignals.length > 0 && (
              <div className="bg-[var(--color-accent-subtle)] rounded-md p-3 border border-[var(--color-accent-light)]">
                <p className="text-xs font-medium text-[var(--color-accent)] mb-2">Why this works:</p>
                <div className="flex flex-wrap gap-1.5">
                  {usedSignals.map((signal, i) => (
                    <span
                      key={i}
                      className="text-xs bg-white text-[var(--color-accent)] px-2 py-0.5 rounded border border-[var(--color-accent-light)]"
                    >
                      {signal}
                    </span>
                  ))}
                </div>
              </div>
            )}

            {/* Tone toggles and regenerate */}
            <div className="flex flex-wrap gap-2">
              <button
                onClick={() => handleToneChange('direct')}
                className={`text-xs px-3 py-1.5 rounded-full border transition-colors ${
                  tone === 'direct'
                    ? 'bg-[var(--color-accent)] text-white border-[var(--color-accent)]'
                    : 'bg-white text-gray-600 border-gray-300 hover:bg-gray-50'
                }`}
              >
                More direct
              </button>
              <button
                onClick={() => handleToneChange('warm')}
                className={`text-xs px-3 py-1.5 rounded-full border transition-colors ${
                  tone === 'warm'
                    ? 'bg-[var(--color-accent)] text-white border-[var(--color-accent)]'
                    : 'bg-white text-gray-600 border-gray-300 hover:bg-gray-50'
                }`}
              >
                More warm
              </button>
              <button
                onClick={() => generateDraft()}
                className="text-xs px-3 py-1.5 rounded-full border bg-white text-gray-600 border-gray-300 hover:bg-gray-50 flex items-center gap-1.5 transition-colors"
              >
                <RefreshCw className="w-3 h-3" />
                Regenerate
              </button>
            </div>

            {/* Actions */}
            <div className="flex gap-2 pt-2 border-t border-gray-100">
              <button
                onClick={handleCopy}
                className="flex-1 flex items-center justify-center gap-2 px-4 py-2.5 border border-gray-300 rounded-md text-sm font-medium hover:bg-gray-50 transition-colors"
              >
                {copied ? (
                  <>
                    <Check className="w-4 h-4 text-green-500" />
                    <span className="text-green-600">Copied!</span>
                  </>
                ) : (
                  <>
                    <Copy className="w-4 h-4 text-gray-500" />
                    <span>Copy</span>
                  </>
                )}
              </button>

              {contact.email ? (
                <>
                  {/* Phase 2A: Platform send button (primary when available) */}
                  {emailServiceAvailable && !sendSuccess ? (
                    <button
                      onClick={handleSendViaApi}
                      disabled={sending || !subject || !body}
                      className="flex-1 flex items-center justify-center gap-2 px-4 py-2.5 bg-[var(--color-accent)] text-white rounded-md text-sm font-medium hover:bg-[var(--color-accent-hover)] transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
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
                    </button>
                  ) : sendSuccess ? (
                    <div className="flex-1 flex items-center justify-center gap-2 px-4 py-2.5 bg-green-100 text-green-700 rounded-md text-sm font-medium">
                      <Check className="w-4 h-4" />
                      <span>Sent!</span>
                    </div>
                  ) : (
                    /* Fallback: mailto link when email service unavailable */
                    <button
                      onClick={handleSend}
                      className="flex-1 flex items-center justify-center gap-2 px-4 py-2.5 bg-[var(--color-accent)] text-white rounded-md text-sm font-medium hover:bg-[var(--color-accent-hover)] transition-colors"
                    >
                      <ExternalLink className="w-4 h-4" />
                      <span>Open Mail</span>
                    </button>
                  )}
                </>
              ) : (
                <button
                  onClick={handleOpenLinkedIn}
                  disabled={!contact.linkedin_url}
                  className="flex-1 flex items-center justify-center gap-2 px-4 py-2.5 bg-[var(--color-accent)] text-white rounded-md text-sm font-medium hover:bg-[var(--color-accent-hover)] transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
                >
                  <Linkedin className="w-4 h-4" />
                  Open LinkedIn
                </button>
              )}
            </div>

            {/* Send error message */}
            {sendError && (
              <div className="flex items-center gap-2 text-red-600 text-xs bg-red-50 px-3 py-2 rounded-md">
                <AlertCircle className="w-4 h-4 flex-shrink-0" />
                <span>{sendError}</span>
              </div>
            )}

            {/* Success message with tracked info */}
            {sendSuccess && (
              <div className="flex items-center gap-2 text-green-700 text-xs bg-green-50 px-3 py-2 rounded-md">
                <Check className="w-4 h-4 flex-shrink-0" />
                <span>Email sent and tracked! Activity logged.</span>
              </div>
            )}

            {/* No email note */}
            {!contact.email && (
              <p className="text-xs text-gray-400 text-center">
                No email available. Copy the text and send via LinkedIn.
              </p>
            )}

            {/* Mailto fallback when platform send is available */}
            {contact.email && emailServiceAvailable && !sendSuccess && (
              <button
                onClick={handleSend}
                className="w-full text-xs text-gray-500 hover:text-gray-700 underline"
              >
                Or open in your email client
              </button>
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
          <p className="text-xs text-gray-500">
            To: <span className="text-gray-900 font-medium">{contact.full_name}</span> · {company.name}
          </p>
        </div>
        {content}
      </div>
    );
  }

  return (
    <div className="bg-white rounded-lg border border-gray-200 shadow-sm">
      {/* Header */}
      <div className="flex justify-between items-start px-4 py-3 border-b border-gray-100">
        <div>
          <div className="flex items-center gap-2">
            <Mail className="w-4 h-4 text-[var(--color-accent)]" />
            <h3 className="font-semibold text-gray-900 text-sm">Engage</h3>
          </div>
          <p className="text-xs text-gray-500 mt-0.5">
            To: {contact.full_name} at {company.name}
          </p>
        </div>
        {onClose && (
          <button
            onClick={onClose}
            className="p-1 text-gray-400 hover:text-gray-600 hover:bg-gray-100 rounded transition-colors"
          >
            <X className="w-4 h-4" />
          </button>
        )}
      </div>

      {content}
    </div>
  );
}
