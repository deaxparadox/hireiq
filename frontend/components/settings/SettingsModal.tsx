// frontend/components/settings/SettingsModal.tsx

"use client";

import React, { useState } from 'react';
import Link from 'next/link';
import { Bell, Palette, Shield, Download, Check } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { useSettings } from '@/contexts/SettingsContext';
import { useToast } from '../ui/Toast';
import { debugError } from '../../lib/debugLog';
import { apiClient, ApiError } from '@/lib/apiClient';
import SettingsLayout from './SettingsLayout';

interface SettingsModalProps {
  isOpen: boolean;
  onClose: () => void;
  userToken?: string;
  embedInPage?: boolean;
  backRoute?: string;
  hideHeader?: boolean;
}

type SettingsTab = 'notifications' | 'appearance' | 'privacy';

const TABS: { key: SettingsTab; label: string; icon: typeof Bell }[] = [
  { key: 'notifications', label: 'Notifications', icon: Bell },
  { key: 'appearance', label: 'Appearance', icon: Palette },
  { key: 'privacy', label: 'Privacy', icon: Shield },
];

const SIDEBAR_TEXT: Record<SettingsTab, { title: string; description: string }> = {
  notifications: {
    title: 'Notification Preferences',
    description: 'Control how and when you receive notifications about job matches and updates.',
  },
  appearance: {
    title: 'Appearance Settings',
    description: 'Customize how the application looks and feels.',
  },
  privacy: {
    title: 'Privacy & Data',
    description: 'Manage your profile visibility and data preferences.',
  },
};

