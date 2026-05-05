// frontend/components/profile/ProfileTabBar.tsx
// Horizontal pill-tab navigation for ProfileModal with "Talk to Akira" CTA

import React from 'react';
import { type LucideIcon } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Spinner } from '../custom-ui/ios-spinner';

type TabKey = 'essential' | 'preferences' | 'resume' | 'persona' | 'private';

interface TabDef {
  key: TabKey;
  label: string;
  isPrivate?: boolean;
}

interface ProfileTabBarProps {
  visibleTabs: TabDef[];
  activeTab: TabKey;
  onTabChange: (tab: TabKey) => void;
  tabIcons: Record<TabKey, LucideIcon>;
  effectiveHighlightRequired: boolean;
  missingMatchSummary: string;
  isSaving: boolean;
  userToken?: string;
  onSave: () => void;
  onNext: () => void;
  isLastTab: boolean;
  nextDisabled: boolean;
  nextTitle?: string;
}

export default function ProfileTabBar({
  visibleTabs,
  activeTab,
  onTabChange,
  tabIcons,
  effectiveHighlightRequired,
  missingMatchSummary,
  isSaving,
  userToken,
  onSave,
  onNext,
  isLastTab,
  nextDisabled,
  nextTitle,
}: ProfileTabBarProps) {
  const handleTabKeyDown = (event: React.KeyboardEvent<HTMLButtonElement>, index: number) => {
    const lastIndex = visibleTabs.length - 1;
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
    const nextTab = visibleTabs[nextIndex];
    onTabChange(nextTab.key);
    window.requestAnimationFrame(() => {
      document.getElementById(`profile-tab-${nextTab.key}`)?.focus();
    });
  };

  return (
    <div className="shrink-0 border-b border-border bg-card">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between px-4 sm:px-6 py-1 sm:py-1 relative">
        <nav className="min-w-0 flex-1 overflow-x-auto scrollbar-none" role="tablist" aria-label="Profile sections">
          <div
            className="inline-flex items-stretch gap-0.5 p-1 rounded-[11px] min-w-min bg-border-light shadow-inset-subtle"
          >
            {visibleTabs.map((tab, index) => {
              const isActive = activeTab === tab.key;
              const TabIcon = tabIcons[tab.key];
              return (
                <Button
                  key={tab.key}
                  id={`profile-tab-${tab.key}`}
                  type="button"
                  variant="ghost"
                  role="tab"
                  aria-selected={isActive}
                  aria-controls={`profile-panel-${tab.key}`}
                  tabIndex={isActive ? 0 : -1}
                  onClick={() => {
                    onTabChange(tab.key);
                  }}
                  onKeyDown={(event) => handleTabKeyDown(event, index)}
                  className={`group shrink-0 cursor-pointer rounded-[10px] px-2.5 sm:px-3.5 py-2 text-[12px] sm:text-[13px] font-medium leading-tight h-auto inline-flex items-center gap-1.5 sm:gap-2 hover:bg-transparent [&_svg]:size-auto ${isActive
                      ? 'bg-card text-primary hover:text-primary shadow-sm ring-1 ring-border'
                      : tab.isPrivate
                        ? '!text-black hover:!text-primary hover:bg-card/70'
                        : '!text-black hover:!text-primary hover:bg-card/55'
                    } ${isActive ? 'scale-[1.01]' : 'active:scale-[0.99]'}`}
                >
                  <TabIcon
                    className={`w-3.5 h-3.5 shrink-0 ${isActive ? 'text-primary' : '!text-black group-hover:!text-primary'}`}
                    aria-hidden
                  />
                  <span className="whitespace-nowrap">{tab.label}</span>
                </Button>
              );
            })}
          </div>
        </nav>

        {/* Save / Next actions (replaces Talk to Akira CTA; Akira is global floating button) */}
        <div className="relative group shrink-0 sm:pl-1">
          <div className="flex items-center gap-2">
            <Button
              type="button"
              variant="outline"
              onClick={onSave}
              disabled={isSaving || !userToken}
              className="px-3 py-[8px] rounded-full cursor-pointer text-secondary-foreground font-bold text-[13px] hover:bg-card hover:shadow-md active:scale-95 uppercase tracking-wider flex items-center justify-center min-w-[112px] font-card h-auto"
            >
              {isSaving ? (
                <span className="inline-flex items-center gap-2">
                  <Spinner size="sm" className="text-primary" />
                  Saving
                </span>
              ) : (
                'Save'
              )}
            </Button>
            <Button
              type="button"
              onClick={onNext}
              disabled={nextDisabled}
              title={nextTitle}
              className="px-3 py-[8px] rounded-full font-bold cursor-pointer text-[13px] shadow-lg hover:opacity-90 hover:shadow-xl active:scale-95 uppercase tracking-wider flex items-center justify-center min-w-[112px] font-card bg-primary text-white h-auto"
            >
              {isSaving ? 'Saving...' : isLastTab ? 'Go to Matches' : 'Next'}
            </Button>
          </div>

          <div className={`absolute bottom-full right-0 mb-3 w-56 px-4 py-1 bg-card border border-border text-foreground rounded-2xl z-50 shadow-2xl transition-all duration-300 ${
            effectiveHighlightRequired
              ? 'opacity-100 visible translate-y-0'
              : 'opacity-0 invisible translate-y-2 group-hover:opacity-100 group-hover:visible group-hover:translate-y-0'
          }`}>
            <p className="text-[12px] font-bold mb-1 leading-tight font-card">Complete required fields</p>
            <p className="text-[11px] opacity-70 leading-relaxed font-card">
              {effectiveHighlightRequired
                ? `Fill in ${missingMatchSummary || 'your missing fields'} first, then click Next to continue.`
                : 'Use Save to persist changes, then click Next to continue.'}
            </p>
            {/* Arrow pointing down */}
            <div className="absolute -bottom-1.5 right-8 w-3 h-3 bg-card border-b border-r border-border rotate-45 rounded-sm" />
          </div>
        </div>
      </div>
    </div>
  );
}
