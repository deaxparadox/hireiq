'use client';

import React, { useCallback, useEffect, useState } from 'react';
import { RefreshCw, Users, ShieldCheck, Mail } from 'lucide-react';
import { apiClient } from '@/lib/apiClient';
import { debugError } from '@/lib/debugLog';
import CandidateCard, { type CandidateCardData } from '@/components/employer/CandidateCard';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { Button } from '@/components/ui/button';

interface Role {
  id: string;
  title: string;
  status: string;
}

interface DiscoveryResponse {
  role_id: string;
  candidates: CandidateCardData[];
  total_pool: number;
}

interface OrgProfile {
  verification_status: string;
}

function BlurredCardSkeleton() {
  return (
    <div className="bg-card border border-border rounded-xl overflow-hidden">
      <div className="p-5">
        <div className="flex items-start justify-between gap-3 mb-4">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-full bg-muted shrink-0" />
            <div className="space-y-1.5">
              <div className="h-3 w-28 bg-muted rounded" />
              <div className="h-2.5 w-40 bg-muted rounded" />
            </div>
          </div>
          <div className="h-6 w-20 bg-muted rounded-full shrink-0" />
        </div>
        <div className="space-y-1.5 mb-4">
          <div className="h-2.5 w-full bg-muted rounded" />
          <div className="h-2.5 w-4/5 bg-muted rounded" />
        </div>
        <div className="flex gap-1.5 mb-4">
          {[60, 80, 50, 70].map((w, i) => (
            <div key={i} className="h-5 bg-muted rounded-full" style={{ width: `${w}px` }} />
          ))}
        </div>
        <div className="grid grid-cols-2 gap-3">
          <div className="space-y-1">
            <div className="h-2.5 w-16 bg-muted rounded" />
            {[1, 2, 3].map((i) => <div key={i} className="h-2.5 w-full bg-muted rounded" />)}
          </div>
          <div className="space-y-1">
            <div className="h-2.5 w-12 bg-muted rounded" />
            {[1, 2].map((i) => <div key={i} className="h-2.5 w-full bg-muted rounded" />)}
          </div>
        </div>
      </div>
      <div className="border-t border-border px-5 py-3 flex gap-2">
        <div className="h-8 w-32 bg-muted rounded-md" />
        <div className="h-8 w-24 bg-muted rounded-md" />
        <div className="h-8 w-16 bg-muted rounded-md ml-auto" />
      </div>
    </div>
  );
}

function VerificationPendingState({ candidateCount }: { candidateCount: number | null }) {
  return (
    <div className="flex flex-col gap-5 p-6 w-full">
      <div>
        <h1 className="text-lg font-semibold text-foreground">Top introductions</h1>
        <p className="text-sm text-muted-foreground mt-0.5">Anonymous candidates hand-picked by Arika</p>
      </div>

      <div className="relative">
        <div className="flex flex-col gap-4 blur-sm pointer-events-none select-none" aria-hidden="true">
          {[1, 2, 3].map((i) => <BlurredCardSkeleton key={i} />)}
        </div>

        <div className="absolute inset-0 flex flex-col items-center justify-center gap-5 text-center px-8">
          <div className="bg-background/90 backdrop-blur-sm rounded-2xl p-8 flex flex-col items-center gap-5 max-w-sm w-full shadow-sm border border-border">
            <div className="w-14 h-14 rounded-full bg-amber-50 flex items-center justify-center">
              <ShieldCheck size={28} className="text-amber-500" />
            </div>
            <div className="space-y-2">
              <h2 className="text-base font-semibold text-foreground">Account pending verification</h2>
              {candidateCount != null && (
                <p className="text-sm font-medium text-foreground">
                  {candidateCount} candidate{candidateCount !== 1 ? 's' : ''} already matched
                </p>
              )}
              <p className="text-sm text-muted-foreground leading-relaxed">
                We're reviewing your account. You'll hear back within 24 hours. Once verified, you'll see your matches here.
              </p>
            </div>
            <a
              href="mailto:founders@trajectry.com"
              className="inline-flex items-center gap-2 text-sm text-primary hover:underline"
            >
              <Mail size={14} />
              founders@trajectry.com
            </a>
          </div>
        </div>
      </div>
    </div>
  );
}

