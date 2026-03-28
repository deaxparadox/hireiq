/**
 * Sprint 3b Story 3 — Apply Now card (green accent, jobs, score, Apply CTA).
 */
'use client';

import React, { useMemo, useState, useCallback } from 'react';
import { Building2, ExternalLink, Heart, MapPin, Briefcase, ChevronDown, ChevronUp, Loader2 } from 'lucide-react';
import type { Company, MatchingJob } from '../opportunities/types';
import { displayIndustryForApplyNow } from '../opportunities/industryTranslator';
import { getTierBadgeConfig, type TierBadgeInput } from '../opportunities/TierBadge';
import { API_URL } from '@/lib/config';

export interface LazyEnrichmentPayload {
  match_reasons?: string[];
  positioning_advice?: string[];
  career_intelligence?: Record<string, unknown>;
}

function formatUsdRange(min?: number, max?: number): string | null {
  if (min == null && max == null) return null;
  const fmt = (n: number) =>
    new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD', maximumFractionDigits: 0 }).format(n);
  if (min != null && max != null) return `${fmt(min)} – ${fmt(max)}`;
  if (min != null) return `From ${fmt(min)}`;
  return `Up to ${fmt(max!)}`;
}

function parseJobDate(raw?: string): Date | null {
  if (!raw || typeof raw !== 'string') return null;
  try {
    const d = new Date(raw.replace('Z', '+00:00'));
    return Number.isNaN(d.getTime()) ? null : d;
  } catch {
    return null;
  }
}

function jobFreshnessPhrase(job: MatchingJob): string {
  const d =
    parseJobDate(job.first_seen_at) ||
    parseJobDate(job.posted_at) ||
    parseJobDate(job.last_seen_at);
  if (!d) return 'Recently listed';
  const days = Math.max(0, Math.floor((Date.now() - d.getTime()) / 86400000));
  if (days === 0) return 'Today';
  if (days === 1) return '1 day ago';
  if (days < 7) return `${days} days ago`;
  if (days < 30) return `${Math.floor(days / 7)} wk ago`;
  return `${Math.floor(days / 30)} mo ago`;
}

function roleDescriptor(job: MatchingJob): string {
  const occ = job.onet_occupation?.trim();
  if (occ) return occ;
  const code = job.onet_code?.trim();
  if (code) {
    const fam = code.split('.')[0];
    return `O*NET ${fam}`;
  }
  return job.title?.trim() || 'Open role';
}

function buildMatchExplanation(company: Company, primaryJob: MatchingJob | undefined): string {
  const fresh = primaryJob ? jobFreshnessPhrase(primaryJob) : '';
  const role = primaryJob ? roleDescriptor(primaryJob) : 'Open role';
  if (company.match_quality === 'skills_match') {
    const tags = (primaryJob?.tags || []).slice(0, 3).join(', ');
    const tail = tags ? `${tags} · ${fresh}` : fresh;
    return `Skills match: ${tail || 'Open roles using your skills'}`;
  }
  return `Role match: ${role}${fresh ? ` · ${fresh}` : ''}`;
}

function tierInputFromCompany(company: Company): TierBadgeInput {
  return {
    match_quality: company.match_quality,
    tier: company.tier,
    is_verified: company.is_verified,
    has_matching_jobs: company.has_matching_jobs,
    matching_job_count: company.matching_job_count,
    has_open_jobs: company.has_open_jobs,
    source: company.source,
    company_id: company.company_id,
    role_match_job_count: company.role_match_job_count,
    skills_match_job_count: company.skills_match_job_count,
    tier_reason: company.tier_reason,
  };
}

function bestApplyHref(company: Company, jobs: MatchingJob[]): string | null {
  for (const j of jobs) {
    const u = j.source_url?.trim();
    if (u) return u;
  }
  const w = company.website?.trim();
  if (!w) return null;
  return w.startsWith('http') ? w : `https://${w}`;
}

function jobLocationLine(job: MatchingJob): string {
  const ld = job.location_data?.[0];
  if (ld) {
    const parts = [ld.city, ld.country].filter(Boolean);
    if (parts.length) return parts.join(', ');
  }
  return job.location?.trim() || '';
}

