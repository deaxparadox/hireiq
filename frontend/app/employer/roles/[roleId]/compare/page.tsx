'use client';

import React, { useEffect, useState } from 'react';
import { useParams, useSearchParams } from 'next/navigation';
import Link from 'next/link';
import { ArrowLeft, AlertTriangle } from 'lucide-react';
import { apiClient } from '@/lib/apiClient';
import { Badge } from '@/components/ui/badge';
import { debugError } from '@/lib/debugLog';

interface CandidateRow {
  candidate_hash: string;
  experience_years: number | null;
  seniority: string | null;
  location: string | null;
  remote_preference: string | null;
  skills: string[];
  target_salary: number | null;
  availability: string | null;
  match_score: number | null;
  skill_score: number | null;
  team_eval_avg: number | null;
  team_verdict: string | null;
  eval_count: number;
  disagreements: string[];
}

interface ComparisonData {
  candidates: CandidateRow[];
  role_id: string;
}

const ROWS: { key: keyof CandidateRow; label: string }[] = [
  { key: 'experience_years', label: 'Experience (yrs)' },
  { key: 'seniority', label: 'Seniority' },
  { key: 'location', label: 'Location' },
  { key: 'remote_preference', label: 'Work style' },
  { key: 'match_score', label: 'Match score' },
  { key: 'skill_score', label: 'Skill match' },
  { key: 'team_eval_avg', label: 'Team eval avg' },
  { key: 'team_verdict', label: 'Team verdict' },
  { key: 'target_salary', label: 'Target salary' },
  { key: 'availability', label: 'Availability' },
];

function fmt(val: unknown): string {
  if (val === null || val === undefined) return '—';
  if (typeof val === 'number') return val % 1 === 0 ? String(val) : val.toFixed(1);
  return String(val).replace(/_/g, ' ');
}

function bestWorst(data: ComparisonData, key: keyof CandidateRow): { best: string; worst: string } {
  const numeric = data.candidates
    .map((c) => ({ hash: c.candidate_hash, val: c[key] }))
    .filter((x) => typeof x.val === 'number') as { hash: string; val: number }[];
  if (numeric.length < 2) return { best: '', worst: '' };
  const sorted = [...numeric].sort((a, b) => b.val - a.val);
  return { best: sorted[0].hash, worst: sorted[sorted.length - 1].hash };
}

export default function ComparePage() {
  const { roleId } = useParams<{ roleId: string }>();
  const searchParams = useSearchParams();
  const candidatesParam = searchParams?.get('candidates') || '';
  const [data, setData] = useState<ComparisonData | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!candidatesParam) return;
    apiClient<ComparisonData>(`/api/employer/roles/${roleId}/compare?candidates=${encodeURIComponent(candidatesParam)}`)
      .then(setData)
      .catch((e) => debugError('comparison', e))
      .finally(() => setLoading(false));
  }, [roleId, candidatesParam]);

  if (loading) return <div className="flex flex-1 items-center justify-center"><div className="auth-spinner w-6 h-6" /></div>;
  if (!data || data.candidates.length === 0) return <div className="flex flex-1 items-center justify-center text-sm text-muted-foreground">No comparison data.</div>;

  const labels = data.candidates.map((_, i) => String.fromCharCode(65 + i));

  return (
    <div className="flex flex-col flex-1 p-6 gap-6 overflow-x-auto">
      <Link href={`/employer/roles/${roleId}/shortlist`} className="inline-flex items-center gap-2 text-sm text-muted-foreground hover:text-foreground w-fit">
        <ArrowLeft size={16} /> Shortlist
      </Link>

      <h1 className="text-xl font-bold text-foreground">Candidate Comparison</h1>

      <div className="overflow-x-auto">
        <table className="w-full text-sm border-collapse">
          <thead>
            <tr>
              <th className="text-left text-xs font-semibold text-muted-foreground py-2 pr-4 w-32">Dimension</th>
              {data.candidates.map((c, i) => (
                <th key={c.candidate_hash} className="text-center text-sm font-semibold text-foreground px-4 py-2 min-w-[130px]">
                  Candidate {labels[i]}
                  {c.disagreements.length > 0 && (
                    <div className="flex items-center justify-center gap-1 text-amber-500 text-xs font-normal mt-0.5">
                      <AlertTriangle size={10} />
                      {c.disagreements.length} disagreement{c.disagreements.length !== 1 ? 's' : ''}
                    </div>
                  )}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {ROWS.map(({ key, label }) => {
              const { best, worst } = bestWorst(data, key);
              return (
                <tr key={key} className="border-t border-border">
                  <td className="py-2.5 pr-4 text-xs text-muted-foreground font-medium">{label}</td>
                  {data.candidates.map((c) => {
                    const val = c[key];
                    const isBest = best === c.candidate_hash && best !== '';
                    const isWorst = worst === c.candidate_hash && worst !== '' && best !== worst;
                    return (
                      <td
                        key={c.candidate_hash}
                        className={`px-4 py-2.5 text-center text-sm ${
                          isBest ? 'bg-green-50 text-green-800 font-semibold' :
                          isWorst ? 'bg-amber-50 text-amber-700' :
                          'text-foreground'
                        }`}
                      >
                        {key === 'skills'
                          ? (c.skills?.slice(0, 3).join(', ') || '—')
                          : fmt(val)}
                      </td>
                    );
                  })}
                </tr>
              );
            })}

            {/* Skills row */}
            <tr className="border-t border-border">
              <td className="py-2.5 pr-4 text-xs text-muted-foreground font-medium">Top skills</td>
              {data.candidates.map((c) => (
                <td key={c.candidate_hash} className="px-4 py-2.5">
                  <div className="flex flex-wrap gap-1 justify-center">
                    {(c.skills || []).slice(0, 3).map((s) => (
                      <Badge key={s} variant="secondary" className="text-xs">{s}</Badge>
                    ))}
                    {!c.skills?.length && <span className="text-muted-foreground">—</span>}
                  </div>
                </td>
              ))}
            </tr>
          </tbody>
        </table>
      </div>

      <p className="text-xs text-muted-foreground">
        Green = best in column · Amber = lowest in column · Disagreements = 2+ point spread in team evaluations
      </p>
    </div>
  );
}
