"use client";

import { useEffect, useState } from "react";
import { ArrowUp } from "lucide-react";

export default function BackToTopButton() {
  const [visible, setVisible] = useState(false);

  useEffect(() => {
    const updateVisibility = () => {
      setVisible(window.scrollY > 320);
    };

    updateVisibility();
    window.addEventListener("scroll", updateVisibility, { passive: true });
    return () => window.removeEventListener("scroll", updateVisibility);
  }, []);

  if (!visible) {
    return null;
  }

  return (
    <button
      type="button"
      onClick={() => window.scrollTo({ top: 0, behavior: "smooth" })}
      className="legal-print-hidden fixed bottom-6 right-6 hidden items-center gap-1.5 rounded-full border border-border bg-card px-4 py-2 text-[12px] font-semibold text-muted-foreground shadow-sm transition-colors hover:text-foreground md:inline-flex"
      aria-label="Back to top"
    >
      <ArrowUp className="h-3.5 w-3.5" aria-hidden />
      Back to top
    </button>
  );
}
