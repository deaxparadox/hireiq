// frontend/components/settings/SettingsModal.tsx
// Full-screen settings modal matching ProfileModal structure

"use client";

import React, { useState } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { X, Bell, Palette, Shield, Download, Check, ArrowLeft } from 'lucide-react';
import { useSettings } from '@/contexts/SettingsContext';
import { useToast } from '../ui/Toast';
import { debugError } from '../../lib/debugLog';
import { apiClient, ApiError } from '@/lib/apiClient';
import { getEmbeddableWrapperClass } from '@/lib/embeddableModal';

interface SettingsModalProps {
  isOpen: boolean;
  onClose: () => void;
  userToken?: string;
  embedInPage?: boolean;
  backRoute?: string;
  /** When true, used inside UnifiedSettingsModal; only render content (no header). */
  hideHeader?: boolean;
}

type SettingsTab = 'notifications' | 'appearance' | 'privacy';

const TABS: { key: SettingsTab; label: string; icon: typeof Bell }[] = [
  { key: 'notifications', label: 'Notifications', icon: Bell },
  { key: 'appearance', label: 'Appearance', icon: Palette },
  { key: 'privacy', label: 'Privacy', icon: Shield },
];

const SettingsModal: React.FC<SettingsModalProps> = ({ isOpen, onClose, userToken, embedInPage, backRoute, hideHeader }) => {
  const router = useRouter();
  const { settings, updateSettings } = useSettings();
  const toast = useToast();
  const [activeTab, setActiveTab] = useState<SettingsTab>('notifications');
  const [isSaving, setIsSaving] = useState(false);

  const handleBack = () => {
    if (backRoute) {
      router.push(backRoute);
    } else {
      onClose();
    }
  };

  const handleSettingChange = (key: string, value: boolean | string) => {
    updateSettings({ [key]: value });
  };

  const handleSave = async () => {
    setIsSaving(true);
    await new Promise(resolve => setTimeout(resolve, 300));
    setIsSaving(false);
    onClose();
  };

  const handleExportData = async () => {
    if (!userToken) {
      toast.warning('Login required', 'Please log in to export your data.');
      return;
    }

    try {
      const data = await apiClient('/user/data-summary');
      const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = 'my-data-export.json';
      a.click();
      URL.revokeObjectURL(url);
    } catch (error) {
      debugError('Export error:', error);
      toast.error('Export failed', error instanceof ApiError ? error.message : 'Please try again.');
    }
  };

  if (!isOpen) return null;

  const wrapperClass = getEmbeddableWrapperClass({
    embedInPage,
    embedExtra: 'bg-[var(--color-card)]',
  });

  return (
    <div className={wrapperClass}>
      {!hideHeader && (
        <>
          <div className="px-6 py-4 border-b border-gray-200 bg-white">
            <div className="flex items-center gap-4">
              {embedInPage && (
                <button
                  onClick={handleBack}
                  aria-label="Back"
                  className="p-2 hover:bg-gray-100 rounded-lg transition-colors"
                >
                  <ArrowLeft className="w-5 h-5 text-gray-400 hover:text-gray-600" />
                </button>
              )}
              <h1 className="flex-1 text-2xl font-bold text-gray-900" style={{ fontFamily: 'var(--font-family-serif)' }}>Settings</h1>
              {!embedInPage && (
                <button
                  onClick={onClose}
                  aria-label="Close"
                  className="p-2 hover:bg-gray-100 rounded-lg transition-colors"
                >
                  <X className="w-6 h-6 text-gray-400 hover:text-gray-600" />
                </button>
              )}
            </div>
          </div>

          {/* Tab Navigation */}
          <div className="border-b border-gray-200 bg-white">
            <nav className="flex px-6 gap-8">
              {TABS.map((tab) => (
                <button
                  key={tab.key}
                  className={`py-4 text-sm cursor-pointer font-medium border-b-2 transition-colors flex items-center gap-2 ${
                    activeTab === tab.key
                      ? 'border-[var(--color-accent)] text-[var(--color-accent)]'
                      : 'border-transparent text-gray-500 hover:text-gray-700'
                  }`}
                  onClick={() => setActiveTab(tab.key)}
                >
                  <tab.icon className="w-4 h-4" />
                  {tab.label}
                </button>
              ))}
            </nav>
          </div>
        </>
      )}

      {/* Main Content */}
      <div className="flex-1 flex overflow-hidden">
        {/* Left Sidebar */}
        <div className="w-72 flex-shrink-0 p-8 border-r border-[var(--color-border)]" style={{ backgroundColor: 'var(--color-card)' }}>
          <h2 className="text-lg font-semibold text-[var(--color-text-primary)] mb-2" style={{ fontFamily: 'var(--font-family-serif)' }}>
            {activeTab === 'notifications' && 'Notification Preferences'}
            {activeTab === 'appearance' && 'Appearance Settings'}
            {activeTab === 'privacy' && 'Privacy & Data'}
          </h2>
          <p className="text-sm text-[var(--color-text-secondary)] leading-relaxed">
            {activeTab === 'notifications' && 'Control how and when you receive notifications about job matches and updates.'}
            {activeTab === 'appearance' && 'Customize how the application looks and feels.'}
            {activeTab === 'privacy' && 'Manage your profile visibility and data preferences.'}
          </p>
        </div>

        {/* Right Content Area */}
        <div className="flex-1 overflow-y-auto p-8" style={{ backgroundColor: 'var(--landing-bg)' }}>
          <div className="max-w-2xl space-y-4">
            {/* Notifications Tab */}
            {activeTab === 'notifications' && (
              <>
                <SettingToggle
                  title="Email Notifications"
                  description="Receive emails about your account activity"
                  checked={settings.emailNotifications}
                  onChange={(value) => handleSettingChange('emailNotifications', value)}
                />
                <SettingToggle
                  title="Job Alerts"
                  description="Get notified when new matching jobs are posted"
                  checked={settings.jobAlerts}
                  onChange={(value) => handleSettingChange('jobAlerts', value)}
                />
                <SettingToggle
                  title="Weekly Digest"
                  description="Receive a weekly summary of your job search activity"
                  checked={settings.weeklyDigest}
                  onChange={(value) => handleSettingChange('weeklyDigest', value)}
                />
              </>
            )}

            {/* Appearance Tab */}
            {activeTab === 'appearance' && (
              <div className="p-6 rounded-xl border border-gray-200 bg-white">
                <h3 className="text-sm font-semibold text-gray-900 mb-2">Theme</h3>
                <p className="text-sm text-gray-500 mb-4">
                  Choose how the application looks
                </p>
                <div className="grid grid-cols-3 gap-3">
                  {['light', 'dark', 'system'].map((theme) => (
                    <button
                      key={theme}
                      onClick={() => handleSettingChange('theme', theme)}
                      className={`p-4 rounded-lg border-2 text-sm font-medium transition-colors ${
                        settings.theme === theme
                          ? 'border-[var(--color-accent)] bg-[var(--color-accent-subtle)] text-[var(--color-accent)]'
                          : 'border-gray-200 text-gray-600 hover:border-gray-300 bg-white'
                      }`}
                    >
                      {theme.charAt(0).toUpperCase() + theme.slice(1)}
                    </button>
                  ))}
                </div>
                <p className="text-xs text-gray-400 mt-4">
                  Dark theme coming soon
                </p>
              </div>
            )}

            {/* Privacy Tab */}
            {activeTab === 'privacy' && (
              <>
                <div className="p-6 rounded-xl border border-gray-200 bg-white">
                  <h3 className="text-sm font-semibold text-gray-900 mb-2">Profile Visibility</h3>
                  <p className="text-sm text-gray-500 mb-4">
                    Control who can see your profile
                  </p>
                  <select
                    value={settings.profileVisibility}
                    onChange={(e) => handleSettingChange('profileVisibility', e.target.value)}
                    className="w-full px-4 py-3 border-2 border-gray-200 rounded-lg text-sm focus:border-[var(--color-accent)] focus:outline-none bg-white"
                  >
                    <option value="public">Public - Anyone can see</option>
                    <option value="recruiters_only">Recruiters Only</option>
                    <option value="private">Private - Only you</option>
                  </select>
                </div>

                <SettingToggle
                  title="Show Activity Status"
                  description="Let others see when you're active"
                  checked={settings.showActivityStatus}
                  onChange={(value) => handleSettingChange('showActivityStatus', value)}
                />

                <SettingToggle
                  title="Analytics & Improvement"
                  description="Allow anonymous product analytics. Disabled by default until you opt in."
                  checked={settings.allowDataCollection}
                  onChange={(value) => handleSettingChange('allowDataCollection', value)}
                />

                <div className="p-6 rounded-xl border border-gray-200 bg-white">
                  <h3 className="text-sm font-semibold text-gray-900 mb-2">Legal Information</h3>
                  <p className="text-sm text-gray-500 mb-4">
                    Review how we process your data, analytics preferences, and voice interactions before enabling optional tracking.
                  </p>
                  <div className="flex flex-wrap gap-4 text-sm">
                    <Link href="/privacy" className="font-medium text-[var(--color-accent)] hover:underline underline-offset-4">
                      Privacy Policy
                    </Link>
                    <Link href="/terms" className="font-medium text-[var(--color-accent)] hover:underline underline-offset-4">
                      Terms of Service
                    </Link>
                  </div>
                </div>

                <div className="p-6 rounded-xl border border-gray-200 bg-white">
                  <h3 className="text-sm font-semibold text-gray-900 mb-2">Data Management</h3>
                  <p className="text-sm text-gray-500 mb-4">
                    Download a copy of all your data including profile, conversations, and saved companies.
                  </p>
                  <button
                    onClick={handleExportData}
                    className="flex items-center gap-2 px-4 py-2.5 text-sm font-medium text-gray-700 bg-gray-100 hover:bg-gray-200 rounded-lg transition-colors"
                  >
                    <Download className="w-4 h-4" />
                    Export My Data
                  </button>
                </div>
              </>
            )}
          </div>
        </div>
      </div>

      {/* Save FAB */}
      <button
        onClick={handleSave}
        disabled={isSaving}
        className="fixed bottom-8 right-8 w-14 h-14 bg-[var(--color-accent)] hover:bg-[var(--color-accent-hover)] text-white rounded-full shadow-lg flex items-center justify-center transition-all disabled:opacity-50 z-50"
        title="Save Settings"
      >
        {isSaving ? (
          <div className="w-5 h-5 border-2 border-white border-t-transparent rounded-full animate-spin" />
        ) : (
          <Check className="w-6 h-6" />
        )}
      </button>
    </div>
  );
};

// Reusable toggle component
interface SettingToggleProps {
  title: string;
  description: string;
  checked: boolean;
  onChange: (value: boolean) => void;
}

const SettingToggle: React.FC<SettingToggleProps> = ({ title, description, checked, onChange }) => (
  <div className="flex items-center justify-between p-6 rounded-xl border border-gray-200 bg-white">
    <div>
      <p className="text-sm font-semibold text-gray-900">{title}</p>
      <p className="text-sm text-gray-500 mt-0.5">{description}</p>
    </div>
    <button
      role="switch"
      aria-checked={checked}
      onClick={() => onChange(!checked)}
      className={`relative w-12 h-7 rounded-full transition-colors cursor-pointer ${
        checked ? 'bg-[var(--color-accent)]' : 'bg-gray-200'
      }`}
    >
      <span
        className={`absolute top-0.5 left-0.5 w-6 h-6 bg-white rounded-full shadow transition-transform ${
          checked ? 'translate-x-5' : 'translate-x-0'
        }`}
      />
    </button>
  </div>
);

export default SettingsModal;
