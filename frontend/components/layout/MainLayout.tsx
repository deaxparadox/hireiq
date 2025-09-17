"use client";

import React, { useState, useCallback } from 'react';
import Sidebar from '../sidebar/Sidebar';
import ChatInterface from '../chat/ChatInterface';
import CompaniesPanel from '../companies/CompaniesPanel';
import { useAuth } from '../../hooks/useAuth';

const MainLayout = () => {
  // FIXED: Start with sidebar collapsed (true = collapsed)
  const [sidebarCollapsed, setSidebarCollapsed] = useState(true);
  const [fileUploadTrigger, setFileUploadTrigger] = useState<File | null>(null);
  const [profile, setProfile] = useState<Record<string, any>>({});
  const [sessionId, setSessionId] = useState<string>('');

  // Panel state
  const [isPanelOpen, setIsPanelOpen] = useState(false);
  const [panelData, setPanelData] = useState<any>(null);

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

  // Handle panel data from ChatInterface
  const handlePanelData = useCallback((newPanelData: any) => {
    console.log('📊 MainLayout: Panel data received:', newPanelData);
    
    // If it's the old format with isOpen property
    if ('isOpen' in newPanelData) {
      setIsPanelOpen(newPanelData.isOpen);
      if (newPanelData.companies) {
        setPanelData({
          action: 'show_companies',
          companies: newPanelData.companies,
          isNewSearch: newPanelData.isNewSearch ?? true,
          totalShown: newPanelData.companies.length
        });
      }
    } 
    // New format with action property
    else if (newPanelData && newPanelData.action === 'show_companies') {
      setPanelData(newPanelData);
      setIsPanelOpen(true);
    }
  }, []);

  // Handle artifact clicks - restore company panel with historical data
  const handleArtifactClick = useCallback((artifact: any) => {
    console.log('🎨 MainLayout: Artifact clicked:', artifact);
    
    if (artifact.type === 'company_results') {
      // Create panel data from artifact
      const restoredPanelData = {
        action: 'show_companies',
        companies: artifact.companies,
        isNewSearch: false, // Mark as restored, not new search
        totalShown: artifact.companies.length,
        searchQuery: artifact.searchQuery,
        restoredAt: new Date()
      };
      
      // Open panel with restored data
      setPanelData(restoredPanelData);
      setIsPanelOpen(true);
      
      console.log('📦 Panel restored from artifact with', artifact.companies.length, 'companies');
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
        sessionId={sessionId}
        onProfileUpdate={handleProfileUpdate}
      />
      
      {/* Main Content Area - Flex container for chat and panel */}
      <div className={`flex flex-1 transition-all duration-300 ${
        sidebarCollapsed ? 'ml-16' : 'ml-64'
      }`}>
        {/* Chat Container - Shrinks when panel opens */}
        <div className={`
          flex-1 flex flex-col bg-white transition-all duration-300
          ${isPanelOpen ? 'border-r border-gray-200' : ''}
        `}>
          {/* Chat has its own scrollable area */}
          <ChatInterface 
            fileUploadTrigger={fileUploadTrigger}
            sidebarCollapsed={sidebarCollapsed}
            onProfileUpdate={handleProfileUpdate}
            onSessionIdUpdate={handleSessionIdUpdate}
            onPanelData={handlePanelData}
            isPanelOpen={isPanelOpen}
            onArtifactClick={handleArtifactClick}
          />
        </div>

        {/* Companies Panel Container - Slides in from right */}
        <div className={`
          transition-all duration-300 ease-in-out overflow-hidden
          ${isPanelOpen ? 'w-[450px]' : 'w-0'}
        `}>
          {isPanelOpen && panelData && (
            <CompaniesPanel
              isOpen={isPanelOpen}
              onClose={() => {
                setIsPanelOpen(false);
                setPanelData(null);
              }}
              panelData={panelData}
              chatId={sessionId}
            />
          )}
        </div>
      </div>
    </div>
  );
};

export default MainLayout;