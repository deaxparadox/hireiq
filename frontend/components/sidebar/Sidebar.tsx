"use client";

import React, { useState, useEffect, useRef } from 'react';
import { usePathname, useRouter } from 'next/navigation';
import Link from 'next/link';
import Image from 'next/image';
import {
  MessageSquare,
  Target,
  Activity,
  Bell,
  X,
  UserCircle,
  User,
  LogIn,
  LogOut,
  Globe,
  HelpCircle,
  Settings,
  BarChart3,
  Trash2,
  Zap,
  ChevronRight,
} from 'lucide-react';
import { useAuth } from '../../hooks/useAuth';
import { useProfile } from '@/contexts/ProfileContext';
import { useToast } from '../ui/Toast';
import { debugError, debugLog } from '../../lib/debugLog';
import { ConfirmModal } from '../custom-ui/ConfirmModal';
import { apiClient, ApiError, isApiAbortError } from '@/lib/apiClient';
import { getAppEntryRoute, canProceedToMatches } from '@/lib/profileJourney';
import {
  DropdownMenu,
  DropdownMenuTrigger,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuSeparator,
  DropdownMenuLabel,
  DropdownMenuGroup,
} from '@/components/ui/dropdown-menu';
import { Button } from '@/components/ui/button';
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from '@/components/ui/tooltip';

interface SidebarProps {
  collapsed?: boolean;
  onToggle?: () => void;
  sessionId?: string;
  onFileUpload?: (file: File) => void;
  onNewChat?: () => void;
}

