"use client";

import React, { useState, useCallback } from 'react';
import Sidebar from '../sidebar/Sidebar';
import ChatInterface from '../chat/ChatInterface';
import { useAuth } from '../../hooks/useAuth';

const MainLayout = () => {
  const [sidebarCollapsed, setSidebarCollapsed] = useState(true);
  const [fileUploadTrigger, setFileUploadTrigger] = useState<File | null>(null);
  const [profile, setProfile] = useState<Record<string, any>>({});
  const [sessionId, setSessionId] = useState<string>('');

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
      {/* Collapsible Sidebar with Profile data */}
      <Sidebar
        collapsed={sidebarCollapsed}
        onToggle={() => setSidebarCollapsed(!sidebarCollapsed)}
        onFileUpload={handleFileUpload}
        profile={profile}
        sessionId={sessionId}
        onProfileUpdate={handleProfileUpdate}
      />

      {/* Main Content Area - Full width chat (no panel) */}
      <div className={`flex flex-1 transition-all duration-300 ${
        sidebarCollapsed ? 'ml-16' : 'ml-64'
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