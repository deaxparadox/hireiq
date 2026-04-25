"use client";

import React, { useEffect, useMemo, useState } from 'react';
import { Copy, Download, Loader2, RefreshCw, X } from 'lucide-react';

import { apiClient, ApiError } from '@/lib/apiClient';
import {
  type CoverLetterSectionKey,
  type CoverLetterSections,
  type CoverLetterTone,
  generateCoverLetter,
  generateTailoredResume,
  type TailoredResumeResponse,
} from '@/lib/applicationMaterialsApi';
import { debugError, debugLog } from '@/lib/debugLog';
import { Button } from '@/components/ui/button';
import { Textarea } from '@/components/ui/textarea';
import ErrorAlert from '../custom-ui/ErrorAlert';

const SECTION_LABELS: Record<CoverLetterSectionKey, string> = {
  opening: 'Opening',
  value_proposition: 'Value Proposition',
  achievements: 'Achievements',
  closing: 'Closing',
};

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
  const [matchedSkills, setMatchedSkills] = useState<string[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [activeSection, setActiveSection] = useState<CoverLetterSectionKey | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [resumeData, setResumeData] = useState<TailoredResumeResponse | null>(null);
  const [resumeLoading, setResumeLoading] = useState(false);
  const [resumeError, setResumeError] = useState<string | null>(null);

  const preview = useMemo(() => buildPreview(sections), [sections]);

  useEffect(() => {
    if (!isOpen) {
      setTone('professional');
      setSections(EMPTY_SECTIONS);
      setMatchedSkills([]);
      setError(null);
      setIsLoading(false);
      setActiveSection(null);
      setResumeData(null);
      setResumeLoading(false);
      setResumeError(null);
    }
  }, [isOpen]);

  useEffect(() => {
    if (!isOpen || !companyId || !jobId) return;
    let cancelled = false;
    const activeCompanyId = companyId;
    const activeJobId = jobId;

    async function loadCoverLetter() {
      const cached = loadCoverLetterCache(activeCompanyId, activeJobId, tone);
      if (cached) {
        setSections(cached.sections ?? EMPTY_SECTIONS);
        setMatchedSkills(cached.matched_skills ?? []);
        return;
      }
      try {
        setIsLoading(true);
        setError(null);
        setSections(EMPTY_SECTIONS);
        setMatchedSkills([]);
        const result = await generateCoverLetter({
          companyId: activeCompanyId,
          jobId: activeJobId,
          tone,
        });
        if (cancelled) return;
        saveCoverLetterCache(activeCompanyId, activeJobId, tone, result);
        setSections(result.sections);
        setMatchedSkills(result.matched_skills);
      } catch (err) {
        debugError('Failed to load cover letter', err);
        if (!cancelled) {
          setError(err instanceof ApiError ? err.message : 'Failed to generate cover letter.');
          setSections(EMPTY_SECTIONS);
          setMatchedSkills([]);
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
    };
  }, [isOpen, companyId, jobId, tone]);

  useEffect(() => {
    if (!isOpen || !companyId || !jobId) return;
    let cancelled = false;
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
        });
        if (cancelled) return;
        setResumeData(result);
      } catch (err) {
        debugError('Failed to load tailored resume', err);
        if (!cancelled) {
          setResumeError(err instanceof ApiError ? err.message : 'Failed to generate tailored resume.');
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
    };
  }, [isOpen, companyId, jobId]);

  if (!isOpen) return null;

  const handleSectionChange = (key: CoverLetterSectionKey, value: string) => {
    setSections((current) => ({ ...current, [key]: value }));
  };

  const handleRegenerateSection = async (key: CoverLetterSectionKey) => {
    if (!companyId || !jobId) {
      setError('Missing company or job ID for cover letter generation.');
      return;
    }

    const feedback = window.prompt(
      `Optional feedback for ${SECTION_LABELS[key].toLowerCase()} rewrite`,
      ''
    );

    try {
      setActiveSection(key);
      setError(null);
      const result = await generateCoverLetter({
        companyId,
        jobId,
        tone,
        sectionKey: key,
        feedback: feedback ?? '',
      });
      setSections((current) => ({
        ...current,
        [key]: result.sections[key] || current[key],
      }));
      if (result.matched_skills.length > 0) {
        setMatchedSkills(result.matched_skills);
      }
    } catch (err) {
      debugError('Failed to regenerate cover letter section', err);
      setError(err instanceof ApiError ? err.message : 'Failed to regenerate section.');
    } finally {
      setActiveSection(null);
    }
  };

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(preview);
      debugLog('Copied cover letter preview');
    } catch (err) {
      debugError('Failed to copy cover letter', err);
      setError('Failed to copy cover letter.');
    }
  };

  const handleDownload = () => {
    const fileNameBase = `${companyName || 'company'}-${jobTitle || 'job'}-cover-letter`
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, '-')
      .replace(/^-|-$/g, '');
    const blob = new Blob([preview], { type: 'text/plain;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement('a');
    anchor.href = url;
    anchor.download = `${fileNameBase || 'cover-letter'}.txt`;
    anchor.click();
    URL.revokeObjectURL(url);

    apiClient('/api/tracking/activities', {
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
    const blob = new Blob([resumeData.rendered_html], { type: 'text/html;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const win = window.open(url, '_blank', 'noopener,noreferrer,width=900,height=1200');
    if (!win) {
      URL.revokeObjectURL(url);
      setResumeError('Popup blocked while opening resume print preview.');
      return;
    }
    win.focus();
    window.setTimeout(() => {
      win.print();
      URL.revokeObjectURL(url);
    }, 400);
  };

  const previewParagraphs = preview ? preview.split('\n\n').filter(Boolean) : [];
  const cardClass = 'rounded-sm border border-border bg-card';
  const actionButtonClass =
    'inline-flex h-auto items-center gap-2 rounded-sm border border-border px-3 py-2 text-sm font-medium text-foreground [&_svg]:size-auto';
  const iconButtonClass =
    'h-auto w-auto rounded-sm border border-border p-2 text-secondary-foreground hover:text-foreground [&_svg]:size-auto';
  const sectionCardClass = 'rounded-sm border border-border bg-background p-4';
  const sectionActionClass =
    'inline-flex h-auto items-center gap-2 rounded-sm border border-border px-2.5 py-1.5 text-xs font-medium text-secondary-foreground [&_svg]:size-auto';
  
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

        <div className="flex items-center justify-between gap-4 border-b border-border px-6 py-4">
          <div className="flex flex-wrap items-center gap-2">
            {TONES.map((option) => {
              const isActive = tone === option;
              return (
                <Button
                  key={option}
                  variant={isActive ? 'default' : 'outline'}
                  type="button"
                  onClick={() => setTone(option)}
                  className={`rounded-full px-3 py-1.5 text-sm font-medium capitalize h-auto ${
                    isActive
                      ? 'bg-primary text-primary-foreground'
                      : 'border border-border text-secondary-foreground'
                  }`}
                >
                  {option}
                </Button>
              );
            })}
          </div>

          <div className="flex items-center gap-2">
            <Button
              variant="outline"
              type="button"
              onClick={handleCopy}
              disabled={!preview}
              className={actionButtonClass}
            >
              <Copy className="h-4 w-4" />
              Copy
            </Button>
            <Button
              variant="outline"
              type="button"
              onClick={handleDownload}
              disabled={!preview}
              className={actionButtonClass}
            >
              <Download className="h-4 w-4" />
              Download
            </Button>
          </div>
        </div>

        {matchedSkills.length > 0 && (
          <div className="border-b border-border px-6 py-3">
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-sm font-medium text-foreground">Matched skills</span>
              {matchedSkills.map((skill) => (
                <span
                  key={skill}
                  className="rounded-full border border-border bg-background px-2.5 py-1 text-xs font-medium text-secondary-foreground"
                >
                  {skill}
                </span>
              ))}
            </div>
          </div>
        )}

        {error && (
          <ErrorAlert message={error} className="mx-6 mt-4 rounded-sm" />
        )}

        {resumeError && (
          <div className="mx-6 mt-4 rounded-sm border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800">
            {resumeError}
          </div>
        )}

        <div className="grid min-h-0 flex-1 gap-0 lg:grid-cols-[1.1fr_0.9fr]">
          <div className="min-h-0 overflow-y-auto border-r border-border px-6 py-5">
            {isLoading ? (
              <div className="flex h-full items-center justify-center">
                <div className="flex items-center gap-2 text-sm text-secondary-foreground">
                  <Loader2 className="h-4 w-4 animate-spin" />
                  Generating cover letter...
                </div>
              </div>
            ) : (
              <div className="space-y-5">
                {(Object.keys(SECTION_LABELS) as CoverLetterSectionKey[]).map((key) => (
                  <section
                    key={key}
                    className={sectionCardClass}
                  >
                    <div className="mb-3 flex items-center justify-between gap-3">
                      <div>
                        <h3 className="text-sm font-semibold text-foreground">
                          {SECTION_LABELS[key]}
                        </h3>
                        <p className="mt-1 text-xs text-secondary-foreground">
                          {sections[key].trim() ? 'Edited draft ready for review.' : 'Generate or write this section.'}
                        </p>
                      </div>
                      <Button
                        variant="outline"
                        type="button"
                        onClick={() => handleRegenerateSection(key)}
                        disabled={activeSection !== null}
                        className={sectionActionClass}
                      >
                        {activeSection === key ? (
                          <Loader2 className="h-3.5 w-3.5 animate-spin" />
                        ) : (
                          <RefreshCw className="h-3.5 w-3.5" />
                        )}
                        Regenerate
                      </Button>
                    </div>

                    <Textarea
                      value={sections[key]}
                      onChange={(event) => handleSectionChange(key, event.target.value)}
                      rows={6}
                      className="min-h-0 w-full resize-y rounded-sm border border-border bg-card px-3 py-2 text-sm text-foreground focus-visible:border-primary focus-visible:ring-0"
                    />
                  </section>
                ))}
              </div>
            )}
          </div>

          <div className="min-h-0 overflow-y-auto bg-background px-6 py-5">
            <div className="space-y-5">
              <div className={`${cardClass} p-5`}>
                <div className="mb-4 flex items-start justify-between gap-4">
                  <div>
                    <h3 className="text-sm font-semibold text-foreground">
                      Tailored Resume
                    </h3>
                    <p className="mt-1 text-xs text-secondary-foreground">
                      Generated from fresh profile, company, and job records.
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
                      <Copy className="h-4 w-4" />
                      Copy
                    </Button>
                    <Button
                      variant="outline"
                      type="button"
                      onClick={handleDownloadResumePdf}
                      disabled={!resumeData?.rendered_html}
                      className={actionButtonClass}
                    >
                      <Download className="h-4 w-4" />
                      Download PDF
                    </Button>
                  </div>
                </div>

                {resumeLoading ? (
                  <div className="flex min-h-[220px] items-center justify-center text-sm text-secondary-foreground">
                    <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                    Generating tailored resume...
                  </div>
                ) : resumeData ? (
                  <div className="space-y-4">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="rounded-full bg-accent px-3 py-1 text-sm font-semibold text-primary">
                        Match score: {resumeData.match_score}
                      </span>
                      {resumeData.from_cache && (
                        <span className="rounded-full border border-border px-3 py-1 text-xs font-medium text-secondary-foreground">
                          Cached
                        </span>
                      )}
                    </div>

                    {resumeData.highlighted_skills.length > 0 && (
                      <div>
                        <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-muted-foreground">
                          Highlighted skills
                        </p>
                        <div className="flex flex-wrap gap-2">
                          {resumeData.highlighted_skills.map((skill) => (
                            <span
                              key={skill}
                              className="rounded-full bg-accent px-2.5 py-1 text-xs font-medium text-primary"
                            >
                              {skill}
                            </span>
                          ))}
                        </div>
                      </div>
                    )}

                    {resumeData.missing_skills.length > 0 && (
                      <div>
                        <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-muted-foreground">
                          Missing skills
                        </p>
                        <div className="flex flex-wrap gap-2">
                          {resumeData.missing_skills.map((skill) => (
                            <span
                              key={skill}
                              className="rounded-full border border-amber-200 bg-amber-50 px-2.5 py-1 text-xs font-medium text-amber-800"
                            >
                              {skill}
                            </span>
                          ))}
                        </div>
                      </div>
                    )}

                    {resumeData.changes.length > 0 && (
                      <div>
                        <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-muted-foreground">
                          Changes made
                        </p>
                        <ul className="space-y-1 text-sm text-secondary-foreground">
                          {resumeData.changes.map((change) => (
                            <li key={change}>- {change}</li>
                          ))}
                        </ul>
                      </div>
                    )}

                    <div className="overflow-hidden rounded-sm border border-border bg-card">
                      <iframe
                        title="Tailored resume preview"
                        srcDoc={resumeData.rendered_html}
                        sandbox=""
                        className="h-[540px] w-full bg-card"
                      />
                    </div>
                  </div>
                ) : (
                  <p className="text-sm text-secondary-foreground">
                    Generate a tailored resume to preview it here.
                  </p>
                )}
              </div>

              <div className={`${cardClass} p-5`}>
                <h3 className="mb-4 text-sm font-semibold text-foreground">
                  Cover Letter Preview
                </h3>
                <div className="rounded-sm border border-border bg-background px-5 py-6">
                  <div className="mx-auto max-w-2xl space-y-4 text-sm leading-7 text-foreground">
                    {preview ? (
                      previewParagraphs.map((paragraph, index) => (
                        <p key={`${paragraph.slice(0, 24)}-${index}`}>{paragraph}</p>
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
          </div>
        </div>
      </div>
    </div>
  );
}
