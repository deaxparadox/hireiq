"use client";

import React, { useState, useEffect } from 'react';
import Link from 'next/link';
import Image from 'next/image';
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

      const data = await apiClient<{ data?: AuditLog[]; count?: number }>(`/admin/audit-logs?${params}`, {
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
    if (!authLoading && session?.access_token) {
      fetchLogs();
    }
  }, [authLoading, session, currentPage, actionFilter, searchTerm]);

  const totalPages = Math.ceil(totalLogs / pageSize);

  return (
    <div className="flex-1">
      <main className="max-w-7xl w-full mx-auto px-6 py-10">
          {/* Error */}
          {error && (
            <div className="mb-8 p-4 bg-red-50 border border-red-200 rounded-xl flex items-center gap-3 shadow-sm">
              <AlertTriangle className="w-5 h-5 text-red-600" />
              <span className="text-red-800 text-sm">{error}</span>
            </div>
          )}

          {/* Filters */}
          <div className="bg-card rounded-2xl border border-border p-4 mb-8 shadow-sm flex flex-col sm:flex-row gap-4">
            <div className="relative flex-1">
              <Search className="absolute left-3 top-1/2 transform -translate-y-1/2 w-4 h-4 text-muted-foreground" />
              <Input
                type="text"
                placeholder="Search by actor email..."
                value={searchTerm}
                onChange={(e) => {
                  setSearchTerm(e.target.value);
                  setCurrentPage(0);
                }}
                className="w-full pl-9 pr-4 py-2 text-[13px] border border-border rounded-xl focus:outline-none focus:ring-2 focus:ring-primary/20 focus:border-primary/30 transition-all h-auto"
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
                <SelectTrigger className="pl-9 pr-10 py-2 text-[13px] border border-border rounded-xl focus:outline-none focus:ring-2 focus:ring-primary/20 focus:border-primary/30 transition-all bg-card cursor-pointer h-auto">
                  <Filter className="absolute left-3 top-1/2 transform -translate-y-1/2 w-4 h-4 text-muted-foreground" />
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
            <div className="bg-card rounded-2xl border border-border p-16 text-center shadow-sm">
              <div className="w-16 h-16 bg-muted rounded-full flex items-center justify-center mx-auto mb-4 border border-border-light">
                <ScrollText className="w-8 h-8 text-muted-foreground" />
              </div>
              <p className="text-base font-semibold text-foreground mb-1">No Audit Logs</p>
              <p className="text-sm text-muted-foreground max-w-sm mx-auto">
                {totalLogs === 0
                  ? 'No admin actions have been logged yet. Actions like role changes will appear here.'
                  : 'No logs match your current filters.'}
              </p>
            </div>
          )}

          {/* Logs List */}
          {logs.length > 0 && (
            <div className="bg-card border border-border rounded-2xl overflow-hidden shadow-sm">
              <div className="overflow-x-auto">
                <table className="w-full text-left border-collapse">
                  <thead>
                    <tr className="bg-muted/50 border-b border-border-light text-[11px] text-muted-foreground uppercase tracking-widest">
                      <th className="px-6 py-4 font-semibold w-12 text-center"></th>
                      <th className="px-2 py-4 font-semibold">Activity</th>
                      <th className="px-6 py-4 font-semibold">Actor</th>
                      <th className="px-6 py-4 font-semibold">Context</th>
                      <th className="px-6 py-4 font-semibold text-right">Timestamp</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-gray-100">
                    {logs.map((log) => (
                      <tr key={log.id} className="hover:bg-muted/80 transition-colors group cursor-pointer">
                        <td className="px-4 sm:px-6 py-3 whitespace-nowrap w-12 text-center">
                          <div className={`inline-flex w-8 h-8 rounded-full items-center justify-center transition-colors shadow-sm bg-muted border border-border group-hover:bg-card group-hover:border-border`}>
                            <Shield className={`w-3.5 h-3.5 ${log.action.includes('DELETE') ? 'text-red-400' : 'text-muted-foreground'} group-hover:text-primary transition-colors`} />
                          </div>
                        </td>
                        <td className="px-2 py-3 whitespace-nowrap">
                          <div className="flex items-center gap-3">
                            <span className="text-[13px] font-semibold text-foreground tracking-tight">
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
                            <div className="w-5 h-5 rounded-full bg-muted border border-border flex items-center justify-center text-[10px] font-bold text-muted-foreground uppercase">
                              {log.actor.email?.charAt(0) || 'S'}
                            </div>
                            <span className="text-[13px] text-secondary-foreground font-medium">
                              {log.actor.email}
                            </span>
                          </div>
                        </td>
                        <td className="px-6 py-3 whitespace-nowrap">
                          <div className="flex flex-col">
                            <span className="text-[12px] text-muted-foreground font-medium">
                              {log.ip_address || 'Internal System'}
                            </span>
                            {log.target.id && (
                              <span className="text-[10px] text-muted-foreground font-mono mt-0.5">
                                ID: {log.target.id.slice(0, 8)}...
                              </span>
                            )}
                          </div>
                        </td>
                        <td className="px-6 py-3 whitespace-nowrap text-right">
                          <div className="flex flex-col items-end">
                            <span className="text-[12px] font-medium text-secondary-foreground">
                              {new Date(log.timestamp).toLocaleDateString([], { month: 'short', day: 'numeric', year: 'numeric' })}
                            </span>
                            <span className="text-[11px] font-mono text-muted-foreground mt-0.5 tracking-tight group-hover:text-muted-foreground transition-colors">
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
              <div className="px-6 py-4 border-t border-border-light flex items-center justify-between bg-muted/30">
                <div className="text-[12px] text-muted-foreground font-medium">
                  Showing {currentPage * pageSize + 1} - {Math.min((currentPage + 1) * pageSize, totalLogs)} of {totalLogs}
                </div>
                <div className="flex items-center gap-2">
                  <Button
                    variant="ghost"
                    size="icon"
                    onClick={() => setCurrentPage(p => Math.max(0, p - 1))}
                    disabled={currentPage === 0}
                    className="p-1.5 text-muted-foreground hover:text-foreground hover:bg-muted rounded-lg disabled:opacity-30 disabled:cursor-not-allowed transition-all h-auto w-auto [&_svg]:size-auto"
                  >
                    <ChevronLeft className="w-4 h-4" />
                  </Button>
                  <span className="text-[12px] font-semibold text-foreground min-w-[80px] text-center">
                    Page {currentPage + 1} of {totalPages}
                  </span>
                  <Button
                    variant="ghost"
                    size="icon"
                    onClick={() => setCurrentPage(p => Math.min(totalPages - 1, p + 1))}
                    disabled={currentPage >= totalPages - 1}
                    className="p-1.5 text-muted-foreground hover:text-foreground hover:bg-muted rounded-lg disabled:opacity-30 disabled:cursor-not-allowed transition-all h-auto w-auto [&_svg]:size-auto"
                  >
                    <ChevronRight className="w-4 h-4" />
                  </Button>
                </div>
              </div>
            )}
          </div>
        )}

        {/* Loading State */}
        {loading && (
          <div className="bg-card rounded-2xl border border-border p-12 text-center shadow-sm">
            <RefreshCw className="w-8 h-8 text-primary animate-spin mx-auto mb-3" />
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
      <div className="min-h-screen bg-muted flex items-center justify-center">
        <div className="flex items-center gap-3">
          <RefreshCw className="w-5 h-5 animate-spin text-amber-600" />
          <span className="text-muted-foreground">Loading...</span>
        </div>
      </div>
    }>
      <AuditLogsPage />
    </Suspense>
  );
}