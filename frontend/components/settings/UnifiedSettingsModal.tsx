// frontend/components/settings/UnifiedSettingsModal.tsx
// Single tabbed modal for Settings, Help, Tasks, Language, Upgrade (client feedback: merge modals into one)

"use client";

import React, { useState, useEffect } from 'react';
import { useRouter } from 'next/navigation';
import { X, Settings, HelpCircle, ListTodo, Globe, Sparkles, ArrowLeft } from 'lucide-react';
import SettingsModal from './SettingsModal';
import HelpModal from './HelpModal';
import TasksModal from './TasksModal';
import LanguageSelector from './LanguageSelector';
import UpgradePlanModal from './UpgradePlanModal';

export type SettingsTabKey = 'settings' | 'help' | 'tasks' | 'language' | 'upgrade';

const TABS: { key: SettingsTabKey; label: string; icon: typeof Settings }[] = [
  { key: 'settings', label: 'Settings', icon: Settings },
  { key: 'help', label: 'Help', icon: HelpCircle },
  { key: 'tasks', label: 'Tasks', icon: ListTodo },
  { key: 'language', label: 'Language', icon: Globe },
  { key: 'upgrade', label: 'Upgrade', icon: Sparkles },
];

interface UnifiedSettingsModalProps {
  isOpen: boolean;
  onClose: () => void;
  initialTab?: SettingsTabKey;
  userToken?: string;
  embedInPage?: boolean;
  backRoute?: string;
}

const UnifiedSettingsModal: React.FC<UnifiedSettingsModalProps> = ({
  isOpen,
  onClose,
  initialTab = 'settings',
  userToken,
  embedInPage = true,
  backRoute = '/app/chat',
}) => {
  const router = useRouter();
  const [activeTab, setActiveTab] = useState<SettingsTabKey>(initialTab);

  useEffect(() => {
    if (isOpen && initialTab) {
      setActiveTab(initialTab);
    }
  }, [isOpen, initialTab]);

  const handleBack = () => {
    if (backRoute) {
      router.push(backRoute);
    } else {
      onClose();
    }
  };

  if (!isOpen) return null;

  const wrapperClass = embedInPage
    ? 'flex-1 flex flex-col min-h-0 overflow-hidden'
    : 'fixed inset-0 bg-white z-[100] flex flex-col animate-modalFadeIn';

  const pageBg = embedInPage ? { backgroundColor: 'var(--landing-bg)' } : undefined;

  return (
    <div className={wrapperClass} style={pageBg}>
      {/* Standardized Section Header */}
      <header className="section-header border-b">
        <div className="section-header-icon" aria-hidden>
          {embedInPage ? (
            <button
              onClick={handleBack}
              aria-label="Back"
              className="p-1 hover:bg-black/5 rounded-md transition-colors"
            >
              <ArrowLeft className="w-4 h-4 text-[var(--color-text-secondary)]" />
            </button>
          ) : (
            <Settings className="w-5 h-5 text-[var(--color-text-secondary)]" />
          )}
        </div>
        <div className="section-header-text">
          <h1 className="section-header-title">
            {TABS.find(t => t.key === activeTab)?.label ?? 'Settings'}
          </h1>
          <p className="section-header-subtitle">
            Manage your account and preferences
          </p>
        </div>
        {!embedInPage && (
          <button onClick={onClose} aria-label="Close" className="section-header-close">
            <X className="w-5 h-5" />
          </button>
        )}
      </header>

      {/* Tabs Nav */}
      <nav className="flex px-6 gap-6 border-b border-[var(--color-border)] shrink-0" style={{ backgroundColor: 'var(--color-card)' }} aria-label="Settings sections">
        {TABS.map((tab) => (
          <button
            key={tab.key}
            type="button"
            className={`py-3 text-sm font-medium cursor-pointer border-b-2 transition-colors flex items-center gap-2 ${
              activeTab === tab.key
                ? 'border-[var(--color-accent)] text-[var(--color-accent)]'
                : 'border-transparent text-[var(--color-text-muted)] hover:text-[var(--color-text-secondary)]'
            }`}
            onClick={() => setActiveTab(tab.key)}
          >
            <tab.icon className="w-4 h-4" />
            {tab.label}
          </button>
        ))}
      </nav>

      <div className="flex-1 flex flex-col min-h-0 overflow-hidden">
        {activeTab === 'settings' && (
          <SettingsModal
            isOpen
            onClose={onClose}
            userToken={userToken}
            embedInPage
            backRoute={backRoute}
            hideHeader
          />
        )}
        {activeTab === 'help' && (
          <HelpModal isOpen embedInPage backRoute={backRoute} onClose={onClose} hideHeader />
        )}
        {activeTab === 'tasks' && (
          <TasksModal isOpen embedInPage backRoute={backRoute} onClose={onClose} hideHeader />
        )}
        {activeTab === 'language' && (
          <LanguageSelector isOpen embedInPage backRoute={backRoute} onClose={onClose} hideHeader />
        )}
        {activeTab === 'upgrade' && (
          <UpgradePlanModal isOpen onClose={onClose} hideHeader embedInPage />
        )}
      </div>
    </div>
  );
};

export default UnifiedSettingsModal;
