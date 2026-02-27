"use client";

import React, { useState, useEffect } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { API_URL } from '@/lib/config';
import { debugLog, debugError } from '@/lib/debugLog';
import {
  Users,
  ScrollText,
  BarChart3,
  Shield,
  ArrowLeft,
  RefreshCw,
  AlertTriangle,
  CheckCircle2,
  Clock,
  UserPlus
} from 'lucide-react';
import { useAuth } from '../../hooks/useAuth';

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
        const response = await fetch(`${API_URL}/user/role`, {
          headers: { 'Authorization': `Bearer ${session.access_token}` }
        });

        if (response.ok) {
          const data = await response.json();
          debugLog('Admin: Role fetched');
          if (data.role !== 'admin') {
            debugLog('Admin: User is not admin, redirecting');
            router.push('/');
            return;
          }
          setUserRole(data.role);
          setAuthChecked(true);
        } else {
          debugLog('Admin: Failed to fetch role, redirecting');
          router.push('/');
        }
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
      const response = await fetch(`${API_URL}/admin/analytics`, {
        headers: { 'Authorization': `Bearer ${session.access_token}` }
      });

      if (response.ok) {
        const data = await response.json();
        setAnalytics(data.analytics);
      } else {
        setError('Failed to load analytics');
      }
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

  // Show loading while auth is being checked
  if (authLoading || !authChecked) {
    return (
      <div className="min-h-screen bg-gray-50 flex items-center justify-center">
        <div className="flex items-center gap-3">
          <RefreshCw className="w-5 h-5 animate-spin text-[var(--color-accent)]" />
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
                href="/app"
                className="flex items-center gap-2 text-gray-600 hover:text-gray-900 transition-colors"
              >
                <ArrowLeft className="w-5 h-5" />
                <span>Back to App</span>
              </Link>
              <div className="h-6 w-px bg-gray-300" />
              <div className="flex items-center gap-2">
                <Shield className="w-5 h-5 text-[var(--color-accent)]" />
                <h1 className="text-xl font-semibold text-gray-900">Admin Dashboard</h1>
              </div>
            </div>
            <button
              onClick={fetchAnalytics}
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
        {/* Error Banner */}
        {error && (
          <div className="mb-6 p-4 bg-red-50 border border-red-200 rounded-lg flex items-center gap-3">
            <AlertTriangle className="w-5 h-5 text-red-600" />
            <span className="text-red-800">{error}</span>
          </div>
        )}

        {/* Stats Grid */}
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6 mb-8">
          <div className="bg-white rounded-xl border border-gray-200 p-6">
            <div className="flex items-center gap-3 mb-4">
              <div className="p-2 bg-[var(--color-accent-light)] rounded-lg">
                <Users className="w-5 h-5 text-[var(--color-accent)]" />
              </div>
              <span className="text-sm font-medium text-gray-600">Total Users</span>
            </div>
            <div className="text-3xl font-bold text-gray-900">
              {loading ? '...' : analytics?.users.total || 0}
            </div>
            <div className="mt-2 text-sm text-gray-500">
              {analytics?.users.admins || 0} admins, {analytics?.users.regular_users || 0} users
            </div>
          </div>

          <div className="bg-white rounded-xl border border-gray-200 p-6">
            <div className="flex items-center gap-3 mb-4">
              <div className="p-2 bg-green-100 rounded-lg">
                <CheckCircle2 className="w-5 h-5 text-green-600" />
              </div>
              <span className="text-sm font-medium text-gray-600">Active (7 days)</span>
            </div>
            <div className="text-3xl font-bold text-gray-900">
              {loading ? '...' : analytics?.users.active_last_7_days || 0}
            </div>
            <div className="mt-2 text-sm text-gray-500">
              Users who signed in recently
            </div>
          </div>

          <div className="bg-white rounded-xl border border-gray-200 p-6">
            <div className="flex items-center gap-3 mb-4">
              <div className="p-2 bg-blue-100 rounded-lg">
                <UserPlus className="w-5 h-5 text-blue-600" />
              </div>
              <span className="text-sm font-medium text-gray-600">New Users (7 days)</span>
            </div>
            <div className="text-3xl font-bold text-gray-900">
              {loading ? '...' : analytics?.users.new_last_7_days || 0}
            </div>
            <div className="mt-2 text-sm text-gray-500">
              Recent sign-ups
            </div>
          </div>

          <div className="bg-white rounded-xl border border-gray-200 p-6">
            <div className="flex items-center gap-3 mb-4">
              <div className="p-2 bg-amber-100 rounded-lg">
                <ScrollText className="w-5 h-5 text-amber-600" />
              </div>
              <span className="text-sm font-medium text-gray-600">Audit Events</span>
            </div>
            <div className="text-3xl font-bold text-gray-900">
              {loading ? '...' : analytics?.audit_logs.total_events || 0}
            </div>
            <div className="mt-2 text-sm text-gray-500">
              Total logged actions
            </div>
          </div>
        </div>

        {/* Quick Links */}
        <h2 className="text-lg font-semibold text-gray-900 mb-4">Admin Tools</h2>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-6 mb-8">
          <Link
            href="/admin/users"
            className="bg-white rounded-xl border border-gray-200 p-6 hover:border-[var(--color-accent)]/30 hover:shadow-md transition-all group"
          >
            <div className="flex items-center gap-4">
              <div className="p-3 bg-[var(--color-accent-light)] rounded-lg group-hover:bg-[var(--color-accent-light)] transition-colors">
                <Users className="w-6 h-6 text-[var(--color-accent)]" />
              </div>
              <div>
                <h3 className="font-semibold text-gray-900">User Management</h3>
                <p className="text-sm text-gray-500">View all users, manage roles</p>
              </div>
            </div>
          </Link>

          <Link
            href="/admin/audit-logs"
            className="bg-white rounded-xl border border-gray-200 p-6 hover:border-[var(--color-accent)]/30 hover:shadow-md transition-all group"
          >
            <div className="flex items-center gap-4">
              <div className="p-3 bg-amber-100 rounded-lg group-hover:bg-amber-200 transition-colors">
                <ScrollText className="w-6 h-6 text-amber-600" />
              </div>
              <div>
                <h3 className="font-semibold text-gray-900">Audit Logs</h3>
                <p className="text-sm text-gray-500">View admin activity history</p>
              </div>
            </div>
          </Link>

          <div className="bg-white rounded-xl border border-gray-200 p-6 opacity-50 cursor-not-allowed">
            <div className="flex items-center gap-4">
              <div className="p-3 bg-gray-100 rounded-lg">
                <BarChart3 className="w-6 h-6 text-gray-400" />
              </div>
              <div>
                <h3 className="font-semibold text-gray-500">Analytics</h3>
                <p className="text-sm text-gray-400">Coming soon</p>
              </div>
            </div>
          </div>
        </div>

        {/* System Status */}
        <h2 className="text-lg font-semibold text-gray-900 mb-4">System Status</h2>
        <div className="bg-white rounded-xl border border-gray-200 p-6">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div className="flex items-center gap-3">
              <div className={`w-3 h-3 rounded-full ${analytics?.system.database_configured ? 'bg-green-500' : 'bg-red-500'}`} />
              <span className="text-sm text-gray-600">
                Database: {analytics?.system.database_configured ? 'Connected' : 'Not Connected'}
              </span>
            </div>
            <div className="flex items-center gap-3">
              <div className={`w-3 h-3 rounded-full ${analytics?.system.debug_mode ? 'bg-amber-500' : 'bg-green-500'}`} />
              <span className="text-sm text-gray-600">
                Mode: {analytics?.system.debug_mode ? 'Debug' : 'Production'}
              </span>
            </div>
          </div>
        </div>

        {/* Recent Activity */}
        {analytics?.audit_logs.recent_actions && analytics.audit_logs.recent_actions.length > 0 && (
          <>
            <h2 className="text-lg font-semibold text-gray-900 mb-4 mt-8">Recent Activity</h2>
            <div className="bg-white rounded-xl border border-gray-200 overflow-hidden">
              <div className="divide-y divide-gray-100">
                {analytics.audit_logs.recent_actions.slice(0, 5).map((action: any, index: number) => (
                  <div key={index} className="p-4 flex items-center gap-4">
                    <div className="p-2 bg-gray-100 rounded-lg">
                      <Clock className="w-4 h-4 text-gray-600" />
                    </div>
                    <div className="flex-1">
                      <div className="text-sm font-medium text-gray-900">{action.action}</div>
                      <div className="text-xs text-gray-500">
                        by {action.actor?.email} on {action.target?.type}
                      </div>
                    </div>
                    <div className="text-xs text-gray-400">
                      {new Date(action.timestamp).toLocaleString()}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </>
        )}
      </main>
    </div>
  );
}
