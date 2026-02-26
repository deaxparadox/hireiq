import React from "react";
import LoadingSpinner from "@/components/ui/LoadingSpinner";

export default function Loading() {
  return (
    <main
      className="min-h-screen flex flex-col items-center justify-center px-6 py-20"
      style={{
        background:
          "linear-gradient(180deg, var(--color-bg-gradient-start) 0%, var(--color-bg-gradient-mid) 50%, var(--color-bg-gradient-end) 100%)",
        fontFamily: "var(--font-family)",
      }}
    >
      <div className="max-w-lg w-full flex flex-col items-center justify-center text-center">
        <LoadingSpinner size="lg" text="" />
        <p
          className="mt-6 text-sm uppercase tracking-widest"
          style={{ color: "var(--color-text-muted)", letterSpacing: "0.12em" }}
        >
          Loading
        </p>
      </div>
    </main>
  );
}
