'use client';

import React from 'react';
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

  const pct = Math.max(0, Math.min(100, Math.round(data.readiness_pct)));
  const primaryNextMove = data.next_moves[0];
  // Split the next-move action on the first natural preposition so the tail
  // can be set in italic — gives the editorial roman/italic break shown in
  // the design without relying on hard-coded copy.
  const splitNextMove = (action: string): { head: string; tail: string } => {
    const m = action.match(/^(.+?)\s+(in|to|with|for|on|at|by|about|across|toward|towards|via|into|under|over|through)\s+(.+?)\.?$/i);
    if (!m) return { head: action.replace(/\.$/, ''), tail: '' };
    return { head: m[1], tail: `${m[2]} ${m[3]}`.replace(/\.$/, '') };
  };
  const nextMoveSplit = primaryNextMove ? splitNextMove(primaryNextMove.action) : null;
  const additionalNextMoves = data.next_moves.slice(1);

  return (
    <div className="space-y-10">
      {/* ─── READINESS ─────────────────────────────────────────────────── */}
      <div>
        <p className="text-[11px] font-semibold uppercase tracking-[0.12em] font-card text-muted-foreground">
          Readiness — {data.target_role}
        </p>

        <div className="mt-4 flex flex-wrap items-baseline gap-x-6 gap-y-2">
          <span className="font-serif text-[72px] sm:text-[112px] font-medium leading-[0.9] tracking-tight text-foreground tabular-nums">
            {pct}%
          </span>
          {data.readiness_label && (
            <span className="font-serif italic text-[20px] sm:text-[24px] leading-[1.15] text-primary">
              {data.readiness_label}
              {!data.readiness_label.endsWith('.') && '.'}
            </span>
          )}
        </div>

        <div className="mt-8">
          <div
            className="relative h-[2px] w-full bg-border-light"
            role="progressbar"
            aria-valuenow={pct}
            aria-valuemin={0}
            aria-valuemax={100}
          >
            <div
              className="absolute left-0 top-0 h-full bg-primary"
              style={{ width: `${pct}%` }}
            />
            <div
              className="absolute top-1/2 -translate-x-1/2 -translate-y-1/2"
              style={{ left: `${pct}%` }}
            >
              <span className="block h-2.5 w-2.5 rounded-full bg-primary" />
            </div>
          </div>
          <div className="mt-3 flex justify-between text-[10px] font-semibold uppercase tracking-[0.14em] font-card text-muted-foreground">
            <span>Start</span>
            <span>Fully ready</span>
          </div>
        </div>
      </div>

      {/* ─── STRENGTHS  +  NEXT MOVE ───────────────────────────────────── */}
      <div className="grid grid-cols-1 gap-x-10 gap-y-8 lg:grid-cols-2">
        {/* Current strengths */}
        <div>
          <p className="text-[11px] font-semibold uppercase tracking-[0.12em] font-card text-muted-foreground">
            Current strengths
          </p>
          <div className="mt-3 h-px w-full bg-border-light" />
          {topStrengths.length > 0 ? (
            <ul className="mt-4 space-y-2">
              {topStrengths.map((s) => (
                <li key={s} className="text-[15px] leading-snug text-foreground">
                  {s}
                </li>
              ))}
            </ul>
          ) : (
            <p className="mt-4 text-[13px] italic text-muted-foreground">
              — Add skills to your résumé to surface transferable strengths.
            </p>
          )}
          {hasNoGaps && (
            <p className="mt-6 text-[13px] italic text-muted-foreground">
              — No critical skill gaps identified.
            </p>
          )}
        </div>

        {/* Next move */}
        {primaryNextMove && nextMoveSplit && (
          <div>
            <p className="text-[11px] font-semibold uppercase tracking-[0.12em] font-card text-primary">
              Next move — {primaryNextMove.timeframe}
            </p>
            <div className="mt-3 h-px w-full bg-primary/30" />
            <p className="mt-4 font-serif text-[22px] sm:text-[26px] font-medium leading-[1.15] tracking-tight text-foreground">
              {nextMoveSplit.head}
              {nextMoveSplit.tail && (
                <>
                  {' '}
                  <span className="italic">{nextMoveSplit.tail}</span>
                </>
              )}
              .
            </p>
            {primaryNextMove.target_skill && (
              <p className="mt-4 text-[13px] leading-relaxed text-secondary-foreground">
                A focused credential closes the perception gap recruiters use to filter early — start with{' '}
                <span className="font-semibold text-foreground">{primaryNextMove.target_skill}</span>.
              </p>
            )}
          </div>
        )}
      </div>

      {/* ─── LEARNING PRIORITIES ─────────────────────────────────────── */}
      {data.critical_gaps.length > 0 && (() => {
        // Translate weight (0–1 typical) to a bucketed priority label.
        // Falls back to position in the list if weights aren't meaningful.
        const maxWeight = Math.max(...primaryGaps.map(g => g.weight ?? 0), 0);
        const priorityFor = (gap: typeof primaryGaps[number], idx: number): { label: string; tone: 'high' | 'mid' | 'low'; pct: number } => {
          const w = gap.weight ?? 0;
          if (maxWeight > 0) {
            const ratio = w / maxWeight;
            if (ratio >= 0.66) return { label: 'High', tone: 'high', pct: Math.max(60, Math.round(ratio * 100)) };
            if (ratio >= 0.33) return { label: 'Medium', tone: 'mid', pct: Math.max(40, Math.round(ratio * 100)) };
            return { label: 'Low', tone: 'low', pct: Math.max(20, Math.round(ratio * 100)) };
          }
          return idx === 0
            ? { label: 'High', tone: 'high', pct: 80 }
            : idx === 1
              ? { label: 'Medium', tone: 'mid', pct: 55 }
              : { label: 'Low', tone: 'low', pct: 35 };
        };
        const toneClasses = {
          high: { dot: 'bg-primary', text: 'text-primary', bar: 'bg-primary' },
          mid:  { dot: 'bg-foreground/60', text: 'text-foreground', bar: 'bg-foreground/60' },
          low:  { dot: 'bg-muted-foreground', text: 'text-muted-foreground', bar: 'bg-muted-foreground/60' },
        } as const;

        return (
          <div>
            <div className="flex items-baseline justify-between gap-3">
              <p className="text-[11px] font-semibold uppercase tracking-[0.12em] font-card text-muted-foreground">
                Learning priorities
              </p>
              <p className="text-[11px] font-card text-muted-foreground">
                {primaryGaps.length} {primaryGaps.length === 1 ? 'gap' : 'gaps'} to close
              </p>
            </div>
            <div className="mt-3 h-px w-full bg-border-light" />

            <ol className="mt-6 space-y-6">
              {primaryGaps.map((gap, i) => {
                const priority = priorityFor(gap, i);
                const tone = toneClasses[priority.tone];
                return (
                  <li
                    key={i}
                    className="grid grid-cols-[44px_minmax(0,1fr)] gap-x-5 sm:grid-cols-[56px_minmax(0,1fr)] sm:gap-x-7"
                  >
                    {/* Big serif rank number */}
                    <span
                      className="font-serif text-[28px] sm:text-[34px] font-medium leading-none tabular-nums text-foreground/25 select-none"
                      aria-hidden
                    >
                      {String(i + 1).padStart(2, '0')}
                    </span>

                    <div className="min-w-0">
                      {/* Skill + priority indicator */}
                      <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
                        <h4 className="text-[17px] sm:text-[18px] font-semibold leading-snug text-foreground">
                          {gap.skill}
                        </h4>
                        <span className={`inline-flex items-center gap-1.5 font-card text-[10px] font-semibold uppercase tracking-[0.14em] ${tone.text}`}>
                          <span className={`h-1.5 w-1.5 rounded-full ${tone.dot}`} aria-hidden />
                          {priority.label} priority
                        </span>
                      </div>

                      {/* Weight bar */}
                      <div className="mt-2 h-[2px] w-full bg-border-light">
                        <div
                          className={`h-full transition-all ${tone.bar}`}
                          style={{ width: `${priority.pct}%` }}
                        />
                      </div>

                      <p className="mt-3 text-[14px] leading-relaxed text-secondary-foreground">
                        {gap.why_it_matters}
                      </p>

                      {gap.suggested_providers.length > 0 && (
                        <div className="mt-4 flex flex-wrap items-center gap-x-2 gap-y-2">
                          <span className="font-card text-[10px] font-semibold uppercase tracking-[0.14em] text-muted-foreground">
                            Learn via
                          </span>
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
                                className="inline-flex items-center gap-1 rounded-full border border-border bg-card px-2.5 py-1 text-[12px] font-medium text-foreground transition-colors hover:border-primary hover:text-primary"
                              >
                                {p}
                                <span aria-hidden>→</span>
                              </a>
                            ) : (
                              <span
                                key={j}
                                className="inline-flex items-center rounded-full border border-border bg-muted/40 px-2.5 py-1 text-[12px] text-muted-foreground"
                              >
                                {p}
                              </span>
                            );
                          })}
                        </div>
                      )}
                    </div>
                  </li>
                );
              })}
            </ol>
          </div>
        );
      })()}

      {/* ─── PROOF GAPS ─────────────────────────────────────────────── */}
      {data.proof_gaps.length > 0 && (
        <div>
          <p className="text-[11px] font-semibold uppercase tracking-[0.12em] font-card text-muted-foreground">
            Proof gaps
          </p>
          <div className="mt-3 h-px w-full bg-border-light" />
          <div className="mt-4 grid grid-cols-1 gap-x-8 gap-y-4 sm:grid-cols-2">
            {data.proof_gaps.map((pg, i) => (
              <div key={i}>
                <p className="text-[14px] font-semibold text-foreground">{pg.skill}</p>
                <p className="mt-0.5 text-[12px] text-muted-foreground">
                  Adjacent: <span className="text-foreground">{pg.adjacent_skill}</span>
                </p>
                <p className="mt-1 text-[12.5px] leading-relaxed text-secondary-foreground">
                  {pg.evidence_hint}
                </p>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* ─── ADDITIONAL NEXT MOVES (after the primary one) ──────────── */}
      {additionalNextMoves.length > 0 && (
        <div>
          <div className="flex items-baseline justify-between gap-3">
            <p className="text-[11px] font-semibold uppercase tracking-[0.12em] font-card text-muted-foreground">
              Further moves
            </p>
            <p className="text-[11px] font-card text-muted-foreground">
              {additionalNextMoves.length} {additionalNextMoves.length === 1 ? 'follow-up' : 'follow-ups'}
            </p>
          </div>
          <div className="mt-3 h-px w-full bg-border-light" />

          <ol className="mt-6 space-y-6">
            {additionalNextMoves.map((move, i) => {
              const rank = i + 1;
              return (
                <li
                  key={i}
                  className="grid grid-cols-[44px_minmax(0,1fr)] gap-x-5 sm:grid-cols-[56px_minmax(0,1fr)] sm:gap-x-7"
                >
                  <span
                    className="font-serif text-[28px] sm:text-[34px] font-medium leading-none tabular-nums text-foreground/25 select-none"
                    aria-hidden
                  >
                    {String(rank).padStart(2, '0')}
                  </span>

                  <div className="min-w-0">
                    <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
                      <h4 className="text-[17px] sm:text-[18px] font-semibold leading-snug text-foreground">
                        {move.action}
                      </h4>
                      <span className="inline-flex items-center gap-1.5 font-card text-[10px] font-semibold uppercase tracking-[0.14em] text-primary tabular-nums">
                        <span className="h-1.5 w-1.5 rounded-full bg-primary" aria-hidden />
                        {move.timeframe}
                      </span>
                    </div>

                    {(move.target_skill || move.action_type) && (
                      <p className="mt-3 text-[13px] leading-relaxed text-secondary-foreground">
                        {move.target_skill && (
                          <>
                            Targets <span className="font-semibold text-foreground">{move.target_skill}</span>
                          </>
                        )}
                        {move.target_skill && move.action_type && ' · '}
                        {move.action_type && (
                          <span className="font-card text-[11px] font-semibold uppercase tracking-[0.12em] text-muted-foreground">
                            {move.action_type}
                          </span>
                        )}
                      </p>
                    )}
                  </div>
                </li>
              );
            })}
          </ol>
        </div>
      )}
    </div>
  );
}

export default React.memo(CareerIntelligenceGrid);
