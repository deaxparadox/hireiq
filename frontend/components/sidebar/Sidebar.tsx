"use client";

import React, { useState, useEffect, useRef } from 'react';
import Link from 'next/link';
import {
  Plus,
  MessageSquare,
  UserCircle,
  ChevronLeft,
  ChevronRight,
  Sparkles,
  User,
  LogIn,
  LogOut,
  Globe,
  HelpCircle,
  ClipboardList,
  Settings,
  AlertTriangle,
  Building2,
  BarChart3,
  Heart,
  Trash2
} from 'lucide-react';
import { useAuth } from '../../hooks/useAuth';
import ProfileModal from '../profile/ProfileModal';
import SavedCompaniesKanban from '../dashboard/SavedCompaniesKanban';
import SettingsModal from '../settings/SettingsModal';
import LanguageSelector from '../settings/LanguageSelector';
import HelpModal from '../settings/HelpModal';
import TasksModal from '../settings/TasksModal';
import UpgradePlanModal from '../settings/UpgradePlanModal';
import '../../styles/Sidebar.css';  // Import the CSS file

interface SidebarProps {
  collapsed: boolean;
  onToggle: () => void;
  profile?: Record<string, any>;
  sessionId?: string;
  onProfileUpdate?: (profile: Record<string, any>) => void;
  onFileUpload?: (file: File) => void;
}

