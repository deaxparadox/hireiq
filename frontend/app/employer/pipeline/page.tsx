'use client';

import React, { useEffect, useState } from 'react';
import { Users, UserPlus, CheckCircle2, MessageCircle, FileCheck, Trophy, BarChart2, ChevronRight } from 'lucide-react';
import { apiClient } from '@/lib/apiClient';
import { debugError } from '@/lib/debugLog';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { cn } from '@/lib/utils';

const STAGES = ['INTERESTED', 'CANDIDATE_ACCEPTED', 'INTERVIEWING', 'OFFERED', 'HIRED'] as const;
type Stage = typeof STAGES[number];

const STAGE_META: Record<Stage, {
  label: string;
  description: string;
  icon: React.ReactNode;
  countClass: string;
}> = {
  INTERESTED:         { label: 'Interested',         description: "You've expressed interest.",          icon: <UserPlus size={16} />,      countClass: 'bg-blue-100 text-blue-700' },
  CANDIDATE_ACCEPTED: { label: 'Candidate accepted',  description: "They've accepted to move forward.",   icon: <CheckCircle2 size={16} />,  countClass: 'bg-teal-100 text-teal-700' },
  INTERVIEWING:       { label: 'Interviewing',        description: 'In conversations and evaluations.',   icon: <MessageCircle size={16} />, countClass: 'bg-amber-100 text-amber-700' },
  OFFERED:            { label: 'Offered',             description: 'Offer extended.',                     icon: <FileCheck size={16} />,     countClass: 'bg-purple-100 text-purple-700' },
  HIRED:              { label: 'Hired',               description: 'Welcome to the team! 🎉',             icon: <Trophy size={16} />,        countClass: 'bg-green-100 text-green-700' },
};

interface PipelineEntry {
  id: string;
  candidate_hash: string;
  stage: Stage;
  moved_at: string | null;
  notes: string | null;
  candidate_name?: string | null;
  candidate_email?: string | null;
  candidate_phone?: string | null;
  candidate_linkedin?: string | null;
}

interface Role {
  id: string;
  title: string;
  status: string;
}

