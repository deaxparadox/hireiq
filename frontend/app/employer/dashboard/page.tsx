'use client';

import React, { useEffect, useState } from 'react';
import Link from 'next/link';
import { Briefcase, Users, Clock, CheckCircle, Plus, ArrowRight, AlertCircle } from 'lucide-react';
import { apiClient } from '@/lib/apiClient';
import { debugError } from '@/lib/debugLog';

interface DashboardStats {
  active_roles: number;
  total_matched_candidates: number;
  pending_interests: number;
  accepted_interests: number;
  verification_status: string;
}

function StatCard({
  label,
  value,
  icon,
  href,
}: {
  label: string;
  value: number;
  icon: React.ReactNode;
  href?: string;
}) {
  const inner = (
    <div className="flex items-start justify-between p-5 bg-card rounded-lg border border-border-light hover:border-primary/30 transition-colors">
      <div>
        <p className="text-xs font-medium text-muted-foreground uppercase tracking-wide mb-1">{label}</p>
        <p className="text-2xl font-semibold text-foreground">{value}</p>
      </div>
      <div className="text-muted-foreground mt-0.5">{icon}</div>
    </div>
  );
  return href ? <Link href={href} className="block">{inner}</Link> : inner;
}

function ChecklistItem({ done, label }: { done: boolean; label: string }) {
  return (
    <li className="flex items-center gap-2 text-sm">
      {done ? (
        <CheckCircle size={15} className="text-green-500 shrink-0" />
      ) : (
        <div className="w-[15px] h-[15px] rounded-full border-2 border-border shrink-0" />
      )}
      <span className={done ? 'text-muted-foreground line-through' : 'text-foreground'}>{label}</span>
    </li>
  );
}

export default function EmployerDashboard() {
  const [stats, setStats] = useState<DashboardStats>({
    active_roles: 0,
    total_matched_candidates: 0,
    pending_interests: 0,
    accepted_interests: 0,
    verification_status: 'pending_review',
  });
  const [loading, setLoading] = useState(true);
  const [fetchError, setFetchError] = useState<string | null>(null);

  useEffect(() => {
    async function load() {
      try {
        const [roles, org] = await Promise.all([
          apiClient<Array<{ status: string }>>('/api/employer/roles'),
          apiClient<{ verification_status?: string }>('/api/employer/org/profile'),
        ]);
        const activeRoles = Array.isArray(roles)
          ? roles.filter((r) => r.status === 'active').length
          : 0;
        setStats((prev) => ({
          ...prev,
          active_roles: activeRoles,
          verification_status:
            (org as { verification_status?: string })?.verification_status ?? 'pending_review',
        }));
      } catch (e) {
        debugError('Dashboard load failed:', e);
        setFetchError('Could not load dashboard');
      } finally {
        setLoading(false);
      }
    }
    load();
  }, []);

  const isVerified = stats.verification_status === 'verified';

  if (loading) {
    return (
      <div className="flex flex-1 items-center justify-center p-8">
        <div className="auth-spinner w-6 h-6" />
      </div>
    );
  }

  return (
    <div className="flex flex-col gap-6 p-6 max-w-4xl">

      {!isVerified && (
        <div className="flex items-start gap-3 px-4 py-3 bg-amber-50 border border-amber-200 rounded-lg text-sm text-amber-800">
          <AlertCircle size={16} className="shrink-0 mt-0.5" />
          <div>
            <span className="font-medium">Verification pending. </span>
            Candidate introductions are unlocked once your account is verified.
            Contact us to complete verification.
          </div>
        </div>
      )}

      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        <StatCard
          label="Active roles"
          value={stats.active_roles}
          icon={<Briefcase size={20} />}
          href="/employer/roles"
        />
        <StatCard
          label="Candidates matched"
          value={stats.total_matched_candidates}
          icon={<Users size={20} />}
          href="/employer/candidates"
        />
        <StatCard
          label="Pending interests"
          value={stats.pending_interests}
          icon={<Clock size={20} />}
        />
        <StatCard
          label="Accepted"
          value={stats.accepted_interests}
          icon={<CheckCircle size={20} />}
        />
      </div>

      <div className="bg-card border border-border-light rounded-lg p-5">
        <h2 className="text-sm font-semibold text-foreground mb-3">Getting started</h2>
        <ul className="flex flex-col gap-2">
          <ChecklistItem done label="Create your employer account" />
          <ChecklistItem done={stats.active_roles > 0} label="Post your first role" />
          <ChecklistItem done={isVerified} label="Get your account verified" />
          <ChecklistItem
            done={stats.total_matched_candidates > 0}
            label="Review matched candidates"
          />
          <ChecklistItem
            done={stats.accepted_interests > 0}
            label="Make your first introduction"
          />
        </ul>
      </div>

      <div className="flex flex-col gap-2">
        <h2 className="text-sm font-semibold text-foreground">Quick actions</h2>
        <div className="flex gap-3 flex-wrap">
          <Link
            href="/employer/roles"
            className="flex items-center gap-2 px-4 py-2 bg-primary text-primary-foreground text-sm font-medium rounded-lg hover:bg-primary/90 transition-colors"
          >
            <Plus size={15} />
            Post a role
          </Link>
          <Link
            href="/employer/candidates"
            className="flex items-center gap-2 px-4 py-2 bg-secondary text-secondary-foreground text-sm font-medium rounded-lg hover:bg-secondary/80 transition-colors"
          >
            View candidates
            <ArrowRight size={15} />
          </Link>
        </div>
      </div>

      {fetchError && <p className="text-xs text-destructive">{fetchError}</p>}
    </div>
  );
}
