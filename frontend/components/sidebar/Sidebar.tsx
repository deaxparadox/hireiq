"use client";

import React, { useRef, useState } from 'react';
import Link from 'next/link';
import { 
  PlusIcon, 
  ChatBubbleLeftIcon, 
  Cog6ToothIcon, 
  UserCircleIcon,
  ChevronLeftIcon,
  ChevronRightIcon,
  SparklesIcon,
  DocumentArrowUpIcon,
  UserIcon,
  ArrowRightOnRectangleIcon,
  ArrowLeftOnRectangleIcon,
  LanguageIcon,
  QuestionMarkCircleIcon,
  ClipboardDocumentListIcon,
  ChevronRightIcon as ChevronRightSmallIcon
} from '@heroicons/react/24/outline';
import { useAuth } from '../../hooks/useAuth';

interface SidebarProps {
  collapsed: boolean;
  onToggle: () => void;
  onFileUpload?: (file: File) => void;
  profile?: Record<string, any>;
}

const Sidebar: React.FC<SidebarProps> = ({ collapsed, onToggle, onFileUpload, profile = {} }) => {
  const fileInputRef = useRef<HTMLInputElement>(null);
  const [showProfileDropdown, setShowProfileDropdown] = useState(false);
  const [showAccountDropdown, setShowAccountDropdown] = useState(false);
  
  const { user, signOut } = useAuth();

  const recentChats = [
    { id: 1, title: "Product Manager roles in Amsterdam", date: "Today" },
    { id: 2, title: "Startup opportunities in AI", date: "Yesterday" },
    { id: 3, title: "Career transition advice", date: "2 days ago" },
  ];

  // Calculate profile completion
  const profileFields = Object.keys(profile);
  const completedFields = profileFields.filter(key => profile[key] && profile[key].toString().trim());
  const completionPercentage = profileFields.length > 0 ? Math.round((completedFields.length / profileFields.length) * 100) : 0;

  const handleNewChat = () => {
    if (typeof window !== 'undefined') {
      localStorage.removeItem('career_advisor_session');
      window.location.reload();
    }
  };

  const handleFileSelect = (event: React.ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    if (file && onFileUpload) {
      const allowedTypes = [
        'application/pdf',
        'application/msword',
        'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
        'text/plain'
      ];
      
      if (allowedTypes.includes(file.type)) {
        onFileUpload(file);
      } else {
        alert('Please upload a PDF, Word document, or text file for your resume/CV');
      }
    }
    
    if (fileInputRef.current) {
      fileInputRef.current.value = '';
    }
  };

  const triggerFileUpload = () => {
    fileInputRef.current?.click();
  };

  // Account dropdown handlers
  const handleAccountAction = async (action: string) => {
    console.log(`Account action: ${action}`);
    setShowAccountDropdown(false);
    
    if (action === 'logout' && user) {
      await signOut();
    }
    // Other actions will be implemented later
  };

  return (
    <div 
      className={`
        fixed left-0 top-0 h-full border-r transition-all duration-300 ease-in-out z-30
        sidebar-container
        ${collapsed ? 'w-16' : 'w-64'}
      `}
    >
      {/* Hidden File Input */}
      <input
        ref={fileInputRef}
        type="file"
        accept=".pdf,.doc,.docx,.txt"
        onChange={handleFileSelect}
        className="hidden"
      />

      {/* Header with InterestInk branding */}
      <div className={`border-b sidebar-header-border ${collapsed ? 'p-2' : 'p-4'}`}>
        <div className="flex items-center justify-between">
          {!collapsed && (
            <div className="flex items-center gap-2">
              <SparklesIcon className="w-6 h-6 sidebar-accent-icon" />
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
              <ChevronRightIcon className="w-6 h-6" />
            ) : (
              <ChevronLeftIcon className="w-5 h-5" />
            )}
          </button>
        </div>
      </div>

      {/* Small New Chat Button - Like Claude */}
      <div className={collapsed ? 'p-2 flex justify-center' : 'p-4 flex justify-start'}>
        <button
          onClick={handleNewChat}
          className="w-8 h-8 rounded-full flex items-center justify-center transition-all duration-200 hover:scale-105 sidebar-new-chat-button"
          title="Start new conversation"
        >
          <PlusIcon className="w-4 h-4" />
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
                  <ChatBubbleLeftIcon className="w-5 h-5 mt-0.5 flex-shrink-0 sidebar-text-muted" />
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
          <button
            className={`
              w-full flex items-center rounded-lg transition-colors hover:bg-gray-50
              sidebar-text-secondary
              ${collapsed ? 'justify-center p-3' : 'gap-3 p-3'}
            `}
            title="Settings"
          >
            <Cog6ToothIcon className={collapsed ? "w-8 h-8" : "w-5 h-5"} />
            {!collapsed && <span>Settings</span>}
          </button>

          {/* Profile button with dropdown */}
          <div className="relative">
            <button
              onClick={() => setShowProfileDropdown(!showProfileDropdown)}
              className={`
                w-full flex items-center rounded-lg transition-colors
                ${Object.keys(profile).length > 0 ? 'profile-button-active' : 'hover:bg-gray-50 sidebar-text-secondary'}
                ${collapsed ? 'justify-center p-3' : 'gap-3 p-3'}
              `}
              title="Profile"
            >
              <UserCircleIcon className={collapsed ? "w-8 h-8" : "w-5 h-5"} />
              {!collapsed && <span>Profile</span>}
              {Object.keys(profile).length > 0 && !collapsed && (
                <div className="w-2 h-2 rounded-full bg-green-500 ml-auto"></div>
              )}
            </button>

            {/* Profile Dropdown Panel */}
            {showProfileDropdown && (
              <div className={`profile-dropdown ${collapsed ? 'profile-dropdown-collapsed' : ''}`}>
                <div className="profile-progress-section">
                  <h4 className="profile-progress-title">Profile Collection</h4>
                  <p className="profile-progress-subtitle">
                    {completedFields.length} of {profileFields.length} fields collected
                  </p>
                  
                  {/* Horizontal Progress Bar */}
                  <div className="progress-bar-container">
                    <div 
                      className="progress-bar-fill"
                      style={{ width: `${completionPercentage}%` }}
                    ></div>
                  </div>
                  <div className="progress-bar-text">{completionPercentage}%</div>
                </div>

                {/* Profile Fields List */}
                {profileFields.length > 0 && (
                  <div className="profile-fields-list">
                    {profileFields.slice(0, 5).map((field) => (
                      <div key={field} className="profile-field-item">
                        <span className="profile-field-name">
                          {field.charAt(0).toUpperCase() + field.slice(1)}
                        </span>
                        <div className="profile-field-status"></div>
                      </div>
                    ))}
                    {profileFields.length > 5 && (
                      <div className="profile-field-item">
                        <span className="profile-field-name">
                          +{profileFields.length - 5} more fields
                        </span>
                      </div>
                    )}
                  </div>
                )}

                {profileFields.length === 0 && (
                  <p className="text-xs sidebar-text-muted">
                    Start chatting to collect profile information
                  </p>
                )}
              </div>
            )}
          </div>

          <button
            onClick={triggerFileUpload}
            className={`
              w-full flex items-center rounded-lg transition-colors
              sidebar-upload-button
              ${collapsed ? 'justify-center p-3' : 'gap-3 p-3'}
            `}
            title="Upload Resume/CV (PDF, DOC, DOCX, TXT)"
          >
            <DocumentArrowUpIcon className={collapsed ? "w-8 h-8" : "w-5 h-5"} />
            {!collapsed && <span>Upload Resume</span>}
          </button>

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
              <UserIcon className={collapsed ? "w-8 h-8" : "w-5 h-5"} />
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

                {/* Account Actions */}
                <div className="account-dropdown-section">
                  {!user ? (
                    <>
                      <Link href="/auth/login" className="account-dropdown-item">
                        <ArrowRightOnRectangleIcon className="account-dropdown-item-icon" />
                        Log in
                      </Link>
                      <Link href="/auth/signup" className="account-dropdown-item">
                        <UserIcon className="account-dropdown-item-icon" />
                        Sign up
                      </Link>
                    </>
                  ) : (
                    <button
                      onClick={() => handleAccountAction('logout')}
                      className="account-dropdown-item"
                    >
                      <ArrowLeftOnRectangleIcon className="account-dropdown-item-icon" />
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
                    <Cog6ToothIcon className="account-dropdown-item-icon" />
                    Settings
                  </button>
                  <button
                    onClick={() => handleAccountAction('language')}
                    className="account-dropdown-item account-dropdown-item-with-arrow"
                  >
                    <LanguageIcon className="account-dropdown-item-icon" />
                    Language
                    <ChevronRightSmallIcon className="account-dropdown-arrow" />
                  </button>
                  <button
                    onClick={() => handleAccountAction('tasks')}
                    className="account-dropdown-item"
                  >
                    <ClipboardDocumentListIcon className="account-dropdown-item-icon" />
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
                    <QuestionMarkCircleIcon className="account-dropdown-item-icon" />
                    Get help
                  </button>
                  <button
                    onClick={() => handleAccountAction('upgrade')}
                    className="account-dropdown-item"
                  >
                    <SparklesIcon className="account-dropdown-item-icon" />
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
    </div>
  );
};

export default Sidebar;

