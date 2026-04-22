'use client';

import React, { useState, useEffect } from 'react';
import Link from 'next/link';
import Image from 'next/image';
import { usePathname, useRouter } from 'next/navigation';
import { 
  LayoutDashboard, 
  Users, 
  ScrollText, 
  ArrowLeft,
  ChevronRight,
  Shield,
  Menu,
  X,
  BarChart3
} from 'lucide-react';
import { useAuth } from '@/hooks/useAuth';
import LoadingSpinner from '@/components/ui/LoadingSpinner';
import { Button } from '@/components/ui/button';
import { apiClient } from '@/lib/apiClient';
import { debugLog, debugError } from '@/lib/debugLog';

export default function AdminLayout({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const { session, loading: authLoading } = useAuth();
  const [userRole, setUserRole] = useState<string>('user');
  const [authChecked, setAuthChecked] = useState(false);
  const [isSidebarOpen, setIsSidebarOpen] = useState(true);

  useEffect(() => {
    const verifyAdmin = async () => {
      if (authLoading) return;

      if (!session?.access_token) {
        router.push('/');
        return;
      }

      try {
        const data = await apiClient<{ role: string }>('/user/role', {
        });
        if (data.role !== 'admin') {
          router.push('/');
          return;
        }
        setUserRole(data.role);
        setAuthChecked(true);
      } catch (err) {
        debugError('AdminLayout: Error verifying admin:', err);
        router.push('/');
      }
    };

    verifyAdmin();
  }, [session, router, authLoading]);

  if (authLoading || !authChecked) {
    return (
      <div className="min-h-screen bg-muted flex items-center justify-center">
        <LoadingSpinner text="Connecting to Admin Portal..." size="xl" className="[&_p]:text-muted-foreground [&_svg]:text-primary" />
      </div>
    );
  }

  const navItems = [
    { name: 'Dashboard', href: '/admin', icon: LayoutDashboard },
    { name: 'User Directory', href: '/admin/users', icon: Users },
    { name: 'Security Ledger', href: '/admin/audit-logs', icon: ScrollText },
  ];

  return (
    <div className="min-h-screen bg-muted flex">
      {/* Admin Sidebar */}
      <aside 
        className={`fixed inset-y-0 left-0 z-50 bg-card border-r border-border transition-all duration-300 ease-in-out ${
          isSidebarOpen ? 'w-64' : 'w-20'
        } hidden md:flex flex-col`}
      >
        <div className="h-16 flex items-center px-6 border-b border-border-light">
          <Link href="/" className="flex items-center gap-3 overflow-hidden">
            <Image
              src="/Tlogo2.png"
              alt="Logo"
              width={28}
              height={28}
              className="w-8 h-8 object-contain shrink-0"
            />
            {isSidebarOpen && (
              <span className="font-bold text-lg tracking-tight whitespace-nowrap">Admin Portal</span>
            )}
          </Link>
        </div>

        <nav className="flex-1 px-3 py-6 space-y-1">
          {navItems.map((item) => {
            const isActive = pathname === item.href;
            const Icon = item.icon;
            
            return (
              <Link
                key={item.href}
                href={item.href}
                className={`flex items-center gap-3 px-4 py-2.5 rounded-xl transition-all duration-200 group ${
                  isActive 
                    ? 'bg-primary text-white shadow-sm' 
                    : 'text-muted-foreground hover:bg-muted hover:text-foreground font-[inherit] cursor-pointer'
                }`}
              >
                <Icon className={`w-5 h-5 shrink-0 ${isActive ? 'text-white' : 'text-muted-foreground group-hover:text-secondary-foreground'}`} />
                {isSidebarOpen && (
                  <span className="text-sm font-semibold whitespace-nowrap">{item.name}</span>
                )}
                {isActive && isSidebarOpen && (
                  <ChevronRight className="w-4 h-4 ml-auto opacity-70" />
                )}
              </Link>
            );
          })}
        </nav>

        <div className="p-4 border-t border-border-light">
          <Link
            href="/app"
            className={`flex items-center gap-3 px-4 py-2.5 rounded-xl text-muted-foreground hover:bg-red-50 hover:text-red-600 transition-all group font-[inherit] cursor-pointer`}
          >
            <ArrowLeft className="w-5 h-5 shrink-0 group-hover:-translate-x-1 transition-transform" />
            {isSidebarOpen && <span className="text-sm font-semibold">Exit Admin</span>}
          </Link>
        </div>
        
        {/* Toggle Button */}
        <Button
          variant="ghost"
          size="icon"
          onClick={() => setIsSidebarOpen(!isSidebarOpen)}
          className="absolute -right-3 top-13 w-6 h-6 bg-card border border-border rounded-full flex items-center justify-center shadow-sm hover:shadow-md transition-all cursor-pointer p-0 [&_svg]:size-auto"
        >
          <ChevronRight className={`w-3 h-3 text-muted-foreground transition-transform duration-300 ${isSidebarOpen ? 'rotate-180' : ''}`} />
        </Button>
      </aside>

      {/* Main Content */}
      <main className={`flex-1 flex flex-col min-h-screen transition-all duration-300 ${isSidebarOpen ? 'md:pl-64' : 'md:pl-20'}`}>
        {children}
      </main>
    </div>
  );
}
