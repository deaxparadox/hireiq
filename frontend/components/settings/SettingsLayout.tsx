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
            <nav className="flex px-6 gap-8">
              {tabs.map((tab) => (
                <Button
                  key={tab.key}
                  variant="ghost"
                  className={`py-4 text-sm cursor-pointer font-medium border-b-2 rounded-none h-auto px-0 flex items-center gap-2 hover:bg-transparent [&_svg]:size-auto ${
                    activeTab === tab.key
                      ? 'border-primary text-primary'
                      : 'border-transparent text-muted-foreground hover:text-secondary-foreground'
                  }`}
                  onClick={() => onTabChange(tab.key)}
                >
                  {tab.icon && <tab.icon className="w-4 h-4" />}
                  {tab.label}
                </Button>
              ))}
            </nav>
          </div>
        </>
      )}

      <div className="flex-1 flex overflow-hidden">
        <div className="w-72 flex-shrink-0 p-8 border-r border-border bg-card">
          <h2 className="text-lg font-semibold text-foreground mb-2 font-serif">
            {sidebarTitle}
          </h2>
          <p className="text-sm text-secondary-foreground leading-relaxed">
            {sidebarDescription}
          </p>
          {sidebarExtra}
        </div>

        <div className="flex-1 overflow-y-auto p-8 bg-landing-bg">
          {children}
        </div>
      </div>
    </div>
  );
};

export default SettingsLayout;
