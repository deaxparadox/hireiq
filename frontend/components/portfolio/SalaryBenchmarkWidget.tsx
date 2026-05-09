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
  const { p25_usd: low, median_usd: median, p75_usd: high, currency } = stats;

  const range = high - low;
  const medianPct = range > 0 ? ((median - low) / range) * 100 : 50;

  const userPct =
    targetSalary != null && range > 0
      ? Math.min(100, Math.max(0, ((targetSalary - low) / range) * 100))
      : null;

  const salaryLabel =
    userPct !== null && targetSalary != null
      ? targetSalary < median
        ? 'below'
        : targetSalary > median
          ? 'above'
          : 'at'
      : null;

  return (
    <div className="rounded-sm border border-border bg-background p-4 space-y-3">
      <div className="flex items-center justify-between gap-2">
        <p className="text-[13px] font-semibold text-foreground truncate">
          {role}
          {location ? <span className="font-normal text-muted-foreground"> · {location}</span> : null}
        </p>
        <span className="shrink-0 text-[11px] text-muted-foreground">{data.sample_count} jobs</span>
      </div>

      {/* Range bar — p25 to p75 with median tick */}
      <div className="relative h-5">
        <div className="absolute inset-x-0 top-1/2 -translate-y-1/2 h-2 rounded-full bg-muted" />
        <div className="absolute top-1/2 -translate-y-1/2 h-2 rounded-full bg-primary/25 inset-x-0" />
        {/* Median tick */}
        <div
          className="absolute top-0 h-5 w-0.5 rounded-full bg-primary"
          style={{ left: `${medianPct}%` }}
          title={`Median: ${fmt(median, currency)}`}
        />
        {/* User target pin */}
        {userPct !== null && (
          <div
            className="absolute top-0 h-5 w-1 rounded-full bg-amber-500"
            style={{ left: `${userPct}%` }}
            title={`Your target: ${fmt(targetSalary!, currency)}`}
          />
        )}
      </div>

      {/* Scale labels — p25 / median / p75 */}
      <div className="flex justify-between text-[11.5px] text-muted-foreground">
        <span>P25 {fmt(low, currency)}</span>
        <span className="text-primary font-medium">Median {fmt(median, currency)}</span>
        <span>P75 {fmt(high, currency)}</span>
      </div>

      {salaryLabel !== null && targetSalary != null && (
        <p className="text-[12px] text-secondary-foreground">
          {'Your target (' + fmt(targetSalary, currency) + ') is '}
          {salaryLabel === 'below' ? (
            <span className="text-amber-600 font-medium">below market median</span>
          ) : salaryLabel === 'above' ? (
            <span className="text-emerald-600 font-medium">above market median</span>
          ) : (
            <span className="font-medium">at market median</span>
          )}
        </p>
      )}
    </div>
  );
};

export default SalaryBenchmarkWidget;
