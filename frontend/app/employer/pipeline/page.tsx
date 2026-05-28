'use client';

import React, { useEffect, useState } from 'react';
import { Users, UserPlus, CheckCircle2, MessageCircle, FileCheck, Trophy, BarChart2 } from 'lucide-react';
import { apiClient } from '@/lib/apiClient';
import { debugError } from '@/lib/debugLog';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';

const STAGES = ['INTERESTED', 'CANDIDATE_ACCEPTED', 'INTERVIEWING', 'OFFERED', 'HIRED'] as const;
type Stage = typeof STAGES[number];

const STAGE_META: Record<Stage, {
  label: string;
  description: string;
  icon: React.ReactNode;
  countClass: string;
}> = {
  INTERESTED: {
    label: 'Interested',
    description: "You've expressed interest.",
    icon: <UserPlus size={16} />,
    countClass: 'bg-blue-100 text-blue-700',
  },
  CANDIDATE_ACCEPTED: {
    label: 'Candidate accepted',
    description: "They've accepted to move forward.",
    icon: <CheckCircle2 size={16} />,
    countClass: 'bg-teal-100 text-teal-700',
  },
  INTERVIEWING: {
    label: 'Interviewing',
    description: 'In conversations and evaluations.',
    icon: <MessageCircle size={16} />,
    countClass: 'bg-amber-100 text-amber-700',
  },
  OFFERED: {
    label: 'Offered',
    description: 'Offer extended.',
    icon: <FileCheck size={16} />,
    countClass: 'bg-purple-100 text-purple-700',
  },
  HIRED: {
    label: 'Hired',
    description: 'Welcome to the team! 🎉',
    icon: <Trophy size={16} />,
    countClass: 'bg-green-100 text-green-700',
  },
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
  const stageCounts = Object.fromEntries(
    STAGES.map((s) => [s, entries.filter((e) => e.stage === s).length])
  ) as Record<Stage, number>;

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

      {/* Stage table */}
      {loading ? (
        <div className="flex justify-center py-8">
          <div className="auth-spinner w-5 h-5" />
        </div>
      ) : (
        <div className="bg-card border border-border rounded-xl overflow-hidden">
          <table className="w-full">
            <thead>
              <tr className="border-b border-border bg-muted/30">
                <th className="text-left text-xs font-medium text-muted-foreground uppercase tracking-wide py-3 px-5">Stage</th>
                <th className="text-left text-xs font-medium text-muted-foreground uppercase tracking-wide py-3 px-5">Candidates</th>
                <th className="text-left text-xs font-medium text-muted-foreground uppercase tracking-wide py-3 px-5">Description</th>
              </tr>
            </thead>
            <tbody>
              {STAGES.map((stage) => {
                const meta = STAGE_META[stage];
                const count = stageCounts[stage];
                return (
                  <tr key={stage} className="border-b border-border last:border-0 hover:bg-muted/20 transition-colors">
                    <td className="py-4 px-5">
                      <div className="flex items-center gap-2.5 text-sm font-medium text-foreground">
                        <span className="text-muted-foreground">{meta.icon}</span>
                        {meta.label}
                      </div>
                    </td>
                    <td className="py-4 px-5">
                      <span className={`inline-flex items-center justify-center w-8 h-8 rounded-full text-sm font-semibold ${meta.countClass}`}>
                        {count}
                      </span>
                    </td>
                    <td className="py-4 px-5 text-sm text-muted-foreground">
                      {meta.description}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}

      {/* Analytics link */}
      <div className="flex items-center gap-1.5 text-xs text-muted-foreground/50">
        <BarChart2 size={13} />
        <span>Pipeline analytics — coming soon</span>
      </div>

    </div>
  );
}
