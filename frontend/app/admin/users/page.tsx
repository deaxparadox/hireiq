"use client";

import React, { useState, useEffect } from 'react';
import Link from 'next/link';
import Image from 'next/image';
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
  const fetchUsers = async () => {
    if (!session?.access_token) return;

    setLoading(true);
    setError(null);

    try {
      const data = await apiClient<{ data?: UserData[]; count?: number }>('/admin/users', {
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
    if (!authLoading && session?.access_token) {
      fetchUsers();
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

  return (
    <div className="flex-1">
      <main className="max-w-7xl w-full mx-auto px-6 py-10">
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
          <div className="bg-card rounded-2xl border border-border p-4 mb-8 shadow-sm flex flex-col sm:flex-row gap-4 items-center">
            <div className="relative flex-1 w-full">
              <Search className="absolute left-3 top-1/2 transform -translate-y-1/2 w-4 h-4 text-muted-foreground" />
              <Input
                type="text"
                placeholder="Search by email..."
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
                className="w-full pl-9 pr-4 py-2 text-[13px] border border-border rounded-xl focus:outline-none focus:ring-2 focus:ring-primary/20 focus:border-primary/30 transition-all h-auto"
              />
            </div>
            <div className="flex gap-1.5 p-1 bg-muted border border-border-light rounded-xl">
              <Button
                variant="ghost"
                onClick={() => setRoleFilter('all')}
                className={`px-4 py-1.5 rounded-lg cursor-pointer text-xs font-semibold transition-all h-auto ${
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
                className={`px-4 py-1.5 rounded-lg cursor-pointer text-xs font-semibold transition-all h-auto ${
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
                className={`px-4 py-1.5 rounded-lg cursor-pointer text-xs font-semibold transition-all h-auto ${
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
          <div className="bg-card border border-border rounded-2xl overflow-hidden shadow-sm">
            {loading ? (
              <div className="p-12 text-center text-muted-foreground">
                <RefreshCw className="w-8 h-8 text-primary animate-spin mx-auto mb-3" />
                <div className="text-sm font-medium">Syncing directory...</div>
              </div>
            ) : filteredUsers.length === 0 ? (
              <div className="p-16 text-center shadow-sm">
                <div className="w-16 h-16 bg-muted rounded-full flex items-center justify-center mx-auto mb-4 border border-border-light">
                  <User className="w-8 h-8 text-muted-foreground" />
                </div>
                <p className="text-base font-semibold text-foreground mb-1">No users found</p>
                <p className="text-sm text-muted-foreground max-w-sm mx-auto">Either no users have signed up yet or they don't match your filters.</p>
              </div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left border-collapse">
                  <thead>
                    <tr className="bg-muted/50 border-b border-border-light text-[11px] text-muted-foreground uppercase tracking-widest">
                      <th className="px-6 py-4 font-semibold">User Profile</th>
                      <th className="px-6 py-4 font-semibold">Access Level</th>
                      <th className="px-6 py-4 font-semibold">Registration</th>
                      <th className="px-6 py-4 font-semibold">Last Access</th>
                      <th className="px-6 py-4 font-semibold text-right">Actions</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-gray-100">
                    {filteredUsers.map((u) => (
                      <tr key={u.id} className={`${u.is_current_user ? 'bg-primary/5' : 'hover:bg-muted/80'} transition-all group`}>
                        <td className="px-6 py-4">
                          <div className="flex items-center gap-3">
                            <div className={`w-9 h-9 rounded-full flex items-center justify-center border text-sm font-bold shadow-sm transition-transform group-hover:scale-105 ${u.role === 'admin' ? 'bg-amber-50 text-amber-600 border-amber-100' : 'bg-muted text-muted-foreground border-border'}`}>
                              {u.email.charAt(0).toUpperCase()}
                            </div>
                            <div className="flex flex-col">
                              <div className="flex items-center gap-2">
                                <span className="text-[13px] font-semibold text-foreground tracking-tight">{u.email}</span>
                                {u.is_current_user && (
                                  <span className="px-1.5 py-0.5 text-[9px] font-bold uppercase tracking-wider bg-primary text-white rounded">You</span>
                                )}
                              </div>
                              <span className="text-[10px] text-muted-foreground font-mono mt-0.5">ID: {u.id.slice(0, 8)}...</span>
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
                            <span className="text-[12px] font-medium text-secondary-foreground">{new Date(u.created_at).toLocaleDateString([], { month: 'short', day: 'numeric', year: 'numeric' })}</span>
                            <span className="text-[10px] text-muted-foreground mt-0.5 tracking-tight">{new Date(u.created_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}</span>
                          </div>
                        </td>
                        <td className="px-6 py-4">
                          <div className="flex flex-col">
                            {u.last_sign_in_at ? (
                              <>
                                <span className="text-[12px] font-medium text-secondary-foreground">{new Date(u.last_sign_in_at).toLocaleDateString([], { month: 'short', day: 'numeric', year: 'numeric' })}</span>
                                <span className="text-[10px] text-muted-foreground mt-0.5 tracking-tight">{new Date(u.last_sign_in_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}</span>
                              </>
                            ) : (
                                <span className="text-[11px] text-muted-foreground italic">Never</span>
                            )}
                          </div>
                        </td>
                        <td className="px-6 py-4 text-right">
                          {changingRole === u.id ? (
                            <div className="flex items-center justify-end gap-2 text-[11px] font-medium text-muted-foreground">
                              <RefreshCw className="w-3 h-3 animate-spin" />
                              Applying...
                            </div>
                          ) : (
                            <div className="flex items-center justify-end gap-2">
                              {!u.is_current_user && (
                                <Button
                                  variant="ghost"
                                  onClick={() => changeUserRole(u.id, u.role === 'user' ? 'admin' : 'user')}
                                  className={`px-3 py-1.5 text-[10px] font-bold uppercase tracking-wider rounded-lg transition-all active:scale-95 cursor-pointer h-auto ${
                                    u.role === 'user'
                                      ? 'text-primary bg-primary/10 hover:bg-primary/20 shadow-sm'
                                      : 'text-secondary-foreground bg-muted hover:bg-muted border border-border/50'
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

          {/* Stats */}
          <div className="mt-8 text-[11px] font-medium text-muted-foreground uppercase tracking-widest text-center">
            Showing {filteredUsers.length} of {users.length} registered accounts
          </div>
        </main>
      </div>
    );
  }
