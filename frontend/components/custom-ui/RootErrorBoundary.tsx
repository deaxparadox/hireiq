'use client';

// Root-level React error boundary. Audit F1.
//
// Why this exists:
// - Next.js's built-in error.tsx / global-error.tsx catch errors inside
//   route segments, but they don't cover errors thrown during the initial
//   provider tree render (AuthProvider, SettingsProvider, SWRProvider,
//   PostHogProvider, ToastProvider). One bug in any of those would
//   white-screen the entire app.
// - This boundary wraps the provider tree so a provider crash falls back
//   to a recoverable error UI instead of a blank screen.
//
// Reporting: errors are forwarded to Sentry via the @sentry/nextjs client
// SDK (already configured in instrumentation-client.ts). componentDidCatch
// also logs to the console for local dev.
//
// Recovery: the fallback offers a "Reload" button that does a full page
// refresh. We don't try to reset React state because by the time we land
// here the underlying provider state is corrupt — a clean reload is the
// most reliable path back to a working app.

import React from 'react';
import * as Sentry from '@sentry/nextjs';

interface RootErrorBoundaryProps {
  children: React.ReactNode;
}

interface RootErrorBoundaryState {
  hasError: boolean;
  errorMessage: string | null;
}

export class RootErrorBoundary extends React.Component<
  RootErrorBoundaryProps,
  RootErrorBoundaryState
> {
  state: RootErrorBoundaryState = {
    hasError: false,
    errorMessage: null,
  };

  static getDerivedStateFromError(error: Error): RootErrorBoundaryState {
    return {
      hasError: true,
      // Keep the message in state for display, but never show raw stack
      // traces in prod — those go to Sentry.
      errorMessage: error.message || 'Unknown error',
    };
  }

  componentDidCatch(error: Error, errorInfo: React.ErrorInfo): void {
    Sentry.captureException(error, {
      contexts: {
        react: { componentStack: errorInfo.componentStack ?? '' },
      },
      tags: { boundary: 'root' },
    });
    if (process.env.NODE_ENV !== 'production') {
      // eslint-disable-next-line no-console
      console.error('RootErrorBoundary caught:', error, errorInfo);
    }
  }

  private handleReload = (): void => {
    if (typeof window !== 'undefined') {
      window.location.reload();
    }
  };

  render(): React.ReactNode {
    if (!this.state.hasError) {
      return this.props.children;
    }

    return (
      <div className="min-h-screen flex items-center justify-center bg-background px-4">
        <div className="max-w-md w-full text-center">
          <h1 className="text-2xl font-semibold text-foreground mb-3">
            Something went wrong
          </h1>
          <p className="text-muted-foreground mb-6">
            We hit an unexpected error and the page couldn&apos;t render.
            Our team has been notified. Reloading the page usually fixes it.
          </p>
          <button
            type="button"
            onClick={this.handleReload}
            className="inline-flex items-center justify-center rounded-md bg-primary px-4 py-2 text-sm font-medium text-primary-foreground hover:bg-primary/90 transition-colors"
          >
            Reload page
          </button>
          {process.env.NODE_ENV !== 'production' && this.state.errorMessage && (
            <pre className="mt-6 text-left text-xs text-muted-foreground bg-card border border-border rounded p-3 overflow-auto max-h-48">
              {this.state.errorMessage}
            </pre>
          )}
        </div>
      </div>
    );
  }
}
