"use client";

import React, { useState, useCallback } from 'react';
import Sidebar from '../sidebar/Sidebar';
import ChatInterface from '../chat/ChatInterface';
import CompaniesPanel from '../companies/CompaniesPanel';  // NEW: Import CompaniesPanel
import { useAuth } from '../../hooks/useAuth';

const MainLayout = () => {
  // FIXED: Start with sidebar collapsed (true = collapsed)
  const [sidebarCollapsed, setSidebarCollapsed] = useState(true);
  const [fileUploadTrigger, setFileUploadTrigger] = useState<File | null>(null);
  const [profile, setProfile] = useState<Record<string, any>>({});
  const [sessionId, setSessionId] = useState<string>('');  // ADDED: sessionId state

  // NEW: Panel state
  const [isPanelOpen, setIsPanelOpen] = useState(false);
  const [panelCompanies, setPanelCompanies] = useState<any[]>([]);
  const [isNewSearch, setIsNewSearch] = useState(true);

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

  // ADDED: Handle sessionId updates from ChatInterface
  const handleSessionIdUpdate = useCallback((newSessionId: string) => {
    console.log('🔑 MainLayout: SessionId updated:', newSessionId);
    setSessionId(newSessionId);
  }, []);

  // NEW: Handle panel data from ChatInterface
  const handlePanelData = useCallback((panelData: {
    isOpen: boolean;
    companies?: any[];
    isNewSearch?: boolean;
  }) => {
    console.log('📊 MainLayout: Panel data received:', panelData);
    setIsPanelOpen(panelData.isOpen);
    if (panelData.companies) {
      setPanelCompanies(panelData.companies);
    }
    if (panelData.isNewSearch !== undefined) {
      setIsNewSearch(panelData.isNewSearch);
    }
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
        sessionId={sessionId}  // ADDED: pass sessionId
        onProfileUpdate={handleProfileUpdate}  // ADDED: pass profile update handler
      />
      
      {/* Main Chat Area */}
      <div className={`flex-1 transition-all duration-300 ${
        sidebarCollapsed ? 'ml-16' : 'ml-64'
      }`}>
        <ChatInterface 
          fileUploadTrigger={fileUploadTrigger}
          sidebarCollapsed={sidebarCollapsed}
          onProfileUpdate={handleProfileUpdate}
          onSessionIdUpdate={handleSessionIdUpdate}  // ADDED: pass sessionId update handler
          onPanelData={handlePanelData}  // NEW: pass panel data handler
          isPanelOpen={isPanelOpen}  // NEW: pass panel state
        />
      </div>

      {/* NEW: Companies Panel */}
      <CompaniesPanel
        isOpen={isPanelOpen}
        onClose={() => setIsPanelOpen(false)}
        companies={panelCompanies}
        isNewSearch={isNewSearch}
      />
    </div>
  );
};

export default MainLayout;