'use client';

import React, { useEffect, useRef, useState } from 'react';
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
  X,
  ChevronRight,
} from 'lucide-react';
import { apiClient } from '@/lib/apiClient';
import { useAuth } from '@/hooks/useAuth';
import { Button } from '@/components/ui/button';
import {
  DropdownMenu,
  DropdownMenuTrigger,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuSeparator,
  DropdownMenuLabel,
} from '@/components/ui/dropdown-menu';

const NAV_ITEMS = [
  { id: 'dashboard', label: 'Dashboard', href: '/employer/dashboard', icon: LayoutDashboard },
  { id: 'roles',     label: 'Roles',     href: '/employer/roles',     icon: Briefcase },
  { id: 'candidates',label: 'Candidates',href: '/employer/candidates', icon: Users },
  { id: 'pipeline',  label: 'Pipeline',  href: '/employer/pipeline',  icon: KanbanSquare },
  { id: 'settings',  label: 'Settings',  href: '/employer/settings',  icon: Settings },
];

const TAB_HEIGHT = 72;

const navItemBase =
  'w-full h-18 py-3 flex flex-col items-center justify-center gap-1.5 transition-colors border-l-2 box-border relative z-10';
const navItemClass = (active: boolean) =>
  `${navItemBase} border-transparent hover:bg-primary/10 ${
    active ? 'text-primary' : 'text-black hover:text-primary'
  }`;
const navIconClass = 'w-6 h-6 shrink-0';
const navLabelClass = 'text-[13px] font-medium leading-none text-center';

