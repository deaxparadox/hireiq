'use client';

import React, { useCallback, useEffect, useState } from 'react';
import { RefreshCw, Users } from 'lucide-react';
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

  // Check org verification status
  useEffect(() => {
    apiClient<OrgProfile>('/api/employer/org/profile')
      .then((org) => setIsVerified(org.verification_status === 'verified'))
      .catch(() => setIsVerified(true));
  }, []);

  // Load roles on mount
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

  // Run discovery when role changes
  const runDiscovery = useCallback(async (roleId: string, exclude: string[] = []) => {
    if (!roleId) return;
    setLoading(true);
    setError(null);
    try {
      const data = await apiClient<DiscoveryResponse>('/api/employer/discovery/search', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          role_id: roleId,
          limit: 10,
          exclude_hashes: exclude,
          skip_verification: isVerified === false,
        }),
      });
      setCandidates((data as DiscoveryResponse).candidates || []);
    } catch (e: unknown) {
      debugError('Discovery search failed:', e);
      setError('Could not load candidates. Make sure your role has a completed JD.');
      setCandidates([]);
    } finally {
      setLoading(false);
    }
  }, [isVerified]);

  useEffect(() => {
    if (selectedRoleId && isVerified !== null) {
      setSeenHashes([]);
      setActionedHashes(new Set());
      setCandidates([]);
      runDiscovery(selectedRoleId, []);
    }
  }, [selectedRoleId, isVerified, runDiscovery]);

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
    alert('Ask Arika is coming soon in the next sprint.');
  }

  async function handleFindMore() {
    const allSeen = [...seenHashes, ...candidates.map((c) => c.candidate.candidate_hash)];
    setSeenHashes(allSeen);
    setCandidates([]);
    await runDiscovery(selectedRoleId, allSeen);
  }

  if (isVerified === null || rolesLoading) {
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
        <a href="/employer/roles" className="mt-1 text-xs text-primary hover:underline">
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

      {/* Verification notice */}
      {isVerified === false && (
        <div className="px-4 py-3 bg-amber-50 border border-amber-200 rounded-lg text-sm text-amber-800">
          Your account is pending verification. You can browse candidates but cannot express interest yet.
          Contact <a href="mailto:founders@trajectry.com" className="underline">founders@trajectry.com</a> to get verified.
        </div>
      )}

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
              isVerificationGated={isVerified === false}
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
