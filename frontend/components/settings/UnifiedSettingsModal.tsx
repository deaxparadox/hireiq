// frontend/components/settings/UnifiedSettingsModal.tsx
// Single tabbed modal for Settings, Help, Tasks, Language, Upgrade (client feedback: merge modals into one)

"use client";

import React, { useState, useEffect } from 'react';
import { useRouter } from 'next/navigation';
import { X, Settings, HelpCircle, Globe, Zap, ArrowLeft } from 'lucide-react';
import { Button } from '@/components/ui/button';
import SettingsModal from './SettingsModal';
import HelpModal from './HelpModal';
import LanguageSelector from './LanguageSelector';
import UpgradePlanModal from './UpgradePlanModal';
import { getEmbeddableWrapperClass } from '@/lib/embeddableModal';

export type SettingsTabKey = 'settings' | 'help' | 'language' | 'upgrade';

const TABS: { key: SettingsTabKey; label: string; icon: typeof Settings }[] = [
  { key: 'settings', label: 'Settings', icon: Settings },
  { key: 'help', label: 'Help', icon: HelpCircle },
  { key: 'language', label: 'Language', icon: Globe },
  { key: 'upgrade', label: 'Upgrade', icon: Zap },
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

  const handleTabKeyDown = (event: React.KeyboardEvent<HTMLButtonElement>, index: number) => {
    const lastIndex = TABS.length - 1;
    const nextIndex =
      event.key === 'ArrowRight' || event.key === 'ArrowDown'
        ? index === lastIndex ? 0 : index + 1
        : event.key === 'ArrowLeft' || event.key === 'ArrowUp'
          ? index === 0 ? lastIndex : index - 1
          : event.key === 'Home'
            ? 0
            : event.key === 'End'
              ? lastIndex
              : null;

    if (nextIndex === null) return;

    event.preventDefault();
    const nextTab = TABS[nextIndex];
    setActiveTab(nextTab.key);
    window.requestAnimationFrame(() => {
      document.getElementById(`settings-tab-${nextTab.key}`)?.focus();
    });
  };

  if (!isOpen) return null;

  const wrapperClass = getEmbeddableWrapperClass({
    embedInPage,
    embedExtra: 'overflow-hidden',
  });

  return (
    <div className={`${wrapperClass}${embedInPage ? ' bg-landing-bg' : ''}`}>
      {/* Standardized Section Header */}
      <header className="section-header border-b">
        <div className="section-header-icon" aria-hidden>
          {embedInPage ? (
            <Button
              variant="ghost"
              size="icon"
              onClick={handleBack}
              aria-label="Back"
              className="h-auto w-auto p-1 hover:bg-black/5 rounded-md [&_svg]:size-auto"
            >
              <ArrowLeft className="w-4 h-4 text-secondary-foreground" />
            </Button>
          ) : (
            <Settings className="w-5 h-5 text-secondary-foreground" />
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
          <Button variant="ghost" size="icon" onClick={onClose} aria-label="Close" className="section-header-close [&_svg]:size-auto">
            <X className="w-5 h-5" />
          </Button>
        )}
      </header>

      {/* Tabs Nav */}
      <nav className="flex px-6 gap-6 border-b border-border bg-card shrink-0" role="tablist" aria-label="Settings sections">
        {TABS.map((tab, index) => (
          <Button
            key={tab.key}
            id={`settings-tab-${tab.key}`}
            variant="ghost"
            type="button"
            role="tab"
            aria-selected={activeTab === tab.key}
            aria-controls={`settings-panel-${tab.key}`}
            tabIndex={activeTab === tab.key ? 0 : -1}
            className={`py-3 text-sm font-medium cursor-pointer border-b-2 rounded-none h-auto px-0 flex items-center gap-2 hover:bg-transparent [&_svg]:size-auto ${
              activeTab === tab.key
                ? 'border-primary text-primary'
                : 'border-transparent text-muted-foreground hover:text-secondary-foreground'
            }`}
            onClick={() => setActiveTab(tab.key)}
            onKeyDown={(event) => handleTabKeyDown(event, index)}
          >
            <tab.icon className="w-4 h-4" aria-hidden />
            {tab.label}
          </Button>
        ))}
      </nav>

      <div
        id={`settings-panel-${activeTab}`}
        className="flex-1 flex flex-col min-h-0 overflow-hidden"
        role="tabpanel"
        aria-labelledby={`settings-tab-${activeTab}`}
      >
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
