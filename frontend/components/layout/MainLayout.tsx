"use client";

import React, { useState, useCallback, useEffect } from 'react';
import Sidebar from '../sidebar/Sidebar';
import ChatInterface from '../chat/ChatInterface';
import { useAuth } from '../../hooks/useAuth';
import { Menu, X } from 'lucide-react';

const MainLayout = () => {
  const [sidebarCollapsed, setSidebarCollapsed] = useState(true);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [isMobile, setIsMobile] = useState(false);
  const [fileUploadTrigger, setFileUploadTrigger] = useState<File | null>(null);
  const [profile, setProfile] = useState<Record<string, any>>({});
  const [sessionId, setSessionId] = useState<string>('');

  // Detect mobile viewport
  useEffect(() => {
    const checkMobile = () => {
      setIsMobile(window.innerWidth < 768);
      // Auto-close mobile menu on resize to desktop
      if (window.innerWidth >= 768) {
        setMobileMenuOpen(false);
      }
    };

    checkMobile();
    window.addEventListener('resize', checkMobile);
    return () => window.removeEventListener('resize', checkMobile);
  }, []);

  // Get authentication state
  const { loading: authLoading } = useAuth();

  // Handle file upload from sidebar - pass it to ChatInterface
  const handleFileUpload = (file: File) => {
    setFileUploadTrigger(file);
    // Reset trigger after passing the file
    setTimeout(() => setFileUploadTrigger(null), 100);
  };

  // Handle profile updates from ChatInterface
  const handleProfileUpdate = (updatedProfile: Record<string, any>) => {
    setProfile(updatedProfile);
  };

  // Handle sessionId updates from ChatInterface
  const handleSessionIdUpdate = useCallback((newSessionId: string) => {
    console.log('🔑 MainLayout: SessionId updated:', newSessionId);
    setSessionId(newSessionId);
  }, []);

  // Show loading spinner while authentication is initializing
  if (authLoading) {
    return (
      <div className="flex h-screen layout-background items-center justify-center">
        <div className="flex flex-col items-center gap-4">
          <div className="auth-spinner" style={{ width: '2rem', height: '2rem' }}></div>
          <p className="text-sm sidebar-text-secondary">Initializing...</p>
        </div>
      </div>
    );
  }

  return (
    <div className="flex h-screen layout-background">
      {/* Mobile Header with Menu Toggle */}
      {isMobile && (
        <div className="fixed top-0 left-0 right-0 z-40 bg-white border-b border-gray-200 px-4 py-3 flex items-center justify-between md:hidden">
          <button
            onClick={() => setMobileMenuOpen(!mobileMenuOpen)}
            className="p-2 rounded-lg hover:bg-gray-100 transition-colors"
            aria-label={mobileMenuOpen ? 'Close menu' : 'Open menu'}
          >
            {mobileMenuOpen ? (
              <X className="w-6 h-6 text-gray-700" />
            ) : (
              <Menu className="w-6 h-6 text-gray-700" />
            )}
          </button>
          <span className="text-lg font-semibold text-gray-900">InterestInk</span>
          <div className="w-10" /> {/* Spacer for centering */}
        </div>
      )}

      {/* Mobile Overlay */}
      {isMobile && mobileMenuOpen && (
        <div
          className="fixed inset-0 bg-black/50 z-30 md:hidden"
          onClick={() => setMobileMenuOpen(false)}
        />
      )}

      {/* Sidebar - Hidden on mobile unless menu open, overlay style */}
      <div className={`
        ${isMobile
          ? `fixed inset-y-0 left-0 z-40 transform transition-transform duration-300 ease-in-out ${mobileMenuOpen ? 'translate-x-0' : '-translate-x-full'}`
          : ''
        }
      `}>
        <Sidebar
          collapsed={isMobile ? false : sidebarCollapsed}
          onToggle={() => {
            if (isMobile) {
              setMobileMenuOpen(false);
            } else {
              setSidebarCollapsed(!sidebarCollapsed);
            }
          }}
          onFileUpload={handleFileUpload}
          profile={profile}
          sessionId={sessionId}
          onProfileUpdate={handleProfileUpdate}
        />
      </div>

      {/* Main Content Area */}
      <div className={`flex flex-1 transition-all duration-300 ${
        isMobile
          ? 'ml-0 pt-14' // Mobile: no margin, add padding for fixed header
          : sidebarCollapsed ? 'ml-16' : 'ml-64'
      }`}>
        <div className="flex-1 flex flex-col bg-white">
          <ChatInterface
            fileUploadTrigger={fileUploadTrigger}
            sidebarCollapsed={sidebarCollapsed}
            onProfileUpdate={handleProfileUpdate}
            onSessionIdUpdate={handleSessionIdUpdate}
          />
        </div>
      </div>
    </div>
  );
};

export default MainLayout;