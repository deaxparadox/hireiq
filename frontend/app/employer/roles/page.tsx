'use client';

import React, { useEffect, useState } from 'react';
import Link from 'next/link';
import { Briefcase, Plus, ChevronRight } from 'lucide-react';
import { apiClient } from '@/lib/apiClient';
import { Button } from '@/components/ui/button';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { debugError } from '@/lib/debugLog';

interface EmployerRole {
  id: string;
  title: string;
  status: 'draft' | 'pending_review' | 'active' | 'paused' | 'filled' | 'closed';
  intake_branch: string | null;
  enriched_jd: {
    required_skills: string[];
    seniority_level: string;
    location: string;
    remote_policy: string;
    employment_type: string;
  } | null;
}

type StatusFilter = 'all' | 'draft' | 'pending_review' | 'active' | 'filled' | 'closed';

const STATUS_CONFIG: Record<EmployerRole['status'], {
  label: string;
  badgeClass: string;
  dot?: boolean;
  nextAction: { label: string; variant: 'outline' | 'ghost' | 'default' } | null;
}> = {
  draft: {
    label: 'Draft',
    badgeClass: 'bg-muted text-muted-foreground',
    nextAction: { label: 'Continue', variant: 'outline' },
  },
  pending_review: {
    label: 'Ready for review',
    badgeClass: 'bg-green-100 text-green-700',
    nextAction: { label: 'Review brief', variant: 'default' },
  },
  active: {
    label: 'Live',
    badgeClass: 'bg-green-100 text-green-700',
    dot: true,
    nextAction: { label: 'View role', variant: 'ghost' },
  },
  paused: {
    label: 'Paused',
    badgeClass: 'bg-amber-100 text-amber-700',
    nextAction: { label: 'View role', variant: 'ghost' },
  },
  filled: {
    label: 'Filled',
    badgeClass: 'bg-blue-100 text-blue-700',
    nextAction: { label: 'View role', variant: 'ghost' },
  },
  closed: {
    label: 'Closed',
    badgeClass: 'bg-muted text-muted-foreground',
    nextAction: null,
  },
};

const FILTER_OPTIONS: { value: StatusFilter; label: string }[] = [
  { value: 'all', label: 'All statuses' },
  { value: 'draft', label: 'Draft' },
  { value: 'pending_review', label: 'Ready for review' },
  { value: 'active', label: 'Live' },
  { value: 'filled', label: 'Filled' },
  { value: 'closed', label: 'Closed' },
];

function RoleRow({ role }: { role: EmployerRole }) {
  const config = STATUS_CONFIG[role.status];
  const location = role.enriched_jd
    ? [role.enriched_jd.location, role.enriched_jd.employment_type?.replace('_', '-')]
        .filter(Boolean)
        .join(' · ')
    : '—';

  return (
    <tr className="border-b border-border hover:bg-muted/30 transition-colors group">
      <td className="py-3.5 px-5">
        <Link
          href={`/employer/roles/${role.id}`}
          className="font-medium text-sm text-foreground hover:text-primary transition-colors"
        >
          {role.title}
        </Link>
      </td>
      <td className="py-3.5 px-5 text-sm text-muted-foreground whitespace-nowrap">
        {location}
      </td>
      <td className="py-3.5 px-5">
        <span className={`inline-flex items-center gap-1.5 text-xs font-medium px-2.5 py-1 rounded-full ${config.badgeClass}`}>
          {config.dot && <span className="w-1.5 h-1.5 rounded-full bg-green-500 shrink-0" />}
          {config.label}
        </span>
      </td>
      <td className="py-3.5 px-5 text-right">
        {config.nextAction && (
          <Link href={`/employer/roles/${role.id}`}>
            <Button size="sm" variant={config.nextAction.variant} className="text-xs h-7 px-3">
              {config.nextAction.label}
            </Button>
          </Link>
        )}
      </td>
    </tr>
  );
}

export default function RolesPage() {
  const [roles, setRoles] = useState<EmployerRole[]>([]);
  const [loading, setLoading] = useState(true);
  const [filter, setFilter] = useState<StatusFilter>('all');

  useEffect(() => {
    apiClient<EmployerRole[]>('/api/employer/roles')
      .then((data) => setRoles(Array.isArray(data) ? data : []))
      .catch((e) => debugError('roles fetch', e))
      .finally(() => setLoading(false));
  }, []);

  const filtered = filter === 'all' ? roles : roles.filter((r) => r.status === filter);

  if (loading) {
    return (
      <div className="flex flex-1 items-center justify-center">
        <div className="auth-spinner w-6 h-6" />
      </div>
    );
  }

  return (
    <div className="flex flex-col flex-1 p-6 gap-5 w-full h-full overflow-y-auto">

      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-lg font-semibold text-foreground">All roles</h1>
          {roles.length > 0 && (
            <p className="text-sm text-muted-foreground mt-0.5">
              Showing {filtered.length} of {roles.length} roles
            </p>
          )}
        </div>
        <div className="flex items-center gap-2">
          {roles.length > 0 && (
            <Select value={filter} onValueChange={(v) => setFilter(v as StatusFilter)}>
              <SelectTrigger className="h-9 w-44 text-sm">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {FILTER_OPTIONS.map((opt) => (
                  <SelectItem key={opt.value} value={opt.value}>{opt.label}</SelectItem>
                ))}
              </SelectContent>
            </Select>
          )}
          <Link href="/employer/roles/new">
            <Button size="sm">
              <Plus size={15} className="mr-1.5" />
              New role
            </Button>
          </Link>
        </div>
      </div>

      {/* Empty state */}
      {roles.length === 0 ? (
        <div className="flex flex-col items-center justify-center gap-4 py-16 text-center bg-card border border-border rounded-xl">
          <div className="flex items-center justify-center w-14 h-14 rounded-full bg-muted">
            <Briefcase size={24} className="text-muted-foreground" />
          </div>
          <div>
            <p className="font-medium text-foreground">No roles yet</p>
            <p className="text-sm text-muted-foreground mt-1">
              Create a role, then talk to Arika to define requirements.
            </p>
          </div>
          <Link href="/employer/roles/new">
            <Button size="sm">
              <Plus size={16} className="mr-1.5" />
              Create your first role
            </Button>
          </Link>
        </div>
      ) : filtered.length === 0 ? (
        <div className="flex flex-col items-center justify-center gap-2 py-12 text-center bg-card border border-border rounded-xl">
          <p className="text-sm font-medium text-foreground">No roles match this filter</p>
          <button onClick={() => setFilter('all')} className="text-sm text-primary hover:underline">
            Clear filter
          </button>
        </div>
      ) : (
        /* Table */
        <div className="bg-card border border-border rounded-xl overflow-hidden">
          <table className="w-full">
            <thead>
              <tr className="border-b border-border bg-muted/30">
                <th className="text-left text-xs font-medium text-muted-foreground uppercase tracking-wide py-3 px-5">Role</th>
                <th className="text-left text-xs font-medium text-muted-foreground uppercase tracking-wide py-3 px-5">Location</th>
                <th className="text-left text-xs font-medium text-muted-foreground uppercase tracking-wide py-3 px-5">Status</th>
                <th className="text-right text-xs font-medium text-muted-foreground uppercase tracking-wide py-3 px-5">Next action</th>
              </tr>
            </thead>
            <tbody>
              {filtered.map((role) => (
                <RoleRow key={role.id} role={role} />
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
