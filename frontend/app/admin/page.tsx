"use client";

import React, { useState, useEffect } from 'react';
import Link from 'next/link';
import Image from 'next/image';
import { apiClient } from '@/lib/apiClient';
import {
  Users,
  ScrollText,
  BarChart3,
  Shield,
  ArrowLeft,
  ArrowRight,
  RefreshCw,
  AlertTriangle,
  CheckCircle2,
  Clock,
  UserPlus
} from 'lucide-react';
import { useAuth } from '../../hooks/useAuth';
import LoadingSpinner from '@/components/ui/LoadingSpinner';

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

export default function AdminDashboard() {
  const { session, user, loading: authLoading } = useAuth();
  const [analytics, setAnalytics] = useState<Analytics | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // CA (admin-role-dedup): admin gating is already enforced by
  // `app/admin/layout.tsx`, which fetches /user/role and redirects
  // non-admins BEFORE this page renders. Previously this page re-fetched
  // /user/role and re-checked the role, duplicating the layout's work.

  // Fetch analytics data
  const fetchAnalytics = async () => {
    if (!session?.access_token) return;

    setLoading(true);
    setError(null);

    try {
      const data = await apiClient<{ analytics: Analytics }>('/admin/analytics');
      setAnalytics(data.analytics);
    } catch (err) {
      setError('Failed to connect to server');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (!authLoading && session?.access_token) {
      fetchAnalytics();
    }
  }, [authLoading, session]);
  
  // Time-of-day greeting
  const getGreeting = (): string => {
    const hour = new Date().getHours();
    if (hour < 12) return 'Good morning';
    if (hour < 18) return 'Good afternoon';
    return 'Good evening';
  };

  return (
    <div className="flex-1">
      <main className="max-w-7xl w-full mx-auto px-6 py-10">
          {/* Error Banner */}
          {error && (
            <div className="mb-8 p-4 bg-red-50 border border-red-200 rounded-xl flex items-center gap-3 shadow-sm">
              <AlertTriangle className="w-5 h-5 text-red-600" />
              <span className="text-red-800 text-sm">{error}</span>
            </div>
          )}
          {/* Top Level Metrics */}
          <div className="mb-10">
            <h3 className="text-[12px] font-figtree font-semibold tracking-[0.12em] uppercase text-foreground mb-4">
              Platform Metrics
            </h3>
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
              {/* Card 1 */}
              <div className="group relative bg-card border border-border rounded-2xl p-5 overflow-hidden hover:border-border hover:shadow-md transition-all cursor-pointer">
                <div className="absolute top-0 right-0 w-32 h-32 bg-muted rounded-full -mr-10 -mt-10 group-hover:bg-primary/10 transition-colors" />
                <div className="relative z-10 flex justify-between items-start mb-4">
                  <span className="text-[11px] font-figtree font-semibold uppercase tracking-wider text-muted-foreground">Total Pipeline Users</span>
                  <Users className="w-4 h-4 text-muted-foreground group-hover:text-primary transition-colors" />
                </div>
                <div className="relative z-10 text-3xl font-semibold tracking-tight text-foreground mb-2">
                  {loading ? '--' : analytics?.users.total || 0}
                </div>
                <div className="relative z-10 text-xs text-muted-foreground flex items-center gap-1.5">
                  <span className="inline-block w-1.5 h-1.5 rounded-full bg-muted-foreground" />
                  {analytics?.users.admins || 0} admins, {analytics?.users.regular_users || 0} members
                </div>
              </div>

              {/* Card 2 */}
              <div className="group relative bg-card border border-border rounded-2xl p-5 overflow-hidden hover:border-border hover:shadow-md transition-all cursor-pointer">
                <div className="absolute top-0 right-0 w-32 h-32 bg-muted rounded-full -mr-10 -mt-10 group-hover:bg-green-100 transition-colors" />
                <div className="relative z-10 flex justify-between items-start mb-4">
                  <span className="text-[11px] font-figtree font-semibold uppercase tracking-wider text-muted-foreground">Weekly Active</span>
                  <CheckCircle2 className="w-4 h-4 text-muted-foreground group-hover:text-green-600 transition-colors" />
                </div>
                <div className="relative z-10 text-3xl font-semibold tracking-tight text-foreground mb-2">
                   {loading ? '--' : analytics?.users.active_last_7_days || 0}
                </div>
                <div className="relative z-10 text-xs text-muted-foreground flex items-center gap-1.5">
                   <span className="inline-block w-1.5 h-1.5 rounded-full bg-green-500/50" />
                   Active in last 7 days
                </div>
              </div>

              {/* Card 3 */}
              <div className="group relative bg-card border border-border rounded-2xl p-5 overflow-hidden hover:border-border hover:shadow-md transition-all cursor-pointer">
                <div className="absolute top-0 right-0 w-32 h-32 bg-muted rounded-full -mr-10 -mt-10 group-hover:bg-blue-100 transition-colors" />
                <div className="relative z-10 flex justify-between items-start mb-4">
                  <span className="text-[11px] font-figtree font-semibold uppercase tracking-wider text-muted-foreground">New Sign-ups</span>
                  <UserPlus className="w-4 h-4 text-muted-foreground group-hover:text-blue-600 transition-colors" />
                </div>
                <div className="relative z-10 text-3xl font-semibold tracking-tight text-foreground mb-2">
                   {loading ? '--' : analytics?.users.new_last_7_days || 0}
                </div>
                <div className="relative z-10 text-xs text-muted-foreground flex items-center gap-1.5">
                  <span className="inline-block w-1.5 h-1.5 rounded-full bg-blue-500/50" />
                  Growth this week
                </div>
              </div>

              {/* Card 4 */}
              <div className="group relative bg-card border border-border rounded-2xl p-5 overflow-hidden hover:border-border hover:shadow-md transition-all cursor-pointer">
                <div className="absolute top-0 right-0 w-32 h-32 bg-muted rounded-full -mr-10 -mt-10 group-hover:bg-amber-100 transition-colors" />
                <div className="relative z-10 flex justify-between items-start mb-4">
                  <span className="text-[11px] font-figtree font-semibold uppercase tracking-wider text-muted-foreground">Access Logs</span>
                  <ScrollText className="w-4 h-4 text-muted-foreground group-hover:text-amber-600 transition-colors" />
                </div>
                <div className="relative z-10 text-3xl font-semibold tracking-tight text-foreground mb-2">
                   {loading ? '--' : analytics?.audit_logs.total_events || 0}
                </div>
                <div className="relative z-10 text-xs text-muted-foreground flex items-center gap-1.5">
                  <span className="inline-block w-1.5 h-1.5 rounded-full bg-amber-500/50" />
                  Total recorded actions
                </div>
              </div>
            </div>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-3 gap-8 mb-10">
            {/* Quick Links (2 columns) */}
            <div className="lg:col-span-2">
              <div className="flex items-center justify-between mb-4">
                <h3 className="text-[12px] font-figtree font-semibold tracking-[0.12em] uppercase text-foreground">
                  Control Modules
                </h3>
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                <Link
                  href="/admin/users"
                  className="group flex flex-col p-6 bg-card border border-border rounded-2xl hover:border-primary/30 hover:shadow-md transition-all focus:outline-none focus:ring-2 focus:ring-primary/50 cursor-pointer"
                >
                  <div className="mb-2 w-10 h-10 rounded-full bg-muted border border-border flex items-center justify-center group-hover:bg-primary/10 group-hover:border-primary/20 transition-colors group-hover:scale-110 duration-300">
                    <Users className="w-5 h-5 text-muted-foreground group-hover:text-primary" strokeWidth={1.5} />
                  </div>
                  <h3 className="text-base font-figtree font-semibold text-foreground mb-1">User Directory</h3>
                  <p className="text-sm text-muted-foreground line-clamp-2">Manage accounts, assign roles, and handle user support requests.</p>
                </Link>

                <Link
                  href="/admin/audit-logs"
                  className="group flex flex-col p-6 bg-card border border-border rounded-2xl hover:border-primary/30 hover:shadow-md transition-all focus:outline-none focus:ring-2 focus:ring-primary/50 cursor-pointer"
                >
                  <div className="mb-2 w-10 h-10 rounded-full bg-muted border border-border flex items-center justify-center group-hover:bg-amber-50 group-hover:border-amber-200 transition-colors group-hover:scale-110 duration-300">
                    <ScrollText className="w-5 h-5 text-muted-foreground group-hover:text-amber-600" strokeWidth={1.5} />
                  </div>
                  <h3 className="text-base font-figtree font-semibold text-foreground mb-1">Security Ledger</h3>
                  <p className="text-sm text-muted-foreground line-clamp-2">Review comprehensive audit trails of all administrative actions.</p>
                </Link>

                <div className="group flex flex-col p-6 bg-muted border border-border rounded-2xl opacity-60 cursor-not-allowed">
                  <div className="mb-2 w-10 h-10 rounded-full bg-card border border-border flex items-center justify-center">
                    <BarChart3 className="w-5 h-5 text-muted-foreground" strokeWidth={1.5} />
                  </div>
                  <h3 className="text-base font-figtree font-semibold text-muted-foreground mb-1">Deep Analytics</h3>
                  <p className="text-sm text-muted-foreground line-clamp-2">Advanced reporting and forecasting. (Module inactive)</p>
                </div>
              </div>
            </div>

            {/* System Status (1 column) */}
            <div className="lg:col-span-1">
               <div className="flex items-center justify-between mb-4">
                 <h3 className="text-[12px] font-figtree font-semibold tracking-[0.12em] uppercase text-foreground">
                   Infrastructure
                 </h3>
               </div>
               <div className="bg-card border border-border shadow-sm rounded-2xl px-6 py-3 h-[calc(100%-4rem)] flex flex-col justify-center gap-6">
                 <div className="flex items-center justify-between">
                    <div className="flex items-center gap-3">
                      <div className={`flex items-center justify-center w-8 h-8 rounded-full ${analytics?.system.database_configured ? 'bg-green-100 text-green-600' : 'bg-red-100 text-red-600'}`}>
                         <CheckCircle2 className="w-4 h-4" />
                      </div>
                      <div>
                        <div className="text-sm font-medium text-foreground">Database Link</div>
                        <div className="text-xs text-muted-foreground">{analytics?.system.database_configured ? 'Operational' : 'Disconnected'}</div>
                      </div>
                    </div>
                    {analytics?.system.database_configured ? (
                       <span className="px-2 py-1 rounded-md bg-green-50 text-green-700 border border-green-200 text-[10px] font-bold uppercase tracking-wider">Online</span>
                    ) : (
                       <span className="px-2 py-1 rounded-md bg-red-50 text-red-700 border border-red-200 text-[10px] font-bold uppercase tracking-wider">Fault</span>
                    )}
                 </div>

                 <div className="w-full h-px bg-muted" />

                 <div className="flex items-center justify-between">
                    <div className="flex items-center gap-3">
                      <div className={`flex items-center justify-center w-8 h-8 rounded-full ${analytics?.system.debug_mode ? 'bg-amber-100 text-amber-600' : 'bg-blue-100 text-blue-600'}`}>
                         <Shield className="w-4 h-4" />
                      </div>
                      <div>
                         <div className="text-sm font-medium text-foreground">Environment</div>
                         <div className="text-xs text-muted-foreground">{analytics?.system.debug_mode ? 'Debug Mode' : 'Production'}</div>
                      </div>
                    </div>
                    <span className={`px-2 py-1 rounded-md border text-[10px] font-bold uppercase tracking-wider ${analytics?.system.debug_mode ? 'bg-amber-50 text-amber-700 border-amber-200' : 'bg-blue-50 text-blue-700 border-blue-200'}`}>
                      {analytics?.system.debug_mode ? 'Warn' : 'Secure'}
                    </span>
                 </div>
               </div>
            </div>
          </div>

          {/* Recent Activity */}
          {analytics?.audit_logs.recent_actions && analytics.audit_logs.recent_actions.length > 0 && (
            <div>
              <div className="flex items-center justify-between mb-4">
                <h3 className="text-[12px] font-figtree tracking-[0.12em] uppercase text-foreground">
                  Live Event Stream
                </h3>
              </div>
              <div className="bg-card border border-border rounded-2xl overflow-hidden shadow-sm">
                <div className="overflow-x-auto">
                  <table className="w-full text-left border-collapse">
                    <thead>
                      <tr className="bg-muted/50 border-b border-border-light text-[11px] text-muted-foreground uppercase tracking-widest">
                        <th className="px-6 py-4 font-semibold w-12 text-center"></th>
                        <th className="px-2 py-4 font-semibold">Event Activity</th>
                        <th className="px-6 py-4 font-semibold">Actor</th>
                        <th className="px-6 py-4 font-semibold text-right">Timestamp</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-gray-100">
                      {analytics.audit_logs.recent_actions.slice(0, 5).map((action: AuditAction, index: number) => (
                        <tr key={index} className="hover:bg-muted/80 transition-colors group cursor-pointer">
                          <td className="px-4 sm:px-6 py-3 whitespace-nowrap w-12 text-center">
                            <div className="inline-flex w-8 h-8 rounded-full bg-muted border border-border items-center justify-center group-hover:bg-card group-hover:border-border transition-colors shadow-sm">
                              <Clock className="w-3.5 h-3.5 text-muted-foreground group-hover:text-primary transition-colors" />
                            </div>
                          </td>
                          <td className="px-2 py-3 whitespace-nowrap">
                            <div className="flex items-center gap-3">
                              <span className="text-[13px] font-semibold text-foreground tracking-tight">
                                {action.action}
                              </span>
                              <span className="px-2 py-0.5 rounded-md text-[9px] uppercase font-bold bg-blue-50 text-blue-600 tracking-wider border border-blue-100/50">
                                {action.target?.type || 'SYSTEM'}
                              </span>
                            </div>
                          </td>
                          <td className="px-6 py-3 whitespace-nowrap">
                            <div className="flex items-center gap-2">
                              <div className="w-5 h-5 rounded-full bg-muted border border-border flex items-center justify-center text-[10px] font-bold text-muted-foreground uppercase">
                                {action.actor?.email?.charAt(0) || 'S'}
                              </div>
                              <span className="text-[13px] text-secondary-foreground font-medium">
                                {action.actor?.email || 'System User'}
                              </span>
                            </div>
                          </td>
                          <td className="px-6 py-3 whitespace-nowrap text-right">
                            <div className="flex flex-col items-end">
                              <span className="text-[12px] font-medium text-secondary-foreground">
                                {new Date(action.timestamp).toLocaleDateString([], { month: 'short', day: 'numeric', year: 'numeric' })}
                              </span>
                              <span className="text-[11px] font-mono text-muted-foreground mt-0.5 tracking-tight group-hover:text-muted-foreground transition-colors">
                                {new Date(action.timestamp).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' })}
                              </span>
                            </div>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                <div className="bg-muted/50 p-3 text-center border-t border-border-light hover:bg-muted transition-colors cursor-pointer">
                   <Link href="/admin/audit-logs" className="block text-[14px] text-primary hover:text-primary/80 transition-colors font-medium">
                      View Full History &rarr;
                   </Link>
                </div>
              </div>
            </div>
          )}
        </main>
      </div>
    );
  }
