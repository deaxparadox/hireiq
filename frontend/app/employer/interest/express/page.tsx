'use client';

import React, { useEffect, useState, Suspense } from 'react';
import { useRouter, useSearchParams } from 'next/navigation';
import { CheckCircle2, AlertCircle, Loader2 } from 'lucide-react';
import { apiClient } from '@/lib/apiClient';
import { Button } from '@/components/ui/button';

type State = 'loading' | 'success' | 'duplicate' | 'unverified' | 'error';

function ExpressInterestContent() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const roleId = searchParams?.get('role_id') ?? '';
  const candidateHash = searchParams?.get('hash') ?? '';

  const [state, setState] = useState<State>('loading');

  useEffect(() => {
    if (!roleId || !candidateHash) {
      setState('error');
      return;
    }

    apiClient('/api/employer/interest/express', {
      method: 'POST',
      body: JSON.stringify({ role_id: roleId, candidate_hash: candidateHash }),
    })
      .then(() => {
        setState('success');
        setTimeout(() => router.replace('/employer/candidates'), 2000);
      })
      .catch((err: unknown) => {
        const status = (err as { status?: number })?.status;
        if (status === 409) setState('duplicate');
        else if (status === 403) setState('unverified');
        else setState('error');
      });
  }, [roleId, candidateHash, router]);

  return (
    <div className="flex flex-col flex-1 items-center justify-center p-8 gap-6 text-center">
      {state === 'loading' && (
        <>
          <Loader2 size={40} className="text-primary animate-spin" />
          <p className="text-sm text-muted-foreground">Sending interest…</p>
        </>
      )}

      {state === 'success' && (
        <>
          <CheckCircle2 size={48} className="text-green-500" />
          <div>
            <p className="text-base font-semibold text-foreground">Interest sent!</p>
            <p className="text-sm text-muted-foreground mt-1">
              The candidate has been notified. Redirecting you back…
            </p>
          </div>
        </>
      )}

      {state === 'duplicate' && (
        <>
          <AlertCircle size={48} className="text-amber-500" />
          <div>
            <p className="text-base font-semibold text-foreground">Already expressed interest</p>
            <p className="text-sm text-muted-foreground mt-1">
              You've already expressed interest in this candidate for this role.
            </p>
          </div>
          <Button variant="outline" onClick={() => router.replace('/employer/candidates')}>
            Back to candidates
          </Button>
        </>
      )}

      {state === 'unverified' && (
        <>
          <AlertCircle size={48} className="text-amber-500" />
          <div>
            <p className="text-base font-semibold text-foreground">Account not verified</p>
            <p className="text-sm text-muted-foreground mt-1">
              Your organisation needs to be verified before expressing interest in candidates.
              Contact us to complete verification.
            </p>
          </div>
          <Button variant="outline" onClick={() => router.replace('/employer/candidates')}>
            Back to candidates
          </Button>
        </>
      )}

      {state === 'error' && (
        <>
          <AlertCircle size={48} className="text-destructive" />
          <div>
            <p className="text-base font-semibold text-foreground">Something went wrong</p>
            <p className="text-sm text-muted-foreground mt-1">
              Could not express interest. Please try again.
            </p>
          </div>
          <Button variant="outline" onClick={() => router.replace('/employer/candidates')}>
            Back to candidates
          </Button>
        </>
      )}
    </div>
  );
}

export default function ExpressInterestPage() {
  return (
    <Suspense fallback={
      <div className="flex flex-1 items-center justify-center">
        <Loader2 size={32} className="text-primary animate-spin" />
      </div>
    }>
      <ExpressInterestContent />
    </Suspense>
  );
}
