"use client";

import React, { useEffect } from "react";
import Link from "next/link";
import * as Sentry from "@sentry/nextjs";
import { debugError } from "@/lib/debugLog";
import { AlertTriangle, Home, RefreshCw } from "lucide-react";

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
    <main
      className="min-h-screen flex flex-col items-center justify-center px-6 py-20"
      style={{
        background: "linear-gradient(180deg, var(--color-bg-gradient-start) 0%, var(--color-bg-gradient-mid) 50%, var(--color-bg-gradient-end) 100%)",
        fontFamily: "var(--font-family)",
      }}
    >
      <div className="max-w-lg w-full text-center">
        <span
          className="inline-flex items-center justify-center w-12 h-12 rounded-full mb-8"
          style={{ backgroundColor: "var(--color-error-light)", color: "var(--color-error)" }}
          aria-hidden
        >
          <AlertTriangle className="w-6 h-6" />
        </span>
        <p
          className="text-sm uppercase mb-3"
          style={{ color: "var(--color-text-muted)" }}
        >
          Error
        </p>
        <h1
          className="text-4xl sm:text-5xl font-normal mb-4"
          style={{
            color: "var(--color-text-primary)",
            fontFamily: "var(--font-family-serif)",
            lineHeight: 1.25,
          }}
        >
          Something went wrong
        </h1>
        <p
          className={`text-base ${error?.message ? "mb-4" : "mb-10"} max-w-md mx-auto`}
          style={{ color: "var(--color-text-secondary)", lineHeight: 1.6 }}
        >
          We ran into an unexpected error. You can try again or head back home.
        </p>
        {/* P3.8: Show the actual error message so users can report it precisely. */}
        {error?.message && (
          <p
            className="text-sm mb-10 max-w-md mx-auto font-mono px-3 py-2 rounded text-left"
            style={{
              color: "var(--color-text-muted)",
              backgroundColor: "var(--color-bg-subtle, rgba(0,0,0,0.04))",
              lineHeight: 1.4,
            }}
          >
            {error.message}
            {error.digest && (
              <span className="block opacity-60 mt-1">Ref: {error.digest}</span>
            )}
          </p>
        )}
        <div
          className="w-12 h-px mx-auto mb-10"
          style={{ backgroundColor: "var(--color-border)" }}
        />
        <div className="flex flex-col sm:flex-row gap-4 justify-center items-center">
          <button
            type="button"
            onClick={reset}
            className="inline-flex items-center justify-center gap-2 px-5 py-2.5 text-sm font-medium transition-colors hover:opacity-90"
            style={{
              backgroundColor: "var(--color-accent)",
              color: "var(--color-text-inverse)",
            }}
          >
            <RefreshCw className="w-4 h-4" aria-hidden />
            Try again
          </button>
          <Link
            href="/"
            className="inline-flex items-center justify-center gap-2 px-5 py-2.5 text-sm font-medium transition-opacity hover:opacity-80"
            style={{ color: "var(--color-text-secondary)" }}
          >
            <Home className="w-4 h-4" aria-hidden />
            Go home
          </Link>
        </div>
      </div>
    </main>
  );
}
