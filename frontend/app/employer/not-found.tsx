import React from "react";
import Link from "next/link";
import { Home } from "lucide-react";

export default function EmployerNotFound() {
  return (
    <main className="error-page min-h-screen flex flex-col items-center justify-center px-6 py-20">
      <div className="max-w-lg w-full text-center">
        <p className="error-code text-6xl sm:text-7xl font-normal tabular-nums mb-2">
          404
        </p>
        <p className="error-label text-sm uppercase mb-6">
          Page not found
        </p>
        <h1 className="error-heading text-2xl sm:text-3xl font-normal mb-4">
          This page doesn't exist or has been moved.
        </h1>
        <p className="error-body text-base mb-10 max-w-md mx-auto">
          Head back to the employer portal.
        </p>
        <div className="error-divider w-12 h-px mx-auto mb-10" />
        <Link
          href="/employer/dashboard"
          className="error-btn-primary inline-flex rounded-3xl items-center justify-center gap-2 px-5 py-2.5 text-sm font-medium transition-opacity hover:opacity-90"
        >
          <Home className="w-4 h-4" aria-hidden />
          Go to dashboard
        </Link>
      </div>
    </main>
  );
}
