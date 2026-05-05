"use client";

import React, { useState, useEffect } from 'react';
import { apiClient, ApiError, isApiAbortError } from '@/lib/apiClient';
import {
  Users,
  RefreshCw,
  ShieldCheck,
  User,
  Search,
  AlertTriangle,
  CheckCircle,
  UserPlus,
} from 'lucide-react';
import { useAuth } from '../../../hooks/useAuth';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';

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
  const { session, loading: authLoading } = useAuth();
  const [users, setUsers] = useState<UserData[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [searchTerm, setSearchTerm] = useState('');
  const [roleFilter, setRoleFilter] = useState<'all' | 'admin' | 'user'>('all');
  const [changingRole, setChangingRole] = useState<string | null>(null);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);

  // Admin gating is enforced by app/admin/layout.tsx; no page-level
  // role re-check needed.

  // Fetch users
  const fetchUsers = async (signal?: AbortSignal) => {
    if (!session?.access_token) return;

    setLoading(true);
    setError(null);

    try {
      const data = await apiClient<{ data?: UserData[]; count?: number }>('/admin/users', {
        signal,
      });
      // TD1-7: List endpoints return {data, count}.
      setUsers(data.data || []);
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
      void fetchUsers(controller.signal);
      return () => controller.abort();
    }
  }, [authLoading, session]);

  // Change user role
  const changeUserRole = async (userId: string, newRole: string) => {
    if (!session?.access_token) return;

    setChangingRole(userId);
    setError(null);
    setSuccessMessage(null);

    try {
      await apiClient('/admin/set-role', {
        method: 'POST',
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

  const adminCount = users.filter((user) => user.role === 'admin').length;
  const memberCount = users.length - adminCount;
  const confirmedCount = users.filter((user) => user.email_confirmed_at).length;

  return (
    <div className="flex-1 bg-[linear-gradient(180deg,hsl(var(--muted))_0%,hsl(var(--card))_300px)]">
      <main className="mx-auto w-full max-w-full px-6 py-8 lg:px-10">
          {/* Messages */}
          {error && (
            <div className="mb-8 flex items-center gap-3 rounded-2xl border border-red-200 bg-red-50 p-4 shadow-sm">
              <AlertTriangle className="h-5 w-5 text-red-600" />
              <span className="text-sm text-red-800">{error}</span>
            </div>
          )}

          {successMessage && (
            <div className="mb-8 flex items-center gap-3 rounded-2xl border border-primary/20 bg-primary/10 p-4 shadow-sm">
              <CheckCircle className="h-5 w-5 text-primary" />
              <span className="text-sm text-primary">{successMessage}</span>
            </div>
          )}


          {/* Filters */}
          <div className="sticky top-4 z-20 mb-8 flex flex-col gap-4 p-4 rounded-sm border border-border bg-card shadow-sm backdrop-blur sm:flex-row sm:items-center">
            <div className="relative flex-1 w-full">
              <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
              <Input
                type="text"
                placeholder="Search by email..."
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
                className="h-auto w-full rounded-xl border border-border py-2 pl-9 pr-4 text-[13px] transition-all focus:border-primary/30 focus:outline-none focus:ring-2 focus:ring-primary/20"
              />
            </div>
            <div className="flex gap-1.5 rounded-xl border border-border bg-muted/60 p-1">
              <Button
                variant="ghost"
                onClick={() => setRoleFilter('all')}
                className={`h-auto cursor-pointer rounded-sm px-4 py-1.5 text-xs font-semibold transition-all ${
                  roleFilter === 'all'
                    ? 'bg-card text-primary shadow-sm'
                    : 'text-muted-foreground hover:text-foreground'
                }`}
              >
                All
              </Button>
              <Button
                variant="ghost"
                onClick={() => setRoleFilter('admin')}
                className={`h-auto cursor-pointer rounded-lg px-4 py-1.5 text-xs font-semibold transition-all ${
                  roleFilter === 'admin'
                    ? 'bg-card text-primary shadow-sm'
                    : 'text-muted-foreground hover:text-foreground'
                }`}
              >
                Admins
              </Button>
              <Button
                variant="ghost"
                onClick={() => setRoleFilter('user')}
                className={`h-auto cursor-pointer rounded-lg px-4 py-1.5 text-xs font-semibold transition-all ${
                  roleFilter === 'user'
                    ? 'bg-card text-primary shadow-sm'
                    : 'text-muted-foreground hover:text-foreground'
                }`}
              >
                Regular Users
              </Button>
            </div>
          </div>

          {/* Users Table */}
          <div className="overflow-hidden rounded-sm border border-border bg-card shadow-sm">
            <div className="flex flex-col gap-2 border-b border-border p-6 sm:flex-row sm:items-end sm:justify-between">
              <div>
                <p className="text-[12px] font-bold uppercase tracking-[0.16em] text-muted-foreground">Accounts</p>
                <h2 className="mt-2 text-2xl font-semibold tracking-tight text-foreground">Directory table</h2>
              </div>
              <p className="text-sm text-muted-foreground">
                Showing {filteredUsers.length} of {users.length} registered accounts
              </p>
            </div>
            {loading ? (
              <div className="p-12 text-center text-muted-foreground">
                <RefreshCw className="mx-auto mb-3 h-8 w-8 animate-spin text-primary" />
                <div className="text-sm font-medium">Syncing directory...</div>
              </div>
            ) : filteredUsers.length === 0 ? (
              <div className="p-16 text-center shadow-sm">
                <div className="mx-auto mb-4 flex h-16 w-16 items-center justify-center rounded-full border border-border bg-muted">
                  <User className="h-8 w-8 text-muted-foreground" />
                </div>
                <p className="mb-1 text-base font-semibold text-foreground">No users found</p>
                <p className="mx-auto max-w-sm text-sm text-muted-foreground">Either no users have signed up yet or they don't match your filters.</p>
              </div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full border-collapse text-left">
                  <thead>
                    <tr className="border-b border-border bg-muted/35 text-[11px] uppercase tracking-widest text-muted-foreground">
                      <th className="px-6 py-4 font-semibold">User Profile</th>
                      <th className="px-6 py-4 font-semibold">Access Level</th>
                      <th className="px-6 py-4 font-semibold">Registration</th>
                      <th className="px-6 py-4 font-semibold">Last Access</th>
                      <th className="px-6 py-4 font-semibold text-right">Actions</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border">
                    {filteredUsers.map((u) => (
                      <tr key={u.id} className={`${u.is_current_user ? 'bg-primary/5' : 'hover:bg-muted/35'} group transition-all`}>
                        <td className="px-6 py-4">
                          <div className="flex items-center gap-3">
                            <div className={`flex h-9 w-9 items-center justify-center rounded-full border text-sm font-bold shadow-sm ${u.role === 'admin' ? 'border-primary/20 bg-primary/10 text-primary' : 'border-border bg-muted text-muted-foreground'}`}>
                              {u.email.charAt(0).toUpperCase()}
                            </div>
                            <div className="flex flex-col">
                              <div className="flex items-center gap-2">
                                <span className="text-[13px] font-semibold tracking-tight text-foreground">{u.email}</span>
                                {u.is_current_user && (
                                  <span className="rounded bg-primary px-1.5 py-0.5 text-[9px] font-bold uppercase tracking-wider text-primary-foreground">You</span>
                                )}
                              </div>
                              <span className="mt-0.5 font-mono text-[10px] text-muted-foreground">ID: {u.id.slice(0, 8)}...</span>
                            </div>
                          </div>
                        </td>
                        <td className="px-6 py-4">
                          <span className={`inline-flex items-center gap-1.5 rounded-md border px-2.5 py-1 text-[10px] font-bold uppercase tracking-wider ${
                            u.role === 'admin'
                              ? 'border-primary/20 bg-primary/10 text-primary'
                              : 'border-border bg-muted/60 text-muted-foreground'
                          }`}>
                            {u.role === 'admin' ? <ShieldCheck className="h-3 w-3" /> : <User className="h-3 w-3" />}
                            {u.role}
                          </span>
                        </td>
                        <td className="px-6 py-4">
                          <div className="flex flex-col">
                            <span className="text-[12px] font-medium text-secondary-foreground">{new Date(u.created_at).toLocaleDateString([], { month: 'short', day: 'numeric', year: 'numeric' })}</span>
                            <span className="mt-0.5 text-[10px] tracking-tight text-muted-foreground">{new Date(u.created_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}</span>
                          </div>
                        </td>
                        <td className="px-6 py-4">
                          <div className="flex flex-col">
                            {u.last_sign_in_at ? (
                              <>
                                <span className="text-[12px] font-medium text-secondary-foreground">{new Date(u.last_sign_in_at).toLocaleDateString([], { month: 'short', day: 'numeric', year: 'numeric' })}</span>
                                <span className="mt-0.5 text-[10px] tracking-tight text-muted-foreground">{new Date(u.last_sign_in_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}</span>
                              </>
                            ) : (
                                <span className="text-[11px] italic text-muted-foreground">Never</span>
                            )}
                          </div>
                        </td>
                        <td className="px-6 py-4 text-right">
                          {changingRole === u.id ? (
                            <div className="flex items-center justify-end gap-2 text-[11px] font-medium text-muted-foreground">
                              <RefreshCw className="h-3 w-3 animate-spin" />
                              Applying...
                            </div>
                          ) : (
                            <div className="flex items-center justify-end gap-2">
                              {!u.is_current_user && (
                                <Button
                                  variant="ghost"
                                  onClick={() => changeUserRole(u.id, u.role === 'user' ? 'admin' : 'user')}
                                  className={`h-auto cursor-pointer rounded-lg px-3 py-1.5 text-[8px] font-medium uppercase tracking-wider transition-all active:scale-95 ${
                                    u.role === 'user'
                                      ? 'text-primary bg-primary/10 hover:bg-primary/20 shadow-sm'
                                      : 'border border-border/50 bg-muted text-secondary-foreground hover:bg-muted'
                                  }`}
                                >
                                  {u.role === 'user' ? 'Promote' : 'Demote'}
                                </Button>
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
        </main>
      </div>
    );
  }
