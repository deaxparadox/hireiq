"use client";

import React, { useState, useEffect } from 'react';
import Link from 'next/link';
import Image from 'next/image';
import { useRouter } from 'next/navigation';
import { debugLog, debugError } from '@/lib/debugLog';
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
    recent_actions: any[];
  };
  system: {
    debug_mode: boolean;
    database_configured: boolean;
  };
}

export default function AdminDashboard() {
  const router = useRouter();
  const { session, user, loading: authLoading } = useAuth();
  const [analytics, setAnalytics] = useState<Analytics | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [userRole, setUserRole] = useState<string>('user');
  const [authChecked, setAuthChecked] = useState(false);

  // Fetch user role to verify admin access - wait for auth to finish loading
  useEffect(() => {
    const fetchRole = async () => {
      // Wait for auth to finish loading
      if (authLoading) {
        return;
      }

      // If no session after auth loaded, redirect
      if (!session?.access_token) {
        debugLog('Admin: No session, redirecting to home');
        router.push('/');
        return;
      }

      try {
        debugLog('Admin: Fetching user role...');
        const data: any = await apiClient('/user/role', {
          headers: { Authorization: `Bearer ${session.access_token}` },
        });
          debugLog('Admin: Role fetched');
          if (data.role !== 'admin') {
            debugLog('Admin: User is not admin, redirecting');
            router.push('/');
            return;
          }
          setUserRole(data.role);
          setAuthChecked(true);
      } catch (err) {
        debugError('Failed to fetch role:', err);
        router.push('/');
      }
    };

    fetchRole();
  }, [session, router, authLoading]);

  // Fetch analytics data
  const fetchAnalytics = async () => {
    if (!session?.access_token) return;

    setLoading(true);
    setError(null);

    try {
      const data: any = await apiClient('/admin/analytics', {
        headers: { Authorization: `Bearer ${session.access_token}` },
      });
      setAnalytics(data.analytics);
    } catch (err) {
      setError('Failed to connect to server');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (authChecked && userRole === 'admin' && session?.access_token) {
      fetchAnalytics();
    }
  }, [authChecked, userRole, session]);
  
  // Time-of-day greeting
  const getGreeting = (): string => {
    const hour = new Date().getHours();
    if (hour < 12) return 'Good morning';
    if (hour < 18) return 'Good afternoon';
    return 'Good evening';
  };

  // Show loading while auth is being checked
  if (authLoading || !authChecked) {
    return (
      <div className="min-h-screen bg-gray-50 flex items-center justify-center">
        <div className="flex flex-col items-center gap-6 text-center">
          <LoadingSpinner text="Connecting to Command Center..." size="xl" className="[&_p]:text-gray-500 [&_svg]:text-[var(--color-accent)]" />
        </div>
      </div>
    );
  }

  if (userRole !== 'admin') {
    return (
      <div className="min-h-screen bg-gray-50 flex items-center justify-center">
        <div className="flex flex-col items-center gap-4 text-center max-w-md p-8 border border-gray-200 rounded-2xl bg-white shadow-sm">
          <Shield className="w-8 h-8 text-red-500" strokeWidth={1.5} />
          <h2 className="text-lg font-semibold tracking-wide text-gray-900">Clearance Required</h2>
          <p className="text-sm text-gray-500">Access denied. Your credentials do not possess the required clearance level for this sector.</p>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-gray-50 text-gray-900 font-sans selection:bg-[var(--color-accent)]/20">
      <div className="relative z-10 flex flex-col min-h-screen">
        {/* Header */}
        <header className="sticky top-0 bg-white border-b border-gray-200 z-50">
          <div className="max-w-full mx-auto px-6 h-16 py-4 flex items-center justify-between">
            <div className="flex items-center gap-3">
              <Link href="/" className="flex items-center">
                <Image
                  src="/Tlogo1.png"
                  alt="Trajectry Logo"
                  width={28}
                  height={28}
                  className="w-10 h-10 object-contain hover:opacity-90 transition-opacity"
                  priority
                />
              </Link>
              <div className="h-4 w-px bg-gray-300" />
              <h1 className="section-header-title">Admin Dashboard</h1>
            </div>
            
            <div className="flex items-center gap-3">
              <button
                onClick={fetchAnalytics}
                disabled={loading}
                className="flex items-center justify-center h-8 gap-2 px-3 text-xs font-medium text-gray-600 hover:text-gray-900 bg-gray-100 hover:bg-gray-200 border border-gray-200 rounded-xl transition-all active:scale-95 cursor-pointer"
              >
                <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} strokeWidth={2} />
                {loading ? 'Syncing...' : 'Sync Data'}
              </button>

              <Link
                href="/app"
                className="flex items-center justify-center h-8 gap-2 px-[18px] py-[9px] text-[14px] font-medium text-white bg-[var(--color-accent)] hover:opacity-90 border border-transparent rounded-xl shadow-sm transition-all active:scale-95 cursor-pointer"
              >
                <span>Exit Admin</span>
                <ArrowRight className="w-3.5 h-3.5" strokeWidth={2.5} />
              </Link>
            </div>
          </div>
        </header>

        <main className="flex-1 max-w-7xl w-full mx-auto px-6 py-10">
          {/* Error Banner */}
          {error && (
            <div className="mb-8 p-4 bg-red-50 border border-red-200 rounded-xl flex items-center gap-3 shadow-sm">
              <AlertTriangle className="w-5 h-5 text-red-600" />
              <span className="text-red-800 text-sm">{error}</span>
            </div>
          )}
          {/* Top Level Metrics */}
          <div className="mb-12">
            <h3 className="text-[12px] font-figtree font-semibold tracking-[0.12em] uppercase text-[var(--color-text-primary)]">
              Platform Metrics
            </h3>
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
              {/* Card 1 */}
              <div className="group relative bg-white border border-gray-200 rounded-2xl p-5 overflow-hidden hover:border-gray-300 hover:shadow-md transition-all cursor-pointer">
                <div className="absolute top-0 right-0 w-32 h-32 bg-gray-50 rounded-full -mr-10 -mt-10 group-hover:bg-[var(--color-accent)]/10 transition-colors" />
                <div className="relative z-10 flex justify-between items-start mb-4">
                  <span className="text-[11px] font-figtree font-semibold uppercase tracking-wider text-gray-500">Total Pipeline Users</span>
                  <Users className="w-4 h-4 text-gray-400 group-hover:text-[var(--color-accent)] transition-colors" />
                </div>
                <div className="relative z-10 text-3xl font-semibold tracking-tight text-gray-900 mb-2">
                  {loading ? '--' : analytics?.users.total || 0}
                </div>
                <div className="relative z-10 text-xs text-gray-500 flex items-center gap-1.5">
                  <span className="inline-block w-1.5 h-1.5 rounded-full bg-gray-400" />
                  {analytics?.users.admins || 0} admins, {analytics?.users.regular_users || 0} members
                </div>
              </div>

              {/* Card 2 */}
              <div className="group relative bg-white border border-gray-200 rounded-2xl p-5 overflow-hidden hover:border-gray-300 hover:shadow-md transition-all cursor-pointer">
                <div className="absolute top-0 right-0 w-32 h-32 bg-gray-50 rounded-full -mr-10 -mt-10 group-hover:bg-green-100 transition-colors" />
                <div className="relative z-10 flex justify-between items-start mb-4">
                  <span className="text-[11px] font-figtree font-semibold uppercase tracking-wider text-gray-500">Weekly Active</span>
                  <CheckCircle2 className="w-4 h-4 text-gray-400 group-hover:text-green-600 transition-colors" />
                </div>
                <div className="relative z-10 text-3xl font-semibold tracking-tight text-gray-900 mb-2">
                   {loading ? '--' : analytics?.users.active_last_7_days || 0}
                </div>
                <div className="relative z-10 text-xs text-gray-500 flex items-center gap-1.5">
                   <span className="inline-block w-1.5 h-1.5 rounded-full bg-green-500/50" />
                   Active in last 7 days
                </div>
              </div>

              {/* Card 3 */}
              <div className="group relative bg-white border border-gray-200 rounded-2xl p-5 overflow-hidden hover:border-gray-300 hover:shadow-md transition-all cursor-pointer">
                <div className="absolute top-0 right-0 w-32 h-32 bg-gray-50 rounded-full -mr-10 -mt-10 group-hover:bg-blue-100 transition-colors" />
                <div className="relative z-10 flex justify-between items-start mb-4">
                  <span className="text-[11px] font-figtree font-semibold uppercase tracking-wider text-gray-500">New Sign-ups</span>
                  <UserPlus className="w-4 h-4 text-gray-400 group-hover:text-blue-600 transition-colors" />
                </div>
                <div className="relative z-10 text-3xl font-semibold tracking-tight text-gray-900 mb-2">
                   {loading ? '--' : analytics?.users.new_last_7_days || 0}
                </div>
                <div className="relative z-10 text-xs text-gray-500 flex items-center gap-1.5">
                  <span className="inline-block w-1.5 h-1.5 rounded-full bg-blue-500/50" />
                  Growth this week
                </div>
              </div>

              {/* Card 4 */}
              <div className="group relative bg-white border border-gray-200 rounded-2xl p-5 overflow-hidden hover:border-gray-300 hover:shadow-md transition-all cursor-pointer">
                <div className="absolute top-0 right-0 w-32 h-32 bg-gray-50 rounded-full -mr-10 -mt-10 group-hover:bg-amber-100 transition-colors" />
                <div className="relative z-10 flex justify-between items-start mb-4">
                  <span className="text-[11px] font-figtree font-semibold uppercase tracking-wider text-gray-500">Access Logs</span>
                  <ScrollText className="w-4 h-4 text-gray-400 group-hover:text-amber-600 transition-colors" />
                </div>
                <div className="relative z-10 text-3xl font-semibold tracking-tight text-gray-900 mb-2">
                   {loading ? '--' : analytics?.audit_logs.total_events || 0}
                </div>
                <div className="relative z-10 text-xs text-gray-500 flex items-center gap-1.5">
                  <span className="inline-block w-1.5 h-1.5 rounded-full bg-amber-500/50" />
                  Total recorded actions
                </div>
              </div>
            </div>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-3 gap-8 mb-12">
            {/* Quick Links (2 columns) */}
            <div className="lg:col-span-2">
              <div className="flex items-center justify-between mb-8">
                <h3 className="text-[12px] font-figtree font-semibold tracking-[0.12em] uppercase text-[var(--color-text-primary)]">
                  Control Modules
                </h3>
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                <Link
                  href="/admin/users"
                  className="group flex flex-col p-6 bg-white border border-gray-200 rounded-2xl hover:border-[var(--color-accent)]/30 hover:shadow-md transition-all focus:outline-none focus:ring-2 focus:ring-[var(--color-accent)]/50 cursor-pointer"
                >
                  <div className="mb-2 w-10 h-10 rounded-full bg-gray-50 border border-gray-200 flex items-center justify-center group-hover:bg-[var(--color-accent)]/10 group-hover:border-[var(--color-accent)]/20 transition-colors group-hover:scale-110 duration-300">
                    <Users className="w-5 h-5 text-gray-400 group-hover:text-[var(--color-accent)]" strokeWidth={1.5} />
                  </div>
                  <h3 className="text-base font-figtree font-semibold text-gray-900 mb-1">User Directory</h3>
                  <p className="text-sm text-gray-500 line-clamp-2">Manage accounts, assign roles, and handle user support requests.</p>
                </Link>

                <Link
                  href="/admin/audit-logs"
                  className="group flex flex-col p-6 bg-white border border-gray-200 rounded-2xl hover:border-[var(--color-accent)]/30 hover:shadow-md transition-all focus:outline-none focus:ring-2 focus:ring-[var(--color-accent)]/50 cursor-pointer"
                >
                  <div className="mb-2 w-10 h-10 rounded-full bg-gray-50 border border-gray-200 flex items-center justify-center group-hover:bg-amber-50 group-hover:border-amber-200 transition-colors group-hover:scale-110 duration-300">
                    <ScrollText className="w-5 h-5 text-gray-400 group-hover:text-amber-600" strokeWidth={1.5} />
                  </div>
                  <h3 className="text-base font-figtree font-semibold text-gray-900 mb-1">Security Ledger</h3>
                  <p className="text-sm text-gray-500 line-clamp-2">Review comprehensive audit trails of all administrative actions.</p>
                </Link>

                <div className="group flex flex-col p-6 bg-gray-50 border border-gray-200 rounded-2xl opacity-60 cursor-not-allowed">
                  <div className="mb-2 w-10 h-10 rounded-full bg-white border border-gray-200 flex items-center justify-center">
                    <BarChart3 className="w-5 h-5 text-gray-400" strokeWidth={1.5} />
                  </div>
                  <h3 className="text-base font-figtree font-semibold text-gray-500 mb-1">Deep Analytics</h3>
                  <p className="text-sm text-gray-400 line-clamp-2">Advanced reporting and forecasting. (Module inactive)</p>
                </div>
              </div>
            </div>

            {/* System Status (1 column) */}
            <div className="lg:col-span-1">
               <div className="flex items-center justify-between mb-8">
                 <h3 className="text-[12px] font-figtree font-semibold tracking-[0.12em] uppercase text-[var(--color-text-primary)]">
                   Infrastructure
                 </h3>
               </div>
               <div className="bg-white border border-gray-200 shadow-sm rounded-2xl px-6 py-3 h-[calc(100%-4rem)] flex flex-col justify-center gap-6">
                 <div className="flex items-center justify-between">
                    <div className="flex items-center gap-3">
                      <div className={`flex items-center justify-center w-8 h-8 rounded-full ${analytics?.system.database_configured ? 'bg-green-100 text-green-600' : 'bg-red-100 text-red-600'}`}>
                         <CheckCircle2 className="w-4 h-4" />
                      </div>
                      <div>
                        <div className="text-sm font-medium text-gray-900">Database Link</div>
                        <div className="text-xs text-gray-500">{analytics?.system.database_configured ? 'Operational' : 'Disconnected'}</div>
                      </div>
                    </div>
                    {analytics?.system.database_configured ? (
                       <span className="px-2 py-1 rounded-md bg-green-50 text-green-700 border border-green-200 text-[10px] font-bold uppercase tracking-wider">Online</span>
                    ) : (
                       <span className="px-2 py-1 rounded-md bg-red-50 text-red-700 border border-red-200 text-[10px] font-bold uppercase tracking-wider">Fault</span>
                    )}
                 </div>

                 <div className="w-full h-px bg-gray-100" />

                 <div className="flex items-center justify-between">
                    <div className="flex items-center gap-3">
                      <div className={`flex items-center justify-center w-8 h-8 rounded-full ${analytics?.system.debug_mode ? 'bg-amber-100 text-amber-600' : 'bg-blue-100 text-blue-600'}`}>
                         <Shield className="w-4 h-4" />
                      </div>
                      <div>
                         <div className="text-sm font-medium text-gray-900">Environment</div>
                         <div className="text-xs text-gray-500">{analytics?.system.debug_mode ? 'Debug Mode' : 'Production'}</div>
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
              <div className="flex items-center justify-between mb-8">
                <h3 className="text-[12px] font-figtree tracking-[0.12em] uppercase text-[var(--color-text-primary)]">
                  Live Event Stream
                </h3>
              </div>
              <div className="bg-white border border-gray-200 rounded-2xl overflow-hidden shadow-sm">
                <div className="overflow-x-auto">
                  <table className="w-full text-left border-collapse">
                    <thead>
                      <tr className="bg-gray-50/50 border-b border-gray-100 text-[11px] text-gray-500 uppercase tracking-widest">
                        <th className="px-6 py-4 font-semibold w-12 text-center"></th>
                        <th className="px-2 py-4 font-semibold">Event Activity</th>
                        <th className="px-6 py-4 font-semibold">Actor</th>
                        <th className="px-6 py-4 font-semibold text-right">Timestamp</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-gray-100">
                      {analytics.audit_logs.recent_actions.slice(0, 5).map((action: any, index: number) => (
                        <tr key={index} className="hover:bg-gray-50/80 transition-colors group cursor-pointer">
                          <td className="px-4 sm:px-6 py-3 whitespace-nowrap w-12 text-center">
                            <div className="inline-flex w-8 h-8 rounded-full bg-gray-50 border border-gray-200 items-center justify-center group-hover:bg-white group-hover:border-gray-300 transition-colors shadow-sm">
                              <Clock className="w-3.5 h-3.5 text-gray-400 group-hover:text-[var(--color-accent)] transition-colors" />
                            </div>
                          </td>
                          <td className="px-2 py-3 whitespace-nowrap">
                            <div className="flex items-center gap-3">
                              <span className="text-[13px] font-semibold text-gray-900 tracking-tight">
                                {action.action}
                              </span>
                              <span className="px-2 py-0.5 rounded-md text-[9px] uppercase font-bold bg-blue-50 text-blue-600 tracking-wider border border-blue-100/50">
                                {action.target?.type || 'SYSTEM'}
                              </span>
                            </div>
                          </td>
                          <td className="px-6 py-3 whitespace-nowrap">
                            <div className="flex items-center gap-2">
                              <div className="w-5 h-5 rounded-full bg-gray-100 border border-gray-200 flex items-center justify-center text-[10px] font-bold text-gray-500 uppercase">
                                {action.actor?.email?.charAt(0) || 'S'}
                              </div>
                              <span className="text-[13px] text-gray-600 font-medium">
                                {action.actor?.email || 'System User'}
                              </span>
                            </div>
                          </td>
                          <td className="px-6 py-3 whitespace-nowrap text-right">
                            <div className="flex flex-col items-end">
                              <span className="text-[12px] font-medium text-gray-700">
                                {new Date(action.timestamp).toLocaleDateString([], { month: 'short', day: 'numeric', year: 'numeric' })}
                              </span>
                              <span className="text-[11px] font-mono text-gray-400 mt-0.5 tracking-tight group-hover:text-gray-500 transition-colors">
                                {new Date(action.timestamp).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' })}
                              </span>
                            </div>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                <div className="bg-gray-50/50 p-3 text-center border-t border-gray-100 hover:bg-gray-50 transition-colors cursor-pointer">
                   <Link href="/admin/audit-logs" className="block text-[14px] text-[var(--color-accent)] hover:text-[var(--color-accent)]/80 transition-colors font-medium">
                      View Full History &rarr;
                   </Link>
                </div>
              </div>
            </div>
          )}
        </main>
      </div>
    </div>
  );
}
