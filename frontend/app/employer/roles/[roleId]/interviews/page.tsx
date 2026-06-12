'use client';

import React, { useEffect, useState } from 'react';
import { useParams } from 'next/navigation';
import Link from 'next/link';
import { ArrowLeft, Clock, CheckCircle2, XCircle, AlertCircle } from 'lucide-react';
import { apiClient } from '@/lib/apiClient';
import { debugError } from '@/lib/debugLog';

interface Round {
  id: string;
  candidate_hash: string;
  round_number: number;
  round_type: string;
  status: string;
  feedback?: { recommendation: string; notes: string } | null;
}

const STATUS_ICON: Record<string, React.ReactNode> = {
  assigned: <Clock size={14} className="text-muted-foreground" />,
  accepted: <Clock size={14} className="text-blue-500" />,
  completed: <CheckCircle2 size={14} className="text-green-500" />,
  declined: <XCircle size={14} className="text-red-400" />,
  cancelled: <XCircle size={14} className="text-muted-foreground" />,
};

export default function InterviewDashboardPage() {
  const { roleId } = useParams<{ roleId: string }>();
  const [rounds, setRounds] = useState<Round[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    apiClient<Round[]>(`/api/employer/interviews/${roleId}`)
      .then(setRounds)
      .catch((e) => debugError('interview rounds', e))
      .finally(() => setLoading(false));
  }, [roleId]);

  const grouped = rounds.reduce<Record<string, Round[]>>((acc, r) => {
    (acc[r.candidate_hash] = acc[r.candidate_hash] || []).push(r);
    return acc;
  }, {});

  if (loading) return <div className="flex flex-1 items-center justify-center"><div className="auth-spinner w-6 h-6" /></div>;

  return (
    <div className="flex flex-col flex-1 p-6 gap-6">
      <Link href={`/employer/roles/${roleId}`} className="inline-flex items-center gap-2 text-sm text-muted-foreground hover:text-foreground w-fit">
        <ArrowLeft size={16} /> Role detail
      </Link>
      <h1 className="text-xl font-bold text-foreground">Interview Dashboard</h1>

      {Object.keys(grouped).length === 0 && (
        <div className="bg-card border border-border rounded-xl p-10 text-center">
          <p className="text-sm text-muted-foreground">No candidates in interview process yet.</p>
        </div>
      )}

      {Object.entries(grouped).map(([hash, candidateRounds], ci) => (
        <div key={hash} className="bg-card border border-border rounded-xl p-5">
          <p className="text-sm font-semibold text-foreground mb-3">
            Candidate {String.fromCharCode(65 + ci)}
          </p>
          <div className="flex flex-col gap-2">
            {candidateRounds.map((r) => (
              <div key={r.id} className="flex items-center gap-3 border border-border rounded-lg px-3 py-2.5">
                {STATUS_ICON[r.status] || <AlertCircle size={14} />}
                <span className="text-sm text-foreground capitalize">
                  Round {r.round_number} — {r.round_type.replace(/_/g, ' ')}
                </span>
                <span className="text-xs text-muted-foreground capitalize ml-1">{r.status}</span>
                {r.feedback && (
                  <span className={`ml-auto text-xs font-medium px-1.5 py-0.5 rounded ${
                    r.feedback.recommendation.includes('advance') ? 'bg-green-100 text-green-700' :
                    r.feedback.recommendation === 'reject' ? 'bg-red-100 text-red-700' :
                    'bg-amber-100 text-amber-700'
                  }`}>
                    {r.feedback.recommendation.replace(/_/g, ' ')}
                  </span>
                )}
                <Link href={`/employer/interviews/${r.id}`} className="ml-auto text-xs text-primary hover:underline shrink-0">
                  {r.status === 'accepted' ? 'Submit feedback' : 'View'}
                </Link>
              </div>
            ))}
          </div>
        </div>
      ))}
    </div>
  );
}
