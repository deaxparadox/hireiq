"use client";

import React, { useState, useEffect } from 'react';
import Link from 'next/link';
import Image from 'next/image';
import { useRouter } from 'next/navigation';
import { debugLog, debugError } from '@/lib/debugLog';
import { apiClient, ApiError } from '@/lib/apiClient';
import {
  Users,
  ArrowLeft,
  ArrowRight,
  RefreshCw,
  Shield,
  ShieldCheck,
  User,
  Mail,
  Calendar,
  Clock,
  MoreVertical,
  Search,
  AlertTriangle,
  CheckCircle,
  ChevronLeft,
  ChevronRight
} from 'lucide-react';
import { useAuth } from '../../../hooks/useAuth';
import LoadingSpinner from '@/components/ui/LoadingSpinner';

interface UserData {
  id: string;
  email: string;
  role: string;
  created_at: string;
  last_sign_in_at: string | null;
  email_confirmed_at: string | null;
  is_current_user: boolean;
}

export default function AdminUsersPage() {
  const router = useRouter();
  const { session, loading: authLoading } = useAuth();
  const [users, setUsers] = useState<UserData[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [userRole, setUserRole] = useState<string>('user');
  const [authChecked, setAuthChecked] = useState(false);
  const [searchTerm, setSearchTerm] = useState('');
  const [roleFilter, setRoleFilter] = useState<'all' | 'admin' | 'user'>('all');
  const [changingRole, setChangingRole] = useState<string | null>(null);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);

  // Verify admin access - wait for auth to finish loading
  useEffect(() => {
    const verifyAdmin = async () => {
      if (authLoading) {
        return;
      }

      if (!session?.access_token) {
        debugLog('AdminUsers: No session, redirecting');
        router.push('/');
        return;
      }

      try {
        debugLog('AdminUsers: Verifying admin access...');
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
        debugError('AdminUsers: Error verifying admin:', err);
        router.push('/');
      }
    };

    verifyAdmin();
  }, [session, router, authLoading]);

  // Fetch users
  const fetchUsers = async () => {
    if (!session?.access_token) return;

    setLoading(true);
    setError(null);

    try {
      const data: any = await apiClient('/admin/users', {
        headers: { Authorization: `Bearer ${session.access_token}` },
      });
      // TD1-7: List endpoints return {data, count}.
      setUsers(data.data || []);
    } catch (err) {
      setError('Failed to connect to server');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (authChecked && userRole === 'admin' && session?.access_token) {
      fetchUsers();
    }
  }, [authChecked, userRole, session]);

  // Change user role
  const changeUserRole = async (userId: string, newRole: string) => {
    if (!session?.access_token) return;

    setChangingRole(userId);
    setError(null);
    setSuccessMessage(null);

    try {
      await apiClient('/admin/set-role', {
        method: 'POST',
        headers: { Authorization: `Bearer ${session.access_token}` },
        body: JSON.stringify({ target_user_id: userId, role: newRole }),
      });
      setSuccessMessage(`Role changed to ${newRole} successfully`);
      await fetchUsers();
      setTimeout(() => setSuccessMessage(null), 3000);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to change role');
    } finally {
      setChangingRole(null);
    }
  };

  // Filter users
  const filteredUsers = users.filter(user => {
    const matchesSearch = user.email.toLowerCase().includes(searchTerm.toLowerCase());
    const matchesRole = roleFilter === 'all' || user.role === roleFilter;
    return matchesSearch && matchesRole;
  });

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
                <Users className="w-4 h-4 text-gray-400" />
                <h1 className="text-[15px] font-semibold tracking-wide text-gray-900">User Directory</h1>
              </div>
            </div>
            
            <div className="flex items-center gap-3">
              <button
                onClick={fetchUsers}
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
          {/* Messages */}
          {error && (
            <div className="mb-8 p-4 bg-red-50 border border-red-200 rounded-xl flex items-center gap-3 shadow-sm">
              <AlertTriangle className="w-5 h-5 text-red-600" />
              <span className="text-red-800 text-sm">{error}</span>
            </div>
          )}

          {successMessage && (
            <div className="mb-8 p-4 bg-green-50 border border-green-200 rounded-xl flex items-center gap-3 shadow-sm">
              <CheckCircle className="w-5 h-5 text-green-600" />
              <span className="text-green-800 text-sm">{successMessage}</span>
            </div>
          )}

          {/* Filters */}
          <div className="bg-white rounded-2xl border border-gray-200 p-4 mb-8 shadow-sm flex flex-col sm:flex-row gap-4 items-center">
            <div className="relative flex-1 w-full">
              <Search className="absolute left-3 top-1/2 transform -translate-y-1/2 w-4 h-4 text-gray-400" />
              <input
                type="text"
                placeholder="Search by email..."
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
                className="w-full pl-9 pr-4 py-2 text-[13px] border border-gray-200 rounded-xl focus:outline-none focus:ring-2 focus:ring-[var(--color-accent)]/20 focus:border-[var(--color-accent)]/30 transition-all"
              />
            </div>
            <div className="flex gap-1.5 p-1 bg-gray-50 border border-gray-100 rounded-xl">
              <button
                onClick={() => setRoleFilter('all')}
                className={`px-4 py-1.5 rounded-lg text-xs font-semibold transition-all ${
                  roleFilter === 'all'
                    ? 'bg-white text-[var(--color-accent)] shadow-sm'
                    : 'text-gray-500 hover:text-gray-900'
                }`}
              >
                All
              </button>
              <button
                onClick={() => setRoleFilter('admin')}
                className={`px-4 py-1.5 rounded-lg text-xs font-semibold transition-all ${
                  roleFilter === 'admin'
                    ? 'bg-white text-[var(--color-accent)] shadow-sm'
                    : 'text-gray-500 hover:text-gray-900'
                }`}
              >
                Admins
              </button>
              <button
                onClick={() => setRoleFilter('user')}
                className={`px-4 py-1.5 rounded-lg text-xs font-semibold transition-all ${
                  roleFilter === 'user'
                    ? 'bg-white text-[var(--color-accent)] shadow-sm'
                    : 'text-gray-500 hover:text-gray-900'
                }`}
              >
                Regular Users
              </button>
            </div>
          </div>

          {/* Users Table */}
          <div className="bg-white border border-gray-200 rounded-2xl overflow-hidden shadow-sm">
            {loading ? (
              <div className="p-12 text-center text-gray-500">
                <RefreshCw className="w-8 h-8 text-[var(--color-accent)] animate-spin mx-auto mb-3" />
                <div className="text-sm font-medium">Syncing directory...</div>
              </div>
            ) : filteredUsers.length === 0 ? (
              <div className="p-16 text-center shadow-sm">
                <div className="w-16 h-16 bg-gray-50 rounded-full flex items-center justify-center mx-auto mb-4 border border-gray-100">
                  <User className="w-8 h-8 text-gray-300" />
                </div>
                <p className="text-base font-semibold text-gray-900 mb-1">No users found</p>
                <p className="text-sm text-gray-500 max-w-sm mx-auto">Either no users have signed up yet or they don't match your filters.</p>
              </div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left border-collapse">
                  <thead>
                    <tr className="bg-gray-50/50 border-b border-gray-100 text-[11px] text-gray-500 uppercase tracking-widest">
                      <th className="px-6 py-4 font-semibold">User Profile</th>
                      <th className="px-6 py-4 font-semibold">Access Level</th>
                      <th className="px-6 py-4 font-semibold">Registration</th>
                      <th className="px-6 py-4 font-semibold">Last Access</th>
                      <th className="px-6 py-4 font-semibold text-right">Actions</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-gray-100">
                    {filteredUsers.map((u) => (
                      <tr key={u.id} className={`${u.is_current_user ? 'bg-[var(--color-accent)]/5' : 'hover:bg-gray-50/80'} transition-all group`}>
                        <td className="px-6 py-4">
                          <div className="flex items-center gap-3">
                            <div className={`w-9 h-9 rounded-full flex items-center justify-center border text-sm font-bold shadow-sm transition-transform group-hover:scale-105 ${u.role === 'admin' ? 'bg-amber-50 text-amber-600 border-amber-100' : 'bg-gray-50 text-gray-500 border-gray-200'}`}>
                              {u.email.charAt(0).toUpperCase()}
                            </div>
                            <div className="flex flex-col">
                              <div className="flex items-center gap-2">
                                <span className="text-[13px] font-semibold text-gray-900 tracking-tight">{u.email}</span>
                                {u.is_current_user && (
                                  <span className="px-1.5 py-0.5 text-[9px] font-bold uppercase tracking-wider bg-[var(--color-accent)] text-white rounded">You</span>
                                )}
                              </div>
                              <span className="text-[10px] text-gray-400 font-mono mt-0.5">ID: {u.id.slice(0, 8)}...</span>
                            </div>
                          </div>
                        </td>
                        <td className="px-6 py-4">
                          <span className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md text-[10px] font-bold uppercase tracking-wider border ${
                            u.role === 'admin'
                              ? 'bg-amber-50 text-amber-600 border-amber-100/50'
                              : 'bg-blue-50 text-blue-600 border-blue-100/50'
                          }`}>
                            {u.role === 'admin' ? <ShieldCheck className="w-3 h-3" /> : <User className="w-3 h-3" />}
                            {u.role}
                          </span>
                        </td>
                        <td className="px-6 py-4">
                          <div className="flex flex-col">
                            <span className="text-[12px] font-medium text-gray-700">{new Date(u.created_at).toLocaleDateString([], { month: 'short', day: 'numeric', year: 'numeric' })}</span>
                            <span className="text-[10px] text-gray-400 mt-0.5 tracking-tight">{new Date(u.created_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}</span>
                          </div>
                        </td>
                        <td className="px-6 py-4">
                          <div className="flex flex-col">
                            {u.last_sign_in_at ? (
                              <>
                                <span className="text-[12px] font-medium text-gray-700">{new Date(u.last_sign_in_at).toLocaleDateString([], { month: 'short', day: 'numeric', year: 'numeric' })}</span>
                                <span className="text-[10px] text-gray-400 mt-0.5 tracking-tight">{new Date(u.last_sign_in_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}</span>
                              </>
                            ) : (
                                <span className="text-[11px] text-gray-400 italic">Never</span>
                            )}
                          </div>
                        </td>
                        <td className="px-6 py-4 text-right">
                          {changingRole === u.id ? (
                            <div className="flex items-center justify-end gap-2 text-[11px] font-medium text-gray-400">
                              <RefreshCw className="w-3 h-3 animate-spin" />
                              Applying...
                            </div>
                          ) : (
                            <div className="flex items-center justify-end gap-2">
                              {!u.is_current_user && (
                                <button
                                  onClick={() => changeUserRole(u.id, u.role === 'user' ? 'admin' : 'user')}
                                  className={`px-3 py-1.5 text-[10px] font-bold uppercase tracking-wider rounded-lg transition-all active:scale-95 cursor-pointer ${
                                    u.role === 'user'
                                      ? 'text-[var(--color-accent)] bg-[var(--color-accent)]/10 hover:bg-[var(--color-accent)]/20 shadow-sm'
                                      : 'text-gray-600 bg-gray-100 hover:bg-gray-200 border border-gray-200/50'
                                  }`}
                                >
                                  {u.role === 'user' ? 'Promote' : 'Demote'}
                                </button>
                              )}
                            </div>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>

          {/* Stats */}
          <div className="mt-8 text-[11px] font-medium text-gray-400 uppercase tracking-widest text-center">
            Showing {filteredUsers.length} of {users.length} registered accounts
          </div>
        </main>
      </div>
    </div>
  );
}
