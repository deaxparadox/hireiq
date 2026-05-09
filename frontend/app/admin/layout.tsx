'use client';

import React, { useState, useEffect } from 'react';
import Link from 'next/link';
import Image from 'next/image';
import { usePathname, useRouter } from 'next/navigation';
import {
  LayoutDashboard,
  Users,
  ScrollText,
  Activity,
  ArrowLeft,
} from 'lucide-react';
import { useAuth } from '@/hooks/useAuth';
import LoadingSpinner from '@/components/ui/LoadingSpinner';
import { apiClient, isApiAbortError } from '@/lib/apiClient';
import { debugError } from '@/lib/debugLog';

export default function AdminLayout({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const { session, loading: authLoading } = useAuth();
  const [authChecked, setAuthChecked] = useState(false);

  useEffect(() => {
    const controller = new AbortController();
    const verifyAdmin = async () => {
      if (authLoading) return;

      if (!session?.access_token) {
        router.push('/');
        return;
      }

      try {
        const data = await apiClient<{ role: string }>('/user/role', {
          signal: controller.signal,
        });
        if (data.role !== 'admin') {
          router.push('/');
          return;
        }
        setAuthChecked(true);
      } catch (err) {
        if (isApiAbortError(err)) return;
        debugError('AdminLayout: Error verifying admin:', err);
        router.push('/');
      }
    };

    verifyAdmin();
    return () => controller.abort();
  }, [session, router, authLoading]);

  if (authLoading || !authChecked) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-card">
        <LoadingSpinner text="Connecting to Admin Portal..." size="xl" className="[&_p]:text-muted-foreground [&_svg]:text-primary" />
      </div>
    );
  }

  const navItems = [
    { name: 'Dashboard', href: '/admin', icon: LayoutDashboard },
    { name: 'Users', href: '/admin/users', icon: Users },
    { name: 'Audit Logs', href: '/admin/audit-logs', icon: ScrollText },
    { name: 'Health', href: '/admin/health', icon: Activity },
  ];

  const ITEM_HEIGHT = 72;
  const activeIndex = navItems.findIndex((it) => pathname === it.href);

  const navItemBase =
    'w-full h-18 py-3 flex flex-col items-center justify-center gap-1.5 transition-colors border-l-2 box-border relative z-10';
  const navItemClass = (active: boolean) =>
    `${navItemBase} border-transparent hover:bg-primary/10 ${
      active ? 'text-primary' : 'text-black hover:text-primary'
    }`;
  const navIconClass = 'w-6 h-6 shrink-0';
  const navLabelClass = 'text-[13px] font-medium leading-none text-center';

  return (
    <div className="flex min-h-screen bg-card">
      <div className="fixed left-0 top-0 h-full w-20 border-r border-landing-border bg-landing-bg z-30 flex flex-col">
        <div className="py-5 flex justify-center">
          <Link
            href="/"
            className="w-10 h-10 flex cursor-pointer items-center justify-center transition-opacity hover:opacity-90 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-landing-cta-bg"
            aria-label="Go to home"
          >
            <Image
              src="/TBlack.png"
              alt="Trajectry"
              width={40}
              height={40}
              className="w-10 h-10 object-contain cursor-pointer"
              priority
            />
          </Link>
        </div>

        <nav className="flex-1 flex flex-col w-full relative" aria-label="Admin navigation">
          {activeIndex >= 0 && (
            <div
              className="absolute left-0 top-0 w-full h-18 border-l-2 transition-transform duration-300 pointer-events-none z-0 ease-in-out bg-border-light border-landing-cta-bg"
              style={{ transform: `translateY(${activeIndex * ITEM_HEIGHT}px)` }}
            />
          )}

          {navItems.map((item) => {
            const isActive = pathname === item.href;
            const Icon = item.icon;
            return (
              <Link
                key={item.href}
                href={item.href}
                className={navItemClass(isActive)}
              >
                <Icon className={navIconClass} strokeWidth={1.5} aria-hidden />
                <span className={navLabelClass}>{item.name}</span>
              </Link>
            );
          })}
        </nav>

        <div className="py-4 flex flex-col items-center gap-3">
          <Link
            href="/app"
            className={`${navItemClass(false)} rounded-none p-0`}
            aria-label="Back to app"
          >
            <ArrowLeft className={navIconClass} strokeWidth={1.5} aria-hidden />
            <span className={navLabelClass}>Back</span>
          </Link>
        </div>
      </div>

      <main className="flex min-h-screen flex-1 flex-col md:pl-20">
        {children}
      </main>
    </div>
  );
}
