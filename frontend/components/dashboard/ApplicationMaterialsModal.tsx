"use client";

import React, { useEffect, useMemo, useState } from 'react';
import { Copy, Download, Loader2, RefreshCw, X } from 'lucide-react';

import { ApiError } from '@/lib/apiClient';
import {
  type CoverLetterSectionKey,
  type CoverLetterSections,
  type CoverLetterTone,
  generateCoverLetter,
  generateTailoredResume,
  type TailoredResumeResponse,
} from '@/lib/applicationMaterialsApi';
import { debugError, debugLog } from '@/lib/debugLog';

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

  return (
    <div className="fixed inset-0 z-[140] flex items-center justify-center bg-black/40 p-4">
      <div className="flex h-[90vh] w-full max-w-6xl flex-col overflow-hidden rounded-3xl border border-[var(--color-border)] bg-[var(--color-card)] shadow-2xl">
        <header className="flex items-start justify-between gap-4 border-b border-[var(--color-border)] px-6 py-5">
          <div>
            <h2
              className="text-lg font-semibold text-[var(--color-text-primary)]"
              style={{ fontFamily: 'var(--font-family-serif)' }}
            >
              Application Materials
            </h2>
            <p className="mt-1 text-sm text-[var(--color-text-secondary)]">
              Cover letter and tailored resume for <span className="font-medium">{jobTitle}</span> at{' '}
              <span className="font-medium">{companyName}</span>
            </p>
          </div>

          <button
            type="button"
            onClick={onClose}
            className="rounded-xl border border-[var(--color-border)] p-2 text-[var(--color-text-secondary)] transition-colors hover:text-[var(--color-text-primary)]"
          >
            <X className="h-5 w-5" />
          </button>
        </header>

        <div className="flex items-center justify-between gap-4 border-b border-[var(--color-border)] px-6 py-4">
          <div className="flex flex-wrap items-center gap-2">
            {TONES.map((option) => {
              const isActive = tone === option;
              return (
                <button
                  key={option}
                  type="button"
                  onClick={() => setTone(option)}
                  className={`rounded-full px-3 py-1.5 text-sm font-medium capitalize transition-colors ${
                    isActive
                      ? 'bg-[var(--color-accent)] text-white'
                      : 'border border-[var(--color-border)] text-[var(--color-text-secondary)]'
                  }`}
                >
                  {option}
                </button>
              );
            })}
          </div>

          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={handleCopy}
              disabled={!preview}
              className="inline-flex items-center gap-2 rounded-xl border border-[var(--color-border)] px-3 py-2 text-sm font-medium text-[var(--color-text-primary)] disabled:opacity-50"
            >
              <Copy className="h-4 w-4" />
              Copy
            </button>
            <button
              type="button"
              onClick={handleDownload}
              disabled={!preview}
              className="inline-flex items-center gap-2 rounded-xl border border-[var(--color-border)] px-3 py-2 text-sm font-medium text-[var(--color-text-primary)] disabled:opacity-50"
            >
              <Download className="h-4 w-4" />
              Download
            </button>
          </div>
        </div>

        {matchedSkills.length > 0 && (
          <div className="border-b border-[var(--color-border)] px-6 py-3 text-sm text-[var(--color-text-secondary)]">
            Matched skills: {matchedSkills.join(', ')}
          </div>
        )}

        {error && (
          <div className="mx-6 mt-4 rounded-2xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
            {error}
          </div>
        )}

        {resumeError && (
          <div className="mx-6 mt-4 rounded-2xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800">
            {resumeError}
          </div>
        )}

        <div className="grid min-h-0 flex-1 gap-0 lg:grid-cols-[1.1fr_0.9fr]">
          <div className="min-h-0 overflow-y-auto border-r border-[var(--color-border)] px-6 py-5">
            {isLoading ? (
              <div className="flex h-full items-center justify-center">
                <div className="flex items-center gap-2 text-sm text-[var(--color-text-secondary)]">
                  <Loader2 className="h-4 w-4 animate-spin" />
                  Generating cover letter...
                </div>
              </div>
            ) : (
              <div className="space-y-5">
                {(Object.keys(SECTION_LABELS) as CoverLetterSectionKey[]).map((key) => (
                  <section
                    key={key}
                    className="rounded-2xl border border-[var(--color-border)] bg-[var(--color-background)] p-4"
                  >
                    <div className="mb-3 flex items-center justify-between gap-3">
                      <h3 className="text-sm font-semibold text-[var(--color-text-primary)]">
                        {SECTION_LABELS[key]}
                      </h3>
                      <button
                        type="button"
                        onClick={() => handleRegenerateSection(key)}
                        disabled={activeSection !== null}
                        className="inline-flex items-center gap-2 rounded-lg border border-[var(--color-border)] px-2.5 py-1.5 text-xs font-medium text-[var(--color-text-secondary)] disabled:opacity-50"
                      >
                        {activeSection === key ? (
                          <Loader2 className="h-3.5 w-3.5 animate-spin" />
                        ) : (
                          <RefreshCw className="h-3.5 w-3.5" />
                        )}
                        Regenerate
                      </button>
                    </div>

                    <textarea
                      value={sections[key]}
                      onChange={(event) => handleSectionChange(key, event.target.value)}
                      rows={6}
                      className="w-full resize-y rounded-xl border border-[var(--color-border)] bg-white px-3 py-2 text-sm text-[var(--color-text-primary)] outline-none focus:border-[var(--color-accent)]"
                    />
                  </section>
                ))}
              </div>
            )}
          </div>

          <div className="min-h-0 overflow-y-auto bg-[var(--color-background)] px-6 py-5">
            <div className="space-y-5">
              <div className="rounded-2xl border border-[var(--color-border)] bg-white p-5 shadow-sm">
                <div className="mb-4 flex items-start justify-between gap-4">
                  <div>
                    <h3 className="text-sm font-semibold text-[var(--color-text-primary)]">
                      Tailored Resume
                    </h3>
                    <p className="mt-1 text-xs text-[var(--color-text-secondary)]">
                      Generated from fresh profile, company, and job records.
                    </p>
                  </div>
                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      onClick={handleCopyResume}
                      disabled={!resumeData?.rendered_html}
                      className="inline-flex items-center gap-2 rounded-xl border border-[var(--color-border)] px-3 py-2 text-sm font-medium text-[var(--color-text-primary)] disabled:opacity-50"
                    >
                      <Copy className="h-4 w-4" />
                      Copy
                    </button>
                    <button
                      type="button"
                      onClick={handleDownloadResumePdf}
                      disabled={!resumeData?.rendered_html}
                      className="inline-flex items-center gap-2 rounded-xl border border-[var(--color-border)] px-3 py-2 text-sm font-medium text-[var(--color-text-primary)] disabled:opacity-50"
                    >
                      <Download className="h-4 w-4" />
                      Download PDF
                    </button>
                  </div>
                </div>

                {resumeLoading ? (
                  <div className="flex min-h-[220px] items-center justify-center text-sm text-[var(--color-text-secondary)]">
                    <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                    Generating tailored resume...
                  </div>
                ) : resumeData ? (
                  <div className="space-y-4">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="rounded-full bg-[var(--color-accent-subtle)] px-3 py-1 text-sm font-semibold text-[var(--color-accent)]">
                        Match score: {resumeData.match_score}
                      </span>
                      {resumeData.from_cache && (
                        <span className="rounded-full border border-[var(--color-border)] px-3 py-1 text-xs font-medium text-[var(--color-text-secondary)]">
                          Cached
                        </span>
                      )}
                    </div>

                    {resumeData.highlighted_skills.length > 0 && (
                      <div>
                        <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-[var(--color-text-muted)]">
                          Highlighted skills
                        </p>
                        <div className="flex flex-wrap gap-2">
                          {resumeData.highlighted_skills.map((skill) => (
                            <span
                              key={skill}
                              className="rounded-full bg-[var(--color-accent-subtle)] px-2.5 py-1 text-xs font-medium text-[var(--color-accent)]"
                            >
                              {skill}
                            </span>
                          ))}
                        </div>
                      </div>
                    )}

                    {resumeData.missing_skills.length > 0 && (
                      <div>
                        <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-[var(--color-text-muted)]">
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
                        <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-[var(--color-text-muted)]">
                          Changes made
                        </p>
                        <ul className="space-y-1 text-sm text-[var(--color-text-secondary)]">
                          {resumeData.changes.map((change) => (
                            <li key={change}>- {change}</li>
                          ))}
                        </ul>
                      </div>
                    )}

                    <div className="overflow-hidden rounded-2xl border border-[var(--color-border)] bg-white">
                      <iframe
                        title="Tailored resume preview"
                        srcDoc={resumeData.rendered_html}
                        sandbox=""
                        className="h-[540px] w-full bg-white"
                      />
                    </div>
                  </div>
                ) : (
                  <p className="text-sm text-[var(--color-text-secondary)]">
                    Generate a tailored resume to preview it here.
                  </p>
                )}
              </div>

              <div className="rounded-2xl border border-[var(--color-border)] bg-white p-5 shadow-sm">
                <h3 className="mb-4 text-sm font-semibold text-[var(--color-text-primary)]">
                  Cover Letter Preview
                </h3>
                <div className="space-y-4 text-sm leading-7 text-[var(--color-text-primary)]">
                  {preview ? (
                    preview.split('\n\n').map((paragraph, index) => (
                      <p key={`${paragraph.slice(0, 24)}-${index}`}>{paragraph}</p>
                    ))
                  ) : (
                    <p className="text-[var(--color-text-secondary)]">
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
  );
}
