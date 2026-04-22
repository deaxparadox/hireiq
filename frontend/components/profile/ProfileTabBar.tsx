// frontend/components/profile/ProfileTabBar.tsx
// Horizontal pill-tab navigation for ProfileModal with "Talk to Akira" CTA

import React from 'react';
import { Mic, type LucideIcon } from 'lucide-react';
import { Button } from '@/components/ui/button';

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
  onTalkToAkira: () => void;
}

export default function ProfileTabBar({
  visibleTabs,
  activeTab,
  onTabChange,
  tabIcons,
  effectiveHighlightRequired,
  missingMatchSummary,
  onTalkToAkira,
}: ProfileTabBarProps) {
  return (
    <div className="shrink-0 border-b border-border bg-card">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between px-4 sm:px-6 py-1 sm:py-1 relative">
        <nav className="min-w-0 flex-1 overflow-x-auto scrollbar-none" role="tablist" aria-label="Profile sections">
          <div
            className="inline-flex items-stretch gap-0.5 p-1 rounded-[13px] min-w-min bg-border-light shadow-inset-subtle"
          >
            {visibleTabs.map((tab) => {
              const isActive = activeTab === tab.key;
              const TabIcon = tabIcons[tab.key];
              return (
                <Button
                  key={tab.key}
                  type="button"
                  variant="ghost"
                  role="tab"
                  aria-selected={isActive}
                  onClick={() => {
                    onTabChange(tab.key);
                  }}
                  className={`shrink-0 cursor-pointer rounded-[10px] px-2.5 sm:px-3.5 py-1.5 text-[11px] sm:text-[11px] font-medium leading-none h-auto inline-flex items-center gap-1.5 sm:gap-2 hover:bg-transparent hover:text-primary/85 [&_svg]:size-auto ${isActive
                      ? 'bg-card text-primary shadow-sm ring-1 ring-border hover:text-primary/85'
                      : tab.isPrivate
                        ? 'text-foreground hover:bg-card/70'
                        : 'text-muted-foreground hover:text-primary/85 hover:bg-card/55'
                    } ${isActive ? 'scale-[1.01]' : 'active:scale-[0.99]'}`}
                >
                  <TabIcon
                    className={`w-6 h-6 shrink-0 ${isActive ? 'text-primary' : tab.isPrivate ? 'text-secondary-foreground' : 'opacity-65'}`}
                    strokeWidth={1.5}
                    aria-hidden
                  />
                  <span className="whitespace-nowrap">{tab.label}</span>
                </Button>
              );
            })}
          </div>
        </nav>

        {/* Voice Interview Button with persistent incomplete cue */}
        <div className="relative group shrink-0 sm:pl-1">
          <Button
            type="button"
            onClick={onTalkToAkira}
            className="px-[18px] py-[9px] rounded-xl text-[13px] font-bold bg-primary text-white hover:bg-primary-hover shadow-sm inline-flex items-center justify-center gap-2 active:scale-95 cursor-pointer min-w-[168px] font-card h-auto [&_svg]:size-auto"
          >
            <Mic className="w-6 h-6" strokeWidth={1.5} />
            <span className="hidden sm:inline">Talk to Akira</span>
            <span className="sm:hidden text-[11px]">Talk to Akira</span>
          </Button>

          <div className={`absolute bottom-full right-0 mb-3 w-56 px-4 py-1 bg-card border border-border text-foreground rounded-2xl z-50 shadow-2xl transition-all duration-300 ${
            effectiveHighlightRequired
              ? 'opacity-100 visible translate-y-0'
              : 'opacity-0 invisible translate-y-2 group-hover:opacity-100 group-hover:visible group-hover:translate-y-0'
          }`}>
            <p className="text-[12px] font-bold mb-1 leading-tight font-card">Complete by talking</p>
            <p className="text-[11px] opacity-70 leading-relaxed font-card">
              {effectiveHighlightRequired
                ? `Ask Akira for ${missingMatchSummary || 'your missing fields'} first, then fill in the rest for better matches.`
                : 'You can also complete your profile by talking to Akira.'}
            </p>
            {/* Arrow pointing down */}
            <div className="absolute -bottom-1.5 right-8 w-3 h-3 bg-card border-b border-r border-border rotate-45 rounded-sm" />
          </div>
        </div>
      </div>
    </div>
  );
}

