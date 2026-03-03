"use client";

import React, { useState, useEffect, useRef } from 'react';
import { useSearchParams, useRouter } from 'next/navigation';
import Link from 'next/link';
import {
  Plus,
  UserCircle,
  User,
  LogIn,
  LogOut,
  Globe,
  HelpCircle,
  ClipboardList,
  Settings,
  AlertTriangle,
  BarChart3,
  Trash2,
  Compass,
  Sparkles,
  Building2,
  ListChecks
} from 'lucide-react';
import { useAuth } from '../../hooks/useAuth';
import { useToast } from '../ui/Toast';
import { API_URL } from '@/lib/config';
import { debugError, debugLog } from '../../lib/debugLog';
import ProfileModal from '../profile/ProfileModal';
import { ConfirmModal } from '../ui/ConfirmModal';
import SavedCompaniesKanban from '../dashboard/SavedCompaniesKanban';
import SettingsModal from '../settings/SettingsModal';
import LanguageSelector from '../settings/LanguageSelector';
import HelpModal from '../settings/HelpModal';
import TasksModal from '../settings/TasksModal';
import UpgradePlanModal from '../settings/UpgradePlanModal';
import DiscoverModal from '../settings/DiscoverModal';
import TrackingModal from '../tracking/TrackingModal';

interface SidebarProps {
  collapsed?: boolean;
  onToggle?: () => void;
  profile?: Record<string, any>;
  sessionId?: string;
  onProfileUpdate?: (profile: Record<string, any>) => void;
  onFileUpload?: (file: File) => void;
  onSearchIndustry?: (industry: string) => void;
}

