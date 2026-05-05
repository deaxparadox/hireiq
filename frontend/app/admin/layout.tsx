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
  ChevronRight,
} from 'lucide-react';
import { useAuth } from '@/hooks/useAuth';
import LoadingSpinner from '@/components/ui/LoadingSpinner';
import { Button } from '@/components/ui/button';
import { apiClient, isApiAbortError } from '@/lib/apiClient';
import { debugError } from '@/lib/debugLog';

export default function AdminLayout({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const { session, loading: authLoading } = useAuth();
  const [authChecked, setAuthChecked] = useState(false);
  const [isSidebarOpen, setIsSidebarOpen] = useState(true);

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
    { name: 'User Directory', href: '/admin/users', icon: Users },
    { name: 'Security Ledger', href: '/admin/audit-logs', icon: ScrollText },
    { name: 'Health', href: '/admin/health', icon: Activity },
  ];

  return (
    <div className="flex min-h-screen bg-card">
      {/* Admin Sidebar */}
      <aside 
        className={`fixed inset-y-0 left-0 z-50 hidden flex-col border-r border-border bg-card/95 shadow-[8px_0_30px_rgba(15,23,42,0.03)] transition-all duration-300 ease-in-out md:flex ${
          isSidebarOpen ? 'w-64' : 'w-20'
        }`}
      >
        <div className={`flex h-20 items-center border-b border-border ${isSidebarOpen ? 'px-5' : 'justify-center px-3'}`}>
          <Link href="/" className={`flex items-center overflow-hidden ${isSidebarOpen ? 'gap-3' : 'flex-col gap-1'}`}>
            <Image
              src="/TBlack.png"
              alt="Logo"
              width={28}
              height={28}
              className={`${isSidebarOpen ? 'h-9 w-9' : 'h-8 w-8'} shrink-0 object-contain`}
            />
            {isSidebarOpen ? (
              <span className="flex min-w-0 flex-col">
                <span className="whitespace-nowrap text-[15px] font-semibold tracking-tight text-foreground">
                  Trajectry Admin
                </span>
              </span>
            ) : (
              <span className="text-[9px] font-bold uppercase tracking-[0.12em] text-muted-foreground">
                Admin
              </span>
            )}
          </Link>
        </div>

        <nav className="flex-1 space-y-1 px-3 py-6">
          {isSidebarOpen && (
            <p className="mb-3 px-4 text-[10px] font-bold uppercase tracking-[0.16em] text-muted-foreground">
              Workspace
            </p>
          )}
          {navItems.map((item) => {
            const isActive = pathname === item.href;
            const Icon = item.icon;
            
            return (
              <Link
                key={item.href}
                href={item.href}
                className={`group flex items-center gap-3 rounded-xl border px-4 py-3 transition-all duration-200 ${
                  isActive 
                    ? 'border-primary/20 bg-primary/10 text-primary shadow-sm' 
                    : 'border-transparent text-muted-foreground hover:border-border hover:bg-muted/60 hover:text-foreground'
                }`}
              >
                <Icon className={`h-5 w-5 shrink-0 ${isActive ? 'text-primary' : 'text-muted-foreground group-hover:text-foreground'}`} />
                {isSidebarOpen && (
                  <span className="whitespace-nowrap text-sm font-semibold">{item.name}</span>
                )}
                {isActive && isSidebarOpen && (
                  <ChevronRight className="ml-auto h-4 w-4 opacity-70" />
                )}
              </Link>
            );
          })}
        </nav>

        <div className="space-y-3 border-t border-border p-4">
          
          <Link
            href="/app"
            className="group flex items-center gap-3 rounded-xl border border-transparent px-4 py-3 text-muted-foreground transition-all hover:border-border hover:bg-muted/60 hover:text-foreground"
          >
            <ArrowLeft className="h-5 w-5 shrink-0 transition-transform group-hover:-translate-x-1" />
            {isSidebarOpen && <span className="text-sm font-semibold">Back to App</span>}
          </Link>
        </div>
        
        {/* Toggle Button */}
        <Button
          variant="ghost"
          size="icon"
          onClick={() => setIsSidebarOpen(!isSidebarOpen)}
          className="absolute -right-3 top-16 flex h-6 w-6 cursor-pointer items-center justify-center rounded-full border border-border bg-card p-0 shadow-sm transition-all hover:shadow-md [&_svg]:size-auto"
        >
          <ChevronRight className={`h-3 w-3 text-muted-foreground transition-transform duration-300 ${isSidebarOpen ? 'rotate-180' : ''}`} />
        </Button>
      </aside>

      {/* Main Content */}
      <main className={`flex min-h-screen flex-1 flex-col transition-all duration-300 ${isSidebarOpen ? 'md:pl-64' : 'md:pl-20'}`}>
        {children}
      </main>
    </div>
  );
}
