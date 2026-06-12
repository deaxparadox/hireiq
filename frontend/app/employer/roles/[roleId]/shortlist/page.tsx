'use client';

import React, { useEffect, useState } from 'react';
import { useParams, useRouter } from 'next/navigation';
import Link from 'next/link';
import { ArrowLeft, Trash2, GitCompare } from 'lucide-react';
import { apiClient } from '@/lib/apiClient';
import { Button } from '@/components/ui/button';
import { debugError } from '@/lib/debugLog';

export default function ShortlistPage() {
  const { roleId } = useParams<{ roleId: string }>();
  const router = useRouter();
  const [shortlist, setShortlist] = useState<string[]>([]);
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    apiClient<{ shortlist: string[] }>(`/api/employer/roles/${roleId}/shortlist`)
      .then((r) => setShortlist(r.shortlist))
      .catch((e) => debugError('shortlist', e))
      .finally(() => setLoading(false));
  }, [roleId]);

  const removeCandidate = async (hash: string) => {
    try {
      await apiClient(`/api/employer/roles/${roleId}/shortlist/${hash}`, { method: 'DELETE', body: '{}' });
      setShortlist((prev) => prev.filter((h) => h !== hash));
      setSelected((prev) => { const n = new Set(prev); n.delete(hash); return n; });
    } catch (e) { debugError('remove shortlist', e); }
  };

  const toggleSelect = (hash: string) => {
    setSelected((prev) => {
      const n = new Set(prev);
      if (n.has(hash)) n.delete(hash); else n.add(hash);
      return n;
    });
  };

  const compareSelected = () => {
    if (selected.size < 2) return;
    const hashes = Array.from(selected).join(',');
    router.push(`/employer/roles/${roleId}/compare?candidates=${hashes}`);
  };

  if (loading) return <div className="flex flex-1 items-center justify-center"><div className="auth-spinner w-6 h-6" /></div>;

  return (
    <div className="flex flex-col flex-1 p-6 gap-6">
      <Link href={`/employer/roles/${roleId}`} className="inline-flex items-center gap-2 text-sm text-muted-foreground hover:text-foreground w-fit">
        <ArrowLeft size={16} /> Role detail
      </Link>

      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-bold text-foreground">Shortlist</h1>
          <p className="text-sm text-muted-foreground mt-0.5">{shortlist.length} candidate{shortlist.length !== 1 ? 's' : ''} shortlisted</p>
        </div>
        {selected.size >= 2 && (
          <Button size="sm" onClick={compareSelected} className="gap-1.5">
            <GitCompare size={14} />
            Compare {selected.size} selected
          </Button>
        )}
      </div>

      {shortlist.length === 0 && (
        <div className="bg-card border border-border rounded-xl p-10 text-center">
          <p className="text-sm text-muted-foreground">No candidates shortlisted yet. Save candidates from the discovery view.</p>
        </div>
      )}

      <div className="flex flex-col gap-3">
        {shortlist.map((hash, i) => (
          <div
            key={hash}
            className={`bg-card border rounded-xl p-4 flex items-center gap-3 transition-colors ${
              selected.has(hash) ? 'border-primary' : 'border-border'
            }`}
          >
            <input
              type="checkbox"
              checked={selected.has(hash)}
              onChange={() => toggleSelect(hash)}
              className="h-4 w-4 rounded border-border"
            />
            <div className="flex-1">
              <p className="text-sm font-medium text-foreground">
                Candidate {String.fromCharCode(65 + i)}
              </p>
              <p className="text-xs text-muted-foreground font-mono mt-0.5">{hash.slice(0, 12)}…</p>
            </div>
            <Link
              href={`/employer/candidates?role=${roleId}&highlight=${hash}`}
              className="text-xs text-primary hover:underline"
            >
              View
            </Link>
            <button
              onClick={() => removeCandidate(hash)}
              className="text-muted-foreground hover:text-destructive transition-colors"
              aria-label="Remove from shortlist"
            >
              <Trash2 size={14} />
            </button>
          </div>
        ))}
      </div>
    </div>
  );
}
