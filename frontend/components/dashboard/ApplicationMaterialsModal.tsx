"use client";

import React, { useEffect, useMemo, useState } from 'react';
import { Copy, Download, Loader2, X } from 'lucide-react';

import { apiClient, ApiError, isApiAbortError } from '@/lib/apiClient';
import {
  type CoverLetterSectionKey,
  type CoverLetterSections,
  type CoverLetterTone,
  generateCoverLetter,
  generateTailoredResume,
  type TailoredResumeResponse,
} from '@/lib/applicationMaterialsApi';
import { debugError, debugLog } from '@/lib/debugLog';
import { trackApplicationStarted } from '@/lib/analytics';
import { Button } from '@/components/ui/button';
import ErrorAlert from '../custom-ui/ErrorAlert';
import { useRateLimitCooldown } from '@/hooks/useRateLimitCooldown';
import { useToast } from '@/components/ui/Toast';

const TONES: CoverLetterTone[] = ['professional', 'conversational', 'formal'];

const EMPTY_SECTIONS: CoverLetterSections = {
  opening: '',
  value_proposition: '',
  achievements: '',
  closing: '',
};

interface ApplicationMaterialsModalProps {
  isOpen: boolean;
  onClose: () => void;
  companyId: string | null;
  companyName: string;
  jobId: string | null;
  jobTitle: string;
}

const COVER_LETTER_CACHE_PREFIX = 'cl_cache_';

function getCoverLetterCacheKey(companyId: string, jobId: string, tone: string): string {
  return `${COVER_LETTER_CACHE_PREFIX}${companyId}_${jobId}_${tone}`;
}

function loadCoverLetterCache(companyId: string, jobId: string, tone: string) {
  try {
    const raw = sessionStorage.getItem(getCoverLetterCacheKey(companyId, jobId, tone));
    return raw ? JSON.parse(raw) : null;
  } catch {
    return null;
  }
}

function saveCoverLetterCache(companyId: string, jobId: string, tone: string, data: unknown) {
  try {
    sessionStorage.setItem(getCoverLetterCacheKey(companyId, jobId, tone), JSON.stringify(data));
  } catch {
    // sessionStorage full — skip silently
  }
}

function buildPreview(sections: CoverLetterSections): string {
  return [
    sections.opening,
    sections.value_proposition,
    sections.achievements,
    sections.closing,
  ]
    .map((part) => part.trim())
    .filter(Boolean)
    .join('\n\n');
}

