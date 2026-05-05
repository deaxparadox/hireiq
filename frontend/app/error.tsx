"use client";

import React, { useEffect } from "react";
import Link from "next/link";
import * as Sentry from "@sentry/nextjs";
import { debugError } from "@/lib/debugLog";
import { AlertTriangle, Home, RefreshCw } from "lucide-react";
import { Button } from "@/components/ui/button";

interface ErrorProps {
  error: Error & { digest?: string };
  reset: () => void;
}

export default function Error({ error, reset }: ErrorProps) {
  useEffect(() => {
    debugError("Application error:", error?.message ?? error, error?.digest ? { digest: error.digest } : undefined);
    // Report to Sentry for production visibility
    if (error) Sentry.captureException(error);
  }, [error]);

  return (
    <main className="error-page min-h-screen flex flex-col items-center justify-center px-6 py-20">
      <div className="max-w-lg w-full text-center">
        <span
          className="error-icon inline-flex items-center justify-center w-12 h-12 rounded-full mb-8"
          aria-hidden
        >
          <AlertTriangle className="w-6 h-6" />
        </span>
        <p className="error-label text-sm uppercase mb-3">
          Error
        </p>
        <h1 className="error-heading text-4xl sm:text-5xl font-normal mb-4">
          Something went wrong
        </h1>
        <p className="error-body text-base mb-10 max-w-md mx-auto">
          We ran into an unexpected error. You can try again or head back home.
          {error?.digest && (
            <span className="error-label block text-xs mt-2">
              Ref: {error.digest}
            </span>
          )}
        </p>
        <div className="error-divider w-12 h-px mx-auto mb-10" />
        <div className="flex flex-col sm:flex-row gap-4 justify-center items-center">
          <Button
            type="button"
            onClick={reset}
            className="error-btn-primary inline-flex items-center justify-center gap-2 px-5 py-2.5 text-sm font-medium transition-colors hover:opacity-90"
          >
            <RefreshCw className="w-4 h-4" aria-hidden />
            Try again
          </Button>
          <Link
            href="/"
            className="error-btn-secondary inline-flex rounded-3xl items-center justify-center gap-2 px-5 py-2.5 text-sm font-medium transition-opacity hover:opacity-80"
          >
            <Home className="w-4 h-4" aria-hidden />
            Go home
          </Link>
        </div>
      </div>
    </main>
  );
}
