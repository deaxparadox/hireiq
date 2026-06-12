'use client';

import React, { useEffect, useState } from 'react';
import Link from 'next/link';
import { ClipboardList, CheckCircle2 } from 'lucide-react';
import { apiClient } from '@/lib/apiClient';
import { debugError } from '@/lib/debugLog';

interface Assignment {
  id: string;
  role_id: string;
  candidate_hash: string;
  status: string;
  assigned_at: string;
}

export default function EvaluatorDashboardPage() {
  const [assignments, setAssignments] = useState<Assignment[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    apiClient<Assignment[]>('/api/employer/evaluations/my-assignments')
      .then(setAssignments)
      .catch((e) => debugError('evaluator assignments', e))
      .finally(() => setLoading(false));
  }, []);

  const pending = assignments.filter((a) => a.status === 'pending');
  const completed = assignments.filter((a) => a.status === 'completed');

  if (loading) {
    return (
      <div className="flex flex-1 items-center justify-center">
        <div className="auth-spinner w-6 h-6" />
      </div>
    );
  }

  return (
    <div className="flex flex-col flex-1 p-6 gap-6 max-w-2xl">
      <div>
        <h1 className="text-xl font-bold text-foreground">My Evaluations</h1>
        <p className="text-sm text-muted-foreground mt-1">
          Candidates assigned to you for evaluation
        </p>
      </div>

      {pending.length === 0 && completed.length === 0 && (
        <div className="bg-card border border-border rounded-xl p-10 text-center">
          <ClipboardList className="h-10 w-10 text-muted-foreground mx-auto mb-3" />
          <p className="text-sm text-muted-foreground">No evaluations assigned to you yet.</p>
        </div>
      )}

      {pending.length > 0 && (
        <div className="flex flex-col gap-3">
          <p className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
            Pending ({pending.length})
          </p>
          {pending.map((a) => (
            <Link
              key={a.id}
              href={`/employer/evaluate/${a.id}`}
              className="bg-card border border-border rounded-xl p-4 flex items-center gap-3 hover:border-primary/40 transition-colors"
            >
              <div className="flex-1">
                <p className="text-sm font-medium text-foreground">
                  Candidate evaluation
                </p>
                <p className="text-xs text-muted-foreground mt-0.5">
                  Assigned {new Date(a.assigned_at).toLocaleDateString()}
                </p>
              </div>
              <span className="text-xs bg-amber-100 text-amber-700 px-2 py-0.5 rounded-full font-medium">
                Pending
              </span>
            </Link>
          ))}
        </div>
      )}

      {completed.length > 0 && (
        <div className="flex flex-col gap-3">
          <p className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
            Completed ({completed.length})
          </p>
          {completed.map((a) => (
            <div
              key={a.id}
              className="bg-card border border-border rounded-xl p-4 flex items-center gap-3 opacity-60"
            >
              <CheckCircle2 className="h-4 w-4 text-green-500 shrink-0" />
              <p className="text-sm text-foreground flex-1">Evaluation submitted</p>
              <p className="text-xs text-muted-foreground">
                {new Date(a.assigned_at).toLocaleDateString()}
              </p>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
