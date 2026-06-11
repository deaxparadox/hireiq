'use client';

import React, { useEffect, useState } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { ShieldCheck, AlertCircle, CheckCircle2, Plus, Users } from 'lucide-react';
import { apiClient } from '@/lib/apiClient';
import { useAuth } from '@/hooks/useAuth';
import { debugError } from '@/lib/debugLog';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import RoleCard, { type EmployerRole } from '@/components/employer/RoleCard';

interface EnrichedCompany {
  size_band?: string;
  industry?: string;
  funding_stage?: string;
  location?: string;
  tech_stack?: string[];
}

interface EmployerOrg {
  id: string;
  name: string;
  verification_status: string;
  enriched_company?: EnrichedCompany | null;
}

interface RoleStats {
  draft: number;
  live: number;
  inReview: number;
  hires: number;
  total: number;
}

function getGreeting(): string {
  const h = new Date().getHours();
  if (h < 12) return 'Good morning';
  if (h < 17) return 'Good afternoon';
  return 'Good evening';
}

function getFirstName(email: string | undefined): string {
  if (!email) return 'there';
  const raw = email.split('@')[0].replace(/[._-]/g, ' ');
  return raw.charAt(0).toUpperCase() + raw.slice(1);
}

function computeStats(roles: EmployerRole[]): RoleStats {
  return {
    draft:    roles.filter((r) => r.status === 'draft').length,
    live:     roles.filter((r) => r.status === 'active').length,
    inReview: roles.filter((r) => (r.status as string) === 'pending_review').length,
    hires:    roles.filter((r) => r.status === 'filled').length,
    total:    roles.length,
  };
}

function StatPill({ label, value }: { label: string; value: number }) {
  return (
    <div className="flex flex-col items-center gap-0.5 px-4 py-3 min-w-[72px]">
      <span className="text-2xl font-bold text-foreground">{value}</span>
      <span className="text-xs text-muted-foreground font-medium">{label}</span>
    </div>
  );
}

