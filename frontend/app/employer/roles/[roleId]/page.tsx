'use client';

import React, { useEffect, useState } from 'react';
import { useParams, useRouter } from 'next/navigation';
import Image from 'next/image';
import Link from 'next/link';
import { ArrowLeft, Pencil, XCircle, DollarSign, Target, TrendingUp, FileText, MapPin, Rocket, CheckCircle2, X, Users, Star, ArrowRight, Share2, History, Check } from 'lucide-react';
import { apiClient } from '@/lib/apiClient';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { AnimatePresence, motion } from 'framer-motion';
import { debugError } from '@/lib/debugLog';
import { TalkToArikaButton } from '@/components/employer/TalkToArikaButton';

interface SalaryRange {
  min?: number;
  max?: number;
  currency?: string;
}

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
  salary_range: SalaryRange | null;
  key_responsibilities: string[];
  dealbreakers: string[];
  culture_signals: string[];
  team_context: string | null;
  first_90_days: string | null;
  what_great_looks_like: string | null;
  intake_branch: string;
  confidence: number;
}

interface EmployerRole {
  id: string;
  title: string;
  status: 'draft' | 'pending_review' | 'active' | 'paused' | 'filled' | 'closed';
  raw_jd: string | null;
  intake_branch: string | null;
  enriched_jd: EnrichedJD | null;
}

const STATUS_CONFIG: Record<EmployerRole['status'], { label: string; badgeClass: string }> = {
  draft:          { label: 'Draft',             badgeClass: 'bg-muted text-muted-foreground' },
  pending_review: { label: 'Ready for review',  badgeClass: 'bg-green-100 text-green-700' },
  active:         { label: 'Live',              badgeClass: 'bg-green-100 text-green-700' },
  paused:         { label: 'Paused',            badgeClass: 'bg-amber-100 text-amber-700' },
  filled:         { label: 'Filled',            badgeClass: 'bg-blue-100 text-blue-700' },
  closed:         { label: 'Closed',            badgeClass: 'bg-muted text-muted-foreground' },
};

function formatSalary(range: SalaryRange): string {
  const fmt = (n: number) =>
    new Intl.NumberFormat('en-US', { style: 'currency', currency: range.currency ?? 'USD', maximumFractionDigits: 0 }).format(n);
  if (range.min && range.max) return `${fmt(range.min)} – ${fmt(range.max)}`;
  if (range.min) return `From ${fmt(range.min)}`;
  if (range.max) return `Up to ${fmt(range.max)}`;
  return '—';
}

function SectionHeader({ icon, title }: { icon: React.ReactNode; title: string }) {
  return (
    <div className="flex items-center gap-2 mb-3">
      <span className="text-muted-foreground">{icon}</span>
      <h3 className="text-sm font-semibold text-foreground">{title}</h3>
    </div>
  );
}

