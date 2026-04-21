'use client';

import React from 'react';
import { BadgeCheck } from 'lucide-react';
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
}

function CareerIntelligenceGrid({ data }: CareerIntelligenceGridProps) {
  const hasNoGaps = data.critical_gaps.length === 0 && data.proof_gaps.length === 0;

  return (
    <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
        {/* Readiness card — col-span-2 */}
        <Card className="md:col-span-2">
          <CardContent className="p-4">
            <div className="flex items-center justify-between mb-2">
              <span className="text-[20px] font-bold text-foreground">
                {Math.round(data.readiness_pct)}%
              </span>
              <span className="text-[12px] text-muted-foreground">
                {data.readiness_label}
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
          </CardContent>
        </Card>

        {/* Transferable Strengths card — col-span-1 */}
        {data.transferable_strengths.length > 0 && (
          <Card className="md:col-span-1">
            <CardHeader className="p-4 pb-2">
              <CardTitle className="text-[13px] font-medium text-foreground">
                Transferable strengths
              </CardTitle>
            </CardHeader>
            <CardContent className="p-4 pt-0">
              <div className="flex flex-wrap gap-1.5">
                {data.transferable_strengths.map((s, i) => (
                  <span
                    key={i}
                    className="inline-flex items-center gap-1 text-[12px] bg-muted text-foreground px-2.5 py-1 rounded-full"
                  >
                    {s.skill}
                    {s.category && (
                      <span className="text-muted-foreground">&middot; {s.category}</span>
                    )}
                  </span>
                ))}
              </div>
            </CardContent>
          </Card>
        )}

        {/* Critical Gaps card — col-span-2 */}
        {data.critical_gaps.length > 0 && (
          <Card className="md:col-span-2">
            <CardHeader className="p-4 pb-2">
              <CardTitle className="text-[13px] font-medium text-foreground">
                Critical gaps
              </CardTitle>
            </CardHeader>
            <CardContent className="p-4 pt-0">
              <div className="space-y-3">
                {data.critical_gaps.map((gap, i) => (
                  <div key={i} className="flex items-start gap-2.5">
                    <span className="shrink-0 h-5 w-5 rounded-full bg-muted text-muted-foreground flex items-center justify-center text-[11px] font-semibold">
                      {i + 1}
                    </span>
                    <div className="min-w-0 flex-1">
                      <p className="text-[13px] font-medium text-foreground">{gap.skill}</p>
                      <p className="text-[12px] text-muted-foreground mt-0.5 leading-relaxed">
                        {gap.why_it_matters}
                      </p>
                      {gap.suggested_providers.length > 0 && (
                        <div className="flex flex-wrap gap-2 mt-1.5">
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
                                className="text-[11px] text-primary hover:underline"
                              >
                                {p}
                              </a>
                            ) : (
                              <span key={j} className="text-[11px] text-muted-foreground">
                                {p}
                              </span>
                            );
                          })}
                        </div>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            </CardContent>
          </Card>
        )}

        {/* Next Moves card — col-span-1 */}
        {data.next_moves.length > 0 && (
          <Card className="md:col-span-1">
            <CardHeader className="p-4 pb-2">
              <CardTitle className="text-[13px] font-medium text-foreground">
                Next moves
              </CardTitle>
            </CardHeader>
            <CardContent className="p-4 pt-0">
              <div className="space-y-3 border-l-2 border-border pl-3">
                {data.next_moves.map((move, i) => (
                  <div key={i}>
                    <p className="text-[11px] font-medium text-muted-foreground uppercase tracking-wide">
                      {move.timeframe}
                    </p>
                    <p className="text-[12.5px] text-foreground mt-0.5 leading-relaxed">
                      {move.action}
                    </p>
                  </div>
                ))}
              </div>
            </CardContent>
          </Card>
        )}

        {/* Great match — no gaps */}
        {hasNoGaps && (
          <Card className="md:col-span-3">
            <CardContent className="p-4 flex items-center gap-2 text-[13px] text-foreground">
              <BadgeCheck size={16} className="text-muted-foreground" />
              <span>
                <span className="font-medium">Great match.</span> No critical skill gaps identified.
              </span>
            </CardContent>
          </Card>
        )}

        {/* Proof Gaps card — full width */}
        {data.proof_gaps.length > 0 && (
          <Card className="md:col-span-3">
            <CardHeader className="p-4 pb-2">
              <CardTitle className="text-[13px] font-medium text-foreground">
                Proof gaps
              </CardTitle>
            </CardHeader>
            <CardContent className="p-4 pt-0">
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
                {data.proof_gaps.map((pg, i) => (
                  <div key={i} className="rounded-lg border border-border p-3">
                    <p className="text-[13px] font-medium text-foreground">{pg.skill}</p>
                    <p className="text-[12px] text-muted-foreground mt-0.5">
                      <span className="text-foreground">{pg.adjacent_skill}</span> &rarr; evidence needed
                    </p>
                    <p className="text-[11px] text-muted-foreground mt-1 leading-relaxed">
                      {pg.evidence_hint}
                    </p>
                  </div>
                ))}
              </div>
            </CardContent>
          </Card>
        )}
    </div>
  );
}

export default React.memo(CareerIntelligenceGrid);
