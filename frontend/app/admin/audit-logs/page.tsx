"use client";

import React, { useState, useEffect } from 'react';
import Link from 'next/link';
import Image from 'next/image';
import { useRouter } from 'next/navigation';
import { debugLog, debugError } from '@/lib/debugLog';
import { apiClient } from '@/lib/apiClient';
import {
  ScrollText,
  ArrowLeft,
  ArrowRight,
  RefreshCw,
  Search,
  Filter,
  Clock,
  User,
  Shield,
  AlertTriangle,
  ChevronLeft,
  ChevronRight,
  Globe
} from 'lucide-react';
import { useAuth } from '../../../hooks/useAuth';
import { Suspense } from 'react';
import LoadingSpinner from '@/components/ui/LoadingSpinner';


interface AuditLog {
  id: string;
  timestamp: string;
  action: string;
  actor: {
    id: string;
    email: string;
  };
  target: {
    type: string;
    id: string | null;
  };
  details: Record<string, any>;
  ip_address: string | null;
}

function AuditLogsPage() {
  const router = useRouter();
  const { session, loading: authLoading } = useAuth();
  const [logs, setLogs] = useState<AuditLog[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [userRole, setUserRole] = useState<string>('user');
  const [authChecked, setAuthChecked] = useState(false);
  const [searchTerm, setSearchTerm] = useState('');
  const [actionFilter, setActionFilter] = useState('');
  const [currentPage, setCurrentPage] = useState(0);
  const [totalLogs, setTotalLogs] = useState(0);
  const pageSize = 20;

  // Verify admin access - wait for auth to finish loading
  useEffect(() => {
    const verifyAdmin = async () => {
      if (authLoading) {
        return;
      }

      if (!session?.access_token) {
        debugLog('AuditLogs: No session, redirecting');
        router.push('/');
        return;
      }

      try {
        debugLog('AuditLogs: Verifying admin access...');
        const data: any = await apiClient('/user/role', {
          headers: { Authorization: `Bearer ${session.access_token}` },
        });
          if (data.role !== 'admin') {
            router.push('/');
            return;
          }
          setUserRole(data.role);
          setAuthChecked(true);
      } catch (err) {
        debugError('AuditLogs: Error verifying admin:', err);
        router.push('/');
      }
    };

    verifyAdmin();
  }, [session, router, authLoading]);

  // Fetch audit logs
  const fetchLogs = async () => {
    if (!session?.access_token) return;

    setLoading(true);
    setError(null);

    try {
      const params = new URLSearchParams({
        limit: pageSize.toString(),
        offset: (currentPage * pageSize).toString()
      });

      if (actionFilter) {
        params.append('action_filter', actionFilter);
      }

      if (searchTerm) {
        params.append('actor_filter', searchTerm);
      }

      const data: any = await apiClient(`/admin/audit-logs?${params}`, {
        headers: { Authorization: `Bearer ${session.access_token}` },
      });
      // TD1-7: List endpoints return {data, count}.
      setLogs(data.data || []);
      setTotalLogs(data.count || 0);
    } catch (err) {
      setError('Failed to connect to server');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (authChecked && userRole === 'admin' && session?.access_token) {
      fetchLogs();
    }
  }, [authChecked, userRole, session, currentPage, actionFilter, searchTerm]);

  const totalPages = Math.ceil(totalLogs / pageSize);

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
          <div className="max-w-7xl mx-auto px-6 h-16 flex items-center justify-between">
            <div className="flex items-center gap-3">
              <Link href="/" className="flex items-center">
                <Image
                  src="/Tlogo1.png"
                  alt="Trajectry Logo"
                  width={28}
                  height={28}
                  className="w-7 h-7 object-contain hover:opacity-90 transition-opacity"
                  priority
                />
              </Link>
              <div className="h-4 w-px bg-gray-300" />
              <div className="flex items-center gap-2">
                <ScrollText className="w-4 h-4 text-gray-400" />
                <h1 className="text-[15px] font-semibold tracking-wide text-gray-900">Audit Logs</h1>
              </div>
            </div>
            
            <div className="flex items-center gap-3">
              <button
                onClick={fetchLogs}
                disabled={loading}
                className="flex items-center justify-center h-8 gap-2 px-3 text-xs font-medium text-gray-600 hover:text-gray-900 bg-gray-100 hover:bg-gray-200 border border-gray-200 rounded-lg transition-all active:scale-95 cursor-pointer"
              >
                <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} strokeWidth={2} />
                {loading ? 'Syncing...' : 'Sync Data'}
              </button>

              <Link
                href="/admin"
                className="flex items-center justify-center h-8 gap-2 px-3 text-xs font-medium text-white bg-[var(--color-accent)] hover:opacity-90 border border-transparent rounded-lg shadow-sm transition-all active:scale-95 cursor-pointer"
              >
                <ArrowLeft className="w-3.5 h-3.5" strokeWidth={2.5} />
                <span>Back</span>
              </Link>
            </div>
          </div>
        </header>

        <main className="flex-1 max-w-7xl w-full mx-auto px-6 py-10">
          {/* Error */}
          {error && (
            <div className="mb-8 p-4 bg-red-50 border border-red-200 rounded-xl flex items-center gap-3 shadow-sm">
              <AlertTriangle className="w-5 h-5 text-red-600" />
              <span className="text-red-800 text-sm">{error}</span>
            </div>
          )}

          {/* Filters */}
          <div className="bg-white rounded-2xl border border-gray-200 p-4 mb-8 shadow-sm flex flex-col sm:flex-row gap-4">
            <div className="relative flex-1">
              <Search className="absolute left-3 top-1/2 transform -translate-y-1/2 w-4 h-4 text-gray-400" />
              <input
                type="text"
                placeholder="Search by actor email..."
                value={searchTerm}
                onChange={(e) => {
                  setSearchTerm(e.target.value);
                  setCurrentPage(0);
                }}
                className="w-full pl-9 pr-4 py-2 text-[13px] border border-gray-200 rounded-xl focus:outline-none focus:ring-2 focus:ring-[var(--color-accent)]/20 focus:border-[var(--color-accent)]/30 transition-all"
              />
            </div>
            <div className="relative">
              <Filter className="absolute left-3 top-1/2 transform -translate-y-1/2 w-4 h-4 text-gray-400" />
              <select
                value={actionFilter}
                onChange={(e) => {
                  setActionFilter(e.target.value);
                  setCurrentPage(0);
                }}
                className="pl-9 pr-10 py-2 text-[13px] border border-gray-200 rounded-xl focus:outline-none focus:ring-2 focus:ring-[var(--color-accent)]/20 focus:border-[var(--color-accent)]/30 transition-all appearance-none bg-white cursor-pointer min-w-[160px]"
              >
                <option value="">All Actions</option>
                <option value="SET_USER_ROLE">Role Changes</option>
                <option value="DELETE">Deletions</option>
                <option value="CREATE">Creations</option>
              </select>
            </div>
          </div>

          {/* Empty State */}
          {!loading && logs.length === 0 && (
            <div className="bg-white rounded-2xl border border-gray-200 p-16 text-center shadow-sm">
              <div className="w-16 h-16 bg-gray-50 rounded-full flex items-center justify-center mx-auto mb-4 border border-gray-100">
                <ScrollText className="w-8 h-8 text-gray-300" />
              </div>
              <p className="text-base font-semibold text-gray-900 mb-1">No Audit Logs</p>
              <p className="text-sm text-gray-500 max-w-sm mx-auto">
                {totalLogs === 0
                  ? 'No admin actions have been logged yet. Actions like role changes will appear here.'
                  : 'No logs match your current filters.'}
              </p>
            </div>
          )}

          {/* Logs List */}
          {logs.length > 0 && (
            <div className="bg-white border border-gray-200 rounded-2xl overflow-hidden shadow-sm">
              <div className="overflow-x-auto">
                <table className="w-full text-left border-collapse">
                  <thead>
                    <tr className="bg-gray-50/50 border-b border-gray-100 text-[11px] text-gray-500 uppercase tracking-widest">
                      <th className="px-6 py-4 font-semibold w-12 text-center"></th>
                      <th className="px-2 py-4 font-semibold">Activity</th>
                      <th className="px-6 py-4 font-semibold">Actor</th>
                      <th className="px-6 py-4 font-semibold">Context</th>
                      <th className="px-6 py-4 font-semibold text-right">Timestamp</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-gray-100">
                    {logs.map((log) => (
                      <tr key={log.id} className="hover:bg-gray-50/80 transition-colors group cursor-pointer">
                        <td className="px-4 sm:px-6 py-3 whitespace-nowrap w-12 text-center">
                          <div className={`inline-flex w-8 h-8 rounded-full items-center justify-center transition-colors shadow-sm bg-gray-50 border border-gray-200 group-hover:bg-white group-hover:border-gray-300`}>
                            <Shield className={`w-3.5 h-3.5 ${log.action.includes('DELETE') ? 'text-red-400' : 'text-gray-400'} group-hover:text-[var(--color-accent)] transition-colors`} />
                          </div>
                        </td>
                        <td className="px-2 py-3 whitespace-nowrap">
                          <div className="flex items-center gap-3">
                            <span className="text-[13px] font-semibold text-gray-900 tracking-tight">
                              {log.action}
                            </span>
                            <span className={`px-2 py-0.5 rounded-md text-[9px] uppercase font-bold tracking-wider border ${
                              log.action.includes('DELETE') 
                                ? 'bg-red-50 text-red-600 border-red-100/50' 
                                : log.action.includes('UPDATE') || log.action.includes('SET')
                                ? 'bg-amber-50 text-amber-600 border-amber-100/50'
                                : 'bg-blue-50 text-blue-600 border-blue-100/50'
                            }`}>
                              {log.target.type}
                            </span>
                          </div>
                        </td>
                        <td className="px-6 py-3 whitespace-nowrap">
                          <div className="flex items-center gap-2">
                            <div className="w-5 h-5 rounded-full bg-gray-100 border border-gray-200 flex items-center justify-center text-[10px] font-bold text-gray-500 uppercase">
                              {log.actor.email?.charAt(0) || 'S'}
                            </div>
                            <span className="text-[13px] text-gray-600 font-medium">
                              {log.actor.email}
                            </span>
                          </div>
                        </td>
                        <td className="px-6 py-3 whitespace-nowrap">
                          <div className="flex flex-col">
                            <span className="text-[12px] text-gray-500 font-medium">
                              {log.ip_address || 'Internal System'}
                            </span>
                            {log.target.id && (
                              <span className="text-[10px] text-gray-400 font-mono mt-0.5">
                                ID: {log.target.id.slice(0, 8)}...
                              </span>
                            )}
                          </div>
                        </td>
                        <td className="px-6 py-3 whitespace-nowrap text-right">
                          <div className="flex flex-col items-end">
                            <span className="text-[12px] font-medium text-gray-700">
                              {new Date(log.timestamp).toLocaleDateString([], { month: 'short', day: 'numeric', year: 'numeric' })}
                            </span>
                            <span className="text-[11px] font-mono text-gray-400 mt-0.5 tracking-tight group-hover:text-gray-500 transition-colors">
                              {new Date(log.timestamp).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' })}
                            </span>
                          </div>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

            {/* Pagination */}
            {totalPages > 1 && (
              <div className="px-6 py-4 border-t border-gray-100 flex items-center justify-between bg-gray-50/30">
                <div className="text-[12px] text-gray-500 font-medium">
                  Showing {currentPage * pageSize + 1} - {Math.min((currentPage + 1) * pageSize, totalLogs)} of {totalLogs}
                </div>
                <div className="flex items-center gap-2">
                  <button
                    onClick={() => setCurrentPage(p => Math.max(0, p - 1))}
                    disabled={currentPage === 0}
                    className="p-1.5 text-gray-400 hover:text-gray-900 hover:bg-gray-100 rounded-lg disabled:opacity-30 disabled:cursor-not-allowed transition-all"
                  >
                    <ChevronLeft className="w-4 h-4" />
                  </button>
                  <span className="text-[12px] font-semibold text-gray-900 min-w-[80px] text-center">
                    Page {currentPage + 1} of {totalPages}
                  </span>
                  <button
                    onClick={() => setCurrentPage(p => Math.min(totalPages - 1, p + 1))}
                    disabled={currentPage >= totalPages - 1}
                    className="p-1.5 text-gray-400 hover:text-gray-900 hover:bg-gray-100 rounded-lg disabled:opacity-30 disabled:cursor-not-allowed transition-all"
                  >
                    <ChevronRight className="w-4 h-4" />
                  </button>
                </div>
              </div>
            )}
          </div>
        )}

        {/* Loading State */}
        {loading && (
          <div className="bg-white rounded-2xl border border-gray-200 p-12 text-center shadow-sm">
            <RefreshCw className="w-8 h-8 text-[var(--color-accent)] animate-spin mx-auto mb-3" />
            <div className="text-sm font-medium text-gray-500">Syncing security ledger...</div>
          </div>
        )}
      </main>
      </div>
    </div>
  );
}


export default function AuditLogsPageWrapper() {
  return (
    <Suspense fallback={
      <div className="min-h-screen bg-gray-50 flex items-center justify-center">
        <div className="flex items-center gap-3">
          <RefreshCw className="w-5 h-5 animate-spin text-amber-600" />
          <span className="text-gray-500">Loading...</span>
        </div>
      </div>
    }>
      <AuditLogsPage />
    </Suspense>
  );
}