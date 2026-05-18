// frontend/components/settings/SettingsModal.tsx

"use client";

import React, { useEffect, useRef, useState } from 'react';
import Link from 'next/link';
import { Bell, Palette, Shield, Download, Check, Copy } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { useSettings } from '@/contexts/SettingsContext';
import { useToast } from '../ui/Toast';
import { debugError } from '../../lib/debugLog';
import { apiClient, ApiError, isApiAbortError } from '@/lib/apiClient';
import SettingsLayout from './SettingsLayout';
import InlineErrorState from '../custom-ui/InlineErrorState';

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
  const [isExporting, setIsExporting] = useState(false);
  const [exportError, setExportError] = useState<string | null>(null);
  const exportControllerRef = useRef<AbortController | null>(null);

  // Digest state
  const [digestEnabled, setDigestEnabled] = useState(settings.weeklyDigest);
  const [digestFrequency, setDigestFrequency] = useState<'daily' | 'weekly' | 'monthly'>('weekly');
  const [digestApiLoading, setDigestApiLoading] = useState(false);
  const digestControllerRef = useRef<AbortController | null>(null);

  // Referral state
  const [referralStats, setReferralStats] = useState<{ referral_code: string; click_count: number; conversions: number } | null>(null);
  const [referralCopied, setReferralCopied] = useState(false);
  const referralControllerRef = useRef<AbortController | null>(null);

  // Employer discovery opt-out (DB-backed, default false = in pool)
  const [employerDiscoveryOptOut, setEmployerDiscoveryOptOut] = useState(false);
  const [employerDiscoveryLoading, setEmployerDiscoveryLoading] = useState(false);
  const employerDiscoveryControllerRef = useRef<AbortController | null>(null);

  useEffect(() => {
    return () => {
      exportControllerRef.current?.abort();
      digestControllerRef.current?.abort();
      referralControllerRef.current?.abort();
      employerDiscoveryControllerRef.current?.abort();
    };
  }, []);

  // Load digest preferences + referral stats when modal opens
  useEffect(() => {
    if (!isOpen) return;

    const dc = new AbortController();
    digestControllerRef.current = dc;
    // Backend wraps prefs in { preferences: { frequency, enabled, ... } }
    apiClient('/digest/preferences', { signal: dc.signal })
      .then((d: unknown) => {
        const prefs = (d as { preferences?: { enabled?: boolean; frequency?: string } }).preferences ?? {};
        const enabled = prefs.enabled ?? settings.weeklyDigest;
        const freq = (prefs.frequency as 'daily' | 'weekly' | 'monthly') ?? 'weekly';
        setDigestEnabled(enabled);
        setDigestFrequency(freq);
        updateSettings({ weeklyDigest: enabled });
      })
      .catch((err) => { if (!isApiAbortError(err)) debugError('Digest prefs load failed:', err); });

    const rc = new AbortController();
    referralControllerRef.current = rc;
    // Backend returns { code, total_clicks, conversions } — remap to our UI shape
    apiClient('/referral/stats', { signal: rc.signal })
      .then((d: unknown) => {
        const data = d as { code: string | null; total_clicks: number; conversions: number };
        if (data.code) {
          setReferralStats({ referral_code: data.code, click_count: data.total_clicks, conversions: data.conversions });
        }
      })
      .catch((err) => { if (!isApiAbortError(err)) debugError('Referral stats load failed:', err); });

    const ec = new AbortController();
    employerDiscoveryControllerRef.current = ec;
    apiClient('/user/profile', { signal: ec.signal })
      .then((d: unknown) => {
        const profile = (d as { profile?: { employer_discovery_opt_out?: boolean } }).profile ?? {};
        setEmployerDiscoveryOptOut(profile.employer_discovery_opt_out ?? false);
      })
      .catch((err) => { if (!isApiAbortError(err)) debugError('Employer discovery prefs load failed:', err); });

    return () => { dc.abort(); rc.abort(); ec.abort(); };
  }, [isOpen]);

  const handleSettingChange = (key: string, value: boolean | string) => {
    updateSettings({ [key]: value });
  };

  const handleEmployerDiscoveryToggle = async (value: boolean) => {
    setEmployerDiscoveryOptOut(value);
    setEmployerDiscoveryLoading(true);
    try {
      employerDiscoveryControllerRef.current?.abort();
      const controller = new AbortController();
      employerDiscoveryControllerRef.current = controller;
      await apiClient('/user/employer-discovery-opt-out', {
        method: 'PATCH',
        signal: controller.signal,
        body: JSON.stringify({ opt_out: value }),
      });
    } catch (err) {
      if (!isApiAbortError(err)) {
        debugError('Employer discovery toggle failed:', err);
        setEmployerDiscoveryOptOut(!value); // revert on error
      }
    } finally {
      setEmployerDiscoveryLoading(false);
    }
  };

  const handleDigestToggle = async (value: boolean) => {
    handleSettingChange('weeklyDigest', value);
    setDigestEnabled(value);
    setDigestApiLoading(true);
    try {
      digestControllerRef.current?.abort();
      const controller = new AbortController();
      digestControllerRef.current = controller;
      await apiClient('/digest/preferences', {
        method: 'PATCH',
        signal: controller.signal,
        body: JSON.stringify({ enabled: value, frequency: digestFrequency }),
      });
    } catch (err) {
      if (!isApiAbortError(err)) debugError('Digest toggle failed:', err);
    } finally {
      setDigestApiLoading(false);
    }
  };

  const handleDigestFrequency = async (freq: 'daily' | 'weekly' | 'monthly') => {
    setDigestFrequency(freq);
    try {
      await apiClient('/digest/preferences', {
        method: 'PATCH',
        body: JSON.stringify({ enabled: digestEnabled, frequency: freq }),
      });
    } catch (err) {
      if (!isApiAbortError(err)) debugError('Digest frequency update failed:', err);
    }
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
      exportControllerRef.current?.abort();
      const controller = new AbortController();
      exportControllerRef.current = controller;
      setIsExporting(true);
      setExportError(null);
      const data = await apiClient('/user/data-summary', {
        signal: controller.signal,
      });
      const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = 'my-data-export.json';
      a.click();
      URL.revokeObjectURL(url);
    } catch (error) {
      if (isApiAbortError(error)) return;
      debugError('Export error:', error);
      const message = error instanceof ApiError ? error.message : 'Please try again.';
      setExportError(message);
      toast.error('Export failed', message);
    } finally {
      exportControllerRef.current = null;
      setIsExporting(false);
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
            {/* Job Digest — toggle + frequency picker wired to /digest/preferences */}
            <div className="p-6 rounded-xl border border-border bg-card space-y-4">
              <div className="flex items-center justify-between">
                <div>
                  <p className="text-sm font-semibold text-foreground">Job Digest</p>
                  <p className="text-sm text-muted-foreground mt-0.5">Receive a summary of your job search activity</p>
                </div>
                <Button
                  variant="ghost"
                  role="switch"
                  aria-checked={digestEnabled}
                  onClick={() => handleDigestToggle(!digestEnabled)}
                  disabled={digestApiLoading}
                  className={`relative w-12 h-7 rounded-full transition-colors cursor-pointer p-0 ${
                    digestEnabled ? 'bg-primary hover:bg-primary' : 'bg-muted hover:bg-muted'
                  }`}
                >
                  <span
                    className={`absolute top-0.5 left-0.5 w-6 h-6 bg-card rounded-full shadow transition-transform ${
                      digestEnabled ? 'translate-x-5' : 'translate-x-0'
                    }`}
                  />
                </Button>
              </div>
              {digestEnabled && (
                <div className="flex items-center gap-3">
                  <span className="text-sm text-muted-foreground">Frequency</span>
                  <div className="flex gap-2">
                    {(['daily', 'weekly', 'monthly'] as const).map((freq) => (
                      <Button
                        key={freq}
                        variant="outline"
                        size="sm"
                        onClick={() => handleDigestFrequency(freq)}
                        className={`h-auto px-3 py-1.5 text-xs rounded-full [&_svg]:size-auto ${
                          digestFrequency === freq
                            ? 'border-primary bg-accent text-primary'
                            : 'border-border text-secondary-foreground bg-card'
                        }`}
                      >
                        {freq.charAt(0).toUpperCase() + freq.slice(1)}
                      </Button>
                    ))}
                  </div>
                </div>
              )}
            </div>

            {/* Referral Program */}
            {referralStats && (
              <div className="p-6 rounded-xl border border-border bg-card space-y-4">
                <div>
                  <h3 className="text-sm font-semibold text-foreground">Referral Program</h3>
                  <p className="text-sm text-muted-foreground mt-0.5">Share your link to earn rewards for each signup</p>
                </div>
                <div className="flex items-center gap-2">
                  <code className="flex-1 px-3 py-2 rounded-lg bg-muted text-sm font-mono text-foreground border border-border truncate">
                    {referralStats.referral_code}
                  </code>
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={async () => {
                      await navigator.clipboard.writeText(referralStats.referral_code);
                      setReferralCopied(true);
                      setTimeout(() => setReferralCopied(false), 2000);
                    }}
                    className="h-auto px-3 py-2 text-xs text-secondary-foreground hover:bg-muted [&_svg]:size-auto"
                    title="Copy referral code"
                  >
                    {referralCopied ? <Check className="w-4 h-4 text-green-500" /> : <Copy className="w-4 h-4" />}
                  </Button>
                </div>
                <div className="grid grid-cols-2 gap-3">
                  <div className="rounded-lg border border-border bg-background p-3 text-center">
                    <p className="text-xl font-semibold text-foreground">{referralStats.click_count}</p>
                    <p className="text-xs text-muted-foreground mt-0.5">Clicks</p>
                  </div>
                  <div className="rounded-lg border border-border bg-background p-3 text-center">
                    <p className="text-xl font-semibold text-foreground">{referralStats.conversions}</p>
                    <p className="text-xs text-muted-foreground mt-0.5">Conversions</p>
                  </div>
                </div>
              </div>
            )}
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
                  aria-pressed={settings.theme === theme}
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

            <SettingToggle
              title="Employer Discovery"
              description="Your anonymised profile (no name, email, or company names) may be matched against employer roles. Employers must request an introduction — you always choose whether to connect."
              checked={!employerDiscoveryOptOut}
              onChange={(value) => handleEmployerDiscoveryToggle(!value)}
              disabled={employerDiscoveryLoading}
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
              {exportError && (
                <InlineErrorState
                  id="settings-export-error"
                  title="Could not export your data"
                  message={exportError}
                  onRetry={handleExportData}
                  retryLabel="Retry export"
                  className="mb-4 px-4 py-6"
                />
              )}
              <Button
                variant="secondary"
                onClick={handleExportData}
                disabled={isExporting}
                aria-describedby={exportError ? 'settings-export-error' : undefined}
                className="flex items-center gap-2 px-4 py-2.5 text-sm font-medium text-secondary-foreground bg-muted hover:bg-muted rounded-lg h-auto [&_svg]:size-auto"
              >
                {isExporting ? (
                  <div className="h-4 w-4 rounded-full border-2 border-muted-foreground border-t-transparent animate-spin" />
                ) : (
                  <Download className="w-4 h-4" />
                )}
                {isExporting ? 'Exporting...' : 'Export My Data'}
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
        aria-label="Save settings"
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
  disabled?: boolean;
}

