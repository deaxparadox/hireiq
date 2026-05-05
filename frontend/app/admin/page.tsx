"use client";

import React, { useState, useEffect } from 'react';
import Link from 'next/link';
import { useApiQuery } from '@/hooks/useApiQuery';
import {
  Users,
  ScrollText,
  BarChart3,
  AlertTriangle,
  CheckCircle2,
  Clock,
  UserPlus,
  RefreshCw,
  ArrowUpRight,
} from 'lucide-react';
import { useAuth } from '../../hooks/useAuth';

interface AuditAction {
  action: string;
  actor?: { email?: string };
  target?: { type?: string };
  timestamp: string;
  details?: string;
  [key: string]: unknown;
}

interface Analytics {
  users: {
    total: number;
    admins: number;
    regular_users: number;
    active_last_7_days: number;
    new_last_7_days: number;
  };
  audit_logs: {
    total_events: number;
    recent_actions: AuditAction[];
  };
  system: {
    debug_mode: boolean;
    database_configured: boolean;
  };
}

function EmptyValue({ loading, value }: { loading: boolean; value: number | undefined }) {
  return <>{loading ? '--' : value || 0}</>;
}

export default function AdminDashboard() {
  const { session, loading: authLoading } = useAuth();
  const [analytics, setAnalytics] = useState<Analytics | null>(null);
  const [error, setError] = useState<string | null>(null);
  const {
    data: analyticsResponse,
    error: analyticsError,
    isLoading,
    isValidating,
    mutate,
  } = useApiQuery<{ analytics: Analytics }>(
    !authLoading && session?.access_token ? '/admin/analytics' : null,
  );
  const loading = isLoading || isValidating;

  // CA (admin-role-dedup): admin gating is already enforced by
  // `app/admin/layout.tsx`, which fetches /user/role and redirects
  // non-admins BEFORE this page renders. Previously this page re-fetched
  // /user/role and re-checked the role, duplicating the layout's work.

  // Fetch analytics data
  const fetchAnalytics = async () => {
    if (!session?.access_token) return;
    setError(null);

    try {
      const data = await mutate();
      if (data) {
        setAnalytics(data.analytics);
      }
    } catch (err) {
      setError('Failed to connect to server');
    }
  };

  useEffect(() => {
    if (analyticsResponse) {
      setAnalytics(analyticsResponse.analytics);
    }
  }, [analyticsResponse]);

  useEffect(() => {
    if (analyticsError) {
      setError('Failed to connect to server');
    }
  }, [analyticsError]);
  
  const recentActions = analytics?.audit_logs.recent_actions?.slice(0, 5) || [];

  return (
    <div className="flex-1 bg-[linear-gradient(180deg,hsl(var(--muted))_0%,hsl(var(--card))_320px)]">
      <main className="mx-auto w-full max-w-full px-6 py-8 lg:px-10">
        <section className="mb-8 rounded-sm border border-border bg-card p-6 shadow-sm md:p-8">
          <p className="text-[12px] font-bold uppercase tracking-[0.16em] text-primary">
            Admin Console
          </p>
          <div className="mt-4 flex flex-col gap-5 lg:flex-row lg:items-end lg:justify-between">
            <div>
              <h1 className="text-[34px] font-semibold leading-tight tracking-tight text-foreground md:text-[44px]">
                Platform overview
              </h1>
              <p className="mt-3 max-w-2xl text-[15px] leading-7 text-muted-foreground">
                Monitor users, infrastructure, and recent admin activity.
              </p>
            </div>
            <div className="flex flex-wrap gap-3">
              <button
                type="button"
                onClick={() => {
                  void fetchAnalytics();
                }}
                disabled={loading}
                className="inline-flex items-center gap-2 rounded-full bg-primary px-4 py-2 text-[13px] font-semibold text-primary-foreground shadow-sm transition-colors hover:bg-primary/90 disabled:cursor-not-allowed disabled:opacity-70"
              >
                <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
                Refresh
              </button>
              <Link
                href="/admin/audit-logs"
                className="inline-flex items-center gap-2 rounded-full border border-border bg-card px-4 py-2 text-[13px] font-semibold text-foreground transition-colors hover:bg-muted/70"
              >
                Audit trail
                <ArrowUpRight className="h-4 w-4" />
              </Link>
            </div>
          </div>
        </section>

        {error && (
          <div className="mb-8 flex items-center gap-3 rounded-sm border border-red-200 bg-red-50 p-4 shadow-sm">
            <AlertTriangle className="h-5 w-5 text-red-600" />
            <span className="text-sm text-red-800">{error}</span>
          </div>
        )}

        <section className="mb-8 grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-4">
          <div className="rounded-sm border border-border bg-card p-5 shadow-sm">
            <div className="flex items-start justify-between gap-4">
              <p className="text-[11px] font-bold uppercase tracking-[0.14em] text-muted-foreground">Total users</p>
              <Users className="h-4 w-4 text-primary" />
            </div>
            <p className="mt-5 text-4xl font-semibold tracking-tight text-foreground">
              <EmptyValue loading={loading} value={analytics?.users.total} />
            </p>
            <p className="mt-2 text-xs text-muted-foreground">
              {analytics?.users.admins || 0} admins, {analytics?.users.regular_users || 0} members
            </p>
          </div>
          <div className="rounded-sm border border-border bg-card p-5 shadow-sm">
            <div className="flex items-start justify-between gap-4">
              <p className="text-[11px] font-bold uppercase tracking-[0.14em] text-muted-foreground">Weekly active</p>
              <CheckCircle2 className="h-4 w-4 text-primary" />
            </div>
            <p className="mt-5 text-4xl font-semibold tracking-tight text-foreground">
              <EmptyValue loading={loading} value={analytics?.users.active_last_7_days} />
            </p>
            <p className="mt-2 text-xs text-muted-foreground">Users active in the last 7 days</p>
          </div>
          <div className="rounded-sm border border-border bg-card p-5 shadow-sm">
            <div className="flex items-start justify-between gap-4">
              <p className="text-[11px] font-bold uppercase tracking-[0.14em] text-muted-foreground">New sign-ups</p>
              <UserPlus className="h-4 w-4 text-primary" />
            </div>
            <p className="mt-5 text-4xl font-semibold tracking-tight text-foreground">
              <EmptyValue loading={loading} value={analytics?.users.new_last_7_days} />
            </p>
            <p className="mt-2 text-xs text-muted-foreground">New accounts created this week</p>
          </div>
          <div className="rounded-sm border border-border bg-card p-5 shadow-sm">
            <div className="flex items-start justify-between gap-4">
              <p className="text-[11px] font-bold uppercase tracking-[0.14em] text-muted-foreground">Audit events</p>
              <ScrollText className="h-4 w-4 text-primary" />
            </div>
            <p className="mt-5 text-4xl font-semibold tracking-tight text-foreground">
              <EmptyValue loading={loading} value={analytics?.audit_logs.total_events} />
            </p>
            <p className="mt-2 text-xs text-muted-foreground">Recorded administrative actions</p>
          </div>
        </section>

        <section className="space-y-8">
            <div className="rounded-sm border border-border bg-card p-6 shadow-sm">
              <div className="flex flex-col gap-2 sm:flex-row sm:items-end sm:justify-between">
                <div>
                  <p className="text-[12px] font-bold uppercase tracking-[0.16em] text-muted-foreground">Workspaces</p>
                  <h2 className="mt-2 text-2xl font-semibold tracking-tight text-foreground">Admin modules</h2>
                </div>
              </div>

              <div className="mt-6 grid grid-cols-1 gap-4 md:grid-cols-3">
                <Link href="/admin/users" className="group rounded-sm border border-border bg-muted/30 p-5 transition-all hover:border-primary/30 hover:bg-card hover:shadow-md">
                  <div className="flex h-11 w-11 items-center justify-center rounded-full border border-border bg-card text-muted-foreground transition-colors group-hover:text-primary">
                    <Users className="h-5 w-5" strokeWidth={1.5} />
                  </div>
                  <h3 className="mt-5 text-base font-semibold text-foreground">User Directory</h3>
                  <p className="mt-2 text-sm leading-6 text-muted-foreground">Manage accounts, roles, and support handoffs.</p>
                  <span className="mt-5 inline-flex items-center gap-1 text-[13px] font-semibold text-primary">
                    Open module <ArrowUpRight className="h-3.5 w-3.5" />
                  </span>
                </Link>

                <Link href="/admin/audit-logs" className="group rounded-sm border border-border bg-muted/30 p-5 transition-all hover:border-primary/30 hover:bg-card hover:shadow-md">
                  <div className="flex h-11 w-11 items-center justify-center rounded-full border border-border bg-card text-muted-foreground transition-colors group-hover:text-primary">
                    <ScrollText className="h-5 w-5" strokeWidth={1.5} />
                  </div>
                  <h3 className="mt-5 text-base font-semibold text-foreground">Security Ledger</h3>
                  <p className="mt-2 text-sm leading-6 text-muted-foreground">Review audit trails and sensitive account actions.</p>
                  <span className="mt-5 inline-flex items-center gap-1 text-[13px] font-semibold text-primary">
                    Open ledger <ArrowUpRight className="h-3.5 w-3.5" />
                  </span>
                </Link>

                <div className="rounded-sm border border-dashed border-border bg-muted/40 p-5">
                  <div className="flex h-11 w-11 items-center justify-center rounded-full border border-border bg-card text-muted-foreground">
                    <BarChart3 className="h-5 w-5" strokeWidth={1.5} />
                  </div>
                  <h3 className="mt-5 text-base font-semibold text-muted-foreground">Deep Analytics</h3>
                  <p className="mt-2 text-sm leading-6 text-muted-foreground">Advanced reporting and forecasting is not active yet.</p>
                  <span className="mt-5 inline-flex rounded-full border border-border bg-card px-3 py-1 text-[11px] font-bold uppercase tracking-[0.12em] text-muted-foreground">
                    Planned
                  </span>
                </div>
              </div>
            </div>

            <div className="overflow-hidden rounded-sm border border-border bg-card shadow-sm">
              <div className="flex flex-col gap-3 border-b border-border p-6 sm:flex-row sm:items-center sm:justify-between">
                <div>
                  <p className="text-[12px] font-bold uppercase tracking-[0.16em] text-muted-foreground">Recent Activity</p>
                  <h2 className="mt-2 text-2xl font-semibold tracking-tight text-foreground">Live event stream</h2>
                </div>
                <Link href="/admin/audit-logs" className="inline-flex items-center gap-2 text-sm font-semibold text-primary hover:text-primary/80">
                  View full history
                  <ArrowUpRight className="h-4 w-4" />
                </Link>
              </div>

              {recentActions.length > 0 ? (
                <div className="overflow-x-auto">
                  <table className="w-full border-collapse text-left">
                    <thead>
                      <tr className="border-b border-border bg-muted/35 text-[11px] uppercase tracking-widest text-muted-foreground">
                        <th className="px-6 py-4 font-semibold">Event</th>
                        <th className="px-6 py-4 font-semibold">Actor</th>
                        <th className="px-6 py-4 text-right font-semibold">Timestamp</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-border">
                      {recentActions.map((action: AuditAction, index: number) => (
                        <tr key={index} className="transition-colors hover:bg-muted/35">
                          <td className="whitespace-nowrap px-6 py-4">
                            <div className="flex items-center gap-3">
                              <div className="flex h-8 w-8 items-center justify-center rounded-full border border-border bg-muted/60">
                                <Clock className="h-3.5 w-3.5 text-muted-foreground" />
                              </div>
                              <div>
                                <p className="text-[13px] font-semibold tracking-tight text-foreground">{action.action}</p>
                                <p className="mt-1 text-[11px] font-bold uppercase tracking-[0.12em] text-primary">{action.target?.type || 'System'}</p>
                              </div>
                            </div>
                          </td>
                          <td className="whitespace-nowrap px-6 py-4">
                            <div className="flex items-center gap-2">
                              <div className="flex h-6 w-6 items-center justify-center rounded-full border border-border bg-muted text-[10px] font-bold uppercase text-muted-foreground">
                                {action.actor?.email?.charAt(0) || 'S'}
                              </div>
                              <span className="text-[13px] font-medium text-secondary-foreground">
                                {action.actor?.email || 'System User'}
                              </span>
                            </div>
                          </td>
                          <td className="whitespace-nowrap px-6 py-4 text-right">
                            <p className="text-[12px] font-medium text-secondary-foreground">
                              {new Date(action.timestamp).toLocaleDateString([], { month: 'short', day: 'numeric', year: 'numeric' })}
                            </p>
                            <p className="mt-1 font-mono text-[11px] tracking-tight text-muted-foreground">
                              {new Date(action.timestamp).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' })}
                            </p>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : (
                <div className="p-8 text-sm text-muted-foreground">
                  No recent audit activity to display.
                </div>
              )}
            </div>
        </section>
      </main>
    </div>
  );
  }
