"use client";

import React, { useState, useEffect, useRef } from 'react';
import { usePathname, useRouter } from 'next/navigation';
import Link from 'next/link';
import {
  MessageSquare,
  Target,
  Activity,
  UserCircle,
  User,
  LogIn,
  LogOut,
  Globe,
  HelpCircle,
  ClipboardList,
  Settings,
  BarChart3,
  Trash2,
  Sparkles,
} from 'lucide-react';
import { useAuth } from '../../hooks/useAuth';
import { useToast } from '../ui/Toast';
import { API_URL } from '@/lib/config';
import { debugError, debugLog } from '../../lib/debugLog';
import { ConfirmModal } from '../ui/ConfirmModal';

interface SidebarProps {
  collapsed?: boolean;
  onToggle?: () => void;
  profile?: Record<string, any>;
  sessionId?: string;
  onProfileUpdate?: (profile: Record<string, any>) => void;
  onFileUpload?: (file: File) => void;
  onNewChat?: () => void;
}

const Sidebar: React.FC<SidebarProps> = ({ profile = {}, sessionId, onProfileUpdate, onFileUpload, onNewChat }) => {
  const [showAccountDropdown, setShowAccountDropdown] = useState(false);
  const [databaseProfile, setDatabaseProfile] = useState<Record<string, any>>({});
  const [showTooltip, setShowTooltip] = useState(false);
  const [tooltipPosition, setTooltipPosition] = useState({ x: 0, y: 0 });
  const profileButtonRef = useRef<HTMLAnchorElement>(null);
  const [userRole, setUserRole] = useState<string>('user');
  const [showDeleteDataConfirm, setShowDeleteDataConfirm] = useState(false);

  const { user, signOut, session } = useAuth();
  const toast = useToast();
  const pathname = usePathname();
  const router = useRouter();

  // Derive active nav from pathname for highlighting
  const activeNav =
    pathname === '/app/profile'
      ? 'profile'
      : pathname === '/app/matches'
        ? 'discover'
        : pathname === '/app/pipeline'
          ? 'saved'
          : pathname === '/app/tracking'
            ? 'tracking'
            : pathname === '/app/chat' || pathname === '/app'
              ? 'home'
              : 'home';

  // Calculate profile completion based on database profile (27 total fields)
  const calculateProfileCompletion = (profile: Record<string, any>) => {
    const TOTAL_FIELDS = 27;
    const filledFields = Object.entries(profile).filter(([key, value]) => {
      if (['id', 'user_id', 'created_at', 'updated_at', 'last_active', 'sync_version', 'last_sync', 'profile_completeness', 'confidence_scores'].includes(key)) {
        return false;
      }
      if (Array.isArray(value)) {
        return value.length > 0;
      }
      return value && value.toString().trim() !== '';
    });

    return Math.round((filledFields.length / TOTAL_FIELDS) * 100);
  };

  const handleMouseEnterProfile = () => {
    if (profileButtonRef.current) {
      const rect = profileButtonRef.current.getBoundingClientRect();
      const x = rect.right + 8;
      const y = rect.top + (rect.height / 2);
      setTooltipPosition({ x, y });
    }
    setShowTooltip(true);
  };

  const fetchDatabaseProfile = async () => {
    if (!session?.access_token) return;

    try {
      const response = await fetch(`${API_URL}/user/profile`, {
        method: 'GET',
        headers: { 'Authorization': `Bearer ${session.access_token}` }
      });

      if (response.ok) {
        const data = await response.json();
        setDatabaseProfile(data.profile || {});
      } else {
        setDatabaseProfile({});
      }
    } catch (error) {
      debugError('Error fetching database profile:', error);
      setDatabaseProfile({});
    }
  };

  const fetchUserRole = async () => {
    if (!session?.access_token) {
      setUserRole('user');
      return;
    }

    try {
      const response = await fetch(`${API_URL}/user/role`, {
        method: 'GET',
        headers: { 'Authorization': `Bearer ${session.access_token}` }
      });

      if (response.ok) {
        const data = await response.json();
        setUserRole(data.role || 'user');
      } else {
        setUserRole('user');
      }
    } catch (error) {
      debugError('Error fetching user role:', error);
      setUserRole('user');
    }
  };

  // Fetch profile/role when user identity is known; use user id so token refresh doesn't retrigger (avoids GET /user/profile storm and 429s)
  useEffect(() => {
    if (session?.access_token && session?.user?.id) {
      fetchDatabaseProfile();
      fetchUserRole();
    }
  }, [session?.user?.id]);

  const handleAdminAction = async (action: string) => {
    setShowAccountDropdown(false);

    if (!user) {
      toast.warning('Login required', 'Please log in to access this feature.');
      return;
    }

    switch (action) {
      case 'admin-dashboard':
        window.location.href = '/admin';
        break;
      case 'manage-users':
        window.location.href = '/admin/users';
        break;
      case 'view-analytics':
        window.location.href = '/admin';
        break;
      case 'audit-logs':
        window.location.href = '/admin/audit-logs';
        break;
      case 'delete-my-data':
        setShowDeleteDataConfirm(true);
        break;
      default:
        debugLog(`Unhandled admin action: ${action}`);
    }
  };

  const handleAccountAction = async (action: string, event?: React.MouseEvent) => {
    setShowAccountDropdown(false);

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
      case 'tasks':
        router.push('/app/settings?tab=tasks');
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

  const getNavIndex = () => {
    switch (activeNav) {
      case 'discover': return 0;
      case 'home': return 1;
      case 'saved': return 2;
      case 'tracking': return 3;
      case 'profile': return 4;
      default: return 1;
    }
  };
  const activeIndex = getNavIndex();
  const ITEM_HEIGHT = 64;

  // Shared nav item: same width, padding, min-height, icon + label for consistency
  const navItemBase =
    'w-full h-16 flex flex-col items-center justify-center gap-1.5 transition-colors border-l-2 box-border relative z-10';
  const navItemClass = (active: boolean) =>
    `${navItemBase} border-transparent hover:bg-black/5`;
  const navItemStyle = (active: boolean) =>
    active ? { color: 'var(--landing-text)' } : { color: 'var(--landing-text-muted)' };
  const navIconClass = 'w-6 h-6 shrink-0';
  const navLabelClass = 'text-[13px] font-medium leading-none text-center';

  return (
    <>
      {/* Fixed Icon Sidebar - same theme as landing / single-page */}
      <div className="fixed left-0 top-0 h-full w-20 border-r z-30 flex flex-col" style={{ borderColor: 'var(--landing-border)', backgroundColor: 'var(--landing-bg)' }}>
        {/* Logo - clickable, navigates to app home (Explore) */}
        <div className="py-5 flex justify-center">
          <Link
            href="/"
            className="w-10 h-10 rounded-xl flex items-center justify-center transition-opacity hover:opacity-90 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-[var(--landing-cta-bg)]"
            style={{ backgroundColor: '#1a1a1a' }}
            aria-label="Go to home"
          >
            <span className="font-semibold text-xl" style={{ color: '#ffffff' }}>T</span>
          </Link>
        </div>

        {/* Main Navigation - vertical stack, consistent padding and icons */}
        <nav className="flex-1 flex flex-col w-full relative" aria-label="Main navigation">
          {/* Animated active background indicator */}
          <div 
            className="absolute left-0 top-0 w-full h-16 border-l-2 transition-transform duration-300 pointer-events-none z-0"
            style={{ 
              transform: `translateY(${activeIndex * ITEM_HEIGHT}px)`,
              transitionTimingFunction: 'cubic-bezier(0.4, 0, 0.2, 1)',
              backgroundColor: 'var(--color-border-light)',
              borderColor: 'var(--landing-cta-bg)'
            }}
          />

          <Link
            href="/app/matches"
            className={navItemClass(activeNav === 'discover')}
            style={navItemStyle(activeNav === 'discover')}
          >
            <Target className={navIconClass} strokeWidth={1.5} aria-hidden />
            <span className={navLabelClass}>Matches</span>
          </Link>

          <button
            type="button"
            onClick={() => onNewChat?.()}
            className={`${navItemClass(activeNav === 'home')} appearance-none border-0 bg-transparent m-0 font-inherit text-inherit cursor-pointer`}
            style={navItemStyle(activeNav === 'home')}
          >
            <MessageSquare className={navIconClass} strokeWidth={1.5} aria-hidden />
            <span className={navLabelClass}>Explore</span>
          </button>

          <Link
            href="/app/pipeline"
            className={navItemClass(activeNav === 'saved')}
            style={navItemStyle(activeNav === 'saved')}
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
            style={navItemStyle(activeNav === 'tracking')}
          >
            <Activity className={navIconClass} strokeWidth={1.5} aria-hidden />
            <span className={navLabelClass}>Tracking</span>
          </Link>

          <Link
            ref={profileButtonRef}
            href="/app/profile"
            className={`${navItemClass(activeNav === 'profile')} relative`}
            style={navItemStyle(activeNav === 'profile')}
            onMouseEnter={handleMouseEnterProfile}
            onMouseLeave={() => setShowTooltip(false)}
          >
            <UserCircle className={navIconClass} strokeWidth={1.5} aria-hidden />
            <span className={navLabelClass}>Profile</span>
            {profileCompletion > 0 && profileCompletion < 100 && (
              <span className="absolute top-2 right-2 w-2 h-2 rounded-full bg-amber-500" aria-hidden />
            )}
          </Link>
        </nav>

        {/* Bottom Section - User Avatar only */}
        <div className="py-4 flex flex-col items-center gap-3">
          {/* User Avatar / Account */}
          <div className="relative">
            <button
              onClick={() => setShowAccountDropdown(!showAccountDropdown)}
              className="w-10 h-10 rounded-full cursor-pointer flex items-center justify-center transition-colors overflow-hidden border hover:opacity-90"
              style={{ backgroundColor: 'var(--color-border-light)', borderColor: 'var(--landing-border)', color: 'var(--landing-text)' }}
            >
              {user ? (
                <span className="text-sm font-medium">
                  {user.email?.charAt(0).toUpperCase() || 'U'}
                </span>
              ) : (
                <User className="w-5 h-5" strokeWidth={1.5} style={{ color: 'var(--landing-text-muted)' }} />
              )}
            </button>

            {/* Account Dropdown Menu - same theme as landing cards */}
            {showAccountDropdown && (
              <div className="absolute left-14 bottom-0 backdrop-blur-md rounded-xl shadow-xl w-56 overflow-hidden z-50 dropdown-animate-in border" style={{ backgroundColor: 'var(--color-card)', borderColor: 'var(--landing-border)' }}>
                {/* Header */}
                <div className="px-4 py-3 border-b" style={{ borderColor: 'var(--color-border-light)' }}>
                  <div className="text-sm font-medium truncate" style={{ color: 'var(--landing-text)' }}>
                    {user?.email || 'user@example.com'}
                  </div>
                  <div className="text-xs mt-0.5 flex items-center gap-1.5" style={{ color: 'var(--landing-text-muted)' }}>
                    Personal
                    <span className="px-1.5 py-0.5 bg-[var(--color-border-light)] rounded text-xs">
                      {user ? 'Authenticated' : 'Free'}
                    </span>
                  </div>
                </div>

                {/* Admin Actions */}
                {isAdmin && (
                  <>
                    <div className="py-1">
                      <div className="px-4 py-1.5">
                        <span className="text-xs font-semibold text-[var(--color-text-muted)] uppercase">Admin</span>
                      </div>
                      <button onClick={() => handleAdminAction('admin-dashboard')} className="w-full px-4 py-2 text-sm text-left hover:bg-[var(--color-border-light)] flex items-center gap-3" style={{ color: 'var(--color-text-primary)' }}>
                        <BarChart3 className="w-4 h-4 text-[var(--color-text-muted)]" />
                        Admin Dashboard
                      </button>
                      <button onClick={() => handleAdminAction('manage-users')} className="w-full px-4 py-2 text-sm text-left hover:bg-[var(--color-border-light)] flex items-center gap-3" style={{ color: 'var(--color-text-primary)' }}>
                        <User className="w-4 h-4 text-[var(--color-text-muted)]" />
                        Manage Users
                      </button>
                      <button onClick={() => handleAdminAction('audit-logs')} className="w-full px-4 py-2 text-sm text-left hover:bg-[var(--color-border-light)] flex items-center gap-3" style={{ color: 'var(--color-text-primary)' }}>
                        <ClipboardList className="w-4 h-4 text-[var(--color-text-muted)]" />
                        Audit Logs
                      </button>
                    </div>
                    <div className="border-t border-[var(--color-border-light)]"></div>
                  </>
                )}

                {/* GDPR Delete */}
                {user && (
                  <>
                    <div className="py-1">
                      <button onClick={() => handleAdminAction('delete-my-data')} className="w-full px-4 py-2 text-sm cursor-pointer text-left hover:bg-red-50 flex items-center gap-3 text-red-600">
                        <Trash2 className="w-4 h-4" />
                        Delete My Data
                      </button>
                    </div>
                    <div className="border-t border-[var(--color-border-light)]"></div>
                  </>
                )}

                {/* Account Actions */}
                <div className="py-1">
                  {!user ? (
                    <>
                      <Link href="/?auth=login" className="w-full px-4 py-2 cursor-pointer text-sm text-left hover:bg-black/5 flex items-center gap-3" style={{ color: 'var(--landing-text)' }}>
                        <LogIn className="w-4 h-4" style={{ color: 'var(--landing-text-muted)' }} />
                        Log in
                      </Link>
                      <Link href="/?auth=signup" className="w-full px-4 py-2 cursor-pointer text-sm text-left hover:bg-black/5 flex items-center gap-3" style={{ color: 'var(--landing-text)' }}>
                        <User className="w-4 h-4" style={{ color: 'var(--landing-text-muted)' }} />
                        Sign up
                      </Link>
                    </>
                  ) : (
                    <button onClick={() => handleAccountAction('logout')} className="w-full px-4 cursor-pointer py-2 text-sm text-left hover:bg-[var(--color-border-light)] flex items-center gap-3" style={{ color: 'var(--color-text-primary)' }}>
                      <LogOut className="w-4 h-4 text-[var(--color-text-muted)]" />
                      Log out
                    </button>
                  )}
                </div>

                <div className="border-t border-[var(--color-border-light)]"></div>

                {/* Settings & Options */}
                <div className="py-1">
                  <button onClick={() => handleAccountAction('settings')} className="w-full px-4 py-2 text-sm text-left hover:bg-[var(--color-border-light)] flex items-center gap-3 cursor-pointer" style={{ color: 'var(--color-text-primary)' }}>
                    <Settings className="w-4 h-4 text-[var(--color-text-muted)]" />
                    Settings
                  </button>
                  <button onClick={() => handleAccountAction('language')} className="w-full px-4 py-2 text-sm text-left hover:bg-[var(--color-border-light)] flex items-center gap-3 cursor-pointer" style={{ color: 'var(--color-text-primary)' }}>
                    <Globe className="w-4 h-4 text-[var(--color-text-muted)]" />
                    Language
                  </button>
                  <button onClick={() => handleAccountAction('tasks')} className="w-full px-4 py-2 text-sm text-left hover:bg-[var(--color-border-light)] flex items-center gap-3 cursor-pointer" style={{ color: 'var(--color-text-primary)' }}>
                    <ClipboardList className="w-4 h-4 text-[var(--color-text-muted)]" />
                    Tasks
                  </button>
                </div>

                <div className="border-t border-[var(--color-border-light)]"></div>

                {/* Help & Upgrade */}
                <div className="py-1">
                  <button onClick={() => handleAccountAction('help')} className="w-full px-4 py-2 text-sm text-left hover:bg-[var(--color-border-light)] flex items-center gap-3 cursor-pointer" style={{ color: 'var(--color-text-primary)' }}>
                    <HelpCircle className="w-4 h-4 text-[var(--color-text-muted)]" />
                    Get help
                  </button>
                  <button onClick={() => handleAccountAction('upgrade')} className="w-full px-4 py-2 text-sm text-left hover:bg-[var(--color-border-light)] flex items-center gap-3 cursor-pointer" style={{ color: 'var(--color-text-primary)' }}>
                    <Sparkles className="w-4 h-4 text-[var(--color-text-muted)]" />
                    Upgrade plan
                  </button>
                </div>
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Click outside to close dropdowns */}
      {showAccountDropdown && (
        <div
          className="fixed inset-0 z-20"
          onClick={() => setShowAccountDropdown(false)}
        ></div>
      )}

      {/* Profile Tooltip */}
      {showTooltip && (
        <div
          className="fixed z-50 bg-gray-900 text-white text-xs px-3 py-2 rounded-lg shadow-lg"
          style={{
            left: `${tooltipPosition.x}px`,
            top: `${tooltipPosition.y}px`,
            transform: 'translateY(-50%)'
          }}
        >
          Profile: {profileCompletion}% complete
          <div className="absolute left-0 top-1/2 -translate-x-1 -translate-y-1/2 w-2 h-2 bg-gray-900 rotate-45"></div>
        </div>
      )}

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
            const response = await fetch(`${API_URL}/user/delete-all-data`, {
              method: 'DELETE',
              headers: {
                Authorization: `Bearer ${session?.access_token}`,
                'Content-Type': 'application/json',
              },
            });
            if (response.ok) {
              const result = await response.json();
              toast.success(
                'Data deleted',
                `${result.summary?.total_records_deleted ?? 0} records deleted. You will be logged out.`
              );
              await signOut();
              router.push('/');
            } else {
              const error = await response.json();
              toast.error('Delete failed', error.detail ?? 'Unknown error');
            }
          } catch (error) {
            debugError('Delete data error:', error);
            toast.error('Delete failed', 'Please try again or contact support.');
          }
        }}
      />
    </>
  );
};

export default Sidebar;
