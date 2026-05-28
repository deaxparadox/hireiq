import React, { useRef } from 'react';
import { useFocusTrap } from '@/hooks/useFocusTrap';

interface AuthModalShellProps {
  isOpen: boolean;
  onClose: () => void;
  /** When false, clicking backdrop does NOT close (e.g. success state). Default: true. */
  backdropClose?: boolean;
  labelledBy?: string;
  describedBy?: string;
  children: React.ReactNode;
}

export default function AuthModalShell({
  isOpen,
  onClose,
  backdropClose = true,
  labelledBy,
  describedBy,
  children,
}: AuthModalShellProps) {
  const dialogRef = useRef<HTMLDivElement>(null);
  useFocusTrap(dialogRef, isOpen, backdropClose ? onClose : undefined);

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-[var(--z-toast)] flex items-center justify-center p-4 transition-all">
      <div
        className="absolute inset-0 bg-black/60 backdrop-blur-[8px] animate-in fade-in duration-300"
        onClick={backdropClose ? onClose : undefined}
        aria-hidden
      />
      <div
        ref={dialogRef}
        className="relative z-10 w-full max-w-[420px] transform transition-all animate-modalFadeIn"
        role="dialog"
        aria-modal="true"
        aria-labelledby={labelledBy}
        aria-describedby={describedBy}
        tabIndex={-1}
      >
        <div className="bg-card rounded-[24px] shadow-[0_20px_50px_rgba(0,0,0,0.15)] border border-border-light overflow-hidden">
          <div className="p-8">
            {children}
          </div>
        </div>
      </div>
    </div>
  );
}