export default function EmployerSidebar() {
  const pathname = usePathname();
  const router = useRouter();
  const { user, signOut } = useAuth();
  const [unreadCount, setUnreadCount] = useState(0);
  const [showNotifications, setShowNotifications] = useState(false);
  const [sidebarNotifs, setSidebarNotifs] = useState<Array<{ id: string; message: string; read_at: string | null; created_at: string }>>([]);
  const [notifsLoading, setNotifsLoading] = useState(false);
  const notificationsPanelRef = useRef<HTMLDivElement | null>(null);
  const notificationsTriggerRef = useRef<HTMLButtonElement | null>(null);

  useEffect(() => {
    const fetch = () =>
      apiClient<{ count: number }>('/api/notifications/unread-count')
        .then((d) => setUnreadCount(d?.count ?? 0))
        .catch(() => {});
    fetch();
    const interval = setInterval(fetch, 60_000);
    return () => clearInterval(interval);
  }, []);

  useEffect(() => {
    if (!showNotifications) return;
    setNotifsLoading(true);
    apiClient<{ data: Array<{ id: string; message: string; read_at: string | null; created_at: string }> }>(
      '/api/notifications?limit=10'
    )
      .then((d) => setSidebarNotifs(d?.data ?? []))
      .catch(() => {})
      .finally(() => setNotifsLoading(false));
  }, [showNotifications]);

  async function markSidebarNotifRead(id: string) {
    try {
      await apiClient(`/api/notifications/${id}/read`, { method: 'PATCH' });
      const now = new Date().toISOString();
      setSidebarNotifs((prev) => prev.map((n) => n.id === id ? { ...n, read_at: now } : n));
      setUnreadCount((c) => Math.max(0, c - 1));
    } catch { /* best-effort */ }
  }

  useEffect(() => {
    setShowNotifications(false);
  }, [pathname]);

  useEffect(() => {
    if (!showNotifications) return;
    const handlePointerDown = (e: MouseEvent | PointerEvent | TouchEvent) => {
      const target = e.target as Node;
      if (
        notificationsPanelRef.current?.contains(target) ||
        notificationsTriggerRef.current?.contains(target)
      ) return;
      setShowNotifications(false);
    };
    const handleEscape = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setShowNotifications(false);
    };
    document.addEventListener('pointerdown', handlePointerDown);
    document.addEventListener('mousedown', handlePointerDown);
    document.addEventListener('touchstart', handlePointerDown);
    document.addEventListener('keydown', handleEscape);
    return () => {
      document.removeEventListener('pointerdown', handlePointerDown);
      document.removeEventListener('mousedown', handlePointerDown);
      document.removeEventListener('touchstart', handlePointerDown);
      document.removeEventListener('keydown', handleEscape);
    };
  }, [showNotifications]);

  const activeId =
    NAV_ITEMS.find(
      (item) => pathname === item.href || pathname.startsWith(`${item.href}/`)
    )?.id ?? 'dashboard';

  const activeIndex = NAV_ITEMS.findIndex((item) => item.id === activeId);

  const handleSignOut = async () => {
    await signOut();
    router.push('/employer/auth/login');
  };

  return (
    <aside className="fixed left-0 top-0 h-full w-20 border-r border-landing-border bg-landing-bg z-30 flex flex-col">
      {/* Logo */}
      <div className="py-5 flex justify-center">
        <Link
          href="/employer/dashboard"
          className="w-10 h-10 flex cursor-pointer items-center justify-center transition-opacity hover:opacity-90 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-landing-cta-bg"
          aria-label="Trajectry Employer"
        >
          <Image
            src="/TBlack.png"
            alt="Trajectry"
            width={40}
            height={40}
            className="w-10 h-10 object-contain"
            priority
          />
        </Link>
      </div>

      {/* Main Navigation */}
      <nav className="flex-1 flex flex-col w-full relative" aria-label="Employer navigation">
        {/* Animated active background indicator */}
        {activeIndex >= 0 && (
          <div
            className="absolute left-0 top-0 w-full h-18 border-l-2 transition-transform duration-300 pointer-events-none z-0 ease-in-out bg-border-light border-landing-cta-bg"
            style={{ transform: `translateY(${activeIndex * TAB_HEIGHT}px)` }}
          />
        )}

        {NAV_ITEMS.map(({ id, label, href, icon: Icon }) => {
          const isActive = activeId === id;
          return (
            <Link
              key={id}
              href={href}
              className={navItemClass(isActive)}
              aria-current={isActive ? 'page' : undefined}
            >
              <Icon className={navIconClass} strokeWidth={1.5} aria-hidden />
              <span className={navLabelClass}>{label}</span>
            </Link>
          );
        })}
      </nav>

      {/* Bottom Section */}
      <div className="relative py-4 flex flex-col items-center gap-2">
        {/* Notification bell */}
        <Button
          ref={notificationsTriggerRef}
          variant="ghost"
          type="button"
          aria-label="Open notifications"
          aria-expanded={showNotifications}
          onClick={() => setShowNotifications((prev) => !prev)}
          className={`${navItemClass(showNotifications)} rounded-none p-0 cursor-pointer w-full [&_svg]:size-auto relative`}
        >
          <Bell className={navIconClass} strokeWidth={1.5} aria-hidden />
          <span className={`text-[11px] ${navLabelClass}`}>Alerts</span>
          {unreadCount > 0 && (
            <span className="absolute top-2 right-2 flex items-center justify-center w-4 h-4 bg-destructive text-destructive-foreground text-[10px] font-bold rounded-full">
              {unreadCount > 9 ? '9+' : unreadCount}
            </span>
          )}
        </Button>

        {/* Notifications panel */}
        {showNotifications && (
          <div
            ref={notificationsPanelRef}
            className="absolute left-full bottom-10 ml-4 z-[9999] flex h-[360px] w-[320px] flex-col overflow-hidden rounded-[8px] border border-ui-border-strong bg-card [box-shadow:0_12px_40px_var(--color-panel-shadow-floating)]"
          >
            <div className="flex items-center justify-between border-b border-ui-divider-soft px-4 py-3">
              <div>
                <h3 className="text-[15px] font-semibold text-foreground">Notifications</h3>
                <p className="mt-0.5 text-[11px] text-muted-foreground">Candidate activity and updates.</p>
              </div>
              <Button
                variant="ghost"
                size="icon"
                type="button"
                onClick={() => setShowNotifications(false)}
                className="h-8 w-8 rounded-full text-muted-foreground hover:bg-muted [&_svg]:size-auto"
                aria-label="Close notifications"
              >
                <X className="h-4 w-4" strokeWidth={1.7} />
              </Button>
            </div>
            <div className="min-h-0 flex-1 overflow-y-auto px-2 py-2">
              {notifsLoading ? (
                <div className="flex items-center justify-center py-10">
                  <div className="auth-spinner w-5 h-5" />
                </div>
              ) : sidebarNotifs.length === 0 ? (
                <div className="flex flex-col items-center justify-center px-4 py-10 text-center">
                  <div className="mb-3 flex h-11 w-11 items-center justify-center rounded-full bg-primary/[0.08] text-primary">
                    <Bell className="h-4 w-4" strokeWidth={1.7} />
                  </div>
                  <p className="text-[14px] font-medium text-foreground">No notifications yet</p>
                  <p className="mt-1 max-w-[220px] text-[12px] leading-relaxed text-muted-foreground">
                    Candidate interest, pipeline updates, and team activity will appear here.
                  </p>
                </div>
              ) : (
                <div className="flex flex-col gap-0.5">
                  {sidebarNotifs.map((n) => (
                    <button
                      key={n.id}
                      onClick={() => { if (!n.read_at) markSidebarNotifRead(n.id); }}
                      className={`w-full text-left flex items-start gap-2.5 px-3 py-2.5 rounded-md transition-colors ${
                        n.read_at ? 'opacity-50' : 'hover:bg-muted'
                      }`}
                    >
                      <span className={`mt-1.5 w-1.5 h-1.5 rounded-full shrink-0 ${n.read_at ? 'bg-muted-foreground/30' : 'bg-primary'}`} />
                      <div className="flex-1 min-w-0">
                        <p className="text-[13px] leading-snug text-foreground">{n.message}</p>
                        <p className="text-[11px] text-muted-foreground mt-0.5">
                          {new Date(n.created_at).toLocaleDateString()}
                        </p>
                      </div>
                    </button>
                  ))}
                </div>
              )}
            </div>
          </div>
        )}

        {/* Avatar dropdown */}
        <DropdownMenu>
          <DropdownMenuTrigger asChild>
            <Button
              variant="ghost"
              size="icon"
              aria-label="Account menu"
              className="rounded-full cursor-pointer overflow-hidden border hover:bg-transparent hover:opacity-90 [&_svg]:size-auto bg-border-light border-landing-border text-landing-text"
            >
              <span className="text-sm font-medium">
                {user?.email?.charAt(0).toUpperCase() ?? 'E'}
              </span>
            </Button>
          </DropdownMenuTrigger>
          <DropdownMenuContent side="right" align="end" sideOffset={16} className="z-[9999] w-56">
            <DropdownMenuLabel className="font-normal">
              <div className="text-sm font-medium truncate">{user?.email ?? ''}</div>
              <div className="text-xs text-muted-foreground mt-0.5">Employer</div>
            </DropdownMenuLabel>
            <DropdownMenuSeparator />
            <DropdownMenuItem onClick={handleSignOut} className="cursor-pointer">
              <LogOut className="text-muted-foreground" />
              Log out
            </DropdownMenuItem>
          </DropdownMenuContent>
        </DropdownMenu>
      </div>
    </aside>
  );
}
