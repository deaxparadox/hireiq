'use client';

// Audit CR-15: per-route boundary so a render error on /app/emails
// doesn't bounce the user to the global error page. The sidebar +
// other tabs stay usable; only the emails list shows a retry.

import { useEffect } from 'react';
import * as Sentry from '@sentry/nextjs';
import { RefreshCw } from 'lucide-react';

import { debugError } from '@/lib/debugLog';

interface ErrorProps {
  error: Error & { digest?: string };
  reset: () => void;
}

export default function EmailsError({ error, reset }: ErrorProps) {
  useEffect(() => {
    debugError('Emails route error:', error?.message ?? error, error?.digest ? { digest: error.digest } : undefined);
    Sentry.captureException(error, { tags: { boundary: 'route:emails' } });
  }, [error]);

  return (
    <div className="flex flex-1 flex-col items-center justify-center p-6 text-center">
      <p className="text-xs uppercase tracking-wider text-muted-foreground">Emails error</p>
      <h2 className="mt-2 text-lg font-semibold text-foreground">Couldn&apos;t load your sent emails</h2>
      <p className="mt-2 max-w-md text-sm text-muted-foreground">
        Delivery status and engagement metrics will be back shortly. Other parts of the app should still work.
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