export default function RoleDetailPage() {
  const params = useParams();
  const router = useRouter();
  const roleId = params?.roleId as string;

  const [role, setRole] = useState<EmployerRole | null>(null);
  const [loading, setLoading] = useState(true);
  const [editingTitle, setEditingTitle] = useState(false);
  const [titleDraft, setTitleDraft] = useState('');
  const [saving, setSaving] = useState(false);
  const [statusUpdating, setStatusUpdating] = useState(false);
  const [editBriefOpen, setEditBriefOpen] = useState(false);
  const [briefDraft, setBriefDraft] = useState<Partial<EnrichedJD>>({});
  const [roleTitleDraft, setRoleTitleDraft] = useState('');
  const [skillInput, setSkillInput] = useState('');
  const [prefSkillInput, setPrefSkillInput] = useState('');
  const [savingBrief, setSavingBrief] = useState(false);
  const [poolPreview, setPoolPreview] = useState<{ total_matches: number; strong_matches: number; average_experience_years: number; top_skills: string[] } | null>(null);
  const [poolPreviewLoading, setPoolPreviewLoading] = useState(false);
  const [gapAnalysis, setGapAnalysis] = useState<{ missing_fields: {field:string;importance:string;suggestion:string}[]; concerns: {issue:string;suggestion:string}[] } | null>(null);
  const [suggestions, setSuggestions] = useState<{id:string;field_name:string;suggested_value:string;note:string;suggested_by_email:string;status:string}[]>([]);
  const [changeLog, setChangeLog] = useState<{id:string;field_name:string;old_value:string;new_value:string;change_type:string;user_email:string;created_at:string}[]>([]);
  const [showChangeLog, setShowChangeLog] = useState(false);
  const [shareEmail, setShareEmail] = useState('');
  const [sharing, setSharing] = useState(false);
  const [showShareInput, setShowShareInput] = useState(false);

  useEffect(() => {
    if (!roleId) return;
    apiClient<EmployerRole>(`/api/employer/roles/${roleId}`)
      .then((r) => { setRole(r); setTitleDraft(r.title); })
      .catch((e) => { debugError('role fetch', e); router.replace('/employer/roles'); })
      .finally(() => setLoading(false));
  }, [roleId, router]);

  // Fetch gap analysis once when JD first exists (S3-03)
  useEffect(() => {
    if (!role?.raw_jd || !roleId || gapAnalysis) return;
    apiClient<{ missing_fields: {field:string;importance:string;suggestion:string}[]; concerns: {issue:string;suggestion:string}[] }>(
      `/api/employer/roles/${roleId}/gap-analysis`
    )
      .then(setGapAnalysis)
      .catch(() => {});
  }, [roleId, role?.raw_jd, gapAnalysis]);

  // Fetch suggestions + change log when JD exists (S3-05/S3-06)
  useEffect(() => {
    if (!role?.enriched_jd || !roleId) return;
    apiClient<typeof suggestions>(`/api/employer/roles/${roleId}/suggestions`)
      .then(setSuggestions).catch(() => {});
    apiClient<typeof changeLog>(`/api/employer/roles/${roleId}/change-log`)
      .then(setChangeLog).catch(() => {});
  }, [roleId, role?.enriched_jd]);

  const handleShareForReview = async () => {
    if (!shareEmail.trim() || !role) return;
    setSharing(true);
    try {
      await apiClient(`/api/employer/roles/${roleId}/share-for-review`, {
        method: 'POST',
        body: JSON.stringify({ reviewer_emails: [shareEmail.trim()], role_title: role.title }),
      });
      setRole((r) => r ? { ...r, status: 'pending_review' } : r);
      setShareEmail('');
      setShowShareInput(false);
    } catch { } finally { setSharing(false); }
  };

  const handleFinalize = async () => {
    if (!confirm('Finalize this JD and go active?')) return;
    try {
      await apiClient(`/api/employer/roles/${roleId}/finalize`, { method: 'POST', body: '{}' });
      setRole((r) => r ? { ...r, status: 'active' } : r);
    } catch { }
  };

  const handleResolveSuggestion = async (id: string, action: 'accept' | 'reject') => {
    await apiClient(`/api/employer/roles/${roleId}/suggestions/${id}`, {
      method: 'PATCH',
      body: JSON.stringify({ action }),
    });
    setSuggestions((prev) => prev.map((s) => s.id === id ? { ...s, status: action === 'accept' ? 'accepted' : 'rejected' } : s));
  };

  // Fetch pool preview when JD exists; re-fetch after edit brief save (S2-01/S2-03)
  useEffect(() => {
    if (!role?.enriched_jd || !roleId) return;
    setPoolPreviewLoading(true);
    apiClient<{ total_matches: number; strong_matches: number; average_experience_years: number; top_skills: string[] }>(
      `/api/employer/roles/${roleId}/pool-preview`
    )
      .then(setPoolPreview)
      .catch(() => setPoolPreview(null))
      .finally(() => setPoolPreviewLoading(false));
  }, [roleId, role?.enriched_jd]);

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

  const fillRole = async () => {
    if (!role || !confirm('Mark this role as filled? This will remove it from active search.')) return;
    setStatusUpdating(true);
    try {
      const updated = await apiClient<EmployerRole>(`/api/employer/roles/${roleId}/fill`, {
        method: 'POST',
        body: JSON.stringify({}),
      });
      setRole(updated);
    } catch (e) {
      debugError('role fill', e);
    } finally {
      setStatusUpdating(false);
    }
  };

  const closeRole = async () => {
    if (!role || !confirm('Close this role without a hire?')) return;
    setStatusUpdating(true);
    try {
      const updated = await apiClient<EmployerRole>(`/api/employer/roles/${roleId}/close`, {
        method: 'POST',
        body: JSON.stringify({}),
      });
      setRole(updated);
    } catch (e) {
      debugError('role close', e);
    } finally {
      setStatusUpdating(false);
    }
  };

  const updateStatus = async (newStatus: 'pending_review' | 'active') => {
    if (!role) return;
    setStatusUpdating(true);
    try {
      const updated = await apiClient<EmployerRole>(`/api/employer/roles/${roleId}`, {
        method: 'PATCH',
        body: JSON.stringify({ status: newStatus }),
      });
      setRole(updated);
    } catch (e) {
      debugError('role status update', e);
    } finally {
      setStatusUpdating(false);
    }
  };

  const openEditBrief = () => {
    if (!role?.enriched_jd) return;
    setRoleTitleDraft(role.title);
    setBriefDraft({
      location: role.enriched_jd.location,
      seniority_level: role.enriched_jd.seniority_level,
      employment_type: role.enriched_jd.employment_type,
      remote_policy: role.enriched_jd.remote_policy,
      required_skills: [...role.enriched_jd.required_skills],
      preferred_skills: [...role.enriched_jd.preferred_skills],
      required_experience_years: role.enriched_jd.required_experience_years,
    });
    setSkillInput('');
    setPrefSkillInput('');
    setEditBriefOpen(true);
  };

  const saveBrief = async () => {
    if (!role) return;
    setSavingBrief(true);
    try {
      const updated = await apiClient<EmployerRole>(`/api/employer/roles/${roleId}`, {
        method: 'PATCH',
        body: JSON.stringify({
          ...(roleTitleDraft.trim() && roleTitleDraft.trim() !== role?.title ? { title: roleTitleDraft.trim() } : {}),
          enriched_jd_updates: briefDraft,
        }),
      });
      setRole(updated);
      setEditBriefOpen(false);
      // Re-fetch pool preview after JD changes (S2-03 real-time calibration)
      if (updated.enriched_jd && roleId) {
        setTimeout(() => {
          apiClient<{ total_matches: number; strong_matches: number; average_experience_years: number; top_skills: string[] }>(
            `/api/employer/roles/${roleId}/pool-preview`
          )
            .then(setPoolPreview)
            .catch(() => {});
        }, 500);
      }
    } catch (e) {
      debugError('brief save', e);
    } finally {
      setSavingBrief(false);
    }
  };

  const addSkill = (list: 'required' | 'preferred') => {
    const val = list === 'required' ? skillInput.trim() : prefSkillInput.trim();
    if (!val) return;
    const key = list === 'required' ? 'required_skills' : 'preferred_skills';
    const current = (briefDraft[key] as string[]) ?? [];
    if (!current.includes(val)) setBriefDraft((p) => ({ ...p, [key]: [...current, val] }));
    list === 'required' ? setSkillInput('') : setPrefSkillInput('');
  };

  const removeSkill = (list: 'required' | 'preferred', skill: string) => {
    const key = list === 'required' ? 'required_skills' : 'preferred_skills';
    setBriefDraft((p) => ({ ...p, [key]: ((p[key] as string[]) ?? []).filter((s) => s !== skill) }));
  };

  if (loading) {
    return (
      <div className="flex flex-1 items-center justify-center">
        <div className="auth-spinner w-6 h-6" />
      </div>
    );
  }

  if (!role) return null;

  const statusCfg = STATUS_CONFIG[role.status];
  const jd = role.enriched_jd;

  const marketIntel = [
    jd?.what_great_looks_like,
    ...(jd?.culture_signals ?? []),
  ].filter(Boolean).join(' ');

  return (
    <div className="flex flex-col flex-1 p-6 gap-6 w-full h-full overflow-y-auto">

      {/* Back */}
      <Link
        href="/employer/roles"
        className="inline-flex items-center gap-2 text-sm text-muted-foreground hover:text-foreground transition-colors w-fit"
      >
        <ArrowLeft size={16} />
        Roles
      </Link>

      {/* Title + status */}
      <div className="flex items-start gap-3">
        <div className="flex-1 min-w-0">
          {editingTitle ? (
            <input
              autoFocus
              value={titleDraft}
              onChange={(e) => setTitleDraft(e.target.value)}
              onBlur={saveTitle}
              onKeyDown={(e) => { if (e.key === 'Enter') saveTitle(); if (e.key === 'Escape') setEditingTitle(false); }}
              className="w-full text-xl font-bold bg-transparent border-b border-primary outline-none text-foreground"
              disabled={saving}
            />
          ) : (
            <div className="flex items-center gap-2 group">
              <h1 className="text-xl font-bold text-foreground">{role.title}</h1>
              <button
                onClick={() => setEditingTitle(true)}
                className="opacity-0 group-hover:opacity-100 transition-opacity text-muted-foreground hover:text-foreground"
                aria-label="Edit title"
              >
                <Pencil size={14} />
              </button>
            </div>
          )}

          {jd && (
            <p className="text-sm text-muted-foreground mt-1 flex items-center gap-1.5">
              <MapPin size={13} className="shrink-0" />
              {[jd.location, jd.employment_type?.replace('_', '-')].filter(Boolean).join(' · ')}
            </p>
          )}
        </div>

        <div className="flex items-center gap-2 shrink-0 flex-wrap">
          {jd && (
            <Button variant="outline" size="sm" onClick={openEditBrief} className="gap-1.5 text-xs h-8">
              <Pencil size={12} />
              Edit brief
            </Button>
          )}
          {jd && role.status !== 'pending_review' && (
            <Button variant="outline" size="sm" onClick={() => setShowShareInput((v) => !v)} className="gap-1.5 text-xs h-8">
              <Share2 size={12} />
              Share for review
            </Button>
          )}
          {role.status === 'pending_review' && (
            <Button size="sm" onClick={handleFinalize} className="gap-1.5 text-xs h-8">
              <Check size={12} />
              Finalize JD
            </Button>
          )}
          <span className={`inline-flex items-center text-xs font-medium px-2.5 py-1 rounded-full ${statusCfg.badgeClass}`}>
            {statusCfg.label}
          </span>
        </div>
      </div>

      {/* Pool preview (S2-02) — shown when enriched_jd exists */}
      {jd && (
        <div className="bg-card border border-border rounded-xl p-5">
          {poolPreviewLoading ? (
            <div className="space-y-2 animate-pulse">
              <div className="h-4 w-1/3 rounded bg-muted" />
              <div className="h-6 w-1/2 rounded bg-muted" />
              <div className="h-4 w-2/3 rounded bg-muted" />
            </div>
          ) : poolPreview ? (
            <div className="flex items-start justify-between gap-4">
              <div className="flex flex-col gap-3">
                <div className="flex items-center gap-4">
                  <div>
                    <p className="text-2xl font-bold text-foreground">{poolPreview.total_matches}</p>
                    <p className="text-xs text-muted-foreground">candidates match</p>
                  </div>
                  <div>
                    <p className="text-2xl font-bold text-primary">{poolPreview.strong_matches}</p>
                    <p className="text-xs text-muted-foreground">strong matches (85%+)</p>
                  </div>
                  {poolPreview.average_experience_years > 0 && (
                    <div>
                      <p className="text-2xl font-bold text-foreground">{poolPreview.average_experience_years}</p>
                      <p className="text-xs text-muted-foreground">avg years exp</p>
                    </div>
                  )}
                </div>
                {poolPreview.top_skills.length > 0 && (
                  <div className="flex flex-wrap gap-1.5">
                    {poolPreview.top_skills.map((s) => (
                      <Badge key={s} variant="secondary" className="text-xs">{s}</Badge>
                    ))}
                  </div>
                )}
              </div>
              <Link
                href={`/employer/candidates?role=${roleId}`}
                className="flex items-center gap-1 text-sm text-primary hover:underline shrink-0"
              >
                See top candidates <ArrowRight size={14} />
              </Link>
            </div>
          ) : null}
        </div>
      )}

      {/* Gap analysis (S3-03) — shown when there are findings */}
      {jd && gapAnalysis && (gapAnalysis.missing_fields.length > 0 || gapAnalysis.concerns.length > 0) && (
        <div className="bg-amber-50 border border-amber-200 rounded-xl p-5">
          <p className="text-sm font-semibold text-amber-800 mb-3">JD gaps detected</p>
          <div className="flex flex-col gap-2">
            {gapAnalysis.missing_fields.map((g, i) => (
              <div key={i} className="flex items-start gap-2">
                <span className={`text-xs font-medium px-1.5 py-0.5 rounded shrink-0 ${
                  g.importance === 'high' ? 'bg-red-100 text-red-700' : 'bg-amber-100 text-amber-700'
                }`}>{g.importance}</span>
                <div>
                  <span className="text-xs font-medium text-foreground capitalize">{g.field.replace(/_/g, ' ')}</span>
                  {g.suggestion && <p className="text-xs text-muted-foreground mt-0.5">{g.suggestion}</p>}
                </div>
                <button
                  onClick={openEditBrief}
                  className="ml-auto text-xs text-primary hover:underline shrink-0"
                >
                  Fill
                </button>
              </div>
            ))}
            {gapAnalysis.concerns.map((c, i) => (
              <div key={`c${i}`} className="flex items-start gap-2">
                <span className="text-xs font-medium px-1.5 py-0.5 rounded shrink-0 bg-orange-100 text-orange-700">concern</span>
                <div>
                  <p className="text-xs text-foreground">{c.issue}</p>
                  {c.suggestion && <p className="text-xs text-muted-foreground mt-0.5">{c.suggestion}</p>}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Share for review inline input (S3-04) */}
      {showShareInput && (
        <div className="bg-card border border-border rounded-xl p-4 flex items-center gap-2">
          <input
            type="email"
            placeholder="Reviewer email address"
            value={shareEmail}
            onChange={(e) => setShareEmail(e.target.value)}
            onKeyDown={(e) => { if (e.key === 'Enter') void handleShareForReview(); }}
            className="flex-1 text-sm bg-background border border-border rounded-lg px-3 py-2 outline-none focus:border-primary"
          />
          <Button size="sm" onClick={handleShareForReview} disabled={sharing || !shareEmail.trim()}>
            {sharing ? '…' : 'Send'}
          </Button>
          <Button variant="outline" size="sm" onClick={() => setShowShareInput(false)}>Cancel</Button>
        </div>
      )}

      {/* Pending suggestions from reviewers (S3-05) */}
      {suggestions.filter((s) => s.status === 'pending').length > 0 && (
        <div className="bg-card border border-border rounded-xl p-5">
          <p className="text-sm font-semibold text-foreground mb-3">Reviewer suggestions</p>
          <div className="flex flex-col gap-2">
            {suggestions.filter((s) => s.status === 'pending').map((s) => (
              <div key={s.id} className="flex items-start gap-3 border border-border rounded-lg p-3">
                <div className="flex-1 min-w-0">
                  <p className="text-xs font-medium text-muted-foreground capitalize">{s.field_name.replace(/_/g, ' ')}</p>
                  <p className="text-sm text-foreground mt-0.5">{s.suggested_value}</p>
                  {s.note && <p className="text-xs text-muted-foreground mt-0.5 italic">{s.note}</p>}
                  <p className="text-xs text-muted-foreground mt-1">by {s.suggested_by_email}</p>
                </div>
                <div className="flex gap-1.5 shrink-0">
                  <Button size="sm" className="h-7 text-xs" onClick={() => handleResolveSuggestion(s.id, 'accept')}>Accept</Button>
                  <Button variant="outline" size="sm" className="h-7 text-xs" onClick={() => handleResolveSuggestion(s.id, 'reject')}>Reject</Button>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Change history (S3-06) */}
      {changeLog.length > 0 && (
        <div className="bg-card border border-border rounded-xl p-5">
          <button
            className="flex items-center gap-2 text-sm font-semibold text-foreground w-full text-left"
            onClick={() => setShowChangeLog((v) => !v)}
          >
            <History size={14} />
            Change history ({changeLog.length})
          </button>
          {showChangeLog && (
            <div className="mt-3 flex flex-col gap-1.5">
              {changeLog.map((c) => (
                <div key={c.id} className="text-xs text-muted-foreground flex gap-2">
                  <span className="shrink-0">{new Date(c.created_at).toLocaleDateString()}</span>
                  <span className="capitalize font-medium text-foreground">{c.field_name.replace(/_/g, ' ')}</span>
                  <span>→ {c.new_value}</span>
                  <span className="ml-auto shrink-0 capitalize">{c.change_type.replace(/_/g, ' ')}</span>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Pre-intake state */}
      {!jd && (
        <div className="flex flex-col items-center gap-5 py-12 text-center bg-card border border-border rounded-xl">
          <div className="h-16 w-16 rounded-full overflow-hidden border border-border shadow-sm">
            <Image src="/akira.png" alt="Arika" width={64} height={64} className="object-cover" />
          </div>
          <div>
            <h2 className="font-semibold text-foreground">Role Intake with Arika</h2>
            <p className="text-sm text-muted-foreground mt-1.5 max-w-xs mx-auto">
              Our AI hiring partner will guide you through a few questions to build a high-quality role brief.
            </p>
          </div>
          <TalkToArikaButton roleId={roleId} />
        </div>
      )}

      {/* Post-intake brief */}
      {jd && (
        <div className="flex flex-col gap-5">

          {/* Must-haves */}
          {jd.required_skills.length > 0 && (
            <div className="bg-card border border-border rounded-xl p-5">
              <SectionHeader icon={<Target size={15} />} title="Must-haves" />
              <div className="flex flex-wrap gap-1.5">
                {jd.required_skills.map((s) => (
                  <Badge key={s} variant="secondary">{s}</Badge>
                ))}
              </div>
              {jd.preferred_skills.length > 0 && (
                <div className="mt-3 pt-3 border-t border-border">
                  <p className="text-xs text-muted-foreground font-medium mb-2">Nice to have</p>
                  <div className="flex flex-wrap gap-1.5">
                    {jd.preferred_skills.map((s) => (
                      <Badge key={s} variant="outline">{s}</Badge>
                    ))}
                  </div>
                </div>
              )}
            </div>
          )}

          {/* Dealbreakers */}
          {jd.dealbreakers.length > 0 && (
            <div className="bg-card border border-border rounded-xl p-5">
              <SectionHeader icon={<XCircle size={15} />} title="Dealbreakers" />
              <ul className="flex flex-col gap-2">
                {jd.dealbreakers.map((d, i) => (
                  <li key={i} className="flex gap-2 text-sm text-foreground">
                    <XCircle size={14} className="text-destructive shrink-0 mt-0.5" />
                    {d}
                  </li>
                ))}
              </ul>
            </div>
          )}

          {/* Salary range */}
          {jd.salary_range && (
            <div className="bg-card border border-border rounded-xl p-5">
              <SectionHeader icon={<DollarSign size={15} />} title="Salary range" />
              <p className="text-sm font-semibold text-foreground">{formatSalary(jd.salary_range)}</p>
              {jd.required_experience_years > 0 && (
                <p className="text-xs text-muted-foreground mt-1">{jd.required_experience_years}+ years experience required</p>
              )}
            </div>
          )}

          {/* 90-day goals */}
          {jd.first_90_days && (
            <div className="bg-card border border-border rounded-xl p-5">
              <SectionHeader icon={<Target size={15} />} title="90-day goals" />
              <p className="text-sm text-foreground leading-relaxed">{jd.first_90_days}</p>
            </div>
          )}

          {/* Market intel */}
          {marketIntel && (
            <div className="bg-card border border-border rounded-xl p-5">
              <SectionHeader icon={<TrendingUp size={15} />} title="Market intel" />
              <p className="text-sm text-foreground leading-relaxed">{marketIntel}</p>
            </div>
          )}

          {/* Role summary */}
          {jd.key_responsibilities.length > 0 && (
            <div className="bg-card border border-border rounded-xl p-5">
              <SectionHeader icon={<FileText size={15} />} title="Role summary" />
              <ul className="flex flex-col gap-2">
                {jd.key_responsibilities.map((r, i) => (
                  <li key={i} className="flex gap-2 text-sm text-foreground">
                    <span className="text-muted-foreground shrink-0 mt-0.5">·</span>
                    {r}
                  </li>
                ))}
              </ul>
              {jd.team_context && (
                <p className="text-sm text-muted-foreground mt-3 pt-3 border-t border-border leading-relaxed">{jd.team_context}</p>
              )}
            </div>
          )}

          {/* Meta row */}
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            {[
              { label: 'Level', value: jd.seniority_level },
              { label: 'Type', value: jd.employment_type?.replace('_', ' ') },
              { label: 'Location', value: jd.location },
              { label: 'Remote', value: jd.remote_policy },
            ].map(({ label, value }) => (
              <div key={label} className="bg-muted/40 rounded-lg p-3">
                <p className="text-xs text-muted-foreground mb-1">{label}</p>
                <p className="text-sm font-medium text-foreground capitalize">{value}</p>
              </div>
            ))}
          </div>

          {/* Action buttons */}
          <div className="flex flex-wrap gap-3 pt-2">
            {role.status === 'draft' && (
              <Button
                variant="outline"
                onClick={() => updateStatus('pending_review')}
                disabled={statusUpdating}
                className="flex-1"
              >
                {statusUpdating ? 'Updating…' : 'Share for review'}
              </Button>
            )}
            {(role.status === 'draft' || role.status === 'pending_review') && (
              <Button
                onClick={() => updateStatus('active')}
                disabled={statusUpdating}
                className="flex-1 gap-2"
              >
                <Rocket size={14} />
                {statusUpdating ? 'Updating…' : 'Go live'}
              </Button>
            )}
            {(role.status === 'active' || role.status === 'paused' || role.status === 'filled' || role.status === 'closed') && (
              <TalkToArikaButton roleId={roleId} />
            )}
            {(role.status === 'active' || role.status === 'paused') && (
              <Button
                variant="outline"
                onClick={fillRole}
                disabled={statusUpdating}
                className="gap-2"
              >
                <CheckCircle2 size={14} />
                Mark as filled
              </Button>
            )}
            {(role.status === 'active' || role.status === 'paused') && (
              <Button
                variant="outline"
                onClick={closeRole}
                disabled={statusUpdating}
                className="gap-2 text-destructive hover:text-destructive border-destructive/30 hover:border-destructive/60"
              >
                <XCircle size={14} />
                Close role
              </Button>
            )}
          </div>

        </div>
      )}

      {/* Edit brief modal */}
      <AnimatePresence>
        {editBriefOpen && (
          <>
            {/* Backdrop */}
            <motion.div
              className="fixed inset-0 z-50 bg-black/60"
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              transition={{ duration: 0.2 }}
              onClick={() => setEditBriefOpen(false)}
            />
            {/* Panel */}
            <motion.div
              className="fixed left-1/2 top-1/2 z-50 -translate-x-1/2 -translate-y-1/2 w-full max-w-lg bg-background border border-border rounded-xl p-6 shadow-xl max-h-[90vh] overflow-y-auto"
              initial={{ opacity: 0, y: -28 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -28 }}
              transition={{ duration: 0.25, ease: [0.16, 1, 0.3, 1] }}
            >
              <div className="flex items-center justify-between mb-4">
                <h2 className="text-lg font-semibold text-foreground">Edit role brief</h2>
                <button onClick={() => setEditBriefOpen(false)} className="text-muted-foreground hover:text-foreground transition-colors">
                  <X size={18} />
                </button>
              </div>

          <div className="flex flex-col gap-4">
            {/* Role title */}
            <div className="flex flex-col gap-1.5">
              <Label className="text-xs">Role title</Label>
              <Input
                value={roleTitleDraft}
                onChange={(e) => setRoleTitleDraft(e.target.value)}
                placeholder="e.g. Senior Backend Engineer"
              />
            </div>

            {/* Location */}
            <div className="flex flex-col gap-1.5">
              <Label className="text-xs">Location</Label>
              <Input
                value={briefDraft.location ?? ''}
                onChange={(e) => setBriefDraft((p) => ({ ...p, location: e.target.value }))}
                placeholder="e.g. Amsterdam, Netherlands"
              />
            </div>

            {/* Seniority + Employment type */}
            <div className="grid grid-cols-2 gap-3">
              <div className="flex flex-col gap-1.5">
                <Label className="text-xs">Seniority</Label>
                <Select value={briefDraft.seniority_level} onValueChange={(v) => setBriefDraft((p) => ({ ...p, seniority_level: v }))}>
                  <SelectTrigger className="h-9 text-sm"><SelectValue /></SelectTrigger>
                  <SelectContent>
                    {['junior','mid','senior','lead','head'].map(v => <SelectItem key={v} value={v} className="capitalize">{v}</SelectItem>)}
                  </SelectContent>
                </Select>
              </div>
              <div className="flex flex-col gap-1.5">
                <Label className="text-xs">Employment type</Label>
                <Select value={briefDraft.employment_type} onValueChange={(v) => setBriefDraft((p) => ({ ...p, employment_type: v }))}>
                  <SelectTrigger className="h-9 text-sm"><SelectValue /></SelectTrigger>
                  <SelectContent>
                    <SelectItem value="full_time">Full time</SelectItem>
                    <SelectItem value="part_time">Part time</SelectItem>
                    <SelectItem value="contract">Contract</SelectItem>
                  </SelectContent>
                </Select>
              </div>
            </div>

            {/* Remote policy + Experience */}
            <div className="grid grid-cols-2 gap-3">
              <div className="flex flex-col gap-1.5">
                <Label className="text-xs">Remote policy</Label>
                <Select value={briefDraft.remote_policy} onValueChange={(v) => setBriefDraft((p) => ({ ...p, remote_policy: v }))}>
                  <SelectTrigger className="h-9 text-sm"><SelectValue /></SelectTrigger>
                  <SelectContent>
                    <SelectItem value="onsite">Onsite</SelectItem>
                    <SelectItem value="hybrid">Hybrid</SelectItem>
                    <SelectItem value="remote">Remote</SelectItem>
                  </SelectContent>
                </Select>
              </div>
              <div className="flex flex-col gap-1.5">
                <Label className="text-xs">Min. years experience</Label>
                <Input
                  type="number"
                  min={0} max={30}
                  value={briefDraft.required_experience_years ?? 0}
                  onChange={(e) => setBriefDraft((p) => ({ ...p, required_experience_years: parseInt(e.target.value) || 0 }))}
                  className="h-9 text-sm rounded-md"
                />
              </div>
            </div>

            {/* Required skills */}
            <div className="flex flex-col gap-1.5">
              <Label className="text-xs">Required skills</Label>
              <div className="flex flex-wrap gap-1.5 mb-1">
                {(briefDraft.required_skills ?? []).map((s) => (
                  <span key={s} className="inline-flex items-center gap-1 text-xs bg-muted px-2 py-0.5 rounded-full">
                    {s}
                    <button onClick={() => removeSkill('required', s)} className="hover:text-destructive"><X size={11} /></button>
                  </span>
                ))}
              </div>
              <Input
                value={skillInput}
                onChange={(e) => setSkillInput(e.target.value)}
                onKeyDown={(e) => { if (e.key === 'Enter') { e.preventDefault(); addSkill('required'); } }}
                placeholder="Type a skill and press Enter"
                className="h-8 text-sm rounded-md"
              />
            </div>

            {/* Preferred skills */}
            <div className="flex flex-col gap-1.5">
              <Label className="text-xs">Nice-to-have skills</Label>
              <div className="flex flex-wrap gap-1.5 mb-1">
                {(briefDraft.preferred_skills ?? []).map((s) => (
                  <span key={s} className="inline-flex items-center gap-1 text-xs bg-muted/50 border border-border px-2 py-0.5 rounded-full">
                    {s}
                    <button onClick={() => removeSkill('preferred', s)} className="hover:text-destructive"><X size={11} /></button>
                  </span>
                ))}
              </div>
              <Input
                value={prefSkillInput}
                onChange={(e) => setPrefSkillInput(e.target.value)}
                onKeyDown={(e) => { if (e.key === 'Enter') { e.preventDefault(); addSkill('preferred'); } }}
                placeholder="Type a skill and press Enter"
                className="h-8 text-sm rounded-md"
              />
            </div>

            {/* Actions */}
            <div className="flex justify-end gap-2 pt-2 border-t border-border">
              <Button variant="outline" onClick={() => setEditBriefOpen(false)} disabled={savingBrief}>Cancel</Button>
              <Button onClick={saveBrief} disabled={savingBrief}>{savingBrief ? 'Saving…' : 'Save changes'}</Button>
            </div>
          </div>
            </motion.div>
          </>
        )}
      </AnimatePresence>
    </div>
  );
}