// frontend/components/profile/ProfileTabBar.tsx
// Horizontal pill-tab navigation for ProfileModal with "Talk to Akira" CTA

import React from 'react';
import { Mic, type LucideIcon } from 'lucide-react';
import { Button } from '@/components/ui/button';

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
  onTalkToAkira: () => void;
}

export default function ProfileTabBar({
  visibleTabs,
  activeTab,
  onTabChange,
  tabIcons,
  effectiveHighlightRequired,
  missingMatchSummary,
  onTalkToAkira,
}: ProfileTabBarProps) {
  return (
    <div className="shrink-0 border-b border-border bg-card">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between px-4 sm:px-6 py-1 sm:py-1 relative">
        <nav className="min-w-0 flex-1 overflow-x-auto scrollbar-none" role="tablist" aria-label="Profile sections">
          <div
            className="inline-flex items-stretch gap-0.5 p-1 rounded-[13px] min-w-min bg-border-light shadow-inset-subtle"
          >
            {visibleTabs.map((tab) => {
              const isActive = activeTab === tab.key;
              const TabIcon = tabIcons[tab.key];
              return (
                <Button
                  key={tab.key}
                  type="button"
                  variant="ghost"
                  role="tab"
                  aria-selected={isActive}
                  onClick={() => {
                    onTabChange(tab.key);
                  }}
                  className={`shrink-0 cursor-pointer rounded-[10px] px-2.5 sm:px-3.5 py-2 text-[12px] sm:text-[13px] font-medium leading-tight h-auto inline-flex items-center gap-1.5 sm:gap-2 hover:bg-transparent [&_svg]:size-auto ${isActive
                      ? 'bg-card text-foreground shadow-sm ring-1 ring-border'
                      : tab.isPrivate
                        ? 'text-foreground hover:bg-card/70'
                        : 'text-muted-foreground hover:text-secondary-foreground hover:bg-card/55'
                    } ${isActive ? 'scale-[1.01]' : 'active:scale-[0.99]'}`}
                >
                  <TabIcon
                    className={`w-3.5 h-3.5 shrink-0 ${isActive ? 'text-primary' : tab.isPrivate ? 'text-secondary-foreground' : 'opacity-65'}`}
                    aria-hidden
                  />
                  <span className="whitespace-nowrap">{tab.label}</span>
                </Button>
              );
            })}
          </div>
        </nav>

        {/* Voice Interview Button with persistent incomplete cue */}
        <div className="relative group shrink-0 sm:pl-1">
          <Button
            type="button"
            onClick={onTalkToAkira}
            className="px-[18px] py-[9px] rounded-xl text-[13px] font-bold bg-primary text-white hover:bg-primary-hover shadow-sm inline-flex items-center justify-center gap-2 active:scale-95 cursor-pointer min-w-[168px] font-card h-auto [&_svg]:size-auto"
          >
            <Mic className="w-4 h-4" />
            <span className="hidden sm:inline">Talk to Akira</span>
            <span className="sm:hidden text-[11px]">Talk to Akira</span>
          </Button>

          <div className={`absolute bottom-full right-0 mb-3 w-56 px-4 py-1 bg-card border border-border text-foreground rounded-2xl z-50 shadow-2xl transition-all duration-300 ${
            effectiveHighlightRequired
              ? 'opacity-100 visible translate-y-0'
              : 'opacity-0 invisible translate-y-2 group-hover:opacity-100 group-hover:visible group-hover:translate-y-0'
          }`}>
            <p className="text-[12px] font-bold mb-1 leading-tight font-card">Complete by talking</p>
            <p className="text-[11px] opacity-70 leading-relaxed font-card">
              {effectiveHighlightRequired
                ? `Ask Akira for ${missingMatchSummary || 'your missing fields'} first, then fill in the rest for better matches.`
                : 'You can also complete your profile by talking to Akira.'}
            </p>
            {/* Arrow pointing down */}
            <div className="absolute -bottom-1.5 right-8 w-3 h-3 bg-card border-b border-r border-border rotate-45 rounded-sm" />
          </div>
        </div>
      </div>
    </div>
  );
}
