'use client';

import React, { useEffect, useState } from 'react';
import { useParams, useRouter } from 'next/navigation';
import { ArrowLeft, AlertCircle, CheckCircle2, Clock, XCircle, Pencil } from 'lucide-react';
import { apiClient } from '@/lib/apiClient';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { debugError } from '@/lib/debugLog';

interface EnrichedJD {
  title: string;
  seniority_level: string;
  employment_type: string;
  location: string;
  remote_policy: string;
  required_skills: string[];
  preferred_skills: string[];
  required_experience_years: number;
  required_industries: string[];
  salary_range: { min: number; max: number; currency: string } | null;
  key_responsibilities: string[];
  team_context: string | null;
  intake_branch: string;
  confidence: number;
}

interface EmployerRole {
  id: string;
  title: string;
  status: 'draft' | 'active' | 'filled' | 'closed';
  raw_jd: string | null;
  intake_branch: string | null;
  enriched_jd: EnrichedJD | null;
}

const STATUS_CONFIG = {
  draft:  { label: 'Draft',  icon: Clock,        className: 'bg-muted text-muted-foreground' },
  active: { label: 'Active', icon: CheckCircle2,  className: 'bg-green-100 text-green-700' },
  filled: { label: 'Filled', icon: CheckCircle2,  className: 'bg-blue-100 text-blue-700' },
  closed: { label: 'Closed', icon: XCircle,       className: 'bg-muted text-muted-foreground' },
};