const SettingsModal: React.FC<SettingsModalProps> = ({ isOpen, onClose, userToken, embedInPage, backRoute, hideHeader }) => {
  const { settings, updateSettings } = useSettings();
  const toast = useToast();
  const [activeTab, setActiveTab] = useState<SettingsTab>('notifications');
  const [isSaving, setIsSaving] = useState(false);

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

  const sidebar = SIDEBAR_TEXT[activeTab];

  return (
    <SettingsLayout
      isOpen={isOpen}
      onClose={onClose}
      title="Settings"
      embedInPage={embedInPage}
      backRoute={backRoute}
      hideHeader={hideHeader}
      tabs={TABS}
      activeTab={activeTab}
      onTabChange={(key) => setActiveTab(key as SettingsTab)}
      sidebarTitle={sidebar.title}
      sidebarDescription={sidebar.description}
    >
      <div className="max-w-2xl space-y-4">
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

        {activeTab === 'appearance' && (
          <div className="p-6 rounded-xl border border-border bg-card">
            <h3 className="text-sm font-semibold text-foreground mb-2">Theme</h3>
            <p className="text-sm text-muted-foreground mb-4">
              Choose how the application looks
            </p>
            <div className="grid grid-cols-3 gap-3">
              {['light', 'dark', 'system'].map((theme) => (
                <Button
                  key={theme}
                  variant="outline"
                  onClick={() => handleSettingChange('theme', theme)}
                  className={`p-4 rounded-lg border-2 text-sm font-medium h-auto ${
                    settings.theme === theme
                      ? 'border-primary bg-accent text-primary'
                      : 'border-border text-secondary-foreground hover:border-border bg-card'
                  }`}
                >
                  {theme.charAt(0).toUpperCase() + theme.slice(1)}
                </Button>
              ))}
            </div>
            <p className="text-xs text-muted-foreground mt-4">
              Dark theme coming soon
            </p>
          </div>
        )}

        {activeTab === 'privacy' && (
          <>
            <div className="p-6 rounded-xl border border-border bg-card">
              <h3 className="text-sm font-semibold text-foreground mb-2">Profile Visibility</h3>
              <p className="text-sm text-muted-foreground mb-4">
                Control who can see your profile
              </p>
              <Select
                value={settings.profileVisibility}
                onValueChange={(val) => handleSettingChange('profileVisibility', val)}
              >
                <SelectTrigger className="w-full px-4 py-3 border-2 border-border rounded-lg text-sm focus:border-primary focus:outline-none focus:ring-2 focus:ring-ring bg-card h-auto">
                  <SelectValue placeholder="Select visibility" />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="public">Public - Anyone can see</SelectItem>
                  <SelectItem value="recruiters_only">Recruiters Only</SelectItem>
                  <SelectItem value="private">Private - Only you</SelectItem>
                </SelectContent>
              </Select>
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

            <div className="p-6 rounded-xl border border-border bg-card">
              <h3 className="text-sm font-semibold text-foreground mb-2">Legal Information</h3>
              <p className="text-sm text-muted-foreground mb-4">
                Review how we process your data, analytics preferences, and voice interactions before enabling optional tracking.
              </p>
              <div className="flex flex-wrap gap-4 text-sm">
                <Link href="/privacy" className="font-medium text-primary hover:underline underline-offset-4">
                  Privacy Policy
                </Link>
                <Link href="/terms" className="font-medium text-primary hover:underline underline-offset-4">
                  Terms of Service
                </Link>
              </div>
            </div>

            <div className="p-6 rounded-xl border border-border bg-card">
              <h3 className="text-sm font-semibold text-foreground mb-2">Data Management</h3>
              <p className="text-sm text-muted-foreground mb-4">
                Download a copy of all your data including profile, conversations, and saved companies.
              </p>
              <Button
                variant="secondary"
                onClick={handleExportData}
                className="flex items-center gap-2 px-4 py-2.5 text-sm font-medium text-secondary-foreground bg-muted hover:bg-muted rounded-lg h-auto [&_svg]:size-auto"
              >
                <Download className="w-4 h-4" />
                Export My Data
              </Button>
            </div>

            <div className="p-6 rounded-xl border border-border bg-card">
              <p className="ui-heading-thin-caps text-foreground mb-3">Delete your account</p>
              <p className="ui-body-light text-muted-foreground">
                You are about to begin the process to delete your
                account.
              </p>

              <div className="mt-5">
                <p className="ui-body-light text-foreground mb-2">REMEMBER:</p>
                <p className="ui-body-light text-muted-foreground">
                  You will not able to access your Live Dress account.
                </p>
              </div>
            </div>

            <div className="p-6 rounded-xl border border-border bg-card">
              <p className="ui-heading-thin-caps text-foreground mb-3">Confirm the deletion your account</p>
              <p className="ui-body-light text-muted-foreground mb-5">
                Enter your login details to continue.
              </p>

              <div className="space-y-4">
                <div>
                  <p className="ui-label-uppercase-spaced text-muted-foreground mb-2">Region</p>
                  <Input
                    type="text"
                    placeholder="Enter region"
                    className="w-full px-4 py-3 border-2 border-border rounded-lg text-sm focus-visible:ring-2 focus-visible:ring-primary focus-visible:border-primary h-auto bg-card"
                  />
                </div>

                <div>
                  <p className="ui-label-uppercase-spaced text-muted-foreground mb-2">Postal code</p>
                  <Input
                    type="text"
                    placeholder="Enter postal code"
                    className="w-full px-4 py-3 border-2 border-border rounded-lg text-sm focus-visible:ring-2 focus-visible:ring-primary focus-visible:border-primary h-auto bg-card"
                  />
                </div>
              </div>
            </div>
          </>
        )}
      </div>

      {/* Save FAB */}
      <Button
        onClick={handleSave}
        disabled={isSaving}
        className="fixed bottom-8 right-8 w-14 h-14 bg-primary hover:bg-primary-hover text-white rounded-full shadow-lg flex items-center justify-center z-50 [&_svg]:size-auto"
        title="Save Settings"
      >
        {isSaving ? (
          <div className="w-5 h-5 border-2 border-white border-t-transparent rounded-full animate-spin" />
        ) : (
          <Check className="w-6 h-6" />
        )}
      </Button>
    </SettingsLayout>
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
  <div className="flex items-center justify-between p-6 rounded-xl border border-border bg-card">
    <div>
      <p className="text-sm font-semibold text-foreground">{title}</p>
      <p className="text-sm text-muted-foreground mt-0.5">{description}</p>
    </div>
    <Button
      variant="ghost"
      role="switch"
      aria-checked={checked}
      onClick={() => onChange(!checked)}
      className={`relative w-12 h-7 rounded-full transition-colors cursor-pointer p-0 ${
        checked ? 'bg-primary hover:bg-primary' : 'bg-muted hover:bg-muted'
      }`}
    >
      <span
        className={`absolute top-0.5 left-0.5 w-6 h-6 bg-card rounded-full shadow transition-transform ${
          checked ? 'translate-x-5' : 'translate-x-0'
        }`}
      />
    </Button>
  </div>
);

export default SettingsModal;
