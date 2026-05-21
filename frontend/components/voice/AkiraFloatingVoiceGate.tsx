"use client";

import { usePathname } from 'next/navigation';
import { AkiraFloatingVoiceButton } from './AkiraFloatingVoiceButton';

const HIDDEN_ROUTES = ['/privacy', '/terms', '/security', '/employer'];

export function AkiraFloatingVoiceGate() {
  const pathname = usePathname();
  const shouldHide = HIDDEN_ROUTES.some((route) => pathname === route || pathname.startsWith(`${route}/`));

  if (shouldHide) return null;

  return <AkiraFloatingVoiceButton />;
}
