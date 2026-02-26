import React from "react";
import Link from "next/link";
import { Home } from "lucide-react";

export default function NotFound() {
  return (
    <main
      className="min-h-screen flex flex-col items-center justify-center px-6 py-20"
      style={{
        background: "linear-gradient(180deg, var(--color-bg-gradient-start) 0%, var(--color-bg-gradient-mid) 50%, var(--color-bg-gradient-end) 100%)",
        fontFamily: "var(--font-family)",
      }}
    >
      <div className="max-w-lg w-full text-center">
        <p
          className="text-6xl sm:text-7xl font-normal tabular-nums mb-2"
          style={{
            color: "var(--color-accent)",
            fontFamily: "var(--font-family-serif)",
            letterSpacing: "var(--tracking-tight)",
            lineHeight: 1,
          }}
        >
          404
        </p>
        <p
          className="text-sm uppercase tracking-widest mb-6"
          style={{ color: "var(--color-text-muted)", letterSpacing: "0.12em" }}
        >
          Page not found
        </p>
        <h1
          className="text-2xl sm:text-3xl font-normal mb-4"
          style={{
            color: "var(--color-text-primary)",
            fontFamily: "var(--font-family-serif)",
            letterSpacing: "var(--tracking-tight)",
            lineHeight: 1.25,
          }}
        >
          This page doesn’t exist or has been moved.
        </h1>
        <p
          className="text-base mb-10 max-w-md mx-auto"
          style={{ color: "var(--color-text-secondary)", lineHeight: 1.6 }}
        >
          Head back home to continue.
        </p>
        <div
          className="w-12 h-px mx-auto mb-10"
          style={{ backgroundColor: "var(--color-border)" }}
        />
        <Link
          href="/"
          className="inline-flex items-center justify-center gap-2 px-5 py-2.5 text-sm font-medium transition-opacity hover:opacity-90"
          style={{
            backgroundColor: "var(--color-accent)",
            color: "var(--color-text-inverse)",
          }}
        >
          <Home className="w-4 h-4" aria-hidden />
          Go home
        </Link>
      </div>
    </main>
  );
}
