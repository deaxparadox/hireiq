// frontend/contexts/SettingsContext.tsx
// Global settings context for theme, notifications, and user preferences

"use client";

import React, { createContext, useContext, useState, useEffect, ReactNode } from 'react';
import { debugError } from '@/lib/debugLog';
import { safeSetItem, safeRemoveItem } from '@/lib/safeStorage';

interface Settings {
  theme: 'light' | 'dark' | 'system';
  language: string;
  emailNotifications: boolean;
  jobAlerts: boolean;
  weeklyDigest: boolean;
  profileVisibility: 'public' | 'recruiters_only' | 'private';
  showActivityStatus: boolean;
  allowDataCollection: boolean;
}

interface SettingsContextType {
  settings: Settings;
  updateSettings: (newSettings: Partial<Settings>) => void;
  resetSettings: () => void;
}

const defaultSettings: Settings = {
  theme: 'light',
  language: 'en',
  emailNotifications: true,
  jobAlerts: true,
  weeklyDigest: false,
  profileVisibility: 'recruiters_only',
  showActivityStatus: true,
  allowDataCollection: false,
};

const SettingsContext = createContext<SettingsContextType | undefined>(undefined);

export function SettingsProvider({ children }: { children: ReactNode }) {
  const [settings, setSettings] = useState<Settings>(defaultSettings);
  const [isInitialized, setIsInitialized] = useState(false);

  // Load settings from localStorage on mount
  useEffect(() => {
    const savedSettings = localStorage.getItem('user-settings');
    if (savedSettings) {
      try {
        const parsed = JSON.parse(savedSettings);
        setSettings({ ...defaultSettings, ...parsed });
      } catch (e) {
        debugError('Failed to parse saved settings:', e);
      }
    }
    setIsInitialized(true);
  }, []);

  // Save settings to localStorage when they change. Audit CR-14: wrap
  // through safeSetItem so a Safari private-mode QuotaExceededError
  // doesn't bubble up and crash the settings modal.
  useEffect(() => {
    if (isInitialized) {
      safeSetItem('local', 'user-settings', JSON.stringify(settings));
    }
  }, [settings, isInitialized]);

  const updateSettings = (newSettings: Partial<Settings>) => {
    setSettings(prev => ({ ...prev, ...newSettings }));
  };

  const resetSettings = () => {
    setSettings(defaultSettings);
    safeRemoveItem('local', 'user-settings');
  };

  return (
    <SettingsContext.Provider value={{ settings, updateSettings, resetSettings }}>
      {children}
    </SettingsContext.Provider>
  );
}

export function useSettings() {
  const context = useContext(SettingsContext);
  if (context === undefined) {
    throw new Error('useSettings must be used within a SettingsProvider');
  }
  return context;
}
