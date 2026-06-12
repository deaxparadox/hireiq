'use client';

import React, { useEffect, useState } from 'react';
import { useParams, useRouter } from 'next/navigation';
import { apiClient } from '@/lib/apiClient';
import { Button } from '@/components/ui/button';
import { debugError } from '@/lib/debugLog';

const VERDICTS = [
  { value: 'strong_yes', label: 'Strong Yes', color: 'bg-green-100 text-green-800 border-green-300' },
  { value: 'yes', label: 'Yes', color: 'bg-emerald-50 text-emerald-700 border-emerald-200' },
  { value: 'maybe', label: 'Maybe', color: 'bg-amber-50 text-amber-700 border-amber-200' },
  { value: 'no', label: 'No', color: 'bg-red-50 text-red-700 border-red-200' },
];

const DIMENSIONS = [
  { key: 'technical_fit', label: 'Technical fit' },
  { key: 'experience_relevance', label: 'Experience relevance' },
  { key: 'culture_fit', label: 'Culture fit' },
];

interface Assignment {
  id: string;
  role_id: string;
  candidate_hash: string;
}

export default function EvaluationFormPage() {
  const { evalId } = useParams<{ evalId: string }>();
  const router = useRouter();
  const [assignment, setAssignment] = useState<Assignment | null>(null);
  const [scores, setScores] = useState<Record<string, number>>({});
  const [verdict, setVerdict] = useState('');
  const [notes, setNotes] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    // Get assignment details from evaluations list
    apiClient<Assignment[]>('/api/employer/evaluations/my-assignments')
      .then((list) => {
        const found = list.find((a) => a.id === evalId);
        setAssignment(found || null);
      })
      .catch((e) => debugError('load assignment', e))
      .finally(() => setLoading(false));
  }, [evalId]);

  const handleSubmit = async () => {
    if (!assignment || !verdict || Object.keys(scores).length === 0) return;
    setSubmitting(true);
    try {
      await apiClient('/api/employer/evaluations/submit', {
        method: 'POST',
        body: JSON.stringify({
          role_id: assignment.role_id,
          candidate_hash: assignment.candidate_hash,
          scores,
          verdict,
          notes,
        }),
      });
      router.push('/employer/evaluations');
    } catch (e) {
      debugError('submit evaluation', e);
    } finally {
      setSubmitting(false);
    }
  };

  if (loading) return <div className="flex flex-1 items-center justify-center"><div className="auth-spinner w-6 h-6" /></div>;
  if (!assignment) return <div className="flex flex-1 items-center justify-center text-muted-foreground text-sm">Evaluation not found.</div>;

  return (
    <div className="flex flex-col flex-1 p-6 gap-6 max-w-xl">
      <div>
        <h1 className="text-xl font-bold text-foreground">Evaluate Candidate</h1>
        <p className="text-sm text-muted-foreground mt-1">
          Your scores are blind — other evaluators cannot see them.
        </p>
      </div>

      {/* Dimension scores */}
      <div className="bg-card border border-border rounded-xl p-5 flex flex-col gap-5">
        {DIMENSIONS.map((dim) => (
          <div key={dim.key}>
            <p className="text-sm font-medium text-foreground mb-2">{dim.label}</p>
            <div className="flex gap-2">
              {[1, 2, 3, 4, 5].map((n) => (
                <button
                  key={n}
                  onClick={() => setScores((s) => ({ ...s, [dim.key]: n }))}
                  className={`w-10 h-10 rounded-lg border text-sm font-semibold transition-colors ${
                    scores[dim.key] === n
                      ? 'bg-primary text-primary-foreground border-primary'
                      : 'bg-background border-border text-muted-foreground hover:border-primary/40'
                  }`}
                >
                  {n}
                </button>
              ))}
            </div>
          </div>
        ))}
      </div>

      {/* Verdict */}
      <div className="bg-card border border-border rounded-xl p-5">
        <p className="text-sm font-medium text-foreground mb-3">Overall recommendation</p>
        <div className="grid grid-cols-2 gap-2">
          {VERDICTS.map((v) => (
            <button
              key={v.value}
              onClick={() => setVerdict(v.value)}
              className={`py-2.5 rounded-lg border text-sm font-medium transition-colors ${
                verdict === v.value ? v.color : 'bg-background border-border text-muted-foreground hover:border-primary/40'
              }`}
            >
              {v.label}
            </button>
          ))}
        </div>
      </div>

      {/* Notes */}
      <div className="bg-card border border-border rounded-xl p-5">
        <p className="text-sm font-medium text-foreground mb-2">Notes for manager (optional)</p>
        <textarea
          value={notes}
          onChange={(e) => setNotes(e.target.value)}
          rows={4}
          placeholder="Key observations, areas to probe further..."
          className="w-full text-sm bg-background border border-border rounded-lg px-3 py-2 outline-none focus:border-primary resize-none"
        />
      </div>

      <Button
        onClick={handleSubmit}
        disabled={submitting || !verdict || Object.keys(scores).length === 0}
        className="w-full"
      >
        {submitting ? 'Submitting…' : 'Submit evaluation'}
      </Button>
    </div>
  );
}