const Sidebar: React.FC<SidebarProps> = ({ collapsed, onToggle, profile = {}, sessionId, onProfileUpdate, onFileUpload }) => {
  const [showProfileDropdown, setShowProfileDropdown] = useState(false);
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

  // GET SESSION FROM useAuth
  const { user, signOut, session } = useAuth();

  const recentChats = [
    { id: 1, title: "Product Manager roles in Amsterdam", date: "Today" },
    { id: 2, title: "Startup opportunities in AI", date: "Yesterday" },
    { id: 3, title: "Career transition advice", date: "2 days ago" },
  ];

  // Calculate profile completion based on database profile (27 total fields)
  const calculateProfileCompletion = (profile: Record<string, any>) => {
    const TOTAL_FIELDS = 27;
    const filledFields = Object.entries(profile).filter(([key, value]) => {
      // Skip metadata fields
      if (['id', 'user_id', 'created_at', 'updated_at', 'last_active', 'sync_version', 'last_sync', 'profile_completeness', 'confidence_scores'].includes(key)) {
        return false;
      }
      // Check if field has actual value
      if (Array.isArray(value)) {
        return value.length > 0;
      }
      return value && value.toString().trim() !== '';
    });
    
    return Math.round((filledFields.length / TOTAL_FIELDS) * 100);
  };

  const handleNewChat = () => {
    if (typeof window !== 'undefined') {
      // Set a flag to indicate this is an explicit new chat request
      sessionStorage.setItem('force_new_chat', 'true');

      // Clear all session data for a truly fresh chat
      localStorage.removeItem('career_advisor_session');
      sessionStorage.removeItem('chat_session_state');
      sessionStorage.removeItem('chat_messages'); // Legacy cleanup
      sessionStorage.removeItem('chat_artifacts'); // Legacy cleanup

      // Reload to start fresh
      window.location.reload();
    }
  };

  // Handle mouse enter for tooltip with position calculation
  const handleMouseEnterProfile = () => {
    console.log('🎯 Mouse entered profile button');
    console.log('  - Profile completion:', calculateProfileCompletion(databaseProfile), '%');
    
    if (profileButtonRef.current) {
      const rect = profileButtonRef.current.getBoundingClientRect();
      console.log('  - Button position:', rect);
      
      // Calculate tooltip position
      const x = collapsed ? rect.right + 8 : rect.right + 8;
      const y = rect.top + (rect.height / 2);
      
      console.log('  - Tooltip position:', { x, y });
      setTooltipPosition({ x, y });
    }
    
    setShowTooltip(true);
  };

  // REMOVED: fetchPendingSuggestions function - no longer needed

  // Fetch database profile
  const fetchDatabaseProfile = async () => {
    if (!session?.access_token) {
      console.log('📭 No auth token - cannot fetch database profile');
      return;
    }
    
    console.log('🔄 Fetching profile from database...');
    
    try {
      const response = await fetch('http://localhost:8000/user/profile', {
        method: 'GET',
        headers: {
          'Authorization': `Bearer ${session.access_token}`
        }
      });
      
      if (response.ok) {
        const data = await response.json();
        console.log('✅ Database profile fetched:', data.profile);
        setDatabaseProfile(data.profile || {});
      } else {
        console.log('❌ Failed to fetch database profile');
        setDatabaseProfile({});
      }
    } catch (error) {
      console.error('❌ Error fetching database profile:', error);
      setDatabaseProfile({});
    }
  };

  // Fetch user role from backend (secure approach)
  const fetchUserRole = async () => {
    if (!session?.access_token) {
      console.log('📭 No auth token - cannot fetch user role');
      setUserRole('user');
      return;
    }

    console.log('🔐 Fetching user role from backend...');

    try {
      const response = await fetch('http://localhost:8000/user/role', {
        method: 'GET',
        headers: {
          'Authorization': `Bearer ${session.access_token}`
        }
      });

      if (response.ok) {
        const data = await response.json();
        console.log('✅ User role fetched:', data.role);
        setUserRole(data.role || 'user');
      } else {
        console.log('❌ Failed to fetch user role, defaulting to user');
        setUserRole('user');
      }
    } catch (error) {
      console.error('❌ Error fetching user role:', error);
      setUserRole('user');
    }
  };

  // Fetch profile and role from database on mount and when user authenticates
  useEffect(() => {
    if (session?.access_token) {
      fetchDatabaseProfile();
      fetchUserRole();
    }
  }, [session?.access_token]);

  // Fetch profile when modal opens
  useEffect(() => {
    if (showProfileModal && session?.access_token) {
      console.log('🔄 Modal opened - fetching latest profile...');
      
      // Fetch latest profile from database
      fetchDatabaseProfile();
    }
  }, [showProfileModal, session?.access_token]);

  // Admin action handlers
  const handleAdminAction = async (action: string) => {
    console.log(`Admin action: ${action}`);
    setShowAccountDropdown(false);

    if (!user) {
      alert('Please log in to access this feature.');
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
        const confirmed = confirm(
          'WARNING: This will permanently delete ALL your data including:\n\n' +
          '• Your profile information\n' +
          '• All conversation history\n' +
          '• All interaction logs\n' +
          '• Behavioral analytics\n\n' +
          'This action CANNOT be undone. Are you sure you want to continue?'
        );
        
        if (confirmed) {
          try {
            const response = await fetch('http://localhost:8000/user/delete-all-data', {
              method: 'DELETE',
              headers: {
                'Authorization': `Bearer ${session?.access_token}`,
                'Content-Type': 'application/json',
              },
            });

            if (response.ok) {
              const result = await response.json();
              alert(
                `Data deletion completed!\n\n` +
                `Tables processed: ${result.summary?.tables_processed || 0}\n` +
                `Records deleted: ${result.summary?.total_records_deleted || 0}\n\n` +
                `You will now be logged out.`
              );
              
              // Log out user after data deletion
              await signOut();
            } else {
              const error = await response.json();
              alert(`Failed to delete data: ${error.detail || 'Unknown error'}`);
            }
          } catch (error) {
            console.error('Delete data error:', error);
            alert('Failed to delete data. Please try again or contact support.');
          }
        }
        break;
        
      default:
        console.log(`Unhandled admin action: ${action}`);
    }
  };

  // Account dropdown handlers
  const handleAccountAction = async (action: string, event?: React.MouseEvent) => {
    console.log(`Account action: ${action}`);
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
        console.log(`Unhandled action: ${action}`);
    }
  };

  // Calculate completion percentage for tooltip
  const profileCompletion = calculateProfileCompletion(databaseProfile);

  // Check if user is admin (role-based access control from backend)
  const isAdmin = userRole === 'admin';

  return (
    <div 
      className={`
        fixed left-0 top-0 h-full border-r transition-all duration-300 ease-in-out z-30
        sidebar-container bg-white
        ${collapsed ? 'w-16' : 'w-64'}
      `}
    >
      {/* Header with InterestInk branding */}
      <div className={`border-b sidebar-header-border ${collapsed ? 'p-2' : 'p-4'}`}>
        <div className="flex items-center justify-between">
          {!collapsed && (
            <div className="flex items-center gap-2">
              <Sparkles className="w-6 h-6 sidebar-accent-icon" strokeWidth={1.5} />
              <h1 className="sidebar-title">
                InterestInk
              </h1>
            </div>
          )}

          <button
            onClick={onToggle}
            className={`rounded-lg transition-colors hover:bg-gray-50 sidebar-text-secondary ${collapsed ? 'p-2' : 'p-1.5'}`}
            title={collapsed ? "Expand sidebar" : "Collapse sidebar"}
          >
            {collapsed ? (
              <ChevronRight className="w-6 h-6" strokeWidth={1.5} />
            ) : (
              <ChevronLeft className="w-5 h-5" strokeWidth={1.5} />
            )}
          </button>
        </div>
      </div>

      {/* Small New Chat Button */}
      <div className={collapsed ? 'p-2 flex justify-center' : 'p-4 flex justify-start'}>
        <button
          onClick={handleNewChat}
          className="w-8 h-8 rounded-full flex items-center justify-center transition-all duration-200 hover:scale-105 sidebar-new-chat-button"
          title="Start new conversation"
        >
          <Plus className="w-4 h-4" strokeWidth={2} />
        </button>
      </div>

      {/* Recent Conversations */}
      {!collapsed && (
        <div className="flex-1 overflow-y-auto px-4">
          <div className="mb-3">
            <h3 className="text-xs font-semibold uppercase tracking-wider sidebar-text-muted">
              Recent
            </h3>
          </div>
          <div className="space-y-1">
            {recentChats.map((chat) => (
              <button
                key={chat.id}
                className="w-full text-left p-3 rounded-lg transition-colors group hover:bg-gray-50"
              >
                <div className="flex items-start gap-3">
                  <MessageSquare className="w-5 h-5 mt-0.5 flex-shrink-0 sidebar-text-muted" strokeWidth={1.5} />
                  <div className="flex-1 min-w-0">
                    <p className="text-sm truncate sidebar-text-primary">
                      {chat.title}
                    </p>
                    <p className="text-xs sidebar-text-secondary">
                      {chat.date}
                    </p>
                  </div>
                </div>
              </button>
            ))}
          </div>
        </div>
      )}

      {/* Bottom Section */}
      <div className={`border-t sidebar-header-border ${collapsed ? 'p-2' : 'p-4'}`}>
        <div className={collapsed ? 'space-y-2' : 'space-y-1'}>
          {/* Saved Companies Dashboard Button */}
          <div className="relative">
            <button
              onClick={() => setShowKanban(true)}
              className={`
                w-full flex items-center rounded-lg transition-colors
                hover:bg-gray-50 sidebar-text-secondary
                ${collapsed ? 'justify-center p-3' : 'gap-3 p-3'}
              `}
              title="Saved Companies Dashboard"
            >
              <Building2 className={collapsed ? "w-8 h-8" : "w-5 h-5"} strokeWidth={1.5} />
              {!collapsed && <span>Saved Companies</span>}
            </button>
          </div>

          {/* Profile button with tooltip */}
          <div className="relative">
            <button
              ref={profileButtonRef}
              onClick={() => {
                console.log('🎯 Profile button clicked');
                console.log('  - Database profile:', databaseProfile);
                setShowProfileModal(true);
              }}
              onMouseEnter={handleMouseEnterProfile}
              onMouseLeave={() => {
                console.log('👋 Mouse left profile button');
                setShowTooltip(false);
              }}
              className={`
                w-full flex items-center rounded-lg transition-colors
                ${profileCompletion > 0 ? 'profile-button-active' : 'hover:bg-gray-50 sidebar-text-secondary'}
                ${collapsed ? 'justify-center p-3' : 'gap-3 p-3'}
              `}
            >
              <UserCircle className={collapsed ? "w-8 h-8" : "w-5 h-5"} strokeWidth={1.5} />
              {!collapsed && <span>Profile</span>}
              {!collapsed && profileCompletion > 0 && (
                <div className="w-2 h-2 rounded-full bg-green-500 ml-auto"></div>
              )}
            </button>
            
            {/* Tooltip - Now with fixed positioning */}
            {showTooltip && (
              <div 
                className="profile-tooltip"
                style={{
                  left: `${tooltipPosition.x}px`,
                  top: `${tooltipPosition.y}px`,
                  transform: 'translateY(-50%)'
                }}
              >
                <div className="profile-tooltip-content">
                  <div className="profile-tooltip-info">
                    <div className="profile-tooltip-completion">
                      Profile: {profileCompletion}% complete
                    </div>
                    {/* REMOVED: Suggestion tooltip - no longer needed */}
                  </div>
                  <div className="profile-tooltip-arrow"></div>
                </div>
              </div>
            )}
          </div>

          {/* Profile Incomplete Warning */}
          {!collapsed && profileCompletion < 20 && !showProfileModal && (
            <div className="mx-4 mt-2 p-3 bg-amber-50 border border-amber-200 rounded-lg">
              <div className="flex items-start gap-2">
                <AlertTriangle className="w-4 h-4 text-amber-600 mt-0.5" strokeWidth={1.5} />
                <div>
                  <p className="text-xs font-medium text-amber-900">
                    Profile {profileCompletion}% complete
                  </p>
                  <p className="text-xs text-amber-700 mt-1">
                    Click to complete your profile for better recommendations.
                  </p>
                </div>
              </div>
            </div>
          )}

          {/* Account button with dropdown */}
          <div className="relative">
            <button
              onClick={() => setShowAccountDropdown(!showAccountDropdown)}
              className={`
                w-full flex items-center rounded-lg transition-colors account-button
                ${collapsed ? 'justify-center p-3' : 'gap-3 p-3'}
              `}
              title="Account"
            >
              <User className={collapsed ? "w-8 h-8" : "w-5 h-5"} strokeWidth={1.5} />
              {!collapsed && <span>Account</span>}
            </button>

            {/* Account Dropdown Menu */}
            {showAccountDropdown && (
              <div className={`account-dropdown ${collapsed ? 'account-dropdown-collapsed' : ''}`}>
                {/* Header */}
                <div className="account-dropdown-header">
                  <div className="account-dropdown-email">
                    {user?.email || 'user@example.com'}
                  </div>
                  <div className="account-dropdown-plan">
                    Personal
                    <span className="account-dropdown-plan-badge">
                      {user ? 'Authenticated' : 'Free'}
                    </span>
                  </div>
                </div>

                {/* Admin Actions Section - Only visible to admins */}
                {isAdmin && (
                  <>
                    <div className="account-dropdown-section">
                      <div className="px-3 py-2">
                        <h4 className="text-xs font-semibold uppercase tracking-wider sidebar-text-muted">
                          Admin Actions
                        </h4>
                      </div>

                      <button
                        onClick={() => handleAdminAction('admin-dashboard')}
                        className="account-dropdown-item"
                      >
                        <BarChart3 className="account-dropdown-item-icon" strokeWidth={1.5} />
                        Admin Dashboard
                      </button>

                      <button
                        onClick={() => handleAdminAction('manage-users')}
                        className="account-dropdown-item"
                      >
                        <User className="account-dropdown-item-icon" strokeWidth={1.5} />
                        Manage Users
                      </button>

                      <button
                        onClick={() => handleAdminAction('audit-logs')}
                        className="account-dropdown-item"
                      >
                        <ClipboardList className="account-dropdown-item-icon" strokeWidth={1.5} />
                        Audit Logs
                      </button>
                    </div>

                    <div className="account-dropdown-separator"></div>
                  </>
                )}

                {/* GDPR Delete My Data */}
                {user && (
                  <>
                    <div className="account-dropdown-section">
                      <button
                        onClick={() => handleAdminAction('delete-my-data')}
                        className="account-dropdown-item text-error"
                      >
                        <Trash2 className="account-dropdown-item-icon" strokeWidth={1.5} />
                        Delete My Data
                      </button>
                    </div>

                    <div className="account-dropdown-separator"></div>
                  </>
                )}

                {/* Account Actions */}
                <div className="account-dropdown-section">
                  {!user ? (
                    <>
                      <Link href="/auth/login" className="account-dropdown-item">
                        <LogIn className="account-dropdown-item-icon" strokeWidth={1.5} />
                        Log in
                      </Link>
                      <Link href="/auth/signup" className="account-dropdown-item">
                        <User className="account-dropdown-item-icon" strokeWidth={1.5} />
                        Sign up
                      </Link>
                    </>
                  ) : (
                    <button
                      onClick={() => handleAccountAction('logout')}
                      className="account-dropdown-item"
                    >
                      <LogOut className="account-dropdown-item-icon" strokeWidth={1.5} />
                      Log out
                    </button>
                  )}
                </div>

                <div className="account-dropdown-separator"></div>

                {/* Settings & Options */}
                <div className="account-dropdown-section">
                  <button
                    onClick={() => handleAccountAction('settings')}
                    className="account-dropdown-item"
                  >
                    <Settings className="account-dropdown-item-icon" strokeWidth={1.5} />
                    Settings
                  </button>
                  <button
                    onClick={(e) => handleAccountAction('language', e)}
                    className="account-dropdown-item account-dropdown-item-with-arrow"
                  >
                    <Globe className="account-dropdown-item-icon" strokeWidth={1.5} />
                    Language
                    <ChevronRight className="account-dropdown-arrow" strokeWidth={1.5} />
                  </button>
                  <button
                    onClick={() => handleAccountAction('tasks')}
                    className="account-dropdown-item"
                  >
                    <ClipboardList className="account-dropdown-item-icon" />
                    Tasks
                  </button>
                </div>

                <div className="account-dropdown-separator"></div>

                {/* Help & Upgrade */}
                <div className="account-dropdown-section">
                  <button
                    onClick={() => handleAccountAction('help')}
                    className="account-dropdown-item"
                  >
                    <HelpCircle className="account-dropdown-item-icon" />
                    Get help
                  </button>
                  <button
                    onClick={() => handleAccountAction('upgrade')}
                    className="account-dropdown-item"
                  >
                    <Sparkles className="account-dropdown-item-icon" />
                    Upgrade plan
                  </button>
                </div>
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Click outside to close dropdowns */}
      {(showProfileDropdown || showAccountDropdown) && (
        <div 
          className="fixed inset-0 z-40" 
          onClick={() => {
            setShowProfileDropdown(false);
            setShowAccountDropdown(false);
          }}
        ></div>
      )}
      
      {/* ProfileModal component - Using database profile */}
      <ProfileModal
        isOpen={showProfileModal}
        onClose={() => setShowProfileModal(false)}
        sessionId={sessionId || ''}
        currentProfile={databaseProfile}  // Pass database profile, not prop
        onProfileUpdate={(updatedProfile) => {
          console.log('📝 Profile updated from modal:', updatedProfile);
          
          // Update local database profile
          setDatabaseProfile(updatedProfile);
          
          // Update the parent's profile state
          if (onProfileUpdate) {
            onProfileUpdate(updatedProfile);
          }
          
          console.log('✅ Profile updated in Sidebar');
        }}
        userToken={session?.access_token}
      />
      
      {/* Saved Companies Kanban Dashboard */}
      <SavedCompaniesKanban
        isOpen={showKanban}
        onClose={() => setShowKanban(false)}
      />

      {/* Settings Modal */}
      <SettingsModal
        isOpen={showSettingsModal}
        onClose={() => setShowSettingsModal(false)}
        userToken={session?.access_token}
      />

      {/* Language Selector */}
      <LanguageSelector
        isOpen={showLanguageSelector}
        onClose={() => setShowLanguageSelector(false)}
        anchorPosition={languageSelectorPosition}
      />

      {/* Help Modal */}
      <HelpModal
        isOpen={showHelpModal}
        onClose={() => setShowHelpModal(false)}
      />

      {/* Tasks Modal */}
      <TasksModal
        isOpen={showTasksModal}
        onClose={() => setShowTasksModal(false)}
      />

      {/* Upgrade Plan Modal */}
      <UpgradePlanModal
        isOpen={showUpgradeModal}
        onClose={() => setShowUpgradeModal(false)}
      />
    </div>
  );
};

export default Sidebar;