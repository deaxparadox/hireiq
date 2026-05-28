'use client';

import React, { useEffect, useState } from 'react';
import { ChevronDown, Users } from 'lucide-react';
import { apiClient } from '@/lib/apiClient';
import { debugError } from '@/lib/debugLog';
import { cn } from '@/lib/utils';

const STAGES = ['INTERESTED', 'CANDIDATE_ACCEPTED', 'INTERVIEWING', 'OFFERED', 'HIRED'] as const;
type Stage = typeof STAGES[number];

const STAGE_LABELS: Record<Stage, string> = {
  INTERESTED:          'Interested',
  CANDIDATE_ACCEPTED:  'Accepted',
  INTERVIEWING:        'Interviewing',
  OFFERED:             'Offered',
  HIRED:               'Hired',
};

const STAGE_COLORS: Record<Stage, string> = {
  INTERESTED:          'bg-blue-50 text-blue-700 border-blue-200',
  CANDIDATE_ACCEPTED:  'bg-teal-50 text-teal-700 border-teal-200',
  INTERVIEWING:        'bg-amber-50 text-amber-700 border-amber-200',
  OFFERED:             'bg-purple-50 text-purple-700 border-purple-200',
  HIRED:               'bg-green-50 text-green-700 border-green-200',
};

interface PipelineEntry {
  id: string;
  candidate_hash: string;
  stage: Stage;
  moved_at: string | null;
  notes: string | null;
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
      .then(setEntries)
      .catch((e) => debugError('Pipeline: load entries failed', e))
      .finally(() => setLoading(false));
  }, [selectedRoleId]);

  async function moveStage(entryId: string, stage: Stage) {
    setMovingId(entryId);
    try {
      const updated = await apiClient<PipelineEntry>(`/api/employer/pipeline/${entryId}/move`, {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ stage }),
      });
      setEntries((prev) => prev.map((e) => (e.id === entryId ? { ...e, ...updated } : e)));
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

  return (
    <div className="flex flex-col gap-4 p-6 w-full h-full overflow-y-auto">

      {/* Role selector */}
      <div className="flex items-center gap-3">
        <div className="relative max-w-xs">
          <select
            value={selectedRoleId}
            onChange={(e) => setSelectedRoleId(e.target.value)}
            className="w-full appearance-none bg-card border border-border-light text-foreground text-sm rounded-lg px-3 py-2 pr-8 focus:outline-none focus:border-primary"
          >
            {roles.map((r) => (
              <option key={r.id} value={r.id}>{r.title}</option>
            ))}
          </select>
          <ChevronDown size={14} className="absolute right-2.5 top-1/2 -translate-y-1/2 text-muted-foreground pointer-events-none" />
        </div>
        <p className="text-xs text-muted-foreground">
          {entries.length} candidate{entries.length !== 1 ? 's' : ''} in pipeline
        </p>
      </div>

      {/* Pipeline list */}
      {loading ? (
        <div className="flex justify-center py-8">
          <div className="auth-spinner w-5 h-5" />
        </div>
      ) : entries.length === 0 ? (
        <div className="text-center py-12 text-sm text-muted-foreground">
          No candidates in pipeline yet. Express interest from the Candidates tab to add them here.
        </div>
      ) : (
        <div className="flex flex-col gap-2">
          {/* Column headers */}
          <div className="grid grid-cols-[1fr_160px_160px] gap-3 px-4 py-2 text-xs font-medium text-muted-foreground uppercase tracking-wide">
            <span>Candidate</span>
            <span>Current stage</span>
            <span>Move to</span>
          </div>

          {entries.map((entry) => {
            const currentIdx = STAGES.indexOf(entry.stage as Stage);
            const nextStage = currentIdx < STAGES.length - 1 ? STAGES[currentIdx + 1] : null;
            const isMoving = movingId === entry.id;

            return (
              <div
                key={entry.id}
                className="grid grid-cols-[1fr_160px_160px] gap-3 items-center px-4 py-3 bg-card border border-border-light rounded-lg"
              >
                {/* Candidate ID (anonymized) */}
                <div>
                  <p className="text-xs font-mono text-muted-foreground">
                    {entry.candidate_hash.slice(0, 12)}…
                  </p>
                  {entry.notes && (
                    <p className="text-xs text-muted-foreground mt-0.5 truncate">{entry.notes}</p>
                  )}
                </div>

                {/* Current stage badge */}
                <div>
                  <span className={cn(
                    'text-xs font-medium px-2 py-1 rounded-full border',
                    STAGE_COLORS[entry.stage as Stage] || 'bg-muted text-muted-foreground border-border'
                  )}>
                    {STAGE_LABELS[entry.stage as Stage] || entry.stage}
                  </span>
                </div>

                {/* Move to next stage */}
                <div>
                  {nextStage ? (
                    <button
                      onClick={() => moveStage(entry.id, nextStage)}
                      disabled={isMoving}
                      className="text-xs px-3 py-1.5 border border-border-light rounded-md text-foreground hover:bg-muted transition-colors disabled:opacity-50"
                    >
                      {isMoving ? '…' : `→ ${STAGE_LABELS[nextStage]}`}
                    </button>
                  ) : (
                    <span className="text-xs text-green-600 font-medium">✓ Hired</span>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
