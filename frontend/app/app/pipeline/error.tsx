'use client';

// Audit CR-15: per-route boundary for /app/pipeline. Without it any
// render error in the kanban / saved-companies surface escalates to
// the root error.tsx and the sidebar disappears too. Localising it
// keeps the rest of the authenticated shell usable.

import { useEffect } from 'react';
import * as Sentry from '@sentry/nextjs';
import { RefreshCw } from 'lucide-react';

import { debugError } from '@/lib/debugLog';

interface ErrorProps {
  error: Error & { digest?: string };
  reset: () => void;
}

export default function PipelineError({ error, reset }: ErrorProps) {
  useEffect(() => {
    debugError('Pipeline route error:', error?.message ?? error, error?.digest ? { digest: error.digest } : undefined);
    Sentry.captureException(error, { tags: { boundary: 'route:pipeline' } });
  }, [error]);

  return (
    <div className="flex flex-1 flex-col items-center justify-center p-6 text-center">
      <p className="text-xs uppercase tracking-wider text-muted-foreground">Pipeline error</p>
      <h2 className="mt-2 text-lg font-semibold text-foreground">Couldn&apos;t load your pipeline</h2>
      <p className="mt-2 max-w-md text-sm text-muted-foreground">
        Saved companies and shortlists will be back shortly. Your data is safe — this is a render error.
        {error?.digest && (
          <span className="mt-2 block text-xs text-muted-foreground">Ref: {error.digest}</span>
        )}
      </p>
      <button
        type="button"
        onClick={reset}
        className="mt-5 inline-flex items-center gap-2 rounded-md border border-border bg-card px-4 py-2 text-sm font-medium text-foreground hover:bg-muted"
      >
        <RefreshCw className="h-4 w-4" aria-hidden />
        Try again
      </button>
    </div>
  );
}
