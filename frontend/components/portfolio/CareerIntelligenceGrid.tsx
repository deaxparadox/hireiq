'use client';

import React from 'react';
import { ArrowRight, BadgeCheck, ShieldCheck, Target, TriangleAlert } from 'lucide-react';
import { Card, CardHeader, CardTitle, CardContent } from '@/components/ui/card';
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
  const primaryGaps = data.critical_gaps;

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
    <div className="space-y-3">
      <Card className="rounded-sm border-border/70 shadow-none">
        <CardContent className="p-4">
          <div className="flex items-start justify-between gap-3 mb-3">
            <div>
              <div className="inline-flex items-center gap-1 rounded-full border border-border bg-muted/30 px-2.5 py-1 text-[11px] font-medium text-muted-foreground">
                <Target className="h-3.5 w-3.5" />
                Readiness
              </div>
              <div className="mt-3 flex items-end gap-2">
                <span className="text-[20px] font-bold text-foreground">
                  {Math.round(data.readiness_pct)}%
                </span>
                <span className="pb-0.5 text-[12px] text-muted-foreground">
                  {data.readiness_label}
                </span>
              </div>
            </div>
            <span className="inline-flex items-center rounded-full border border-border bg-card px-2.5 py-1 text-[11px] font-medium text-secondary-foreground">
              {data.target_role}
            </span>
          </div>
          <div
            className="h-1.5 w-full rounded-full bg-muted overflow-hidden"
            role="progressbar"
            aria-valuenow={Math.round(data.readiness_pct)}
            aria-valuemin={0}
            aria-valuemax={100}
          >
            <div
              className="h-full rounded-full bg-primary transition-all"
              style={{ width: `${Math.min(data.readiness_pct, 100)}%` }}
            />
          </div>
          {(topStrengths.length > 0 || data.critical_gaps.length > 0) && (
            <div className="mt-3 pt-3 border-t border-border/50 space-y-1.5">
              {topStrengths.length > 0 && (
                <p className="text-[12.5px] text-secondary-foreground">
                  <span className="font-semibold text-foreground">Strengths: </span>
                  {topStrengths.join('; ')}.
                </p>
              )}
              {data.critical_gaps.length > 0 && (
                <p className="text-[12.5px] text-secondary-foreground">
                  <span className="font-semibold text-foreground">Currently developing: </span>
                  {data.critical_gaps.slice(0, 3).map(g => g.skill).join('; ')}.
                </p>
              )}
            </div>
          )}
        </CardContent>
      </Card>

      {data.critical_gaps.length > 0 && (
        <Card className="rounded-sm border-border/70 shadow-none">
          <CardHeader className="p-4 pb-2">
            <CardTitle className="flex items-center gap-2 text-[13px] font-medium text-foreground">
              <TriangleAlert className="h-4 w-4 text-amber-600" />
              Learning priorities
            </CardTitle>
          </CardHeader>
          <CardContent className="p-4 pt-0">
            <div className="space-y-3">
              {primaryGaps.map((gap, i) => (
                <div key={i} className="rounded-sm border border-border/70 bg-muted/20 p-3">
                  <div className="flex items-start gap-2.5">
                    <span className="flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-muted text-[11px] font-semibold text-muted-foreground">
                      {i + 1}
                    </span>
                    <div className="min-w-0 flex-1">
                      <p className="text-[13px] font-medium text-foreground">{gap.skill}</p>
                      <p className="mt-0.5 text-[12px] leading-relaxed text-muted-foreground">
                        {gap.why_it_matters}
                      </p>
                      {gap.suggested_providers.length > 0 && (
                        <div className="mt-2 flex flex-wrap gap-2">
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
                                className="inline-flex items-center gap-1 rounded-full border border-border bg-card px-2 py-1 text-[11px] text-primary hover:underline"
                              >
                                {p}
                                <ArrowRight className="h-3 w-3" />
                              </a>
                            ) : (
                              <span key={j} className="inline-flex items-center rounded-full border border-border bg-card px-2 py-1 text-[11px] text-muted-foreground">
                                {p}
                              </span>
                            );
                          })}
                        </div>
                      )}
                    </div>
                  </div>
                </div>
              ))}
            </div>
          </CardContent>
        </Card>
      )}

      {data.proof_gaps.length > 0 && (
        <Card className="rounded-sm border-border/70 shadow-none">
          <CardHeader className="p-4 pb-2">
            <CardTitle className="flex items-center gap-2 text-[13px] font-medium text-foreground">
              <ShieldCheck className="h-4 w-4 text-primary" />
              Proof gaps
            </CardTitle>
          </CardHeader>
          <CardContent className="p-4 pt-0">
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 sm:gap-4">
              {data.proof_gaps.map((pg, i) => (
                <div key={i} className="rounded-sm border border-border/70 bg-muted/20 p-3">
                  <p className="text-[13px] font-medium text-foreground">{pg.skill}</p>
                  <p className="mt-0.5 text-[12px] text-muted-foreground">
                    <span className="text-foreground">{pg.adjacent_skill}</span> &rarr; evidence needed
                  </p>
                  <p className="mt-1 text-[11px] leading-relaxed text-muted-foreground">
                    {pg.evidence_hint}
                  </p>
                </div>
              ))}
            </div>
          </CardContent>
        </Card>
      )}

      {data.next_moves.length > 0 && (
        <Card className="rounded-sm border-border/70 shadow-none">
          <CardHeader className="p-4 pb-2">
            <CardTitle className="flex items-center gap-2 text-[13px] font-medium text-foreground">
              <ArrowRight className="h-4 w-4 text-primary" />
              Next moves
            </CardTitle>
          </CardHeader>
          <CardContent className="p-4 pt-0">
            <div className="space-y-3 border-l-2 border-border pl-3">
              {data.next_moves.map((move, i) => (
                <div key={i}>
                  <p className="text-[11px] font-medium uppercase tracking-wide text-muted-foreground">
                    {move.timeframe}
                  </p>
                  <p className="mt-0.5 text-[12.5px] leading-relaxed text-foreground">
                    {move.action}
                  </p>
                </div>
              ))}
            </div>
          </CardContent>
        </Card>
      )}

      {hasNoGaps && (
        <Card className="rounded-sm border-border/70 shadow-none">
          <CardContent className="flex items-center gap-2 p-4 text-[13px] text-foreground">
            <BadgeCheck size={16} className="text-muted-foreground" />
            <span>
              <span className="font-medium">Great match.</span> No critical skill gaps identified.
            </span>
          </CardContent>
        </Card>
      )}
    </div>
  );
}

export default React.memo(CareerIntelligenceGrid);