export default function PipelinePage() {
  const [roles, setRoles] = useState<Role[]>([]);
  const [selectedRoleId, setSelectedRoleId] = useState('');
  const [entries, setEntries] = useState<PipelineEntry[]>([]);
  const [loading, setLoading] = useState(false);
  const [rolesLoading, setRolesLoading] = useState(true);
  const [expandedStages, setExpandedStages] = useState<Set<Stage>>(new Set(['CANDIDATE_ACCEPTED']));
  const [movingId, setMovingId] = useState<string | null>(null);

  useEffect(() => {
    async function loadRoles() {
      try {
        const data = await apiClient<Role[]>('/api/employer/roles');
        const all = Array.isArray(data) ? data : [];
        setRoles(all);
        if (all.length > 0) setSelectedRoleId(all[0].id);
      } catch (e) {
        debugError('Pipeline: load roles failed', e);
      } finally {
        setRolesLoading(false);
      }
    }
    loadRoles();
  }, []);

  useEffect(() => {
    if (!selectedRoleId) return;
    setLoading(true);
    apiClient<PipelineEntry[]>(`/api/employer/pipeline/${selectedRoleId}`)
      .then((data) => setEntries(Array.isArray(data) ? data : []))
      .catch((e) => debugError('Pipeline: load entries failed', e))
      .finally(() => setLoading(false));
  }, [selectedRoleId]);

  function toggleStage(stage: Stage) {
    setExpandedStages((prev) => {
      const next = new Set(prev);
      if (next.has(stage)) next.delete(stage);
      else next.add(stage);
      return next;
    });
  }

  async function moveStage(entryId: string, newStage: Stage) {
    setMovingId(entryId);
    try {
      const updated = await apiClient<PipelineEntry>(`/api/employer/pipeline/${entryId}/move`, {
        method: 'PATCH',
        body: JSON.stringify({ stage: newStage }),
      });
      setEntries((prev) => prev.map((e) => e.id === entryId ? { ...e, stage: updated.stage, moved_at: updated.moved_at } : e));
    } catch (e) {
      debugError('Pipeline: move stage failed', e);
    } finally {
      setMovingId(null);
    }
  }

  if (rolesLoading) {
    return (
      <div className="flex flex-1 items-center justify-center p-8">
        <div className="auth-spinner w-6 h-6" />
      </div>
    );
  }

  if (roles.length === 0) {
    return (
      <div className="flex flex-1 flex-col items-center justify-center gap-3 p-8 text-center">
        <Users size={32} className="text-muted-foreground" />
        <p className="text-sm text-muted-foreground">No roles yet. Create a role to start tracking candidates.</p>
      </div>
    );
  }

  const selectedRole = roles.find((r) => r.id === selectedRoleId);
  const byStage = Object.fromEntries(
    STAGES.map((s) => [s, entries.filter((e) => e.stage === s)])
  ) as Record<Stage, PipelineEntry[]>;

  return (
    <div className="flex flex-col gap-5 p-6 w-full h-full overflow-y-auto">

      {/* Header */}
      <div className="flex items-start justify-between gap-4">
        <div>
          <h1 className="text-lg font-semibold text-foreground">
            {selectedRole?.title ?? 'Pipeline'}
          </h1>
          <p className="text-sm text-muted-foreground mt-0.5">
            {entries.length} candidate{entries.length !== 1 ? 's' : ''} in pipeline
          </p>
        </div>
        {roles.length > 1 && (
          <Select value={selectedRoleId} onValueChange={setSelectedRoleId}>
            <SelectTrigger className="h-9 w-56 text-sm shrink-0">
              <SelectValue placeholder="Select role" />
            </SelectTrigger>
            <SelectContent>
              {roles.map((r) => (
                <SelectItem key={r.id} value={r.id}>{r.title}</SelectItem>
              ))}
            </SelectContent>
          </Select>
        )}
      </div>

      {loading ? (
        <div className="flex justify-center py-8">
          <div className="auth-spinner w-5 h-5" />
        </div>
      ) : entries.length === 0 ? (
        <div className="flex flex-col items-center justify-center gap-3 py-16 text-center">
          <div className="w-14 h-14 rounded-full bg-muted flex items-center justify-center">
            <Users size={24} className="text-muted-foreground" />
          </div>
          <p className="text-sm font-medium text-foreground">No candidates in pipeline yet</p>
          <p className="text-xs text-muted-foreground max-w-xs">
            Express interest in candidates to start tracking them here.
          </p>
          <a href="/employer/candidates" className="mt-1 text-xs text-primary hover:underline">
            Browse candidates →
          </a>
        </div>
      ) : (
        <div className="bg-card border border-border rounded-xl overflow-hidden">
          {STAGES.map((stage, idx) => {
            const meta = STAGE_META[stage];
            const stageEntries = byStage[stage];
            const isExpanded = expandedStages.has(stage);
            const hasEntries = stageEntries.length > 0;

            return (
              <React.Fragment key={stage}>
                {/* Stage header row */}
                <button
                  onClick={() => hasEntries && toggleStage(stage)}
                  className={cn(
                    'w-full flex items-center gap-4 py-4 px-5 text-left transition-colors',
                    idx < STAGES.length - 1 && 'border-b border-border',
                    hasEntries ? 'hover:bg-muted/20 cursor-pointer' : 'cursor-default',
                    isExpanded && hasEntries && 'bg-muted/10',
                  )}
                >
                  <ChevronRight
                    size={14}
                    className={cn('text-muted-foreground/50 transition-transform shrink-0', isExpanded && hasEntries && 'rotate-90')}
                  />
                  <span className="text-muted-foreground">{meta.icon}</span>
                  <span className="text-sm font-medium text-foreground flex-1">{meta.label}</span>
                  <span className={cn('inline-flex items-center justify-center w-7 h-7 rounded-full text-xs font-semibold shrink-0', meta.countClass)}>
                    {stageEntries.length}
                  </span>
                  <span className="text-sm text-muted-foreground hidden sm:block w-52 shrink-0">{meta.description}</span>
                </button>

                {/* Candidate rows */}
                {isExpanded && hasEntries && stageEntries.map((entry) => (
                  <div
                    key={entry.id}
                    className={cn(
                      'flex items-center gap-4 py-3 px-5 pl-14 bg-muted/5 border-t border-border/50',
                    )}
                  >
                    <div className="flex-1 min-w-0">
                      {entry.candidate_name ? (
                        <div>
                          <p className="text-sm font-medium text-foreground">{entry.candidate_name}</p>
                          <div className="flex flex-wrap gap-x-3 mt-0.5">
                            {entry.candidate_email && (
                              <a href={`mailto:${entry.candidate_email}`} className="text-xs text-primary hover:underline">
                                {entry.candidate_email}
                              </a>
                            )}
                            {entry.candidate_phone && (
                              <span className="text-xs text-muted-foreground">{entry.candidate_phone}</span>
                            )}
                            {entry.candidate_linkedin && /^https?:\/\//i.test(entry.candidate_linkedin) && (
                              <a href={entry.candidate_linkedin} target="_blank" rel="noopener noreferrer" className="text-xs text-primary hover:underline">
                                LinkedIn ↗
                              </a>
                            )}
                          </div>
                        </div>
                      ) : (
                        <p className="text-sm text-foreground font-mono">
                          Candidate {entry.candidate_hash.slice(0, 8).toUpperCase()}
                        </p>
                      )}
                      {entry.moved_at && (
                        <p className="text-xs text-muted-foreground mt-0.5">
                          Since {new Date(entry.moved_at).toLocaleDateString()}
                        </p>
                      )}
                    </div>
                    <Select
                      value={entry.stage}
                      onValueChange={(v) => moveStage(entry.id, v as Stage)}
                      disabled={movingId === entry.id}
                    >
                      <SelectTrigger className="h-8 w-44 text-xs shrink-0">
                        <SelectValue />
                      </SelectTrigger>
                      <SelectContent>
                        {STAGES.map((s) => (
                          <SelectItem key={s} value={s} className="text-xs">
                            {STAGE_META[s].label}
                          </SelectItem>
                        ))}
                      </SelectContent>
                    </Select>
                  </div>
                ))}
              </React.Fragment>
            );
          })}
        </div>
      )}

      <div className="flex items-center gap-1.5 text-xs text-muted-foreground/50">
        <BarChart2 size={13} />
        <span>Pipeline analytics — coming soon</span>
      </div>

    </div>
  );
}
