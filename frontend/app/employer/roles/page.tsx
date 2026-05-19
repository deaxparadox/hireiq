'use client';

import React, { useEffect, useState } from 'react';
import Link from 'next/link';
import { Briefcase, Plus, AlertCircle, CheckCircle2, Clock, XCircle } from 'lucide-react';
import { apiClient } from '@/lib/apiClient';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { debugError } from '@/lib/debugLog';

interface EmployerRole {
  id: string;
  title: string;
  status: 'draft' | 'active' | 'filled' | 'closed';
  intake_branch: string | null;
  enriched_jd: {
    required_skills: string[];
    seniority_level: string;
    location: string;
    remote_policy: string;
  } | null;
}

const STATUS_CONFIG = {
  draft:  { label: 'Draft',  icon: Clock,         className: 'bg-muted text-muted-foreground' },
  active: { label: 'Active', icon: CheckCircle2,   className: 'bg-green-100 text-green-700' },
  filled: { label: 'Filled', icon: CheckCircle2,   className: 'bg-blue-100 text-blue-700' },
  closed: { label: 'Closed', icon: XCircle,        className: 'bg-muted text-muted-foreground' },
};

function RoleCard({ role }: { role: EmployerRole }) {
  const status = STATUS_CONFIG[role.status];
  const StatusIcon = status.icon;

  return (
    <Link
      href={`/employer/roles/${role.id}`}
      className="block bg-card border border-border rounded-xl p-5 hover:border-primary/40 transition-colors"
    >
      <div className="flex items-start justify-between gap-3">
        <div className="flex flex-col gap-1 min-w-0">
          <h3 className="font-medium text-foreground truncate">{role.title}</h3>

          {role.enriched_jd ? (
            <div className="flex flex-wrap gap-1.5 mt-1">
              <span className="text-xs text-muted-foreground">{role.enriched_jd.seniority_level}</span>
              <span className="text-xs text-muted-foreground">·</span>
              <span className="text-xs text-muted-foreground">{role.enriched_jd.location}</span>
              <span className="text-xs text-muted-foreground">·</span>
              <span className="text-xs text-muted-foreground capitalize">{role.enriched_jd.remote_policy}</span>
            </div>
          ) : (
            <div className="flex items-center gap-1.5 mt-1">
              <AlertCircle size={12} className="text-amber-500 shrink-0" />
              <span className="text-xs text-amber-600">Intake needed — talk to Arika to define this role</span>
            </div>
          )}

          {role.enriched_jd?.required_skills?.length ? (
            <div className="flex flex-wrap gap-1 mt-2">
              {role.enriched_jd.required_skills.slice(0, 4).map((s) => (
                <Badge key={s} variant="secondary" className="text-xs">{s}</Badge>
              ))}
              {role.enriched_jd.required_skills.length > 4 && (
                <Badge variant="secondary" className="text-xs">
                  +{role.enriched_jd.required_skills.length - 4}
                </Badge>
              )}
            </div>
          ) : null}
        </div>

        <span className={`inline-flex items-center gap-1 text-xs font-medium px-2 py-1 rounded-full shrink-0 ${status.className}`}>
          <StatusIcon size={11} />
          {status.label}
        </span>
      </div>
    </Link>
  );
}

export default function RolesPage() {
  const [roles, setRoles] = useState<EmployerRole[]>([]);
  const [loading, setLoading] = useState(true);
  const [creating, setCreating] = useState(false);
  const [newTitle, setNewTitle] = useState('');
  const [showCreateForm, setShowCreateForm] = useState(false);

  useEffect(() => {
    apiClient<EmployerRole[]>('/api/employer/roles')
      .then(setRoles)
      .catch((e) => debugError('roles fetch', e))
      .finally(() => setLoading(false));
  }, []);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newTitle.trim()) return;
    setCreating(true);
    try {
      const role = await apiClient<EmployerRole>('/api/employer/roles', {
        method: 'POST',
        body: JSON.stringify({ title: newTitle.trim() }),
      });
      setRoles((prev) => [role, ...prev]);
      setNewTitle('');
      setShowCreateForm(false);
    } catch (e) {
      debugError('role create', e);
    } finally {
      setCreating(false);
    }
  };

  if (loading) {
    return (
      <div className="flex flex-1 items-center justify-center">
        <div className="auth-spinner w-6 h-6" />
      </div>
    );
  }

  return (
    <div className="flex flex-col flex-1 p-6 gap-6 max-w-3xl">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-lg font-semibold text-foreground">Roles</h1>
          <p className="text-sm text-muted-foreground">Manage your open positions</p>
        </div>
        <Button size="sm" onClick={() => setShowCreateForm((v) => !v)}>
          <Plus size={16} className="mr-1.5" />
          New role
        </Button>
      </div>

      {showCreateForm && (
        <form onSubmit={handleCreate} className="flex gap-2">
          <input
            autoFocus
            value={newTitle}
            onChange={(e) => setNewTitle(e.target.value)}
            placeholder="Role title (e.g. Senior Frontend Engineer)"
            className="flex-1 h-9 px-3 text-sm rounded-lg border border-border bg-background focus:outline-none focus:ring-2 focus:ring-primary/30"
            disabled={creating}
          />
          <Button type="submit" size="sm" disabled={creating || !newTitle.trim()}>
            {creating ? 'Creating…' : 'Create'}
          </Button>
          <Button type="button" size="sm" variant="ghost" onClick={() => setShowCreateForm(false)}>
            Cancel
          </Button>
        </form>
      )}

      {roles.length === 0 ? (
        <div className="flex flex-col items-center justify-center gap-4 py-16 text-center">
          <div className="flex items-center justify-center w-14 h-14 rounded-full bg-muted">
            <Briefcase size={24} className="text-muted-foreground" />
          </div>
          <div>
            <p className="font-medium text-foreground">No roles yet</p>
            <p className="text-sm text-muted-foreground mt-1">
              Create a role, then talk to Arika to define requirements.
            </p>
          </div>
          <Button size="sm" onClick={() => setShowCreateForm(true)}>
            <Plus size={16} className="mr-1.5" />
            Create your first role
          </Button>
        </div>
      ) : (
        <div className="flex flex-col gap-3">
          {roles.map((role) => (
            <RoleCard key={role.id} role={role} />
          ))}
        </div>
      )}
    </div>
  );
}
