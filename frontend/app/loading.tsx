import React from "react";
import LoadingSpinner from "@/components/ui/LoadingSpinner";

export default function Loading() {
  return (
    <main className="error-page min-h-screen flex flex-col items-center justify-center px-6 py-20">
      <div className="max-w-lg w-full flex flex-col items-center justify-center text-center">
        <LoadingSpinner size="lg" text="" />
        <p className="error-label mt-6 text-sm uppercase">
          Loading
        </p>
      </div>
    </main>
  );
}