export default function ApplicationMaterialsModal({
  isOpen,
  onClose,
  companyId,
  companyName,
  jobId,
  jobTitle,
}: ApplicationMaterialsModalProps) {
  const [tone, setTone] = useState<CoverLetterTone>('professional');
  const [sections, setSections] = useState<CoverLetterSections>(EMPTY_SECTIONS);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [resumeData, setResumeData] = useState<TailoredResumeResponse | null>(null);
  const [resumeLoading, setResumeLoading] = useState(false);
  const [resumeError, setResumeError] = useState<string | null>(null);

  const coverLetterCooldown = useRateLimitCooldown();
  const resumeCooldown = useRateLimitCooldown();
  const toast = useToast();

  const preview = useMemo(() => buildPreview(sections), [sections]);
  const formattedCoverLetterText = useMemo(() => {
    const today = new Intl.DateTimeFormat(undefined, { year: 'numeric', month: 'long', day: 'numeric' }).format(new Date());
    const lines: string[] = [];

    // Date (top-right in UI; plain line in export)
    lines.push(today);
    lines.push('');

    // Recipient block (best-effort; real recipient unknown)
    lines.push('Hiring Manager');
    if (companyName) lines.push(companyName);
    lines.push('');

    // Subject line
    if (jobTitle && companyName) {
      lines.push(`Re: ${jobTitle} — ${companyName}`);
      lines.push('');
    }

    // Body
    const body = buildPreview(sections).trim();
    if (body) lines.push(body);

    return lines.join('\n');
  }, [sections, companyName, jobTitle]);

  useEffect(() => {
    if (!isOpen) {
      setTone('professional');
      setSections(EMPTY_SECTIONS);
      setError(null);
      setIsLoading(false);
      setResumeData(null);
      setResumeLoading(false);
      setResumeError(null);
      return;
    }
    // Audit G2: fire `application_started` exactly when the user opens the
    // modal for a specific company. Source is opaque to this component, so
    // we report 'saved_company' (the only path that opens this modal today).
    if (companyId) {
      trackApplicationStarted({
        company_id: companyId,
        job_id: jobId ?? undefined,
        source: 'saved_company',
      });
    }
  }, [isOpen, companyId, jobId]);

  useEffect(() => {
    if (!isOpen || !companyId || !jobId) return;
    let cancelled = false;
    const controller = new AbortController();
    const activeCompanyId = companyId;
    const activeJobId = jobId;

    async function loadCoverLetter() {
      const cached = loadCoverLetterCache(activeCompanyId, activeJobId, tone);
      // UX: tone switching should feel instant. If we already generated this tone,
      // just show the cached content and don't re-generate.
      if (cached) {
        setSections(cached.sections ?? EMPTY_SECTIONS);
        return;
      }
      try {
        setIsLoading(true);
        setError(null);
        setSections(EMPTY_SECTIONS);
        const result = await generateCoverLetter({
          companyId: activeCompanyId,
          jobId: activeJobId,
          tone,
          signal: controller.signal,
        });
        if (cancelled) return;
        saveCoverLetterCache(activeCompanyId, activeJobId, tone, result);
        setSections(result.sections);
      } catch (err) {
        if (isApiAbortError(err)) return;
        debugError('Failed to load cover letter', err);
        if (!cancelled) {
          const cooldownSeconds = coverLetterCooldown.handleApiError(err);
          if (cooldownSeconds !== null) {
            const message = coverLetterCooldown.buildToastMessage('cover letter generation', cooldownSeconds);
            setError(message);
            toast.warning('Slow down for a moment', message);
          } else {
            setError(err instanceof ApiError ? err.message : 'Failed to generate cover letter.');
          }
          setSections(EMPTY_SECTIONS);
        }
      } finally {
        if (!cancelled) {
          setIsLoading(false);
        }
      }
    }

    loadCoverLetter();
    return () => {
      cancelled = true;
      controller.abort();
    };
  }, [isOpen, companyId, jobId, tone]);

  useEffect(() => {
    if (!isOpen || !companyId || !jobId) return;
    let cancelled = false;
    const controller = new AbortController();
    const activeCompanyId = companyId;
    const activeJobId = jobId;

    async function loadResume() {
      try {
        setResumeLoading(true);
        setResumeError(null);
        setResumeData(null);
        const result = await generateTailoredResume({
          companyId: activeCompanyId,
          jobId: activeJobId,
          signal: controller.signal,
        });
        if (cancelled) return;
        setResumeData(result);
      } catch (err) {
        if (isApiAbortError(err)) return;
        debugError('Failed to load tailored resume', err);
        if (!cancelled) {
          const cooldownSeconds = resumeCooldown.handleApiError(err);
          if (cooldownSeconds !== null) {
            const message = resumeCooldown.buildToastMessage('tailored resume generation', cooldownSeconds);
            setResumeError(message);
            toast.warning('Slow down for a moment', message);
          } else {
            setResumeError(err instanceof ApiError ? err.message : 'Failed to generate tailored resume.');
          }
          setResumeData(null);
        }
      } finally {
        if (!cancelled) {
          setResumeLoading(false);
        }
      }
    }

    loadResume();
    return () => {
      cancelled = true;
      controller.abort();
    };
  }, [isOpen, companyId, jobId]);

  const printHtmlAsPdf = (html: string, onError: (message: string) => void) => {
    try {
      const iframe = document.createElement('iframe');
      iframe.style.position = 'fixed';
      iframe.style.right = '0';
      iframe.style.bottom = '0';
      iframe.style.width = '0';
      iframe.style.height = '0';
      iframe.style.border = '0';
      iframe.style.opacity = '0';
      iframe.setAttribute('aria-hidden', 'true');

      const blob = new Blob([html], { type: 'text/html;charset=utf-8' });
      const url = URL.createObjectURL(blob);
      iframe.src = url;

      const cleanup = () => {
        try {
          URL.revokeObjectURL(url);
        } catch {
          // ignore
        }
        try {
          iframe.remove();
        } catch {
          // ignore
        }
      };

      iframe.onload = () => {
        try {
          const w = iframe.contentWindow;
          if (!w) {
            cleanup();
            onError('Could not open print preview. Please allow printing and try again.');
            return;
          }
          w.focus();
          w.print();
          window.setTimeout(cleanup, 1500);
        } catch {
          cleanup();
          onError('Could not open print preview. Please try again.');
        }
      };

      document.body.appendChild(iframe);
    } catch {
      onError('Could not open print preview. Please try again.');
    }
  };

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(formattedCoverLetterText);
      debugLog('Copied cover letter preview');
    } catch (err) {
      debugError('Failed to copy cover letter', err);
      setError('Failed to copy cover letter.');
    }
  };

  const handleDownload = () => {
    const safeCompany = String(companyName || 'Company').trim();
    const safeJob = String(jobTitle || 'Role').trim();
    const today = new Intl.DateTimeFormat(undefined, { year: 'numeric', month: 'long', day: 'numeric' }).format(new Date());

    const escapeHtml = (s: string) =>
      s
        .replaceAll('&', '&amp;')
        .replaceAll('<', '&lt;')
        .replaceAll('>', '&gt;')
        .replaceAll('"', '&quot;')
        .replaceAll("'", '&#39;');

    const subject = safeJob && safeCompany ? `Re: ${safeJob} — ${safeCompany}` : 'Cover Letter';
    const paragraphs = buildPreview(sections)
      .split('\n\n')
      .map((p) => p.trim())
      .filter(Boolean)
      .map((p) => `<p>${escapeHtml(p)}</p>`)
      .join('\n');

    const html = `<!DOCTYPE html>
<html>
  <head>
    <meta charset="utf-8" />
    <title>${escapeHtml(subject)}</title>
    <style>
      @page { size: A4; margin: 24mm; }
      body {
        font-family: Inter, Arial, sans-serif;
        color: #0f172a;
        background: #ffffff;
        margin: 0;
        padding: 0;
        line-height: 1.6;
      }
      .page {
        max-width: 860px;
        margin: 0 auto;
      }
      .date {
        text-align: right;
        color: #64748b;
        font-size: 13px;
      }
      .to {
        margin-top: 24px;
        font-size: 15px;
        line-height: 1.5;
      }
      .to .company { color: #334155; }
      .subject {
        margin-top: 18px;
        font-size: 13px;
        font-weight: 600;
      }
      p {
        margin: 0 0 14px 0;
        font-size: 15px;
      }
    </style>
  </head>
  <body>
    <div class="page">
      <div class="date">${escapeHtml(today)}</div>
      <div class="to">
        <div><strong>Hiring Manager</strong></div>
        <div class="company">${escapeHtml(safeCompany)}</div>
      </div>
      <div class="subject">${escapeHtml(subject)}</div>
      <div style="margin-top: 22px;">
        ${paragraphs || `<p style="color:#64748b">No cover letter content yet.</p>`}
      </div>
    </div>
  </body>
</html>`;
    printHtmlAsPdf(html, (message) => setError(message));

    apiClient('/tracking/activities', {
      method: 'POST',
      body: JSON.stringify({
        activity_type: 'document_downloaded',
        company_id: companyId ?? null,
        metadata: {
          company_name: companyName ?? '',
          job_title: jobTitle ?? '',
          document_type: 'cover_letter',
        },
      }),
    }).catch(e => debugError('document_downloaded activity log failed:', e));
  };

  const handleCopyResume = async () => {
    if (!resumeData?.rendered_html) return;
    try {
      const parser = new DOMParser();
      const doc = parser.parseFromString(resumeData.rendered_html, 'text/html');
      await navigator.clipboard.writeText((doc.body.textContent || '').trim());
      debugLog('Copied tailored resume preview');
    } catch (err) {
      debugError('Failed to copy tailored resume', err);
      setResumeError('Failed to copy tailored resume.');
    }
  };

  const handleDownloadResumePdf = () => {
    if (!resumeData?.rendered_html) return;
    printHtmlAsPdf(resumeData.rendered_html, (message) => setResumeError(message));
  };

  const previewParagraphs = preview ? preview.split('\n\n').filter(Boolean) : [];
  const cardClass = 'rounded-sm border border-border bg-card';
  const actionButtonClass =
    'inline-flex h-auto items-center gap-1.5 rounded-sm border border-border px-2.5 py-1.5 text-xs font-medium text-foreground [&_svg]:size-3.5';
  const iconButtonClass =
    'h-auto w-auto rounded-sm border border-border p-2 text-secondary-foreground hover:text-foreground [&_svg]:size-auto';

  const resumeMatchScore = useMemo(() => {
    const raw = resumeData?.match_score ?? 0;
    const asNumber = typeof raw === 'number' ? raw : Number(raw);
    if (!Number.isFinite(asNumber)) return 0;
    const normalized = asNumber <= 1 ? Math.round(asNumber * 100) : Math.round(asNumber);
    return Math.max(0, Math.min(100, normalized));
  }, [resumeData?.match_score]);

  const matchScoreLabel = useMemo(() => {
    const s = resumeMatchScore;
    if (s >= 80) return 'Great Match Score';
    if (s >= 60) return 'Good Match Score';
    if (s >= 40) return 'Fair Match Score';
    return 'Low Match Score';
  }, [resumeMatchScore]);

  const tailoringChangesCount = useMemo(() => (resumeData?.changes?.length ?? 0), [resumeData?.changes]);
  const matchedSkillsCount = useMemo(() => (resumeData?.highlighted_skills?.length ?? 0), [resumeData?.highlighted_skills]);
  const missingSkillsCount = useMemo(() => (resumeData?.missing_skills?.length ?? 0), [resumeData?.missing_skills]);
  const totalSkillsSignals = matchedSkillsCount + missingSkillsCount;
  
  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-[140] flex items-center justify-center bg-black/40 p-4">
      <div className="flex h-[90vh] w-full max-w-6xl flex-col overflow-hidden rounded-sm border border-border bg-card shadow-2xl">
        <header className="flex items-start justify-between gap-4 border-b border-border px-6 py-5">
          <div>
            <h2
              className="text-lg font-semibold text-foreground font-serif"
            >
              Application Materials
            </h2>
            <p className="mt-1 text-sm text-secondary-foreground">
              Cover letter and tailored resume for <span className="font-medium">{jobTitle}</span> at{' '}
              <span className="font-medium">{companyName}</span>
            </p>
          </div>

          <Button
            variant="outline"
            size="icon"
            type="button"
            onClick={onClose}
            className={iconButtonClass}
          >
            <X className="h-5 w-5" />
          </Button>
        </header>

        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-border bg-card px-6 py-3">
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
              Tone
            </span>
            <div className="flex flex-wrap items-center gap-2">
              {TONES.map((option) => {
                const isActive = tone === option;
                return (
                  <Button
                    key={option}
                    variant={isActive ? 'default' : 'outline'}
                    type="button"
                    onClick={() => setTone(option)}
                    disabled={coverLetterCooldown.isOnCooldown}
                    className={`h-auto rounded-full px-3 py-1 text-xs font-medium capitalize ${
                      isActive
                        ? 'bg-primary text-primary-foreground'
                        : 'border border-border text-secondary-foreground'
                    }`}
                  >
                    {coverLetterCooldown.isOnCooldown && isActive ? coverLetterCooldown.formatLabel(option) : option}
                  </Button>
                );
              })}
            </div>
          </div>
        </div>

        {error && (
          <ErrorAlert message={error} className="mx-6 mt-4 rounded-sm" />
        )}

        {resumeError && (
          <div className="mx-6 mt-4 rounded-sm border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800">
            {resumeError}
          </div>
        )}

        <div className="min-h-0 flex-1 overflow-y-auto bg-background">
          <section className="border-b border-border bg-background px-6 py-8">
            <div className="mx-auto max-w-full">
              <div className="mb-6 flex flex-wrap items-start justify-between gap-4">
                <div>
                  <h3 className="font-serif text-2xl font-semibold tracking-tight text-foreground">
                    Tailored Resume
                  </h3>
                  <p className="mt-1 max-w-2xl text-sm text-secondary-foreground">
                    Resume-first preview for <span className="font-medium text-foreground">{jobTitle}</span> at{' '}
                    <span className="font-medium text-foreground">{companyName}</span>.
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  <Button
                    variant="outline"
                    type="button"
                    onClick={handleCopyResume}
                    disabled={!resumeData?.rendered_html}
                    className={actionButtonClass}
                  >
                    <Copy className="h-3.5 w-3.5" />
                    Copy
                  </Button>
                  <Button
                    variant="outline"
                    type="button"
                    onClick={handleDownloadResumePdf}
                    disabled={!resumeData?.rendered_html}
                    className={actionButtonClass}
                  >
                    <Download className="h-3.5 w-3.5" />
                    Download PDF
                  </Button>
                </div>
              </div>

              <div className="mx-auto max-w-full">
                <div className="border border-border bg-white shadow-[0_18px_50px_rgba(15,23,42,0.10)]">
                  {resumeLoading ? (
                    <div className="flex min-h-[640px] items-center justify-center bg-white text-sm text-secondary-foreground">
                      <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                      Generating tailored resume...
                    </div>
                  ) : resumeData ? (
                    <iframe
                      title="Tailored resume preview"
                      srcDoc={resumeData.rendered_html}
                      sandbox=""
                      className="h-[720px] w-full bg-white"
                    />
                  ) : (
                    <div className="flex min-h-[640px] items-center justify-center bg-white px-6 text-center text-sm text-secondary-foreground">
                      Generate a tailored resume to preview it here.
                    </div>
                  )}
                </div>
              </div>
            </div>
          </section>

          <div className="mx-auto max-w-6xl space-y-8 px-6 py-6">
              <div className="h-fit">
                <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <h3 className="text-xl font-semibold text-foreground" style={{ fontFamily: 'Inter, Arial, sans-serif' }}>
                      Cover Letter
                    </h3>
                    <p className="mt-1 text-sm text-secondary-foreground">
                      Document preview using your edited sections.
                    </p>
                  </div>
                  <div className="flex items-center gap-2">
                    <Button
                      variant="outline"
                      type="button"
                      onClick={handleCopy}
                      disabled={!preview}
                      className={actionButtonClass}
                    >
                      <Copy className="h-3.5 w-3.5" />
                      Copy
                    </Button>
                    <Button
                      variant="outline"
                      type="button"
                      onClick={handleDownload}
                      disabled={!preview}
                      className={actionButtonClass}
                    >
                      <Download className="h-3.5 w-3.5" />
                    Download PDF
                    </Button>
                  </div>
                </div>
                <div className="border border-border bg-white px-10 py-12 shadow-[0_18px_50px_rgba(15,23,42,0.10)]" style={{ fontFamily: 'Inter, Arial, sans-serif' }}>
                  <div className="mx-auto min-h-[640px] max-w-4xl text-[15px] leading-8 text-foreground">
                    {/* Date */}
                    <div className="flex justify-end text-sm text-secondary-foreground">
                      {new Intl.DateTimeFormat(undefined, { year: 'numeric', month: 'long', day: 'numeric' }).format(new Date())}
                    </div>

                    {/* Recipient */}
                    <div className="mt-8 text-[15px] leading-7">
                      <div className="font-medium text-foreground">Hiring Manager</div>
                      <div className="text-secondary-foreground">{companyName}</div>
                    </div>

                    {/* Subject */}
                    <div className="mt-6 text-sm font-semibold text-foreground">
                      {jobTitle && companyName ? `Re: ${jobTitle} — ${companyName}` : 'Cover Letter'}
                    </div>

                    {/* Body */}
                    <div className="mt-8 space-y-5 whitespace-pre-wrap text-[15px] leading-8">
                      {isLoading ? (
                        <div className="space-y-4" aria-label="Generating cover letter…">
                          <div className="h-4 w-full animate-pulse rounded bg-muted" />
                          <div className="h-4 w-5/6 animate-pulse rounded bg-muted" />
                          <div className="h-4 w-4/6 animate-pulse rounded bg-muted" />
                          <div className="mt-6 h-4 w-full animate-pulse rounded bg-muted" />
                          <div className="h-4 w-11/12 animate-pulse rounded bg-muted" />
                          <div className="h-4 w-3/4 animate-pulse rounded bg-muted" />
                          <div className="mt-6 h-4 w-full animate-pulse rounded bg-muted" />
                          <div className="h-4 w-5/6 animate-pulse rounded bg-muted" />
                          <div className="mt-6 h-4 w-2/3 animate-pulse rounded bg-muted" />
                        </div>
                      ) : preview ? (
                        previewParagraphs.map((paragraph, index) => (
                          <p key={`${paragraph.slice(0, 24)}-${index}`}>{paragraph.trim()}</p>
                        ))
                      ) : (
                        <p className="text-secondary-foreground">
                          Generate a cover letter to preview it here.
                        </p>
                      )}
                    </div>
                  </div>
                </div>
              </div>

            <section className=" border border-border bg-card p-6 shadow-sm">
              <div className="mb-5 flex items-center gap-3">
                
                <h3 className="text-lg font-semibold text-foreground">
                  Resume Analysis and Matching
                </h3>
              </div>

              <div className="grid gap-5 lg:grid-cols-2">
                {/* Left: progress bars */}
                <div className="space-y-5 rounded-sm border border-border bg-background p-5">
                  {(
                    [
                      {
                        label: 'Tailoring changes applied',
                        meta: `${tailoringChangesCount} update${tailoringChangesCount === 1 ? '' : 's'}`,
                        color: 'bg-rose-500',
                        value: Math.max(5, Math.min(100, tailoringChangesCount === 0 ? 12 : 25 + tailoringChangesCount * 10)),
                      },
                      {
                        label: 'Skills matched',
                        meta: `${matchedSkillsCount} matched`,
                        color: 'bg-indigo-500',
                        value: totalSkillsSignals > 0 ? Math.max(5, Math.round((matchedSkillsCount / totalSkillsSignals) * 100)) : 5,
                      },
                      {
                        label: 'Skill gaps',
                        meta: `${missingSkillsCount} missing`,
                        color: 'bg-amber-400',
                        value: totalSkillsSignals > 0 ? Math.max(5, Math.round((missingSkillsCount / totalSkillsSignals) * 100)) : 5,
                      },
                    ] as const
                  ).map((row) => (
                    <div key={row.label} className="space-y-2">
                      <div className="flex items-center justify-between gap-4">
                        <span className="text-sm font-medium text-foreground">{row.label}</span>
                        <span className="text-md items-center justify-center font-medium text-muted-foreground">{row.meta}</span>
                      </div>
                      <div className="h-2 w-full rounded-full bg-muted">
                        <div
                          className={`h-2 rounded-full ${row.color}`}
                          style={{ width: `${row.value}%` }}
                        />
                      </div>
                    </div>
                  ))}
                </div>

                {/* Right: gauge (match screenshot styling) */}
                <div className="flex items-center justify-center rounded-sm border border-border bg-background p-5">
                  <div className="w-full max-w-sm">
                    <div className="mb-4 flex items-center justify-between">
                      <span className="text-sm font-medium text-center text-muted-foreground">
                        {jobTitle || 'Role'} at {companyName || 'Company'}
                      </span>
                    </div>

                    {(() => {
                      // SVG semicircle gauge: 180° arc (left→right)
                      const clamped = Math.max(0, Math.min(100, resumeMatchScore));
                      const r = 80;
                      const cx = 100;
                      const cy = 100;
                      // Arc from 180° to 0°
                      const startX = cx - r;
                      const startY = cy;
                      const endX = cx + r;
                      const endY = cy;
                      const arcPath = `M ${startX} ${startY} A ${r} ${r} 0 0 1 ${endX} ${endY}`;
                      const arcLen = Math.PI * r;
                      const dash = (clamped / 100) * arcLen;

                      return (
                        <div className="relative mx-auto w-[220px]">
                          <div className="relative mx-auto h-[150px] w-[220px]">
                            <svg
                              viewBox="0 0 200 120"
                              className="h-full w-full"
                              aria-label="Match score gauge"
                            >
                              <defs>
                                <linearGradient id="matchGradient" x1="0" y1="0" x2="1" y2="0">
                                  <stop offset="0%" stopColor="#ef4444" />
                                  <stop offset="55%" stopColor="#f59e0b" />
                                  <stop offset="100%" stopColor="#16a34a" />
                                </linearGradient>
                              </defs>

                              {/* Track */}
                              <path
                                d={arcPath}
                                fill="none"
                                stroke="#e5e7eb"
                                strokeWidth="10"
                                strokeLinecap="round"
                              />

                              {/* Progress */}
                              <path
                                d={arcPath}
                                fill="none"
                                stroke="url(#matchGradient)"
                                strokeWidth="10"
                                strokeLinecap="round"
                                strokeDasharray={`${dash} ${arcLen}`}
                              />

                              {/* End dot */}
                              {clamped > 0 && (
                                <circle
                                  cx={endX}
                                  cy={endY}
                                  r="4"
                                  fill="#ffffff"
                                  stroke="#16a34a"
                                  strokeWidth="2"
                                />
                              )}

                              {/* Sparkles (fixed SVG positioning so they align) */}
                              <g fill="#0f766e">
                                <path d="M178 24 l2.6 5.8 l6.2 2.2 l-6.2 2.2 l-2.6 5.8 l-2.6-5.8 l-6.2-2.2 l6.2-2.2 Z" opacity="0.95" />
                                <path d="M190 34 l1.7 3.8 l4.2 1.5 l-4.2 1.5 l-1.7 3.8 l-1.7-3.8 l-4.2-1.5 l4.2-1.5 Z" opacity="0.8" />
                              </g>
                            </svg>

                            {/* Percent inside the gauge */}
                            <div className="pointer-events-none absolute inset-0 flex items-center justify-center">
                              <div className="translate-y-6 text-center">
                                <div className="text-[56px] font-semibold leading-none text-foreground">
                                  {clamped}%
                                </div>
                              </div>
                            </div>
                          </div>

                            <div className="-mt-3 text-center">
                            <div className="text-[16px] font-medium leading-none text-secondary-foreground">
                              {matchScoreLabel}
                            </div>
                          </div>
                        </div>
                      );
                    })()}
                  </div>
                </div>
              </div>
            </section>
          </div>
        </div>
      </div>
    </div>
  );
}