export default function CandidatesPage() {
  const [roles, setRoles] = useState<Role[]>([]);
  const [selectedRoleId, setSelectedRoleId] = useState<string>('');
  const [candidates, setCandidates] = useState<CandidateCardData[]>([]);
  const [actionedHashes, setActionedHashes] = useState<Set<string>>(new Set());
  const [seenHashes, setSeenHashes] = useState<string[]>([]);
  const [loading, setLoading] = useState(false);
  const [rolesLoading, setRolesLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [isVerified, setIsVerified] = useState<boolean | null>(null);
  const [poolCount, setPoolCount] = useState<number | null>(null);

  // Check org verification status before anything else
  useEffect(() => {
    apiClient<OrgProfile>('/api/employer/org/profile')
      .then((org) => setIsVerified(org.verification_status === 'verified'))
      .catch(() => setIsVerified(true)); // default to showing discovery on error
  }, []);

  // Load roles on mount (runs for all employers, including unverified)
  useEffect(() => {
    async function loadRoles() {
      try {
        const data = await apiClient<Role[]>('/api/employer/roles');
        const active = Array.isArray(data) ? data.filter((r) => r.status === 'active') : [];
        setRoles(active);
        if (active.length > 0) setSelectedRoleId(active[0].id);
      } catch (e) {
        debugError('Failed to load roles:', e);
        setError('Could not load roles');
      } finally {
        setRolesLoading(false);
      }
    }
    loadRoles();
  }, []);

  // For unverified employers: fetch cached pool count to show in blurred preview
  useEffect(() => {
    if (isVerified !== false || !selectedRoleId) return;
    apiClient<DiscoveryResponse>(`/api/employer/discovery/results/${selectedRoleId}`)
      .then((data) => setPoolCount((data as DiscoveryResponse).candidates?.length ?? null))
      .catch(() => setPoolCount(null));
  }, [isVerified, selectedRoleId]);

  // Run discovery when role changes
  const runDiscovery = useCallback(async (roleId: string, exclude: string[] = []) => {
    if (!roleId) return;
    setLoading(true);
    setError(null);
    try {
      const data = await apiClient<DiscoveryResponse>('/api/employer/discovery/search', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ role_id: roleId, limit: 10, exclude_hashes: exclude }),
      });
      setCandidates((data as DiscoveryResponse).candidates || []);
    } catch (e: unknown) {
      debugError('Discovery search failed:', e);
      const message = (e as { status?: number })?.status === 403
        ? 'Your account is pending verification. Contact us to unlock candidate introductions.'
        : 'Could not load candidates. Make sure your role has a completed JD.';
      setError(message);
      setCandidates([]);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (selectedRoleId) {
      setSeenHashes([]);
      setActionedHashes(new Set());
      setCandidates([]);
      runDiscovery(selectedRoleId, []);
    }
  }, [selectedRoleId, runDiscovery]);

  async function recordSignal(hash: string, signal: string, skipReason?: string) {
    if (!selectedRoleId) return;
    try {
      await apiClient(`/api/employer/candidates/${hash}/signal`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ role_id: selectedRoleId, signal, skip_reason: skipReason || null }),
      });
    } catch (e) {
      debugError('Signal record failed:', e);
    }
  }

  async function handleExpressInterest(hash: string) {
    setActionedHashes((prev) => new Set(prev).add(hash));
    // Backend express_interest endpoint records the signal — no duplicate needed here
    window.location.href = `/employer/interest/express?role_id=${selectedRoleId}&hash=${hash}`;
  }

  async function handleSkip(hash: string, reason: string) {
    setActionedHashes((prev) => new Set(prev).add(hash));
    setSeenHashes((prev) => [...prev, hash]);
    await recordSignal(hash, 'skipped', reason);
  }

  async function handleSave(hash: string) {
    await recordSignal(hash, 'saved');
  }

  function handleAskArika(hash: string) {
    // Story 13 — placeholder until implemented
    alert('Ask Arika is coming soon in the next sprint.');
  }

  async function handleFindMore() {
    const allSeen = [...seenHashes, ...candidates.map((c) => c.candidate.candidate_hash)];
    setSeenHashes(allSeen);
    setCandidates([]);
    await runDiscovery(selectedRoleId, allSeen);
  }

  // Show verification pending state before anything else
  if (isVerified === false) return <VerificationPendingState candidateCount={poolCount} />;
  if (isVerified === null) return (
    <div className="flex flex-1 items-center justify-center p-8">
      <div className="auth-spinner w-6 h-6" />
    </div>
  );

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
        <div className="flex items-center justify-center w-14 h-14 rounded-full bg-muted">
          <Users size={24} className="text-muted-foreground" />
        </div>
        <p className="text-sm font-medium text-foreground">No active roles yet</p>
        <p className="text-xs text-muted-foreground max-w-xs">
          Create a role and complete the Arika intake session before searching for candidates.
        </p>
        <a
          href="/employer/roles"
          className="mt-1 text-xs text-primary hover:underline"
        >
          Go to Roles →
        </a>
      </div>
    );
  }

  const visibleCandidates = candidates.filter(
    (c) => !actionedHashes.has(c.candidate.candidate_hash)
  );

  return (
    <div className="flex flex-col gap-5 p-6 w-full h-full overflow-y-auto">

      {/* Header */}
      <div className="flex items-start justify-between gap-4">
        <div>
          <h1 className="text-lg font-semibold text-foreground">Top introductions</h1>
          <p className="text-sm text-muted-foreground mt-0.5">Anonymous candidates hand-picked by Arika</p>
        </div>
        <div className="flex items-center gap-2 shrink-0">
          {roles.length > 1 && (
            <Select value={selectedRoleId} onValueChange={setSelectedRoleId}>
              <SelectTrigger className="h-9 w-56 text-sm">
                <SelectValue placeholder="Select role" />
              </SelectTrigger>
              <SelectContent>
                {roles.map((r) => (
                  <SelectItem key={r.id} value={r.id}>{r.title}</SelectItem>
                ))}
              </SelectContent>
            </Select>
          )}
          {!loading && (
            <span className="text-xs text-muted-foreground whitespace-nowrap">
              {visibleCandidates.length} candidate{visibleCandidates.length !== 1 ? 's' : ''}
            </span>
          )}
        </div>
      </div>

      {/* Error */}
      {error && (
        <div className="px-4 py-3 bg-destructive/10 border border-destructive/20 rounded-lg text-sm text-destructive">
          {error}
        </div>
      )}

      {/* Loading skeleton */}
      {loading && (
        <div className="flex flex-col gap-3">
          {[1, 2, 3].map((i) => (
            <div key={i} className="h-32 bg-muted animate-pulse rounded-lg" />
          ))}
        </div>
      )}

      {/* Candidate cards */}
      {!loading && visibleCandidates.length > 0 && (
        <div className="flex flex-col gap-4">
          {visibleCandidates.map((data, idx) => (
            <CandidateCard
              key={data.candidate.candidate_hash}
              data={data}
              index={idx}
              onExpressInterest={handleExpressInterest}
              onSkip={handleSkip}
              onSave={handleSave}
              onAskArika={handleAskArika}
              isActioned={actionedHashes.has(data.candidate.candidate_hash)}
            />
          ))}
        </div>
      )}

      {/* Empty state */}
      {!loading && !error && visibleCandidates.length === 0 && candidates.length > 0 && (
        <div className="text-center py-8 text-sm text-muted-foreground">
          You&apos;ve reviewed all current candidates.
        </div>
      )}

      {/* Find more */}
      {!loading && !error && (
        <Button variant="outline" onClick={handleFindMore} className="gap-2 self-start">
          <RefreshCw size={14} />
          Find more candidates
        </Button>
      )}
    </div>
  );
}