export interface ApplyNowCardProps {
  company: Company;
  isSaved?: boolean;
  onSave?: (company: Company) => void;
  userSkillTerms?: Set<string>;
  /** For Sprint 3b Story 4 lazy enrichment GET. */
  accessToken?: string;
  className?: string;
}

export default function ApplyNowCard({
  company,
  isSaved = false,
  onSave,
  userSkillTerms,
  accessToken,
  className = '',
}: ApplyNowCardProps) {
  const jobs = useMemo(
    () => (company.matching_jobs && company.matching_jobs.length > 0 ? company.matching_jobs : []),
    [company.matching_jobs]
  );
  const primaryJob = jobs[0];
  const badge = getTierBadgeConfig(tierInputFromCompany(company));
  const industryLabel = displayIndustryForApplyNow(
    company.industry,
    company.categories,
    jobs
  );
  const metaBits = [industryLabel, company.company_type, company.founded_year].filter(Boolean);
  const applyHref = bestApplyHref(company, jobs);
  const explanation = buildMatchExplanation(company, primaryJob);
  const displayScore = company.match_percentage ?? company.composite_score;

  const hasInlineEnrichment =
    (company.match_reasons && company.match_reasons.length > 0) ||
    (company.positioning_advice && company.positioning_advice.length > 0);

  const [insightsOpen, setInsightsOpen] = useState(hasInlineEnrichment);
  const [cachedInsights, setCachedInsights] = useState<LazyEnrichmentPayload | null>(null);
  const [insightsLoading, setInsightsLoading] = useState(false);
  const [lazyLoadFailed, setLazyLoadFailed] = useState(false);

  const companyIdForApi = String(company.company_id || company.id || '').trim();
  const canLazyFetch = Boolean(accessToken && companyIdForApi && !hasInlineEnrichment);
  // Show panel when we might show inline content, lazy-loaded content, or a sign-in hint (Story 4).
  const showInsightsBlock = hasInlineEnrichment || Boolean(companyIdForApi);

  const loadLazyEnrichment = useCallback(async () => {
    if (!canLazyFetch || cachedInsights) return;
    setInsightsLoading(true);
    setLazyLoadFailed(false);
    try {
      const res = await fetch(`${API_URL}/api/companies/${encodeURIComponent(companyIdForApi)}/enrichment`, {
        headers: {
          Authorization: `Bearer ${accessToken}`,
          'Content-Type': 'application/json',
        },
      });
      if (res.ok) {
        const data = await res.json();
        setCachedInsights({
          match_reasons: data.match_reasons,
          positioning_advice: data.positioning_advice,
          career_intelligence: data.career_intelligence,
        });
      } else {
        setLazyLoadFailed(true);
      }
    } catch {
      setLazyLoadFailed(true);
    } finally {
      setInsightsLoading(false);
    }
  }, [accessToken, cachedInsights, canLazyFetch, companyIdForApi]);

  const toggleInsights = async () => {
    const next = !insightsOpen;
    setInsightsOpen(next);
    if (next && canLazyFetch && !cachedInsights) {
      await loadLazyEnrichment();
    }
  };

  const reasons = hasInlineEnrichment ? company.match_reasons : cachedInsights?.match_reasons;
  const advice = hasInlineEnrichment ? company.positioning_advice : cachedInsights?.positioning_advice;
  const hasLazyBody =
    Boolean(reasons?.length) ||
    Boolean(advice?.length) ||
    Boolean(
      cachedInsights?.career_intelligence &&
        Object.keys(cachedInsights.career_intelligence).length > 0
    );

  const allTags = useMemo(() => {
    const seen = new Set<string>();
    const out: string[] = [];
    for (const j of jobs) {
      for (const t of j.tags || []) {
        const s = String(t).trim();
        if (!s) continue;
        const k = s.toLowerCase();
        if (seen.has(k)) continue;
        seen.add(k);
        out.push(s);
        if (out.length >= 12) return out;
      }
    }
    return out;
  }, [jobs]);

  return (
    <article
      className={`relative flex flex-col rounded-2xl border border-emerald-200/90 bg-white shadow-sm overflow-hidden ${className}`}
    >
      <div className="h-1 w-full bg-gradient-to-r from-emerald-500 via-teal-500 to-emerald-400" aria-hidden />

      <div className="flex flex-col gap-3 p-4">
        <div className="flex gap-3 min-w-0">
          <div className="relative h-11 w-11 shrink-0 rounded-xl bg-emerald-50 border border-emerald-100 overflow-hidden flex items-center justify-center">
            {company.logo_url ? (
              // eslint-disable-next-line @next/next/no-img-element -- arbitrary logo hostnames from API
              <img
                src={company.logo_url}
                alt=""
                className="object-cover w-full h-full"
              />
            ) : (
              <Building2 className="h-5 w-5 text-emerald-600" aria-hidden />
            )}
          </div>
          <div className="min-w-0 flex-1">
            <div className="flex items-start justify-between gap-2">
              <h3
                className="text-[15px] font-semibold text-gray-900 leading-tight truncate"
                style={{ fontFamily: 'var(--font-family-card)' }}
              >
                {company.name}
              </h3>
              {displayScore != null && (
                <span
                  className="shrink-0 tabular-nums text-xs font-bold text-emerald-800 bg-emerald-50 border border-emerald-100 px-2 py-0.5 rounded-md"
                  title="Match score"
                >
                  {displayScore}
                </span>
              )}
            </div>
            <p className="text-[11px] text-gray-500 mt-0.5 line-clamp-2">{metaBits.join(' · ')}</p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <span
            className={`inline-flex items-center rounded-md border px-2 py-0.5 text-[11px] font-medium ${badge.bgClass} ${badge.textClass} ${badge.borderClass}`}
            title={badge.tooltip}
          >
            {badge.label}
          </span>
        </div>

        <p className="text-[12px] text-gray-600 leading-snug" style={{ fontFamily: 'var(--font-family-card)' }}>
          {explanation}
        </p>

        {company.matching_skills && company.matching_skills.length > 0 && (
          <div className="flex flex-wrap gap-1.5 items-center">
            <span className="text-[10px] font-semibold uppercase text-emerald-900/80 shrink-0">Your skills</span>
            {company.matching_skills.map((s) => (
              <span
                key={s}
                className="text-[10px] px-2 py-0.5 rounded-full border bg-emerald-100 border-emerald-300 text-emerald-900 font-medium"
              >
                {s}
              </span>
            ))}
          </div>
        )}

        {showInsightsBlock && (
          <div className="rounded-xl border border-emerald-100 bg-emerald-50/40 overflow-hidden">
            <button
              type="button"
              onClick={toggleInsights}
              className="flex w-full items-center justify-between gap-2 px-3 py-2 text-left text-[12px] font-semibold text-emerald-900 hover:bg-emerald-50/80 transition-colors"
              style={{ fontFamily: 'var(--font-family-card)' }}
            >
              <span>Personalized insights</span>
              {insightsOpen ? <ChevronUp className="h-4 w-4 shrink-0" aria-hidden /> : <ChevronDown className="h-4 w-4 shrink-0" aria-hidden />}
            </button>
            {insightsOpen && (
              <div className="px-3 pb-3 space-y-3 border-t border-emerald-100/80 pt-2">
                {insightsLoading && (
                  <div className="flex items-center gap-2 text-[12px] text-emerald-800">
                    <Loader2 className="h-4 w-4 animate-spin shrink-0" aria-hidden />
                    Generating insights…
                  </div>
                )}
                {!insightsLoading && reasons && reasons.length > 0 && (
                  <div>
                    <p className="text-[10px] font-semibold uppercase text-emerald-900/70 mb-1">Why you match</p>
                    <ul className="list-disc pl-4 text-[12px] text-gray-700 space-y-1">
                      {reasons.map((r, i) => (
                        <li key={i}>{r}</li>
                      ))}
                    </ul>
                  </div>
                )}
                {!insightsLoading && advice && advice.length > 0 && (
                  <div>
                    <p className="text-[10px] font-semibold uppercase text-emerald-900/70 mb-1">How to position</p>
                    <ul className="list-disc pl-4 text-[12px] text-gray-700 space-y-1">
                      {advice.map((r, i) => (
                        <li key={i}>{r}</li>
                      ))}
                    </ul>
                  </div>
                )}
                {!insightsLoading && lazyLoadFailed && (
                  <p className="text-[11px] text-gray-600">Could not load insights. Try again in a moment.</p>
                )}
                {!insightsLoading &&
                  !lazyLoadFailed &&
                  !hasInlineEnrichment &&
                  cachedInsights &&
                  !hasLazyBody && (
                    <p className="text-[11px] text-gray-500">No additional personalized detail for this company.</p>
                  )}
                {!insightsLoading && !hasInlineEnrichment && !canLazyFetch && (
                  <p className="text-[11px] text-gray-500">Sign in to load personalized match insights.</p>
                )}
              </div>
            )}
          </div>
        )}

        {jobs.length > 0 && (
          <div className="space-y-2 border-t border-dashed border-emerald-100 pt-2">
            <p className="text-[10px] font-semibold uppercase tracking-wide text-emerald-800/80">Matching roles</p>
            <ul className="space-y-2">
              {jobs.slice(0, 3).map((job) => {
                const sal = formatUsdRange(job.salary_min_usd, job.salary_max_usd);
                const loc = jobLocationLine(job);
                return (
                  <li key={job.id} className="text-[12px] text-gray-800">
                    <div className="font-medium text-gray-900 line-clamp-1">{job.title}</div>
                    <div className="flex flex-wrap gap-x-2 gap-y-0.5 text-[11px] text-gray-500 mt-0.5">
                      {sal && <span>{sal}</span>}
                      {job.seniority && <span className="capitalize">{job.seniority}</span>}
                      {loc && (
                        <span className="inline-flex items-center gap-0.5">
                          <MapPin className="h-3 w-3 shrink-0" aria-hidden />
                          {loc}
                        </span>
                      )}
                    </div>
                  </li>
                );
              })}
            </ul>
          </div>
        )}

        {allTags.length > 0 && (
          <div className="flex flex-wrap gap-1.5">
            {allTags.map((tag) => {
              const hit = userSkillTerms?.has(tag.toLowerCase());
              return (
                <span
                  key={tag}
                  className={`text-[10px] px-2 py-0.5 rounded-full border ${
                    hit
                      ? 'bg-emerald-100 border-emerald-300 text-emerald-900 font-medium'
                      : 'bg-gray-50 border-gray-200 text-gray-600'
                  }`}
                >
                  {tag}
                </span>
              );
            })}
          </div>
        )}

        <div className="flex items-center gap-2 mt-auto pt-1">
          {applyHref && (
            <a
              href={applyHref}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex flex-1 items-center justify-center gap-1.5 rounded-xl bg-emerald-600 text-white text-sm font-semibold py-2.5 px-3 hover:bg-emerald-700 transition-colors"
              style={{ fontFamily: 'var(--font-family-card)' }}
            >
              <Briefcase className="h-4 w-4 shrink-0" aria-hidden />
              Apply
              <ExternalLink className="h-3.5 w-3.5 opacity-80 shrink-0" aria-hidden />
            </a>
          )}
          {onSave && (
            <button
              type="button"
              onClick={() => onSave(company)}
              className={`inline-flex h-11 w-11 shrink-0 items-center justify-center rounded-xl border transition-colors ${
                isSaved
                  ? 'border-rose-200 bg-rose-50 text-rose-600'
                  : 'border-emerald-200 bg-white text-emerald-700 hover:bg-emerald-50'
              }`}
              title={isSaved ? 'Saved' : 'Save company'}
              aria-label={isSaved ? 'Saved' : 'Save company'}
            >
              <Heart className={`h-5 w-5 ${isSaved ? 'fill-current' : ''}`} aria-hidden />
            </button>
          )}
        </div>
      </div>
    </article>
  );
}
