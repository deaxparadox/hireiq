'use client';

import React, { useEffect, useRef, useState } from 'react';
import { apiClient, isApiAbortError } from '@/lib/apiClient';
import { debugError } from '../../lib/debugLog';

// Matches GET /api/salary/benchmark response from salary_routes.py
interface SalaryBenchmarkResponse {
  role: string;
  location: string | null;
  sample_count: number;
  message?: string;
  stats: {
    median_usd: number;
    p25_usd: number;
    p75_usd: number;
    floor_usd: number | null;
    ceiling_usd: number;
    currency: string;
  } | null;
}

interface SalaryBenchmarkWidgetProps {
  targetRole: string;
  targetLocation?: string | null;
  targetSalary?: number | null;
  professionKey?: string | null;
}

function fmt(n: number, currency: string) {
  return new Intl.NumberFormat('en-US', {
    style: 'currency',
    currency,
    maximumFractionDigits: 0,
  }).format(n);
}

const SalaryBenchmarkWidget: React.FC<SalaryBenchmarkWidgetProps> = ({
  targetRole,
  targetLocation,
  targetSalary,
  professionKey,
}) => {
  const [data, setData] = useState<SalaryBenchmarkResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [failed, setFailed] = useState(false);
  const controllerRef = useRef<AbortController | null>(null);

  useEffect(() => {
    if (!targetRole) return;

    controllerRef.current?.abort();
    const controller = new AbortController();
    controllerRef.current = controller;

    setLoading(true);
    setFailed(false);

    const params = new URLSearchParams({ role: targetRole });
    if (professionKey) params.set('profession_key', professionKey);
    if (targetLocation) params.set('location', targetLocation);

    apiClient(`/api/salary/benchmark?${params}`, { signal: controller.signal })
      .then((d: unknown) => setData(d as SalaryBenchmarkResponse))
      .catch((err) => {
        if (!isApiAbortError(err)) {
          debugError('Salary benchmark error:', err);
          setFailed(true);
        }
      })
      .finally(() => setLoading(false));

    return () => controller.abort();
  }, [targetRole, targetLocation, professionKey]);

  if (!targetRole || failed) return null;

  if (loading) {
    return (
      <div className="rounded-sm border border-border bg-background p-4 space-y-3 animate-pulse">
        <div className="h-4 w-2/5 bg-muted rounded" />
        <div className="h-2 w-full bg-muted rounded-full" />
        <div className="flex justify-between">
          <div className="h-3 w-16 bg-muted rounded" />
          <div className="h-3 w-24 bg-muted rounded" />
          <div className="h-3 w-16 bg-muted rounded" />
        </div>
      </div>
    );
  }

  // No data yet or stats null (not enough data points)
  if (!data || !data.stats) return null;

  const { stats, role, location } = data;
  const { currency } = stats;

  // Defend against bad/inconsistent percentile data from the backend
  // (we've seen median < p25 when sample sizes are tiny). Sort the three
  // canonical numbers and bail out if any is missing.
  const rawP25 = stats.p25_usd;
  const rawMedian = stats.median_usd;
  const rawP75 = stats.p75_usd;
  if (![rawP25, rawMedian, rawP75].every((n) => Number.isFinite(n) && n > 0)) return null;
  const sorted = [rawP25, rawMedian, rawP75].sort((a, b) => a - b);
  const [p25, median, p75] = sorted as [number, number, number];

  const floor = Number.isFinite(stats.floor_usd ?? NaN) && (stats.floor_usd ?? 0) > 0 && (stats.floor_usd ?? 0) <= p25
    ? (stats.floor_usd as number)
    : Math.max(0, Math.round(p25 - (p75 - p25) * 0.6));
  const ceiling = Number.isFinite(stats.ceiling_usd) && stats.ceiling_usd >= p75
    ? stats.ceiling_usd
    : Math.round(p75 + (p75 - p25) * 0.6);

  // Map a salary value to a horizontal position (0–100%) on the floor→ceiling axis.
  const axisRange = ceiling - floor;
  const pos = (v: number) =>
    axisRange > 0 ? Math.min(100, Math.max(0, ((v - floor) / axisRange) * 100)) : 50;

  const floorPct = pos(floor);
  const p25Pct = pos(p25);
  const medianPct = pos(median);
  const p75Pct = pos(p75);
  const ceilingPct = pos(ceiling);
  const userPct = targetSalary != null ? pos(targetSalary) : null;

  const salaryLabel =
    targetSalary != null
      ? targetSalary < median
        ? 'below'
        : targetSalary > median
          ? 'above'
          : 'at'
      : null;

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-baseline justify-between gap-3">
        <p className="text-[11px] font-semibold uppercase tracking-[0.12em] font-card text-muted-foreground">
          Market range
          {role && <span className="normal-case tracking-normal text-foreground/80"> · {role}</span>}
          {location && <span className="normal-case tracking-normal text-muted-foreground"> · {location}</span>}
        </p>
        <p className="font-card text-[11px] font-semibold uppercase tracking-[0.12em] text-muted-foreground tabular-nums">
          {data.sample_count} {data.sample_count === 1 ? 'job sampled' : 'jobs sampled'}
        </p>
      </div>
      <div className="h-px w-full bg-border-light" />

      {/* Big serif median */}
      <div className="flex flex-wrap items-baseline gap-x-5 gap-y-1">
        <span className="font-serif text-[44px] sm:text-[64px] font-medium leading-[0.95] tracking-tight text-foreground tabular-nums">
          {fmt(median, currency)}
        </span>
        <span className="font-serif italic text-[18px] sm:text-[22px] leading-[1.15] text-primary">
          market median.
        </span>
      </div>

      {/* Box-and-whisker chart */}
      <div className="pt-6">
        <div className="relative h-12">
          {/* Whisker (floor → ceiling baseline) */}
          <div
            className="absolute top-1/2 h-px -translate-y-1/2 bg-border"
            style={{ left: `${floorPct}%`, width: `${ceilingPct - floorPct}%` }}
            aria-hidden
          />
          {/* Floor cap */}
          <div
            className="absolute top-1/2 h-3 w-px -translate-x-1/2 -translate-y-1/2 bg-border"
            style={{ left: `${floorPct}%` }}
            aria-hidden
          />
          {/* Ceiling cap */}
          <div
            className="absolute top-1/2 h-3 w-px -translate-x-1/2 -translate-y-1/2 bg-border"
            style={{ left: `${ceilingPct}%` }}
            aria-hidden
          />
          {/* IQR box (P25 → P75) */}
          <div
            className="absolute top-1/2 h-6 -translate-y-1/2 border-y border-primary/40 bg-primary/15"
            style={{ left: `${p25Pct}%`, width: `${p75Pct - p25Pct}%` }}
            title={`IQR: ${fmt(p25, currency)} – ${fmt(p75, currency)}`}
            aria-hidden
          />
          {/* Median line */}
          <div
            className="absolute top-1/2 h-7 w-[2px] -translate-x-1/2 -translate-y-1/2 rounded-full bg-primary"
            style={{ left: `${medianPct}%` }}
            title={`Median: ${fmt(median, currency)}`}
            aria-hidden
          />
          {/* User target pin */}
          {userPct !== null && (
            <>
              <div
                className="absolute top-0 h-full w-px -translate-x-1/2 bg-amber-500/40"
                style={{ left: `${userPct}%` }}
                aria-hidden
              />
              <div
                className="absolute top-0 h-2.5 w-2.5 -translate-x-1/2 rounded-full border-2 border-card bg-amber-500 shadow"
                style={{ left: `${userPct}%` }}
                aria-hidden
              />
              <div
                className="absolute -top-5 -translate-x-1/2 whitespace-nowrap font-card text-[10px] font-semibold uppercase tracking-[0.12em] text-amber-700 tabular-nums"
                style={{ left: `${userPct}%` }}
              >
                Your target
              </div>
            </>
          )}
        </div>

        {/* Scale labels — fixed-anchor layout so percentile labels never overlap.
            Left: P25 (interquartile lower bound)
            Center: Median (chart's primary anchor)
            Right: P75 (interquartile upper bound) */}
        <div className="mt-3 grid grid-cols-3 gap-2">
          <div className="text-left">
            <p className="font-card text-[10px] font-semibold uppercase tracking-[0.12em] text-muted-foreground">
              P25
            </p>
            <p className="mt-0.5 text-[12px] font-medium text-foreground tabular-nums">
              {fmt(p25, currency)}
            </p>
          </div>
          <div className="text-center">
            <p className="font-card text-[10px] font-semibold uppercase tracking-[0.12em] text-primary">
              Median
            </p>
            <p className="mt-0.5 text-[12px] font-semibold text-foreground tabular-nums">
              {fmt(median, currency)}
            </p>
          </div>
          <div className="text-right">
            <p className="font-card text-[10px] font-semibold uppercase tracking-[0.12em] text-muted-foreground">
              P75
            </p>
            <p className="mt-0.5 text-[12px] font-medium text-foreground tabular-nums">
              {fmt(p75, currency)}
            </p>
          </div>
        </div>

        {/* Floor / Ceiling — secondary range, smaller and pushed to the edges */}
        <div className="mt-2 flex justify-between font-card text-[10px] uppercase tracking-[0.12em] text-muted-foreground tabular-nums">
          <span>Floor · {fmt(floor, currency)}</span>
          <span>Ceiling · {fmt(ceiling, currency)}</span>
        </div>
      </div>

      {/* Verdict */}
      {salaryLabel !== null && targetSalary != null && (
        <div className="flex items-baseline justify-between gap-3 pt-2">
          <p className="text-[11px] font-semibold uppercase tracking-[0.12em] font-card text-muted-foreground">
            Your target
          </p>
          <p className="text-[14px] tabular-nums text-foreground">
            <span className="font-semibold">{fmt(targetSalary, currency)}</span>
            {' · '}
            {salaryLabel === 'below' ? (
              <span className="font-semibold text-amber-600">below median</span>
            ) : salaryLabel === 'above' ? (
              <span className="font-semibold text-emerald-600">above median</span>
            ) : (
              <span className="font-semibold">at median</span>
            )}
          </p>
        </div>
      )}
    </div>
  );
};

export default SalaryBenchmarkWidget;
