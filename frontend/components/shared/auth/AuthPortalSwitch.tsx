'use client';

import React from 'react';
import Link from 'next/link';

interface AuthPortalSwitchProps {
  prompt: string;
  href: string;
  label: string;
}

// Bottom-of-page link to switch between the candidate and employer auth portals.
export default function AuthPortalSwitch({ prompt, href, label }: AuthPortalSwitchProps) {
  return (
    <p className="text-center text-[12px] text-muted-foreground">
      {prompt}{' '}
      <Link href={href} className="font-semibold text-primary hover:underline">
        {label}
      </Link>
    </p>
  );
}
