'use client';

import React, { useEffect, useState } from 'react';
import { useParams, useRouter } from 'next/navigation';
import { apiClient } from '@/lib/apiClient';
import { Button } from '@/components/ui/button';
import { debugError } from '@/lib/debugLog';

const RECOMMENDATIONS = [
  { value: 'strong_advance', label: 'Strong Advance', color: 'bg-green-100 text-green-800' },
  { value: 'advance', label: 'Advance', color: 'bg-emerald-50 text-emerald-700' },
  { value: 'hold', label: 'Hold', color: 'bg-amber-50 text-amber-700' },
  { value: 'reject', label: 'Reject', color: 'bg-red-50 text-red-700' },
];

const DIMENSIONS = [
  { key: 'technical', label: 'Technical competence' },
  { key: 'communication', label: 'Communication' },
  { key: 'culture', label: 'Culture fit' },
];

interface PrepPack { role_title: string; round_type: string; suggested_questions: string[]; areas_to_validate: string[]; prior_rounds: {round: number; type: string; feedback: {recommendation: string; notes: string} | null}[] }

export default function InterviewRoundPage() {
  const { roundId } = useParams<{ roundId: string }>();
  const router = useRouter();
  const [pack, setPack] = useState<PrepPack | null>(null);
  const [scores, setScores] = useState<Record<string, number>>({});
  const [recommendation, setRecommendation] = useState('');
  const [notes, setNotes] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    apiClient<PrepPack>(`/api/employer/interviews/${roundId}/prep-pack`)
      .then(setPack).catch(() => {}).finally(() => setLoading(false));
  }, [roundId]);

  const handleSubmit = async () => {
    if (!recommendation) return;
    setSubmitting(true);
    try {
      await apiClient(`/api/employer/interviews/${roundId}/feedback`, {
        method: 'POST',
        body: JSON.stringify({ scores, recommendation, notes }),
      });
      router.back();
    } catch (e) { debugError('submit feedback', e); }
    finally { setSubmitting(false); }
  };

  if (loading) return <div className="flex flex-1 items-center justify-center"><div className="auth-spinner w-6 h-6" /></div>;

  return (
    <div className="flex flex-col flex-1 p-6 gap-6 max-w-xl">
      {pack && (
        <div className="bg-card border border-border rounded-xl p-5">
          <p className="text-xs font-semibold uppercase tracking-wide text-muted-foreground mb-2">Prep pack — {pack.role_title}</p>
          {pack.areas_to_validate.length > 0 && (
            <div className="mb-3">
              <p className="text-xs font-medium text-foreground mb-1">Areas to validate</p>
              <ul className="list-disc list-inside text-xs text-muted-foreground space-y-0.5">
                {pack.areas_to_validate.map((a, i) => <li key={i}>{a}</li>)}
              </ul>
            </div>
          )}
          {pack.suggested_questions.length > 0 && (
            <div>
              <p className="text-xs font-medium text-foreground mb-1">Suggested questions</p>
              <ul className="list-disc list-inside text-xs text-muted-foreground space-y-0.5">
                {pack.suggested_questions.map((q, i) => <li key={i}>{q}</li>)}
              </ul>
            </div>
          )}
        </div>
      )}

      <div className="bg-card border border-border rounded-xl p-5 flex flex-col gap-5">
        <p className="text-sm font-semibold text-foreground">Interview feedback</p>
        {DIMENSIONS.map((d) => (
          <div key={d.key}>
            <p className="text-sm font-medium text-foreground mb-2">{d.label}</p>
            <div className="flex gap-2">
              {[1,2,3,4,5].map((n) => (
                <button key={n} onClick={() => setScores((s) => ({...s,[d.key]:n}))}
                  className={`w-10 h-10 rounded-lg border text-sm font-semibold transition-colors ${scores[d.key]===n?'bg-primary text-primary-foreground border-primary':'bg-background border-border text-muted-foreground hover:border-primary/40'}`}>{n}</button>
              ))}
            </div>
          </div>
        ))}
      </div>

      <div className="bg-card border border-border rounded-xl p-5">
        <p className="text-sm font-medium text-foreground mb-3">Recommendation</p>
        <div className="grid grid-cols-2 gap-2">
          {RECOMMENDATIONS.map((r) => (
            <button key={r.value} onClick={() => setRecommendation(r.value)}
              className={`py-2.5 rounded-lg border text-sm font-medium transition-colors ${recommendation===r.value?r.color+' border-transparent':'bg-background border-border text-muted-foreground'}`}>{r.label}</button>
          ))}
        </div>
      </div>

      <div className="bg-card border border-border rounded-xl p-5">
        <p className="text-sm font-medium text-foreground mb-2">Notes for manager</p>
        <textarea value={notes} onChange={(e) => setNotes(e.target.value)} rows={3}
          className="w-full text-sm bg-background border border-border rounded-lg px-3 py-2 outline-none focus:border-primary resize-none" />
      </div>

      <Button onClick={handleSubmit} disabled={submitting || !recommendation} className="w-full">
        {submitting ? 'Submitting…' : 'Submit feedback'}
      </Button>
    </div>
  );
}
