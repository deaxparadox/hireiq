'use client';

import React from 'react';
import Link from 'next/link';

interface AuthPageShellProps {
  children: React.ReactNode;
  variant?: 'default' | 'signup';
  logoHref?: string;
}

export default function AuthPageShell({ children, variant, logoHref = '/' }: AuthPageShellProps) {
  return (
    <div className={`auth-bg min-h-screen w-full flex flex-col${variant === 'signup' ? ' auth-signup' : ''}`}>
      <header className="landing-header">
        <div className="landing-header-inner">
          <Link href={logoHref} className="landing-logo" aria-label="Trajectry">
            Trajectry
          </Link>
          <div className="w-10" aria-hidden />
        </div>
      </header>

      <main
        className="w-full flex-1 flex flex-col items-center justify-center p-4"
        style={{ paddingTop: 'var(--landing-header-height)' }}
      >
        {children}
      </main>
    </div>
  );
}
