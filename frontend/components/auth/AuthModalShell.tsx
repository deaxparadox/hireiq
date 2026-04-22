import React from 'react';

interface AuthModalShellProps {
  isOpen: boolean;
  onClose: () => void;
  /** When false, clicking backdrop does NOT close (e.g. success state). Default: true. */
  backdropClose?: boolean;
  children: React.ReactNode;
}

export default function AuthModalShell({ isOpen, onClose, backdropClose = true, children }: AuthModalShellProps) {
  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-[300] flex items-center justify-center p-4 transition-all" role="dialog" aria-modal="true">
      <div
        className="absolute inset-0 bg-[#0c0c0c]/60 backdrop-blur-[8px] animate-in fade-in duration-300"
        onClick={backdropClose ? onClose : undefined}
        aria-hidden
      />
      <div className="relative z-10 w-full max-w-[420px] transform transition-all animate-modalFadeIn">
        <div className="bg-white rounded-[24px] shadow-[0_20px_50px_rgba(0,0,0,0.15)] border border-gray-100 overflow-hidden">
          <div className="p-8">
            {children}
          </div>
        </div>
      </div>
    </div>
  );
}