export default function EmployerDashboard() {
  const { user } = useAuth();
  const router = useRouter();
  const [roles, setRoles] = useState<EmployerRole[]>([]);
  const [org, setOrg] = useState<EmployerOrg | null>(null);
  const [loading, setLoading] = useState(true);
  const [roleTitle, setRoleTitle] = useState('');
  const [creating, setCreating] = useState(false);
  const [createError, setCreateError] = useState<string | null>(null);

  useEffect(() => {
    async function load() {
      try {
        const [rolesData, orgData] = await Promise.all([
          apiClient<EmployerRole[]>('/api/employer/roles'),
          apiClient<EmployerOrg>('/api/employer/org/profile'),
        ]);
        setRoles(Array.isArray(rolesData) ? rolesData : []);
        setOrg(orgData as EmployerOrg);
      } catch (e) {
        debugError('Dashboard load failed:', e);
      } finally {
        setLoading(false);
      }
    }
    load();
  }, []);

  const handleCreateRole = async () => {
    if (!roleTitle.trim()) { setCreateError('Enter a role title.'); return; }
    setCreateError(null);
    setCreating(true);
    try {
      const role = await apiClient<{ id: string }>('/api/employer/roles', {
        method: 'POST',
        body: JSON.stringify({ title: roleTitle.trim() }),
      });
      router.push(`/employer/roles/${role.id}`);
    } catch (e) {
      debugError('Create role failed:', e);
      setCreateError('Could not create role. Please try again.');
    } finally {
      setCreating(false);
    }
  };

  const isVerified = org?.verification_status === 'verified';
  const firstName = getFirstName(user?.email);
  const stats = computeStats(roles);
  const isFirstTime = !loading && roles.length === 0;

  // Sort roles: active first, then draft, then others
  const sortedRoles = [...roles].sort((a, b) => {
    const order: Record<string, number> = { active: 0, draft: 1, pending_review: 2, filled: 3, closed: 4 };
    return (order[a.status] ?? 5) - (order[b.status] ?? 5);
  });

  if (loading) {
    return (
      <div className="flex flex-1 items-center justify-center p-8">
        <div className="auth-spinner w-6 h-6" />
      </div>
    );
  }

  return (
    <div className="flex flex-col gap-5 p-6 w-full h-full overflow-y-auto">

      {/* Header */}
      <div className="flex items-start justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-foreground">
            {getGreeting()}, {firstName} 👋
          </h1>
          {org?.name && (
            <p className="text-sm text-muted-foreground mt-0.5">{org.name}</p>
          )}
        </div>
        {!isFirstTime && (
          <Link href="/employer/roles/new">
            <Button size="sm" className="gap-1.5 shrink-0">
              <Plus size={14} />
              New role
            </Button>
          </Link>
        )}
      </div>

      {/* Verification banner */}
      {isVerified ? (
        <div className="flex items-center gap-3 px-4 py-3 bg-green-50 border border-green-200 rounded-lg">
          <ShieldCheck size={16} className="text-green-600 shrink-0" />
          <div>
            <span className="text-sm font-semibold text-green-800">Verified organization</span>
            <p className="text-xs text-green-700 mt-0.5">Candidate introductions are unlocked.</p>
          </div>
        </div>
      ) : (
        <div className="flex items-start gap-3 px-4 py-3 bg-amber-50 border border-amber-200 rounded-lg">
          <AlertCircle size={16} className="text-amber-600 shrink-0 mt-0.5" />
          <div>
            <span className="text-sm font-semibold text-amber-800">Verification pending</span>
            <p className="text-xs text-amber-700 mt-0.5">
              Candidate introductions unlock once verified.{' '}
              <a href="mailto:founders@trajectry.com" className="underline">Contact us</a> to complete.
            </p>
          </div>
        </div>
      )}

      {/* Company enrichment banner */}
      {org?.enriched_company && (org.enriched_company.size_band || org.enriched_company.funding_stage || (org.enriched_company.tech_stack?.length ?? 0) > 0) && (
        <div className="flex items-start gap-3 px-4 py-3 bg-primary/5 border border-primary/20 rounded-lg">
          <CheckCircle2 size={16} className="text-primary shrink-0 mt-0.5" />
          <div className="flex flex-col gap-0.5">
            <span className="text-sm font-semibold text-foreground">Company profile found</span>
            <p className="text-xs text-muted-foreground">
              {[
                org.enriched_company.funding_stage,
                org.enriched_company.size_band ? `${org.enriched_company.size_band} employees` : null,
                org.enriched_company.location,
                org.enriched_company.tech_stack?.slice(0, 3).join(', '),
              ].filter(Boolean).join(' · ')}
            </p>
            <p className="text-xs text-muted-foreground/70 mt-0.5">
              Arika will use this during role intake sessions.
            </p>
          </div>
        </div>
      )}

      {/* ── FIRST-TIME VIEW (S1-01) ── */}
      {isFirstTime ? (
        <div className="flex flex-col gap-4 py-4">
          <div>
            <h2 className="text-lg font-semibold text-foreground">Who are you looking to hire?</h2>
            <p className="text-sm text-muted-foreground mt-1">
              Enter a job title to get started. Arika will help you define the role.
            </p>
          </div>
          <div className="flex gap-3">
            <Input
              value={roleTitle}
              onChange={(e) => setRoleTitle(e.target.value)}
              placeholder="e.g. Senior Backend Engineer"
              className="flex-1"
              onKeyDown={(e) => { if (e.key === 'Enter') handleCreateRole(); }}
              autoFocus
              disabled={creating}
            />
            <Button onClick={handleCreateRole} disabled={creating || !roleTitle.trim()}>
              {creating ? 'Creating…' : 'Start with Arika'}
            </Button>
          </div>
          {createError && <p className="text-sm text-destructive">{createError}</p>}
          <Link
            href="/employer/roles/new"
            className="text-sm text-muted-foreground hover:text-foreground transition-colors self-start"
          >
            Or browse templates →
          </Link>
        </div>
      ) : (
        /* ── RETURNING USER VIEW (S1-02) ── */
        <>
          {/* Stats strip */}
          <div className="bg-card border border-border rounded-xl overflow-hidden">
            <div className="flex items-center justify-between px-5 pt-4 pb-2">
              <h2 className="text-sm font-semibold text-foreground">Active roles</h2>
              <Link href="/employer/roles" className="text-xs text-primary hover:underline font-medium">
                View all
              </Link>
            </div>
            <div className="flex divide-x divide-border border-t border-border">
              <StatPill label="Draft"     value={stats.draft} />
              <StatPill label="Live"      value={stats.live} />
              <StatPill label="In review" value={stats.inReview} />
              <StatPill label="Hires"     value={stats.hires} />
            </div>
          </div>

          {/* Role cards */}
          <div className="flex flex-col gap-3">
            {sortedRoles.slice(0, 5).map((role) => (
              <RoleCard key={role.id} role={role} />
            ))}
            {roles.length > 5 && (
              <Link
                href="/employer/roles"
                className="text-sm text-primary hover:underline text-center py-1"
              >
                View all {roles.length} roles →
              </Link>
            )}
          </div>

          {/* No active roles nudge */}
          {stats.live === 0 && stats.draft > 0 && (
            <div className="flex items-center gap-3 px-4 py-3 bg-muted/50 border border-border rounded-lg">
              <Users size={16} className="text-muted-foreground shrink-0" />
              <p className="text-sm text-muted-foreground">
                You have {stats.draft} draft role{stats.draft !== 1 ? 's' : ''} — complete the Arika intake to activate them.
              </p>
            </div>
          )}
        </>
      )}
    </div>
  );
}