const Sidebar: React.FC<SidebarProps> = ({ profile = {}, sessionId, onProfileUpdate, onFileUpload, onSearchIndustry }) => {
  const [showAccountDropdown, setShowAccountDropdown] = useState(false);
  const [showProfileModal, setShowProfileModal] = useState(false);
  const [databaseProfile, setDatabaseProfile] = useState<Record<string, any>>({});
  const [showTooltip, setShowTooltip] = useState(false);
  const [tooltipPosition, setTooltipPosition] = useState({ x: 0, y: 0 });
  const profileButtonRef = useRef<HTMLButtonElement>(null);
  const [showKanban, setShowKanban] = useState(false);
  const [userRole, setUserRole] = useState<string>('user');
  const [showSettingsModal, setShowSettingsModal] = useState(false);
  const [showLanguageSelector, setShowLanguageSelector] = useState(false);
  const [languageSelectorPosition, setLanguageSelectorPosition] = useState({ x: 0, y: 0 });
  const [showHelpModal, setShowHelpModal] = useState(false);
  const [showTasksModal, setShowTasksModal] = useState(false);
  const [showUpgradeModal, setShowUpgradeModal] = useState(false);
  const [showDiscoverModal, setShowDiscoverModal] = useState(false);
  const [showTrackingModal, setShowTrackingModal] = useState(false);
  const [showDeleteDataConfirm, setShowDeleteDataConfirm] = useState(false);

  const { user, signOut, session, loading: authLoading } = useAuth();
  const toast = useToast();
  const searchParams = useSearchParams();
  const router = useRouter();

  // Personalize flow: require login first; redirect to login with returnUrl if not authenticated
  useEffect(() => {
    if (authLoading) return;
    if (searchParams.get('view') !== 'profile') return;
    if (!user) {
      const returnUrl = encodeURIComponent('/app?view=profile');
      router.replace(`/auth/login?returnUrl=${returnUrl}`);
      return;
    }
    setActiveNav('profile');
    setShowProfileModal(true);
  }, [searchParams, user, authLoading, router]);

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

  const handleNewChat = () => {
    if (typeof window !== 'undefined') {
      sessionStorage.setItem('force_new_chat', 'true');
      localStorage.removeItem('career_advisor_session');
      sessionStorage.removeItem('chat_session_state');
      sessionStorage.removeItem('chat_messages');
      sessionStorage.removeItem('chat_artifacts');
      window.location.reload();
    }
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

  useEffect(() => {
    if (session?.access_token) {
      fetchDatabaseProfile();
      fetchUserRole();
    }
  }, [session?.access_token]);

  useEffect(() => {
    if (showProfileModal && session?.access_token) {
      fetchDatabaseProfile();
    }
  }, [showProfileModal, session?.access_token]);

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
        }
        break;
      case 'settings':
        setShowSettingsModal(true);
        break;
      case 'language':
        if (event) {
          const rect = (event.target as HTMLElement).getBoundingClientRect();
          setLanguageSelectorPosition({ x: rect.right + 8, y: rect.top });
        }
        setShowLanguageSelector(true);
        break;
      case 'tasks':
        setShowTasksModal(true);
        break;
      case 'help':
        setShowHelpModal(true);
        break;
      case 'upgrade':
        setShowUpgradeModal(true);
        break;
      default:
        debugLog(`Unhandled action: ${action}`);
    }
  };

  const profileCompletion = calculateProfileCompletion(databaseProfile);
  const isAdmin = userRole === 'admin';

  // Track active nav item
  const [activeNav, setActiveNav] = useState<string>('home');

  return (
    <>
      {/* Fixed Icon Sidebar - Mercor Style */}
      <div className="fixed left-0 top-0 h-full w-20 border-r border-[var(--color-border)] bg-[var(--color-card)] z-30 flex flex-col">
        {/* Logo */}
        <div className="py-6 flex justify-center">
          <div className="w-10 h-10 rounded-xl bg-[var(--color-accent)] flex items-center justify-center">
            <span className="text-white font-bold text-xl">I</span>
          </div>
        </div>

        {/* Main Navigation - Vertical stack with labels */}
        <div className="flex-1 flex flex-col items-center pt-2">
          {/* Matches - First item */}
          <button
            onClick={() => {
              setActiveNav('discover');
              setShowDiscoverModal(true);
            }}
            className={`w-full py-3 flex flex-col items-center gap-1 transition-colors ${
              activeNav === 'discover'
                ? 'bg-[var(--color-accent-subtle)] text-[var(--color-accent)] border-l-2 border-[var(--color-accent)]'
                : 'text-[var(--color-text-muted)] hover:bg-[var(--color-border-light)] hover:text-[var(--color-text-secondary)] border-l-2 border-transparent'
            }`}
          >
            <Compass className="w-6 h-6" strokeWidth={1.5} />
            <span className="text-xs font-medium">Matches</span>
          </button>

          {/* Explore / New Chat - Second item */}
          <button
            onClick={() => {
              setActiveNav('home');
              handleNewChat();
            }}
            className={`w-full py-3 flex flex-col items-center gap-1 transition-colors ${
              activeNav === 'home'
                ? 'bg-[var(--color-accent-subtle)] text-[var(--color-accent)] border-l-2 border-[var(--color-accent)]'
                : 'text-[var(--color-text-muted)] hover:bg-[var(--color-border-light)] hover:text-[var(--color-text-secondary)] border-l-2 border-transparent'
            }`}
          >
            <Plus className="w-6 h-6" strokeWidth={1.5} />
            <span className="text-xs font-medium">Explore</span>
          </button>

          {/* Saved Companies */}
          <button
            onClick={() => {
              setActiveNav('saved');
              setShowKanban(true);
            }}
            className={`w-full py-3 flex flex-col items-center gap-1 transition-colors ${
              activeNav === 'saved'
                ? 'bg-[var(--color-accent-subtle)] text-[var(--color-accent)] border-l-2 border-[var(--color-accent)]'
                : 'text-[var(--color-text-muted)] hover:bg-[var(--color-border-light)] hover:text-[var(--color-text-secondary)] border-l-2 border-transparent'
            }`}
          >
            <Building2 className="w-6 h-6" strokeWidth={1.5} />
            <span className="text-xs font-medium">Saved</span>
          </button>

          {/* Tracking */}
          <button
            onClick={() => {
              setActiveNav('tracking');
              setShowTrackingModal(true);
            }}
            className={`w-full py-3 flex flex-col items-center gap-1 transition-colors ${
              activeNav === 'tracking'
                ? 'bg-[var(--color-accent-subtle)] text-[var(--color-accent)] border-l-2 border-[var(--color-accent)]'
                : 'text-[var(--color-text-muted)] hover:bg-[var(--color-border-light)] hover:text-[var(--color-text-secondary)] border-l-2 border-transparent'
            }`}
          >
            <ListChecks className="w-6 h-6" strokeWidth={1.5} />
            <span className="text-xs font-medium">Tracking</span>
          </button>

          {/* Profile */}
          <button
            ref={profileButtonRef}
            onClick={() => {
              setActiveNav('profile');
              setShowProfileModal(true);
            }}
            onMouseEnter={handleMouseEnterProfile}
            onMouseLeave={() => setShowTooltip(false)}
            className={`w-full py-3 flex flex-col items-center gap-1 transition-colors relative ${
              activeNav === 'profile'
                ? 'bg-[var(--color-accent-subtle)] text-[var(--color-accent)] border-l-2 border-[var(--color-accent)]'
                : 'text-[var(--color-text-muted)] hover:bg-[var(--color-border-light)] hover:text-[var(--color-text-secondary)] border-l-2 border-transparent'
            }`}
          >
            <UserCircle className="w-6 h-6" strokeWidth={1.5} />
            <span className="text-xs font-medium">Profile</span>
            {profileCompletion > 0 && profileCompletion < 100 && (
              <div className="absolute top-2 right-4 w-2 h-2 rounded-full bg-amber-500"></div>
            )}
          </button>
        </div>

        {/* Bottom Section - User Avatar only */}
        <div className="py-4 flex flex-col items-center gap-3">
          {/* User Avatar / Account */}
          <div className="relative">
            <button
              onClick={() => setShowAccountDropdown(!showAccountDropdown)}
              className="w-10 h-10 rounded-full bg-[var(--color-border-light)] hover:bg-[var(--color-accent-light)] flex items-center justify-center transition-colors overflow-hidden"
            >
              {user ? (
                <span className="text-sm font-medium text-[var(--color-text-secondary)]">
                  {user.email?.charAt(0).toUpperCase() || 'U'}
                </span>
              ) : (
                <User className="w-5 h-5 text-[var(--color-text-muted)]" strokeWidth={1.5} />
              )}
            </button>

            {/* Account Dropdown Menu */}
            {showAccountDropdown && (
              <div className="absolute left-14 bottom-0 bg-[var(--color-card)]/95 backdrop-blur-md rounded-xl shadow-xl border border-[var(--color-border)] w-56 overflow-hidden z-50 dropdown-animate-in">
                {/* Header */}
                <div className="px-4 py-3 border-b border-[var(--color-border-light)]">
                  <div className="text-sm font-medium text-[var(--color-text-primary)] truncate">
                    {user?.email || 'user@example.com'}
                  </div>
                  <div className="text-xs text-[var(--color-text-muted)] mt-0.5 flex items-center gap-1.5">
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
                      <button onClick={() => handleAdminAction('admin-dashboard')} className="w-full px-4 py-2 text-sm text-left hover:bg-[var(--color-border-light)] flex items-center gap-3">
                        <BarChart3 className="w-4 h-4 text-[var(--color-text-muted)]" />
                        Admin Dashboard
                      </button>
                      <button onClick={() => handleAdminAction('manage-users')} className="w-full px-4 py-2 text-sm text-left hover:bg-[var(--color-border-light)] flex items-center gap-3">
                        <User className="w-4 h-4 text-[var(--color-text-muted)]" />
                        Manage Users
                      </button>
                      <button onClick={() => handleAdminAction('audit-logs')} className="w-full px-4 py-2 text-sm text-left hover:bg-[var(--color-border-light)] flex items-center gap-3">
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
                      <button onClick={() => handleAdminAction('delete-my-data')} className="w-full px-4 py-2 text-sm text-left hover:bg-red-50 flex items-center gap-3 text-red-600">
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
                      <Link href="/auth/login" className="w-full px-4 py-2 text-sm text-left hover:bg-[var(--color-border-light)] flex items-center gap-3">
                        <LogIn className="w-4 h-4 text-[var(--color-text-muted)]" />
                        Log in
                      </Link>
                      <Link href="/auth/signup" className="w-full px-4 py-2 text-sm text-left hover:bg-[var(--color-border-light)] flex items-center gap-3">
                        <User className="w-4 h-4 text-[var(--color-text-muted)]" />
                        Sign up
                      </Link>
                    </>
                  ) : (
                    <button onClick={() => handleAccountAction('logout')} className="w-full px-4 py-2 text-sm text-left hover:bg-[var(--color-border-light)] flex items-center gap-3">
                      <LogOut className="w-4 h-4 text-[var(--color-text-muted)]" />
                      Log out
                    </button>
                  )}
                </div>

                <div className="border-t border-[var(--color-border-light)]"></div>

                {/* Settings & Options */}
                <div className="py-1">
                  <button onClick={() => handleAccountAction('settings')} className="w-full px-4 py-2 text-sm text-left hover:bg-[var(--color-border-light)] flex items-center gap-3">
                    <Settings className="w-4 h-4 text-[var(--color-text-muted)]" />
                    Settings
                  </button>
                  <button onClick={(e) => handleAccountAction('language', e)} className="w-full px-4 py-2 text-sm text-left hover:bg-[var(--color-border-light)] flex items-center gap-3">
                    <Globe className="w-4 h-4 text-[var(--color-text-muted)]" />
                    Language
                  </button>
                  <button onClick={() => handleAccountAction('tasks')} className="w-full px-4 py-2 text-sm text-left hover:bg-[var(--color-border-light)] flex items-center gap-3">
                    <ClipboardList className="w-4 h-4 text-[var(--color-text-muted)]" />
                    Tasks
                  </button>
                </div>

                <div className="border-t border-[var(--color-border-light)]"></div>

                {/* Help & Upgrade */}
                <div className="py-1">
                  <button onClick={() => handleAccountAction('help')} className="w-full px-4 py-2 text-sm text-left hover:bg-[var(--color-border-light)] flex items-center gap-3">
                    <HelpCircle className="w-4 h-4 text-[var(--color-text-muted)]" />
                    Get help
                  </button>
                  <button onClick={() => handleAccountAction('upgrade')} className="w-full px-4 py-2 text-sm text-left hover:bg-[var(--color-border-light)] flex items-center gap-3">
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

      {/* Modals */}
      <ProfileModal
        isOpen={showProfileModal}
        onClose={() => {
          setShowProfileModal(false);
          setActiveNav('home');
          if (searchParams.get('view') === 'profile') {
            router.replace('/app', { scroll: false });
          }
        }}
        sessionId={sessionId || ''}
        currentProfile={databaseProfile}
        onProfileUpdate={(updatedProfile) => {
          setDatabaseProfile(updatedProfile);
          if (onProfileUpdate) {
            onProfileUpdate(updatedProfile);
          }
        }}
        userToken={session?.access_token}
        startWithVoice={searchParams.get('view') === 'profile'}
        onSearchIndustry={onSearchIndustry}
      />

      <SavedCompaniesKanban
        isOpen={showKanban}
        onClose={() => setShowKanban(false)}
      />

      <DiscoverModal
        isOpen={showDiscoverModal}
        onClose={() => setShowDiscoverModal(false)}
        onNewChat={handleNewChat}
        onNavigateToAuth={() => {
          setShowDiscoverModal(false);
          window.location.href = '/auth/signup';
        }}
      />

      <SettingsModal
        isOpen={showSettingsModal}
        onClose={() => setShowSettingsModal(false)}
        userToken={session?.access_token}
      />

      <LanguageSelector
        isOpen={showLanguageSelector}
        onClose={() => setShowLanguageSelector(false)}
        anchorPosition={languageSelectorPosition}
      />

      <HelpModal
        isOpen={showHelpModal}
        onClose={() => setShowHelpModal(false)}
      />

      <TasksModal
        isOpen={showTasksModal}
        onClose={() => setShowTasksModal(false)}
      />

      <UpgradePlanModal
        isOpen={showUpgradeModal}
        onClose={() => setShowUpgradeModal(false)}
      />

      <TrackingModal
        isOpen={showTrackingModal}
        onClose={() => setShowTrackingModal(false)}
        onNavigateToAuth={() => {
          setShowTrackingModal(false);
          window.location.href = '/auth/signup';
        }}
        onNewChat={handleNewChat}
      />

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
