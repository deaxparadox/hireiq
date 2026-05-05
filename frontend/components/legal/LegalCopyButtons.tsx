"use client";

import { Download, Printer } from "lucide-react";

interface LegalCopyButtonsProps {
  documentTitle: string;
}

export default function LegalCopyButtons({ documentTitle }: LegalCopyButtonsProps) {
  const printDocument = () => {
    const previousTitle = document.title;
    document.title = documentTitle;
    window.print();
    window.setTimeout(() => {
      document.title = previousTitle;
    }, 500);
  };

  return (
    <div className="mt-3 flex flex-wrap gap-2 md:flex-nowrap">
      <button
        type="button"
        onClick={printDocument}
        className="inline-flex items-center gap-1 rounded-md border border-border bg-card px-2 py-1.5 text-[10px] font-medium leading-none text-foreground whitespace-nowrap"
      >
        <Download className="h-2.5 w-2.5" aria-hidden />
        Save as PDF
      </button>
      <button
        type="button"
        onClick={printDocument}
        className="inline-flex items-center gap-1 rounded-md border border-border bg-card px-2 py-1.5 text-[10px] font-medium leading-none text-foreground whitespace-nowrap"
      >
        <Printer className="h-2.5 w-2.5" aria-hidden />
        Print
      </button>
    </div>
  );
}
