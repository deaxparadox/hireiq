'use client';

import React, { useEffect, useRef, useState } from 'react';
import { apiClient, isApiAbortError } from '@/lib/apiClient';
import { debugError } from '../../lib/debugLog';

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
      <div className="space-y-3 animate-pulse">
        <div className="h-4 w-1/3 bg-muted rounded" />
        <div className="h-2 w-full bg-muted rounded-full" />
        <div className="flex justify-between">
          <div className="h-3 w-16 bg-muted rounded" />
          <div className="h-3 w-24 bg-muted rounded" />
          <div className="h-3 w-16 bg-muted rounded" />
        </div>
      </div>
    );
  }

  if (!data || !data.stats) return null;

  const { stats, role } = data;
  const rawP25 = stats.p25_usd;
  const rawMedian = stats.median_usd;
  const rawP75 = stats.p75_usd;
  if (![rawP25, rawMedian, rawP75].every((n) => Number.isFinite(n) && n > 0)) return null;
  const sorted = [rawP25, rawMedian, rawP75].sort((a, b) => a - b);
  const [p25, median, p75] = sorted as [number, number, number];
  const { currency } = stats;

  const range = p75 - p25;
  const medianPct = range > 0 ? Math.max(0, Math.min(100, ((median - p25) / range) * 100)) : 50;

  const userPct =
    targetSalary != null && range > 0
      ? Math.min(100, Math.max(0, ((targetSalary - p25) / range) * 100))
      : null;

  const salaryLabel =
    targetSalary != null
      ? targetSalary < median
        ? 'below'
        : targetSalary > median
          ? 'above'
          : 'at'
      : null;

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between gap-3">
        <p className="text-[14px] font-semibold text-foreground">{role}{data.location ? ` · ${data.location}` : null}</p>
        <span className="text-[12px] text-muted-foreground">{data.sample_count} jobs</span>
      </div>

      <div className="px-2 pt-2">
        <div className="relative h-2.5 w-full rounded-full bg-primary/20">
          <span
            className="absolute top-1/2 h-5 w-5 -translate-x-1/2 -translate-y-1/2 rounded-full bg-primary shadow-sm"
            style={{ left: '0%' }}
            aria-hidden
          />
          <span
            className="absolute top-1/2 h-5 w-5 -translate-x-1/2 -translate-y-1/2 rounded-full bg-primary shadow-sm"
            style={{ left: `${medianPct}%` }}
            aria-hidden
          />
          <span
            className="absolute top-1/2 h-5 w-5 -translate-x-1/2 -translate-y-1/2 rounded-full bg-primary shadow-sm"
            style={{ left: '100%' }}
            aria-hidden
          />
          {userPct !== null && (
            <span
              className="absolute top-1/2 h-3.5 w-3.5 -translate-x-1/2 -translate-y-1/2 rounded-full bg-amber-500 shadow-sm ring-2 ring-white"
              style={{ left: `${userPct}%` }}
              aria-label="Your target salary"
            />
          )}
        </div>

        <div className="relative mt-4 h-5">
          <span
            className="absolute -translate-x-1/2 text-[13px] text-foreground tabular-nums"
            style={{ left: '0%' }}
          >
            P25 {fmt(p25, currency)}
          </span>
          <span
            className="absolute -translate-x-1/2 text-[13px] text-foreground tabular-nums"
            style={{ left: `${medianPct}%` }}
          >
            Median {fmt(median, currency)}
          </span>
          <span
            className="absolute -translate-x-1/2 text-[13px] text-foreground tabular-nums"
            style={{ left: '100%' }}
          >
            P75 {fmt(p75, currency)}
          </span>
        </div>
      </div>

      {salaryLabel !== null && targetSalary != null && (
        <p className="pt-1 text-[13px] font-semibold tabular-nums">
          {salaryLabel === 'below' ? (
            <span className="text-amber-600">
              Your target ({fmt(targetSalary, currency)}) is below market median
            </span>
          ) : salaryLabel === 'above' ? (
            <span className="text-emerald-600 font-bold">
              Your target ({fmt(targetSalary, currency)}) is above market median
            </span>
          ) : (
            <span className="text-foreground">
              Your target ({fmt(targetSalary, currency)}) is at market median
            </span>
          )}
        </p>
      )}
    </div>
  );
};

export default SalaryBenchmarkWidget;
