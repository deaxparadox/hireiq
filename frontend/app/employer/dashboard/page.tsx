'use client';

import React, { useEffect, useState } from 'react';
import Link from 'next/link';
import { ShieldCheck, AlertCircle, ArrowRight, CheckCircle2, Circle } from 'lucide-react';
import { apiClient } from '@/lib/apiClient';
import { useAuth } from '@/hooks/useAuth';
import { debugError } from '@/lib/debugLog';

interface EmployerRole {
  id: string;
  status: 'draft' | 'pending_review' | 'active' | 'paused' | 'filled' | 'closed';
}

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
  verified_at?: string | null;
  enriched_company?: EnrichedCompany | null;
}

interface TeamMember {
  id: string;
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

function computeRoleStats(roles: EmployerRole[]): RoleStats {
  return {
    draft: roles.filter((r) => r.status === 'draft').length,
    live: roles.filter((r) => r.status === 'active' || r.status === 'paused').length,
    inReview: roles.filter((r) => r.status === 'pending_review').length,
    hires: roles.filter((r) => r.status === 'filled').length,
    total: roles.length,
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

function ChecklistRow({ done, label }: { done: boolean; label: string }) {
  return (
    <li className="flex items-center gap-3 py-2.5 border-b border-border last:border-0">
      {done ? (
        <CheckCircle2 size={18} className="text-green-500 shrink-0" />
      ) : (
        <Circle size={18} className="text-border shrink-0" />
      )}
      <span className={`text-sm ${done ? 'text-muted-foreground line-through' : 'text-foreground'}`}>
        {label}
      </span>
      {!done && <ArrowRight size={14} className="ml-auto text-muted-foreground shrink-0" />}
    </li>
  );
}

export default function EmployerDashboard() {
  const { user } = useAuth();
  const [roles, setRoles] = useState<EmployerRole[]>([]);
  const [org, setOrg] = useState<EmployerOrg | null>(null);
  const [teamCount, setTeamCount] = useState(0);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    async function load() {
      try {
        const [rolesData, orgData, teamData] = await Promise.all([
          apiClient<EmployerRole[]>('/api/employer/roles'),
          apiClient<EmployerOrg>('/api/employer/org/profile'),
          apiClient<TeamMember[]>('/api/employer/team').catch(() => []),
        ]);
        setRoles(Array.isArray(rolesData) ? rolesData : []);
        setOrg(orgData as EmployerOrg);
        setTeamCount(Array.isArray(teamData) ? (teamData as TeamMember[]).length : 0);
      } catch (e) {
        debugError('Dashboard load failed:', e);
      } finally {
        setLoading(false);
      }
    }
    load();
  }, []);

  const stats = computeRoleStats(roles);
  const isVerified = org?.verification_status === 'verified';
  const firstName = getFirstName(user?.email);

  const checklist = [
    { label: 'Create your employer account', done: true },
    { label: 'Invite teammates', done: teamCount > 1 },
    { label: 'Create your first role', done: stats.total > 0 },
    { label: 'Review privacy settings', done: false },
    { label: 'Add billing information', done: false },
  ];
  const completedCount = checklist.filter((c) => c.done).length;
  const progressPct = Math.round((completedCount / checklist.length) * 100);

  if (loading) {
    return (
      <div className="flex flex-1 items-center justify-center p-8">
        <div className="auth-spinner w-6 h-6" />
      </div>
    );
  }

  return (
    <div className="flex flex-col gap-5 p-6 w-full h-full overflow-y-auto">

      {/* Greeting + org */}
      <div className="flex items-start justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-foreground">
            {getGreeting()}, {firstName} 👋
          </h1>
          {org?.name && (
            <p className="text-sm text-muted-foreground mt-0.5">{org.name}</p>
          )}
        </div>
      </div>

      {/* Verification banner */}
      {isVerified ? (
        <div className="flex items-center gap-3 px-4 py-3 bg-green-50 border border-green-200 rounded-lg">
          <ShieldCheck size={16} className="text-green-600 shrink-0" />
          <div>
            <span className="text-sm font-semibold text-green-800">Verified organization</span>
            <p className="text-xs text-green-700 mt-0.5">
              Your organization is verified. Candidate introductions are unlocked.
            </p>
          </div>
        </div>
      ) : (
        <div className="flex items-start gap-3 px-4 py-3 bg-amber-50 border border-amber-200 rounded-lg">
          <AlertCircle size={16} className="text-amber-600 shrink-0 mt-0.5" />
          <div>
            <span className="text-sm font-semibold text-amber-800">Verification pending</span>
            <p className="text-xs text-amber-700 mt-0.5">
              Candidate introductions are unlocked once your account is verified. Contact us to complete verification.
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
              Arika will use this context during role intake sessions.
            </p>
          </div>
        </div>
      )}

      {/* Active roles breakdown */}
      <div className="bg-card border border-border rounded-xl overflow-hidden">
        <div className="flex items-center justify-between px-5 pt-4 pb-2">
          <h2 className="text-sm font-semibold text-foreground">Active roles</h2>
          <Link href="/employer/roles" className="text-xs text-primary hover:underline font-medium">
            View all
          </Link>
        </div>
        <div className="flex divide-x divide-border border-t border-border">
          <StatPill label="Draft" value={stats.draft} />
          <StatPill label="Live" value={stats.live} />
          <StatPill label="In review" value={stats.inReview} />
          <StatPill label="Hires" value={stats.hires} />
        </div>
      </div>

      {/* Onboarding checklist */}
      <div className="bg-card border border-border rounded-xl p-5">
        <div className="flex items-center justify-between mb-3">
          <h2 className="text-sm font-semibold text-foreground">Onboarding checklist</h2>
          <span className="text-xs text-muted-foreground font-medium">
            {completedCount}/{checklist.length} completed
          </span>
        </div>

        {/* Progress bar */}
        <div className="w-full h-1.5 bg-border rounded-full mb-4 overflow-hidden">
          <div
            className="h-full bg-primary rounded-full transition-all duration-500"
            style={{ width: `${progressPct}%` }}
          />
        </div>

        <ul className="flex flex-col">
          {checklist.map((item) => (
            <ChecklistRow key={item.label} done={item.done} label={item.label} />
          ))}
        </ul>
      </div>

      {/* Continue hiring CTA */}
      <div className="bg-primary rounded-xl p-5 flex items-center justify-between gap-4">
        <div>
          <h2 className="text-sm font-semibold text-primary-foreground">Continue hiring</h2>
          <p className="text-xs text-primary-foreground/70 mt-0.5">
            {stats.total > 0
              ? 'Pick up where you left off or create a new role.'
              : 'Create your first role to start hiring.'}
          </p>
        </div>
        <Link
          href="/employer/roles"
          className="flex items-center gap-2 px-4 py-2 bg-white text-primary text-sm font-semibold rounded-lg hover:bg-white/90 transition-colors shrink-0"
        >
          Go to roles
          <ArrowRight size={14} />
        </Link>
      </div>

    </div>
  );
}