const SettingToggle: React.FC<SettingToggleProps> = ({ title, description, checked, onChange, disabled }) => {
  const id = `setting-toggle-${title.toLowerCase().replace(/[^a-z0-9]+/g, '-')}`;

  return (
  <div className="flex items-center justify-between p-6 rounded-xl border border-border bg-card">
    <div>
      <p id={`${id}-label`} className="text-sm font-semibold text-foreground">{title}</p>
      <p id={`${id}-description`} className="text-sm text-muted-foreground mt-0.5">{description}</p>
    </div>
    <Button
      variant="ghost"
      role="switch"
      aria-checked={checked}
      aria-labelledby={`${id}-label`}
      aria-describedby={`${id}-description`}
      onClick={() => !disabled && onChange(!checked)}
      disabled={disabled}
      className={`relative w-12 h-7 rounded-full transition-colors p-0 ${
        disabled ? 'opacity-50 cursor-not-allowed' : 'cursor-pointer'
      } ${checked ? 'bg-primary hover:bg-primary' : 'bg-muted hover:bg-muted'}`}
    >
      <span
        className={`absolute top-0.5 left-0.5 w-6 h-6 bg-card rounded-full shadow transition-transform ${
          checked ? 'translate-x-5' : 'translate-x-0'
        }`}
      />
    </Button>
  </div>
  );
};

export default SettingsModal;
