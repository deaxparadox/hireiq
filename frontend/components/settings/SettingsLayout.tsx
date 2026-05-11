'use client';

import React from 'react';
import { useRouter } from 'next/navigation';
import { X, ArrowLeft } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { getEmbeddableWrapperClass } from '@/lib/embeddableModal';

interface TabDef {
  key: string;
  label: string;
  icon?: React.ComponentType<{ className?: string }>;
}

interface SettingsLayoutProps {
  isOpen: boolean;
  onClose: () => void;
  title: string;
  embedInPage?: boolean;
  backRoute?: string;
  hideHeader?: boolean;
  tabs: TabDef[];
  activeTab: string;
  onTabChange: (key: string) => void;
  sidebarTitle: string;
  sidebarDescription: string;
  sidebarExtra?: React.ReactNode;
  children: React.ReactNode;
}

const SettingsLayout: React.FC<SettingsLayoutProps> = ({
  isOpen,
  onClose,
  title,
  embedInPage,
  backRoute,
  hideHeader,
  tabs,
  activeTab,
  onTabChange,
  sidebarTitle,
  sidebarDescription,
  sidebarExtra,
  children,
}) => {
  const router = useRouter();

  const handleBack = () => {
    if (backRoute) {
      router.push(backRoute);
    } else {
      onClose();
    }
  };

  const handleTabKeyDown = (event: React.KeyboardEvent<HTMLButtonElement>, index: number) => {
    const lastIndex = tabs.length - 1;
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
    const nextTab = tabs[nextIndex];
    onTabChange(nextTab.key);
    window.requestAnimationFrame(() => {
      document.getElementById(`settings-inner-tab-${nextTab.key}`)?.focus();
    });
  };

  if (!isOpen) return null;

  const wrapperClass = getEmbeddableWrapperClass({
    embedInPage,
    embedExtra: 'bg-card',
  });

  return (
    <div className={wrapperClass}>
      {!hideHeader && (
        <>
          <div className="px-6 py-4 border-b border-border bg-card">
            <div className="flex items-center gap-4">
              {embedInPage && (
                <Button
                  variant="ghost"
                  size="icon"
                  onClick={handleBack}
                  aria-label="Back"
                  className="h-auto w-auto p-2 hover:bg-muted rounded-lg cursor-pointer [&_svg]:size-auto"
                >
                  <ArrowLeft className="w-5 h-5 text-muted-foreground hover:text-secondary-foreground" />
                </Button>
              )}
              <h1 className="flex-1 text-2xl font-bold text-foreground font-serif">{title}</h1>
              {!embedInPage && (
                <Button
                  variant="ghost"
                  size="icon"
                  onClick={onClose}
                  aria-label="Close"
                  className="h-auto w-auto p-2 hover:bg-muted rounded-lg cursor-pointer [&_svg]:size-auto"
                >
                  <X className="w-6 h-6 text-muted-foreground hover:text-secondary-foreground" />
                </Button>
              )}
            </div>
          </div>

          <div className="border-b border-border bg-card">
            <nav className="flex px-6 gap-8" role="tablist" aria-label={`${title} sections`}>
              {tabs.map((tab, index) => (
                <Button
                  key={tab.key}
                  id={`settings-inner-tab-${tab.key}`}
                  variant="ghost"
                  type="button"
                  role="tab"
                  aria-selected={activeTab === tab.key}
                  aria-controls={`settings-inner-panel-${tab.key}`}
                  tabIndex={activeTab === tab.key ? 0 : -1}
                  className={`py-4 text-sm cursor-pointer font-medium border-b-2 rounded-none h-auto px-0 flex items-center gap-2 hover:bg-transparent [&_svg]:size-auto ${
                    activeTab === tab.key
                      ? 'border-primary text-primary'
                      : 'border-transparent text-muted-foreground hover:text-secondary-foreground'
                  }`}
                  onClick={() => onTabChange(tab.key)}
                  onKeyDown={(event) => handleTabKeyDown(event, index)}
                >
                  {tab.icon && <tab.icon className="w-4 h-4" aria-hidden />}
                  {tab.label}
                </Button>
              ))}
            </nav>
          </div>
        </>
      )}

      {/* Audit F4: layout was a fixed w-72 sidebar + flex-1 panel that
          forced horizontal scroll below ~768px. On <md screens the sidebar
          collapses into a short header above the panel; from md upward it
          returns to the desktop side-by-side layout. */}
      <div className="flex-1 flex flex-col md:flex-row overflow-hidden">
        <div className="w-full md:w-72 flex-shrink-0 px-6 py-4 md:p-8 border-b md:border-b-0 md:border-r border-border bg-card">
          <h2 className="text-lg font-semibold text-foreground mb-2 font-serif">
            {sidebarTitle}
          </h2>
          <p className="text-sm text-secondary-foreground leading-relaxed">
            {sidebarDescription}
          </p>
          {sidebarExtra}
        </div>

        <div
          id={`settings-inner-panel-${activeTab}`}
          className="flex-1 overflow-y-auto p-4 sm:p-6 md:p-8 bg-landing-bg"
          role="tabpanel"
          aria-labelledby={`settings-inner-tab-${activeTab}`}
        >
          {children}
        </div>
      </div>
    </div>
  );
};

export default SettingsLayout;