export default function RoleDetailPage() {
  const params = useParams();
  const router = useRouter();
  const roleId = params?.roleId as string;

  const [role, setRole] = useState<EmployerRole | null>(null);
  const [loading, setLoading] = useState(true);
  const [editingTitle, setEditingTitle] = useState(false);
  const [titleDraft, setTitleDraft] = useState('');
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (!roleId) return;
    apiClient<EmployerRole>(`/api/employer/roles/${roleId}`)
      .then((r) => { setRole(r); setTitleDraft(r.title); })
      .catch((e) => { debugError('role fetch', e); router.replace('/employer/roles'); })
      .finally(() => setLoading(false));
  }, [roleId, router]);

  const saveTitle = async () => {
    if (!role || !titleDraft.trim() || titleDraft === role.title) {
      setEditingTitle(false);
      return;
    }
    setSaving(true);
    try {
      const updated = await apiClient<EmployerRole>(`/api/employer/roles/${roleId}`, {
        method: 'PATCH',
        body: JSON.stringify({ title: titleDraft.trim() }),
      });
      setRole(updated);
    } catch (e) {
      debugError('role title save', e);
    } finally {
      setSaving(false);
      setEditingTitle(false);
    }
  };

  if (loading) {
    return (
      <div className="flex flex-1 items-center justify-center">
        <div className="auth-spinner w-6 h-6" />
      </div>
    );
  }

  if (!role) return null;

  const status = STATUS_CONFIG[role.status];
  const StatusIcon = status.icon;

  return (
    <div className="flex flex-col flex-1 p-6 gap-6 max-w-3xl">
      <div className="flex items-center gap-3">
        <Button variant="ghost" size="icon" className="shrink-0" onClick={() => router.push('/employer/roles')}>
          <ArrowLeft size={18} />
        </Button>
        <span className="text-sm text-muted-foreground">Roles</span>
      </div>

      {/* Header */}
      <div className="flex items-start gap-3">
        <div className="flex-1 min-w-0">
          {editingTitle ? (
            <div className="flex gap-2">
              <input
                autoFocus
                value={titleDraft}
                onChange={(e) => setTitleDraft(e.target.value)}
                onBlur={saveTitle}
                onKeyDown={(e) => { if (e.key === 'Enter') saveTitle(); if (e.key === 'Escape') setEditingTitle(false); }}
                className="flex-1 text-xl font-semibold bg-transparent border-b border-primary outline-none"
                disabled={saving}
              />
            </div>
          ) : (
            <div className="flex items-center gap-2 group">
              <h1 className="text-xl font-semibold text-foreground">{role.title}</h1>
              <button
                onClick={() => setEditingTitle(true)}
                className="opacity-0 group-hover:opacity-100 transition-opacity text-muted-foreground hover:text-foreground"
                aria-label="Edit title"
              >
                <Pencil size={14} />
              </button>
            </div>
          )}
        </div>
        <span className={`inline-flex items-center gap-1.5 text-xs font-medium px-2.5 py-1 rounded-full shrink-0 ${status.className}`}>
          <StatusIcon size={12} />
          {status.label}
        </span>
      </div>

      {/* Enriched JD — present */}
      {role.enriched_jd ? (
        <div className="flex flex-col gap-5">
          <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
            {[
              { label: 'Seniority', value: role.enriched_jd.seniority_level },
              { label: 'Type', value: role.enriched_jd.employment_type.replace('_', ' ') },
              { label: 'Location', value: role.enriched_jd.location },
              { label: 'Remote', value: role.enriched_jd.remote_policy },
            ].map(({ label, value }) => (
              <div key={label} className="bg-muted/50 rounded-lg p-3">
                <p className="text-xs text-muted-foreground mb-1">{label}</p>
                <p className="text-sm font-medium text-foreground capitalize">{value}</p>
              </div>
            ))}
          </div>

          {role.enriched_jd.required_experience_years > 0 && (
            <div>
              <p className="text-xs font-medium text-muted-foreground mb-2">Experience</p>
              <p className="text-sm text-foreground">{role.enriched_jd.required_experience_years}+ years</p>
            </div>
          )}

          {role.enriched_jd.required_skills.length > 0 && (
            <div>
              <p className="text-xs font-medium text-muted-foreground mb-2">Required skills</p>
              <div className="flex flex-wrap gap-1.5">
                {role.enriched_jd.required_skills.map((s) => (
                  <Badge key={s} variant="secondary">{s}</Badge>
                ))}
              </div>
            </div>
          )}

          {role.enriched_jd.preferred_skills.length > 0 && (
            <div>
              <p className="text-xs font-medium text-muted-foreground mb-2">Preferred skills</p>
              <div className="flex flex-wrap gap-1.5">
                {role.enriched_jd.preferred_skills.map((s) => (
                  <Badge key={s} variant="outline">{s}</Badge>
                ))}
              </div>
            </div>
          )}

          {role.enriched_jd.key_responsibilities.length > 0 && (
            <div>
              <p className="text-xs font-medium text-muted-foreground mb-2">Key responsibilities</p>
              <ul className="flex flex-col gap-1.5">
                {role.enriched_jd.key_responsibilities.map((r, i) => (
                  <li key={i} className="flex gap-2 text-sm text-foreground">
                    <span className="text-muted-foreground shrink-0">·</span>
                    {r}
                  </li>
                ))}
              </ul>
            </div>
          )}

          {role.enriched_jd.team_context && (
            <div>
              <p className="text-xs font-medium text-muted-foreground mb-2">Team context</p>
              <p className="text-sm text-foreground">{role.enriched_jd.team_context}</p>
            </div>
          )}
        </div>
      ) : (
        /* Enriched JD — null: intake needed (ISSUE-12 fix) */
        <div className="flex flex-col items-center gap-4 py-12 text-center bg-muted/30 rounded-xl border border-dashed border-border">
          <AlertCircle size={28} className="text-amber-500" />
          <div>
            <p className="font-medium text-foreground">Role requirements not defined yet</p>
            <p className="text-sm text-muted-foreground mt-1 max-w-xs">
              Talk to Arika to define this role. She'll extract skills, experience, location, and more.
            </p>
          </div>
          {/* TalkToArikaButton placeholder — wired in Story 6 */}
          <Button size="sm" disabled className="opacity-50">
            Talk to Arika — coming soon
          </Button>
        </div>
      )}
    </div>
  );
}
