"use client";

import React, { useState, useEffect } from 'react';
import { apiClient, isApiAbortError } from '@/lib/apiClient';
import {
  ScrollText,
  RefreshCw,
  Search,
  Filter,
  Clock,
  Shield,
  AlertTriangle,
  ChevronLeft,
  ChevronRight,
  ArrowUpRight,
} from 'lucide-react';
import { useAuth } from '../../../hooks/useAuth';
import { Suspense } from 'react';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';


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
  details: Record<string, unknown>;
  ip_address: string | null;
}

function AuditLogsPage() {
  const { session, loading: authLoading } = useAuth();
  const [logs, setLogs] = useState<AuditLog[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [searchTerm, setSearchTerm] = useState('');
  const [actionFilter, setActionFilter] = useState('');
  const [currentPage, setCurrentPage] = useState(0);
  const [totalLogs, setTotalLogs] = useState(0);
  const pageSize = 20;

  // Admin gating is enforced by app/admin/layout.tsx; no page-level
  // role re-check needed.

  // Fetch audit logs
  const fetchLogs = async (signal?: AbortSignal) => {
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

      const data = await apiClient<{ data?: AuditLog[]; count?: number }>(`/admin/audit-logs?${params}`, {
        signal,
      });
      // TD1-7: List endpoints return {data, count}.
      setLogs(data.data || []);
      setTotalLogs(data.count || 0);
    } catch (err) {
      if (isApiAbortError(err)) return;
      setError('Failed to connect to server');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (!authLoading && session?.access_token) {
      const controller = new AbortController();
      void fetchLogs(controller.signal);
      return () => controller.abort();
    }
  }, [authLoading, session, currentPage, actionFilter, searchTerm]);

  const totalPages = Math.ceil(totalLogs / pageSize);

  return (
    <div className="flex-1 bg-[linear-gradient(180deg,hsl(var(--muted))_0%,hsl(var(--card))_300px)]">
      <main className="mx-auto w-full max-w-full px-6 py-8 lg:px-10">
          {/* Error */}
          {error && (
            <div className="mb-8 flex items-center gap-3 rounded-2xl border border-red-200 bg-red-50 p-4 shadow-sm">
              <AlertTriangle className="h-5 w-5 text-red-600" />
              <span className="text-sm text-red-800">{error}</span>
            </div>
          )}

          {/* Filters */}
          <div className="sticky top-4 z-20 mb-8 flex flex-col gap-4 rounded-sm border border-border p-4 shadow-sm backdrop-blur sm:flex-row">
            <div className="relative flex-1">
              <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
              <Input
                type="text"
                placeholder="Search by actor email..."
                value={searchTerm}
                onChange={(e) => {
                  setSearchTerm(e.target.value);
                  setCurrentPage(0);
                }}
                className="h-auto w-full rounded-xl border border-border py-2 pl-9 pr-4 text-[13px] transition-all focus:border-primary/30 focus:outline-none focus:ring-2 focus:ring-primary/20"
              />
            </div>
            <div className="relative min-w-[160px]">
              <Select
                value={actionFilter || undefined}
                onValueChange={(val) => {
                  setActionFilter(val === "all" ? "" : val);
                  setCurrentPage(0);
                }}
              >
                <SelectTrigger className="h-auto cursor-pointer rounded-xl border border-border bg-card py-2 pl-9 pr-10 text-[13px] transition-all focus:border-primary/30 focus:outline-none focus:ring-2 focus:ring-primary/20">
                  <Filter className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
                  <SelectValue placeholder="All Actions" />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="all">All Actions</SelectItem>
                  <SelectItem value="SET_USER_ROLE">Role Changes</SelectItem>
                  <SelectItem value="DELETE">Deletions</SelectItem>
                  <SelectItem value="CREATE">Creations</SelectItem>
                </SelectContent>
              </Select>
            </div>
          </div>

          {/* Empty State */}
          {!loading && logs.length === 0 && (
            <div className="rounded-[24px] border border-border bg-card p-16 text-center shadow-sm">
              <div className="mx-auto mb-4 flex h-16 w-16 items-center justify-center rounded-full border border-border bg-muted">
                <ScrollText className="h-8 w-8 text-muted-foreground" />
              </div>
              <p className="mb-1 text-base font-semibold text-foreground">No audit logs</p>
              <p className="mx-auto max-w-sm text-sm text-muted-foreground">
                {totalLogs === 0
                  ? 'No admin actions have been logged yet. Actions like role changes will appear here.'
                  : 'No logs match your current filters.'}
              </p>
            </div>
          )}

          {/* Logs List */}
          {logs.length > 0 && (
            <div className="overflow-hidden rounded-sm border border-border bg-card shadow-sm">
              <div className="flex flex-col gap-2 border-b border-border p-6 sm:flex-row sm:items-end sm:justify-between">
                <div>
                  <p className="text-[12px] font-bold uppercase tracking-[0.16em] text-muted-foreground">Events</p>
                  <h2 className="mt-2 text-2xl font-semibold tracking-tight text-foreground">Ledger table</h2>
                </div>
                <div className="inline-flex items-center gap-2 text-sm font-semibold text-primary">
                  Verified audit stream
                  <ArrowUpRight className="h-4 w-4" />
                </div>
              </div>
              <div className="overflow-x-auto">
                <table className="w-full border-collapse text-left">
                  <thead>
                    <tr className="border-b border-border bg-muted/35 text-[11px] uppercase tracking-widest text-muted-foreground">
                      <th className="w-12 px-6 py-4 text-center font-semibold"></th>
                      <th className="px-2 py-4 font-semibold">Activity</th>
                      <th className="px-6 py-4 font-semibold">Actor</th>
                      <th className="px-6 py-4 font-semibold">Context</th>
                      <th className="px-6 py-4 font-semibold text-right">Timestamp</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border">
                    {logs.map((log) => (
                      <tr key={log.id} className="group transition-colors hover:bg-muted/35">
                        <td className="w-12 whitespace-nowrap px-4 py-3 text-center sm:px-6">
                          <div className="inline-flex h-8 w-8 items-center justify-center rounded-full border border-border bg-muted shadow-sm transition-colors group-hover:bg-card">
                            <Shield className={`h-3.5 w-3.5 ${log.action.includes('DELETE') ? 'text-red-500' : 'text-muted-foreground'} transition-colors group-hover:text-primary`} />
                          </div>
                        </td>
                        <td className="whitespace-nowrap px-2 py-3">
                          <div className="flex items-center gap-3">
                            <span className="text-[13px] font-semibold tracking-tight text-foreground">
                              {log.action}
                            </span>
                            <span className={`rounded-md border px-2 py-0.5 text-[9px] font-bold uppercase tracking-wider ${
                              log.action.includes('DELETE') 
                                ? 'border-red-100/50 bg-red-50 text-red-600' 
                                : log.action.includes('UPDATE') || log.action.includes('SET')
                                ? 'border-amber-100/50 bg-amber-50 text-amber-600'
                                : 'border-primary/20 bg-primary/10 text-primary'
                            }`}>
                              {log.target.type}
                            </span>
                          </div>
                        </td>
                        <td className="whitespace-nowrap px-6 py-3">
                          <div className="flex items-center gap-2">
                            <div className="flex h-5 w-5 items-center justify-center rounded-full border border-border bg-muted text-[10px] font-bold uppercase text-muted-foreground">
                              {log.actor.email?.charAt(0) || 'S'}
                            </div>
                            <span className="text-[13px] font-medium text-secondary-foreground">
                              {log.actor.email}
                            </span>
                          </div>
                        </td>
                        <td className="whitespace-nowrap px-6 py-3">
                          <div className="flex flex-col">
                            <span className="text-[12px] font-medium text-muted-foreground">
                              {log.ip_address || 'Internal System'}
                            </span>
                            {log.target.id && (
                              <span className="mt-0.5 font-mono text-[10px] text-muted-foreground">
                                ID: {log.target.id.slice(0, 8)}...
                              </span>
                            )}
                          </div>
                        </td>
                        <td className="whitespace-nowrap px-6 py-3 text-right">
                          <div className="flex flex-col items-end">
                            <span className="text-[12px] font-medium text-secondary-foreground">
                              {new Date(log.timestamp).toLocaleDateString([], { month: 'short', day: 'numeric', year: 'numeric' })}
                            </span>
                            <span className="mt-0.5 font-mono text-[11px] tracking-tight text-muted-foreground transition-colors">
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
              <div className="flex items-center justify-between border-t border-border bg-muted/30 px-6 py-4">
                <div className="text-[12px] font-medium text-muted-foreground">
                  Showing {currentPage * pageSize + 1} - {Math.min((currentPage + 1) * pageSize, totalLogs)} of {totalLogs}
                </div>
                <div className="flex items-center gap-2">
                  <Button
                    variant="ghost"
                    size="icon"
                    onClick={() => setCurrentPage(p => Math.max(0, p - 1))}
                    disabled={currentPage === 0}
                    className="h-auto w-auto rounded-lg p-1.5 text-muted-foreground transition-all hover:bg-muted hover:text-foreground disabled:cursor-not-allowed disabled:opacity-30 [&_svg]:size-auto"
                  >
                    <ChevronLeft className="h-4 w-4" />
                  </Button>
                  <span className="min-w-[80px] text-center text-[12px] font-semibold text-foreground">
                    Page {currentPage + 1} of {totalPages}
                  </span>
                  <Button
                    variant="ghost"
                    size="icon"
                    onClick={() => setCurrentPage(p => Math.min(totalPages - 1, p + 1))}
                    disabled={currentPage >= totalPages - 1}
                    className="h-auto w-auto rounded-lg p-1.5 text-muted-foreground transition-all hover:bg-muted hover:text-foreground disabled:cursor-not-allowed disabled:opacity-30 [&_svg]:size-auto"
                  >
                    <ChevronRight className="h-4 w-4" />
                  </Button>
                </div>
              </div>
            )}
          </div>
        )}

        {/* Loading State */}
        {loading && (
          <div className="rounded-[24px] border border-border bg-card p-12 text-center shadow-sm">
            <RefreshCw className="mx-auto mb-3 h-8 w-8 animate-spin text-primary" />
            <div className="text-sm font-medium text-muted-foreground">Syncing security ledger...</div>
          </div>
        )}
      </main>
    </div>
  );
}


export default function AuditLogsPageWrapper() {
  return (
    <Suspense fallback={
      <div className="flex min-h-screen items-center justify-center bg-card">
        <div className="flex items-center gap-3">
          <RefreshCw className="h-5 w-5 animate-spin text-primary" />
          <span className="text-muted-foreground">Loading...</span>
        </div>
      </div>
    }>
      <AuditLogsPage />
    </Suspense>
  );
}