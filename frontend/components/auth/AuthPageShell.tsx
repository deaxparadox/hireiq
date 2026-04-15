'use client';

import React from 'react';
import Link from 'next/link';

interface AuthPageShellProps {
  children: React.ReactNode;
}

export default function AuthPageShell({ children }: AuthPageShellProps) {
  return (
    <div className="min-h-screen w-full flex flex-col" style={{ backgroundColor: '#FAFAFA' }}>
      <header
        className="sticky top-0 z-50 flex items-center justify-between"
        style={{
          height: 'var(--landing-header-height)',
          borderColor: 'var(--landing-border)',
          paddingLeft: 'var(--landing-pad)',
          paddingRight: 'var(--landing-pad)',
        }}
      >
        <Link href="/" className="no-underline inline-flex items-center pt-4" aria-label="Trajectry">
          <img
            src="/newlogo.png"
            alt="Trajectry"
            width={140}
            height={48}
            className="h-36 w-auto cursor-pointer"
          />
        </Link>
        <div className="w-10" aria-hidden />
      </header>

      <main className="w-full flex-1 flex flex-col items-center justify-center p-4">
        {children}
      </main>
    </div>
  );
}
