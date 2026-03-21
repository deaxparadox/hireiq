"use client";

import React, { useState, useEffect } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { API_URL } from '@/lib/config';
import { debugLog, debugError } from '@/lib/debugLog';
import {
  ScrollText,
  ArrowLeft,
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
        const response = await fetch(`${API_URL}/user/role`, {
          headers: { 'Authorization': `Bearer ${session.access_token}` }
        });

        if (response.ok) {
          const data = await response.json();
          if (data.role !== 'admin') {
            router.push('/');
            return;
          }
          setUserRole(data.role);
          setAuthChecked(true);
        } else {
          router.push('/');
        }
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

      const response = await fetch(`${API_URL}/admin/audit-logs?${params}`, {
        headers: { 'Authorization': `Bearer ${session.access_token}` }
      });

      if (response.ok) {
        const data = await response.json();
        setLogs(data.logs || []);
        setTotalLogs(data.total || 0);
      } else {
        setError('Failed to load audit logs');
      }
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

  // Format timestamp
  const formatTimestamp = (timestamp: string) => {
    const date = new Date(timestamp);
    const now = new Date();
    const diffMs = now.getTime() - date.getTime();
    const diffMins = Math.floor(diffMs / 60000);
    const diffHours = Math.floor(diffMs / 3600000);
    const diffDays = Math.floor(diffMs / 86400000);

    if (diffMins < 1) return 'Just now';
    if (diffMins < 60) return `${diffMins}m ago`;
    if (diffHours < 24) return `${diffHours}h ago`;
    if (diffDays < 7) return `${diffDays}d ago`;

    return date.toLocaleDateString('en-US', {
      month: 'short',
      day: 'numeric',
      hour: '2-digit',
      minute: '2-digit'
    });
  };

  // Get action color
  const getActionColor = (action: string) => {
    if (action.includes('DELETE')) return 'text-red-600 bg-red-50';
    if (action.includes('SET_') || action.includes('UPDATE')) return 'text-amber-600 bg-amber-50';
    if (action.includes('CREATE') || action.includes('ADD')) return 'text-green-600 bg-green-50';
    return 'text-gray-600 bg-gray-50';
  };

  const totalPages = Math.ceil(totalLogs / pageSize);

  // Show loading while auth is being checked
  if (authLoading || !authChecked) {
    return (
      <div className="min-h-screen bg-gray-50 flex items-center justify-center">
        <div className="flex items-center gap-3">
          <RefreshCw className="w-5 h-5 animate-spin text-amber-600" />
          <span className="text-gray-500">Verifying admin access...</span>
        </div>
      </div>
    );
  }

  if (userRole !== 'admin') {
    return (
      <div className="min-h-screen bg-gray-50 flex items-center justify-center">
        <div className="text-gray-500">Access denied. Redirecting...</div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-gray-50">
      {/* Header */}
      <header className="bg-white border-b border-gray-200">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="flex items-center justify-between h-16">
            <div className="flex items-center gap-4">
              <Link
                href="/admin"
                className="flex items-center gap-2 text-gray-600 hover:text-gray-900 transition-colors"
              >
                <ArrowLeft className="w-5 h-5" />
                <span>Admin</span>
              </Link>
              <div className="h-6 w-px bg-gray-300" />
              <div className="flex items-center gap-2">
                <ScrollText className="w-5 h-5 text-amber-600" />
                <h1 className="text-xl font-semibold text-gray-900">Audit Logs</h1>
              </div>
            </div>
            <button
              onClick={fetchLogs}
              disabled={loading}
              className="flex items-center gap-2 px-3 py-2 text-sm text-gray-600 hover:text-gray-900 hover:bg-gray-100 rounded-lg transition-colors"
            >
              <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
              Refresh
            </button>
          </div>
        </div>
      </header>

      <main className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
        {/* Error */}
        {error && (
          <div className="mb-6 p-4 bg-red-50 border border-red-200 rounded-lg flex items-center gap-3">
            <AlertTriangle className="w-5 h-5 text-red-600" />
            <span className="text-red-800">{error}</span>
          </div>
        )}

        {/* Filters */}
        <div className="bg-white rounded-xl border border-gray-200 p-4 mb-6">
          <div className="flex flex-col sm:flex-row gap-4">
            <div className="relative flex-1">
              <Search className="absolute left-3 top-1/2 transform -translate-y-1/2 w-5 h-5 text-gray-400" />
              <input
                type="text"
                placeholder="Search by actor email..."
                value={searchTerm}
                onChange={(e) => {
                  setSearchTerm(e.target.value);
                  setCurrentPage(0);
                }}
                className="w-full pl-10 pr-4 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-[var(--color-accent)]"
              />
            </div>
            <div className="relative">
              <Filter className="absolute left-3 top-1/2 transform -translate-y-1/2 w-5 h-5 text-gray-400" />
              <select
                value={actionFilter}
                onChange={(e) => {
                  setActionFilter(e.target.value);
                  setCurrentPage(0);
                }}
                className="pl-10 pr-8 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-[var(--color-accent)] appearance-none bg-white"
              >
                <option value="">All Actions</option>
                <option value="SET_USER_ROLE">Role Changes</option>
                <option value="DELETE">Deletions</option>
                <option value="CREATE">Creations</option>
              </select>
            </div>
          </div>
        </div>

        {/* Empty State */}
        {!loading && logs.length === 0 && (
          <div className="bg-white rounded-xl border border-gray-200 p-12 text-center">
            <ScrollText className="w-12 h-12 text-gray-300 mx-auto mb-4" />
            <h3 className="text-lg font-medium text-gray-900 mb-2">No Audit Logs</h3>
            <p className="text-gray-500">
              {totalLogs === 0
                ? 'No admin actions have been logged yet. Actions like role changes will appear here.'
                : 'No logs match your current filters.'}
            </p>
          </div>
        )}

        {/* Logs List */}
        {logs.length > 0 && (
          <div className="bg-white rounded-xl border border-gray-200 overflow-hidden">
            <div className="divide-y divide-gray-100">
              {logs.map((log) => (
                <div key={log.id} className="p-4 hover:bg-gray-50 transition-colors">
                  <div className="flex items-start gap-4">
                    {/* Icon */}
                    <div className={`p-2 rounded-lg ${getActionColor(log.action)}`}>
                      <Shield className="w-5 h-5" />
                    </div>

                    {/* Content */}
                    <div className="flex-1 min-w-0">
                      <div className="flex items-center gap-2 flex-wrap">
                        <span className={`px-2 py-0.5 rounded text-xs font-medium ${getActionColor(log.action)}`}>
                          {log.action}
                        </span>
                        <span className="text-sm text-gray-500">on</span>
                        <span className="text-sm font-medium text-gray-700">{log.target.type}</span>
                        {log.target.id && (
                          <span className="text-xs text-gray-400 font-mono">({log.target.id.slice(0, 8)}...)</span>
                        )}
                      </div>

                      <div className="flex items-center gap-4 mt-2 text-sm text-gray-600">
                        <div className="flex items-center gap-1">
                          <User className="w-4 h-4" />
                          <span>{log.actor.email}</span>
                        </div>
                        {log.ip_address && (
                          <div className="flex items-center gap-1">
                            <Globe className="w-4 h-4" />
                            <span>{log.ip_address}</span>
                          </div>
                        )}
                      </div>

                      {/* Details */}
                      {Object.keys(log.details).length > 0 && (
                        <div className="mt-2 p-2 bg-gray-50 rounded text-xs font-mono text-gray-600">
                          {JSON.stringify(log.details)}
                        </div>
                      )}
                    </div>

                    {/* Timestamp */}
                    <div className="flex items-center gap-1 text-sm text-gray-500 whitespace-nowrap">
                      <Clock className="w-4 h-4" />
                      <span>{formatTimestamp(log.timestamp)}</span>
                    </div>
                  </div>
                </div>
              ))}
            </div>

            {/* Pagination */}
            {totalPages > 1 && (
              <div className="px-4 py-3 border-t border-gray-200 flex items-center justify-between">
                <div className="text-sm text-gray-500">
                  Showing {currentPage * pageSize + 1} - {Math.min((currentPage + 1) * pageSize, totalLogs)} of {totalLogs}
                </div>
                <div className="flex items-center gap-2">
                  <button
                    onClick={() => setCurrentPage(p => Math.max(0, p - 1))}
                    disabled={currentPage === 0}
                    className="p-2 text-gray-600 hover:text-gray-900 hover:bg-gray-100 rounded-lg disabled:opacity-50 disabled:cursor-not-allowed"
                  >
                    <ChevronLeft className="w-5 h-5" />
                  </button>
                  <span className="text-sm text-gray-600">
                    Page {currentPage + 1} of {totalPages}
                  </span>
                  <button
                    onClick={() => setCurrentPage(p => Math.min(totalPages - 1, p + 1))}
                    disabled={currentPage >= totalPages - 1}
                    className="p-2 text-gray-600 hover:text-gray-900 hover:bg-gray-100 rounded-lg disabled:opacity-50 disabled:cursor-not-allowed"
                  >
                    <ChevronRight className="w-5 h-5" />
                  </button>
                </div>
              </div>
            )}
          </div>
        )}

        {/* Loading State */}
        {loading && (
          <div className="bg-white rounded-xl border border-gray-200 p-8 text-center">
            <RefreshCw className="w-8 h-8 text-gray-400 animate-spin mx-auto mb-3" />
            <div className="text-gray-500">Loading audit logs...</div>
          </div>
        )}
      </main>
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