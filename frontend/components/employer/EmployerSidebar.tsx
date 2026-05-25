'use client';

import React, { useEffect, useState } from 'react';
import Link from 'next/link';
import Image from 'next/image';
import { usePathname, useRouter } from 'next/navigation';
import {
  LayoutDashboard,
  Briefcase,
  Users,
  KanbanSquare,
  Settings,
  LogOut,
  Bell,
} from 'lucide-react';
import { apiClient } from '@/lib/apiClient';
import { useAuth } from '@/hooks/useAuth';
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from '@/components/ui/tooltip';
import { Button } from '@/components/ui/button';

const NAV_ITEMS = [
  { id: 'dashboard', label: 'Dashboard', href: '/employer/dashboard', icon: LayoutDashboard },
  { id: 'roles', label: 'Roles', href: '/employer/roles', icon: Briefcase },
  { id: 'candidates', label: 'Candidates', href: '/employer/candidates', icon: Users },
  { id: 'pipeline', label: 'Pipeline', href: '/employer/pipeline', icon: KanbanSquare },
  { id: 'settings', label: 'Settings', href: '/employer/settings', icon: Settings },
];

export default function EmployerSidebar() {
  const pathname = usePathname();
  const router = useRouter();
  const { signOut } = useAuth();
  const [unreadCount, setUnreadCount] = useState(0);

  useEffect(() => {
    apiClient<{ count: number }>('/api/notifications/unread-count')
      .then((d) => setUnreadCount(d?.count ?? 0))
      .catch(() => {});
    const interval = setInterval(() => {
      apiClient<{ count: number }>('/api/notifications/unread-count')
        .then((d) => setUnreadCount(d?.count ?? 0))
        .catch(() => {});
    }, 60_000);
    return () => clearInterval(interval);
  }, []);

  const activeId = NAV_ITEMS.find(
    (item) => pathname === item.href || pathname.startsWith(`${item.href}/`)
  )?.id ?? 'dashboard';

  const handleSignOut = async () => {
    await signOut();
    router.push('/employer/auth/login');
  };

  return (
    <TooltipProvider delayDuration={300}>
      <aside className="flex flex-col items-center w-20 h-screen bg-card border-r border-border py-4 gap-2 shrink-0">
        <Link href="/employer/dashboard" className="mb-4" aria-label="Trajectry Employer">
          <Image
            src="/Trajectry1.png"
            alt="Trajectry"
            width={40}
            height={40}
            className="w-10 h-10 object-contain"
          />
        </Link>

        <nav className="flex flex-col items-center gap-1 flex-1">
          {NAV_ITEMS.map(({ id, label, href, icon: Icon }) => {
            const isActive = activeId === id;
            return (
              <Tooltip key={id}>
                <TooltipTrigger asChild>
                  <Link
                    href={href}
                    className={`flex items-center justify-center w-12 h-12 rounded-xl transition-colors ${
                      isActive
                        ? 'bg-primary text-primary-foreground'
                        : 'text-muted-foreground hover:bg-muted hover:text-foreground'
                    }`}
                    aria-label={label}
                  >
                    <Icon size={20} />
                  </Link>
                </TooltipTrigger>
                <TooltipContent side="right">
                  <p>{label}</p>
                </TooltipContent>
              </Tooltip>
            );
          })}
        </nav>

        {/* Notification bell */}
        <Tooltip>
          <TooltipTrigger asChild>
            <Link
              href="/employer/notifications"
              className="relative flex items-center justify-center w-12 h-12 rounded-xl text-muted-foreground hover:bg-muted hover:text-foreground transition-colors"
              aria-label="Notifications"
            >
              <Bell size={20} />
              {unreadCount > 0 && (
                <span className="absolute top-1.5 right-1.5 flex items-center justify-center w-4 h-4 bg-destructive text-destructive-foreground text-[10px] font-bold rounded-full">
                  {unreadCount > 9 ? '9+' : unreadCount}
                </span>
              )}
            </Link>
          </TooltipTrigger>
          <TooltipContent side="right"><p>Notifications</p></TooltipContent>
        </Tooltip>

        <Tooltip>
          <TooltipTrigger asChild>
            <Button
              variant="ghost"
              size="icon"
              className="w-12 h-12 rounded-xl text-muted-foreground hover:text-foreground"
              onClick={handleSignOut}
              aria-label="Sign out"
            >
              <LogOut size={20} />
            </Button>
          </TooltipTrigger>
          <TooltipContent side="right">
            <p>Sign out</p>
          </TooltipContent>
        </Tooltip>
      </aside>
    </TooltipProvider>
  );
}