const Sidebar: React.FC<SidebarProps> = ({ sessionId, onFileUpload, onNewChat }) => {
  const { profile: databaseProfile } = useProfile();
  const [userRole, setUserRole] = useState<string>('user');
  const [showDeleteDataConfirm, setShowDeleteDataConfirm] = useState(false);
  const [showNotifications, setShowNotifications] = useState(false);
  const notificationsPanelRef = useRef<HTMLDivElement | null>(null);
  const notificationsTriggerRef = useRef<HTMLButtonElement | null>(null);

  const { user, signOut, session } = useAuth();
  const toast = useToast();
  const pathname = usePathname();
  const router = useRouter();

  const activeNav =
    pathname === '/app/profile'
      ? 'profile'
      : pathname === '/app/notifications'
        ? 'notifications'
      : pathname === '/app/matches'
        ? 'discover'
        : pathname === '/app/pipeline'
          ? 'saved'
          : pathname === '/app/tracking'
            ? 'tracking'
            : pathname === '/app/chat' || pathname === '/app'
              ? 'home'
              : 'home';

  const calculateProfileCompletion = (profile: Record<string, unknown>) => {
    const TOTAL_FIELDS = 27;
    const filledFields = Object.entries(profile).filter(([key, value]) => {
      if (['id', 'user_id', 'created_at', 'updated_at', 'last_active', 'sync_version', 'last_sync', 'profile_completeness', 'confidence_scores'].includes(key)) {
        return false;
      }
      if (Array.isArray(value)) {
        return value.length > 0;
      }
      return value != null && String(value).trim() !== '';
    });

    return Math.round((filledFields.length / TOTAL_FIELDS) * 100);
  };

  const fetchUserRole = async (signal?: AbortSignal) => {
    if (!session?.access_token) {
      setUserRole('user');
      return;
    }

    try {
      const data = await apiClient<{ role: string }>('/user/role', {
        method: 'GET',
        signal,
      });
      setUserRole(data.role || 'user');
    } catch (error) {
      if (isApiAbortError(error)) return;
      debugError('Error fetching user role:', error);
      setUserRole('user');
    }
  };

  const handleMatchesNavigation = () => {
    if (!session?.access_token) {
      router.push('/app/matches');
      return;
    }
    router.push(Object.keys(databaseProfile).length > 0 ? getAppEntryRoute(databaseProfile) : '/app');
  };

  useEffect(() => {
    if (session?.access_token && session?.user?.id) {
      const controller = new AbortController();
      void fetchUserRole(controller.signal);
      return () => controller.abort();
    }
  }, [session?.user?.id]);

  useEffect(() => {
    if (!showNotifications) return;

    const handlePointerDown = (event: MouseEvent | PointerEvent | TouchEvent) => {
      const target = event.target as Node;
      if (
        notificationsPanelRef.current?.contains(target) ||
        notificationsTriggerRef.current?.contains(target)
      ) {
        return;
      }
      setShowNotifications(false);
    };

    const handleEscape = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        setShowNotifications(false);
      }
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

  useEffect(() => {
    setShowNotifications(false);
  }, [pathname]);

  const handleAdminAction = async (action: string) => {
    if (!user) {
      toast.warning('Login required', 'Please log in to access this feature.');
      return;
    }

    switch (action) {
      case 'admin-dashboard':
        router.push('/admin');
        break;
      case 'manage-users':
        router.push('/admin/users');
        break;
      case 'view-analytics':
        router.push('/admin');
        break;
      case 'audit-logs':
        router.push('/admin/audit-logs');
        break;
      case 'delete-my-data':
        setShowDeleteDataConfirm(true);
        break;
      default:
        debugLog(`Unhandled admin action: ${action}`);
    }
  };

  const handleAccountAction = async (action: string) => {
    switch (action) {
      case 'logout':
        if (user) {
          await signOut();
          router.push('/');
        }
        break;
      case 'settings':
        router.push('/app/settings');
        break;
      case 'language':
        router.push('/app/settings?tab=language');
        break;
      case 'help':
        router.push('/app/settings?tab=help');
        break;
      case 'upgrade':
        router.push('/app/settings?tab=upgrade');
        break;
      default:
        debugLog(`Unhandled action: ${action}`);
    }
  };

  const profileCompletion = calculateProfileCompletion(databaseProfile);
  const isAdmin = userRole === 'admin';
  const isComplete = canProceedToMatches(databaseProfile);
  const profileHref = isComplete ? "/app/profile" : "/app/profile?incomplete=true";
  const notificationItems = user && profileCompletion > 0 && profileCompletion < 100
    ? [
        {
          id: 'profile-progress',
          title: 'Complete your profile',
          subtitle: `${profileCompletion}% done. Finish it to unlock better matches.`,
          onClick: () => {
            setShowNotifications(false);
            router.push(profileHref);
          },
        },
      ]
    : [];

  const getNavIndex = (): number | null => {
    switch (activeNav) {
      case 'discover': return 0;
      case 'home': return 1;
      case 'saved': return 2;
      case 'tracking': return 3;
      case 'profile': return 4;
      default: return null;
    }
  };
  const activeIndex = getNavIndex();
  const TAB_HEIGHT = 72;
  const ITEM_HEIGHT = TAB_HEIGHT;

  const navItemBase =
    'w-full h-18 py-3 flex flex-col items-center justify-center gap-1.5 transition-colors border-l-2 box-border relative z-10';
  const navItemClass = (active: boolean) =>
    `${navItemBase} border-transparent hover:bg-primary/10 ${
      active ? 'text-primary' : 'text-black hover:text-primary'
    }`;
  const bottomNavItemClass = navItemClass;
  const navIconClass = 'w-6 h-6 shrink-0';
  const navLabelClass = 'text-[13px] font-medium leading-none text-center';

  return (
    <>
      {/* Fixed Icon Sidebar */}
      <div className="fixed left-0 top-0 h-full w-20 border-r border-landing-border bg-landing-bg z-30 flex flex-col">
          {/* Logo */}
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

          {/* Main Navigation */}
          <nav className="flex-1 flex flex-col w-full relative" aria-label="Main navigation">
            {/* Animated active background indicator */}
            {activeIndex !== null && (
              <div
                className="absolute left-0 top-0 w-full h-18 border-l-2 transition-transform duration-300 pointer-events-none z-0 ease-in-out bg-border-light border-landing-cta-bg"
                style={{ transform: `translateY(${activeIndex * ITEM_HEIGHT}px)` }}
              />
            )}

            <Button
              variant="ghost"
              onClick={handleMatchesNavigation}
              className={`${navItemClass(activeNav === 'discover')} rounded-none p-0 cursor-pointer [&_svg]:size-auto`}
            >
              <Target className={navIconClass} strokeWidth={1.5} aria-hidden />
              <span className={navLabelClass}>Matches</span>
            </Button>

            <Button
              variant="ghost"
              onClick={() => {
                // From another page (Pipeline, Matches, etc.) — navigate back to
                // the chat preserving sessionStorage so the existing conversation
                // (messages + inline company cards) survives the round trip.
                // Only intentionally start a fresh chat when the user is already
                // on /app/chat and clicks Explore again, signaling "new chat".
                if (pathname === '/app/chat') {
                  onNewChat?.();
                } else {
                  router.push('/app/chat');
                }
              }}
              className={`${navItemClass(activeNav === 'home')} rounded-none p-0 cursor-pointer [&_svg]:size-auto`}
            >
              <MessageSquare className={navIconClass} strokeWidth={1.5} aria-hidden />
              <span className={navLabelClass}>Explore</span>
            </Button>

            <Link
              href="/app/pipeline"
              className={navItemClass(activeNav === 'saved')}
            >
              <svg
                xmlns="http://www.w3.org/2000/svg"
                fill="none"
                viewBox="0 0 24 24"
                strokeWidth={1.5}
                stroke="currentColor"
                className={navIconClass}
                aria-hidden
              >
                <path strokeLinecap="round" strokeLinejoin="round" d="M12 3c2.755 0 5.455.232 8.083.678.533.09.917.556.917 1.096v1.044a2.25 2.25 0 0 1-.659 1.591l-5.432 5.432a2.25 2.25 0 0 0-.659 1.591v2.927a2.25 2.25 0 0 1-1.244 2.013L9.75 21v-6.568a2.25 2.25 0 0 0-.659-1.591L3.659 7.409A2.25 2.25 0 0 1 3 5.818V4.774c0-.54.384-1.006.917-1.096A48.32 48.32 0 0 1 12 3Z" />
              </svg>
              <span className={navLabelClass}>Shortlist</span>
            </Link>

            <Link
              href="/app/tracking"
              className={navItemClass(activeNav === 'tracking')}
            >
              <Activity className={navIconClass} strokeWidth={1.5} aria-hidden />
              <span className={`${navLabelClass} ${activeNav === 'tracking' ? 'text-primary' : ''}`}>Tracking</span>
            </Link>

            <TooltipProvider>
              <Tooltip>
                <TooltipTrigger asChild>
                  <Link
                    href={profileHref}
                    className={`${navItemClass(activeNav === 'profile')} relative`}
                  >
                    <UserCircle className={navIconClass} strokeWidth={1.5} aria-hidden />
                  <span className={`${navLabelClass} ${activeNav === 'profile' ? 'text-primary' : ''}`}>Profile</span>
                    {profileCompletion > 0 && profileCompletion < 100 && (
                      <span className="absolute top-2 right-2 w-2 h-2 rounded-full bg-amber-500" aria-hidden />
                    )}
                  </Link>
                </TooltipTrigger>
                <TooltipContent side="right">
                  Profile: {profileCompletion}% complete
                </TooltipContent>
              </Tooltip>
            </TooltipProvider>
          </nav>

          {/* Bottom Section - User Avatar / Account Dropdown */}
          <div className="relative py-4 flex flex-col items-center gap-3">
            {user && (
              <div className="w-full flex flex-col gap-2">
                <Button
                  ref={notificationsTriggerRef}
                  variant="ghost"
                  type="button"
                  aria-label="Open notifications"
                  aria-expanded={showNotifications}
                  onClick={() => setShowNotifications((prev) => !prev)}
                  className={`${bottomNavItemClass(showNotifications || activeNav === 'notifications')} rounded-none p-0 cursor-pointer [&_svg]:size-auto`}
                >
                  <Bell className={navIconClass} strokeWidth={1.5} aria-hidden />
                  <span className={`text-[11px] ${navLabelClass}`}>Alerts</span>
                </Button>
              </div>
            )}

            {user && showNotifications && (
              <div
                ref={notificationsPanelRef}
                className="absolute left-full bottom-10 ml-4 z-[9999] flex h-[520px] w-[320px] flex-col overflow-hidden rounded-[8px] border border-ui-border-strong bg-card [box-shadow:0_12px_40px_var(--color-panel-shadow-floating)]"
              >
                <div className="flex items-center justify-between border-b border-ui-divider-soft px-4 py-3">
                  <div>
                    <h3 className="text-[15px] font-semibold text-foreground">Notifications</h3>
                    <p className="mt-0.5 text-[11px] text-muted-foreground">
                      Updates and reminders in one place.
                    </p>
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
                  {notificationItems.length > 0 ? (
                    <div className="space-y-1">
                      {notificationItems.map((item) => (
                        <button
                          key={item.id}
                          type="button"
                          onClick={item.onClick}
                          className="flex w-full items-start gap-3 rounded-[14px] px-3 py-3 text-left transition-colors hover:bg-primary/[0.05]"
                        >
                          <span className="mt-1 h-2 w-2 shrink-0 rounded-full bg-primary" aria-hidden />
                          <span className="min-w-0 flex-1">
                            <span className="block text-[13px] font-medium leading-snug text-foreground">
                              {item.title}
                            </span>
                            <span className="mt-1 block text-[12px] leading-relaxed text-muted-foreground">
                              {item.subtitle}
                            </span>
                          </span>
                          <ChevronRight className="mt-0.5 h-4 w-4 shrink-0 text-muted-foreground" strokeWidth={1.7} />
                        </button>
                      ))}
                    </div>
                  ) : (
                    <div className="flex flex-col items-center justify-center px-4 py-10 text-center">
                      <div className="mb-3 flex h-11 w-11 items-center justify-center rounded-full bg-primary/[0.08] text-primary">
                        <Bell className="h-4.5 w-4.5" strokeWidth={1.7} />
                      </div>
                      <p className="text-[14px] font-medium text-foreground">No notifications yet</p>
                      <p className="mt-1 max-w-[220px] text-[12px] leading-relaxed text-muted-foreground">
                        Reminders, shortlist activity, and important updates will appear here.
                      </p>
                    </div>
                  )}
                </div>
              </div>
            )}

            <DropdownMenu>
              <DropdownMenuTrigger asChild>
                <Button
                  variant="ghost"
                  size="icon"
                  aria-label="Account menu"
                  className="rounded-full cursor-pointer overflow-hidden border hover:bg-transparent hover:opacity-90 [&_svg]:size-auto bg-border-light border-landing-border text-landing-text"
                >
                  {user ? (
                    <span className="text-sm font-medium">
                      {user.email?.charAt(0).toUpperCase() || 'U'}
                    </span>
                  ) : (
                    <User className="w-5 h-5 text-landing-text-muted" strokeWidth={1.5} />
                  )}
                </Button>
              </DropdownMenuTrigger>
              <DropdownMenuContent side="right" align="end" sideOffset={16} className="z-[9999] w-56">
                {/* Header */}
                <DropdownMenuLabel className="font-normal">
                  <div className="text-sm font-medium truncate">
                    {user?.email || 'user@example.com'}
                  </div>
                  <div className="text-xs text-muted-foreground mt-0.5 flex items-center gap-1.5">
                    Personal
                    <span className="px-1.5 py-0.5 bg-muted rounded text-xs">
                      {user ? 'Authenticated' : 'Free'}
                    </span>
                  </div>
                </DropdownMenuLabel>
                <DropdownMenuSeparator />

                {/* Admin Actions */}
                {isAdmin && (
                  <>
                    <DropdownMenuGroup>
                      <DropdownMenuLabel className="text-xs font-semibold text-muted-foreground uppercase">Admin</DropdownMenuLabel>
                      <DropdownMenuItem onClick={() => handleAdminAction('admin-dashboard')} className="cursor-pointer">
                        <BarChart3 className="text-muted-foreground" />
                        Admin Dashboard
                      </DropdownMenuItem>
                    </DropdownMenuGroup>
                    <DropdownMenuSeparator />
                  </>
                )}

                {/* GDPR Delete */}
                {user && (
                  <>
                    <DropdownMenuGroup>
                      <DropdownMenuItem onClick={() => handleAdminAction('delete-my-data')} className="cursor-pointer text-red-600 focus:text-red-600 focus:bg-red-50">
                        <Trash2 />
                        Delete My Data
                      </DropdownMenuItem>
                    </DropdownMenuGroup>
                    <DropdownMenuSeparator />
                  </>
                )}

                {/* Account Actions */}
                <DropdownMenuGroup>
                  {!user ? (
                    <>
                      <DropdownMenuItem asChild className="cursor-pointer">
                        <Link href="/?auth=login">
                          <LogIn className="text-muted-foreground" />
                          Log in
                        </Link>
                      </DropdownMenuItem>
                      <DropdownMenuItem asChild className="cursor-pointer">
                        <Link href="/auth/signup">
                          <User className="text-muted-foreground" />
                          Sign up
                        </Link>
                      </DropdownMenuItem>
                    </>
                  ) : (
                    <DropdownMenuItem onClick={() => handleAccountAction('logout')} className="cursor-pointer">
                      <LogOut className="text-muted-foreground" />
                      Log out
                    </DropdownMenuItem>
                  )}
                </DropdownMenuGroup>
                <DropdownMenuSeparator />

                {/* Settings & Options */}
                <DropdownMenuGroup>
                  <DropdownMenuItem onClick={() => handleAccountAction('settings')} className="cursor-pointer">
                    <Settings className="text-muted-foreground" />
                    Settings
                  </DropdownMenuItem>
                  <DropdownMenuItem onClick={() => handleAccountAction('language')} className="cursor-pointer">
                    <Globe className="text-muted-foreground" />
                    Language
                  </DropdownMenuItem>
                </DropdownMenuGroup>
                <DropdownMenuSeparator />

                {/* Help & Upgrade */}
                <DropdownMenuGroup>
                  <DropdownMenuItem onClick={() => handleAccountAction('help')} className="cursor-pointer">
                    <HelpCircle className="text-muted-foreground" />
                    Get help
                  </DropdownMenuItem>
                  <DropdownMenuItem onClick={() => handleAccountAction('upgrade')} className="cursor-pointer">
                    <Zap className="text-muted-foreground" />
                    Upgrade plan
                  </DropdownMenuItem>
                </DropdownMenuGroup>
              </DropdownMenuContent>
            </DropdownMenu>
          </div>
        </div>

      <ConfirmModal
        isOpen={showDeleteDataConfirm}
        onClose={() => setShowDeleteDataConfirm(false)}
        title="Delete all your data?"
        message={
          'WARNING: This will permanently delete ALL your data including:\n\n' +
          '• Your profile information\n' +
          '• All conversation history\n' +
          '• All interaction logs\n' +
          '• Behavioral analytics\n\n' +
          'This action CANNOT be undone. Are you sure you want to continue?'
        }
        confirmLabel="Delete all data"
        cancelLabel="Cancel"
        variant="danger"
        onConfirm={async () => {
          try {
            const result = await apiClient<{ summary?: { total_records_deleted?: number } }>('/user/delete-all-data', {
              method: 'DELETE',
            });
            {
              toast.success(
                'Data deleted',
                `${result.summary?.total_records_deleted ?? 0} records deleted. You will be logged out.`
              );
              await signOut();
              router.push('/');
            }
          } catch (error) {
            debugError('Delete data error:', error);
            if (error instanceof ApiError) {
              toast.error('Delete failed', error.message);
            } else {
              toast.error('Delete failed', 'Please try again or contact support.');
            }
          }
        }}
      />
    </>
  );
};

export default Sidebar;
