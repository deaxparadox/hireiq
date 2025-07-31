"use client";

import React, { useState } from 'react';
import Sidebar from '../sidebar/Sidebar';
import ChatInterface from '../chat/ChatInterface';

const MainLayout = () => {
  // FIXED: Start with sidebar collapsed (true = collapsed)
  const [sidebarCollapsed, setSidebarCollapsed] = useState(true);
  const [fileUploadTrigger, setFileUploadTrigger] = useState<File | null>(null);
  const [profile, setProfile] = useState<Record<string, any>>({});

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

  return (
    <div className="flex h-screen layout-background">
      {/* Collapsible Sidebar with Profile data */}
      <Sidebar 
        collapsed={sidebarCollapsed} 
        onToggle={() => setSidebarCollapsed(!sidebarCollapsed)}
        onFileUpload={handleFileUpload}
        profile={profile}
      />
      
      {/* Main Chat Area */}
      <div className={`flex-1 transition-all duration-300 ${
        sidebarCollapsed ? 'ml-16' : 'ml-64'
      }`}>
        <ChatInterface 
          fileUploadTrigger={fileUploadTrigger}
          sidebarCollapsed={sidebarCollapsed}
          onProfileUpdate={handleProfileUpdate}
        />
      </div>
    </div>
  );
};

export default MainLayout;