'use client';

import React from 'react';
import { ArrowRight, BadgeCheck, ExternalLink } from 'lucide-react';
import type {
  CareerIntelligence,
} from './PortfolioRenderer';

const PROVIDER_URLS: Record<string, string> = {
  "Coursera": "https://www.coursera.org/search?query=",
  "Udemy": "https://www.udemy.com/courses/search/?q=",
  "edX": "https://www.edx.org/search?q=",
  "Pluralsight": "https://www.pluralsight.com/search?q=",
  "LinkedIn Learning": "https://www.linkedin.com/learning/search?keywords=",
};

interface CareerIntelligenceGridProps {
  data: CareerIntelligence;
  resumeSkills?: string | string[] | null;
}

function CareerIntelligenceGrid({ data, resumeSkills }: CareerIntelligenceGridProps) {
  const hasNoGaps = data.critical_gaps.length === 0 && data.proof_gaps.length === 0;
  const primaryGaps = data.critical_gaps.slice(0, 5);
  const readinessPct = Math.max(0, Math.min(100, Math.round(data.readiness_pct)));

  const topStrengths: string[] = (() => {
    const matched = data.transferable_strengths.map(s => s.skill);
    if (matched.length >= 3) return matched.slice(0, 3);
    const raw: string[] = Array.isArray(resumeSkills)
      ? resumeSkills.map((s: unknown) => String(s).trim()).filter(Boolean)
      : typeof resumeSkills === 'string' && resumeSkills.trim()
        ? resumeSkills.split(',').map((s: string) => s.trim()).filter(Boolean)
        : [];
    const matchedSet = new Set(matched.map(s => s.toLowerCase()));
    const extra = raw.filter(s => !matchedSet.has(s.toLowerCase()));
    return [...matched, ...extra].slice(0, 3);
  })();

  return (
    <div className="space-y-5">
      <div>
        <p className="text-[13px] font-semibold text-foreground">Readiness</p>
        <div className="mt-2.5 flex items-center gap-3">
          <div
            className="relative h-2 flex-1 overflow-hidden rounded-full bg-primary/10"
            role="progressbar"
            aria-valuenow={readinessPct}
            aria-valuemin={0}
            aria-valuemax={100}
          >
            <div
              className="h-full rounded-full bg-primary transition-all"
              style={{ width: `${readinessPct}%` }}
            />
          </div>
          <span className="shrink-0 text-[13px] text-foreground">
            <span className="font-semibold">{readinessPct}%</span>
            {data.readiness_label && (
              <span className="text-secondary-foreground"> – {data.readiness_label}</span>
            )}
          </span>
          {data.target_role && (
            <span className="shrink-0 inline-flex items-center rounded-md bg-primary/10 px-3 py-1.5 text-[13px] font-medium text-primary">
              Target: {data.target_role}
            </span>
          )}
        </div>
      </div>

      <div className="h-px w-full bg-border-light" />

      {topStrengths.length > 0 && (
        <p className="text-[14px] text-foreground leading-relaxed">
          <span className="font-semibold">Strengths:</span>{' '}
          <span className="text-secondary-foreground">{topStrengths.join('; ')}.</span>
        </p>
      )}

      {primaryGaps.length > 0 && (
        <div>
          <p className="mb-3 text-[14px] font-bold text-foreground">Learning priorities</p>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-5">
            {primaryGaps.map((gap, i) => (
              <div
                key={i}
                className="flex flex-col rounded-md border border-border-light bg-card p-3.5"
              >
                <div className="flex items-start gap-2">
                  <span className="flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-primary/10 text-[11px] font-semibold text-primary">
                    {i + 1}
                  </span>
                  <p className="text-[13px] font-bold leading-snug text-foreground">
                    {gap.skill}
                  </p>
                </div>
                <p className="mt-2.5 flex-1 text-[12px] leading-relaxed text-secondary-foreground">
                  {gap.why_it_matters}
                </p>
                {gap.suggested_providers.length > 0 && (
                  <div className="mt-3 flex flex-wrap gap-1.5">
                    {gap.suggested_providers.map((p, j) => {
                      const url = PROVIDER_URLS[p]
                        ? `${PROVIDER_URLS[p]}${encodeURIComponent(gap.skill)}`
                        : null;
                      return url ? (
                        <a
                          key={j}
                          href={url}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="inline-flex items-center gap-1 rounded-md border border-primary/20 bg-primary/5 px-2 py-0.5 text-[11px] font-medium text-primary hover:bg-primary/10"
                        >
                          {p}
                          <ExternalLink className="h-3 w-3" />
                        </a>
                      ) : (
                        <span
                          key={j}
                          className="inline-flex items-center rounded-md border border-border bg-muted/30 px-2 py-0.5 text-[11px] text-muted-foreground"
                        >
                          {p}
                        </span>
                      );
                    })}
                  </div>
                )}
              </div>
            ))}
          </div>
        </div>
      )}

      {data.proof_gaps.length > 0 && (
        <div>
          <p className="mb-3 text-[14px] font-semibold text-foreground">Proof gaps</p>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            {data.proof_gaps.map((pg, i) => (
              <div key={i} className="rounded-md border border-border-light bg-card p-3.5">
                <p className="text-[13px] font-semibold text-foreground">{pg.skill}</p>
                <p className="mt-0.5 text-[12px] text-muted-foreground">
                  <span className="text-foreground">{pg.adjacent_skill}</span> → evidence needed
                </p>
                <p className="mt-1 text-[12px] leading-relaxed text-secondary-foreground">
                  {pg.evidence_hint}
                </p>
              </div>
            ))}
          </div>
        </div>
      )}

      {data.next_moves.length > 0 && (
        <div className="rounded-md border border-border-light bg-card p-4 sm:p-5">
          <div className="mb-4 flex items-center gap-2">
            <ArrowRight className="h-4 w-4 text-primary" strokeWidth={2.5} />
            <p className="text-[14px] font-semibold text-foreground">Next moves</p>
          </div>
          <ul className="relative space-y-3 border-l-2 border-border-light pl-5">
            {data.next_moves.map((move, i) => (
              <li key={i} className="relative">
                <span
                  className="absolute -left-[27px] top-[5px] h-2.5 w-2.5 rounded-full bg-primary ring-4 ring-card"
                  aria-hidden
                />
                <p className="text-[13px] leading-relaxed text-foreground">
                  <span className="font-semibold">{move.timeframe}</span>
                  <span className="text-secondary-foreground"> – {move.action}</span>
                </p>
              </li>
            ))}
          </ul>
        </div>
      )}

      {hasNoGaps && (
        <div className="flex items-center gap-2 rounded-md border border-emerald-200 bg-emerald-50 p-3 text-[13px] text-emerald-900">
          <BadgeCheck className="h-4 w-4 text-emerald-600" />
          <span>
            <span className="font-semibold">Great match.</span> No critical skill gaps identified.
          </span>
        </div>
      )}
    </div>
  );
}

export default React.memo(CareerIntelligenceGrid);
