'use client';

import React from 'react';
import { useRouter } from 'next/navigation';
import { X, ArrowLeft } from 'lucide-react';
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
                  className="p-2 hover:bg-gray-100 rounded-lg transition-colors cursor-pointer"
                >
                  <ArrowLeft className="w-5 h-5 text-gray-400 hover:text-gray-600" />
                </button>
              )}
              <h1 className="flex-1 text-2xl font-bold text-gray-900" style={{ fontFamily: 'var(--font-family-serif)' }}>{title}</h1>
              {!embedInPage && (
                <button
                  onClick={onClose}
                  aria-label="Close"
                  className="p-2 hover:bg-gray-100 rounded-lg transition-colors cursor-pointer"
                >
                  <X className="w-6 h-6 text-gray-400 hover:text-gray-600" />
                </button>
              )}
            </div>
          </div>

          <div className="border-b border-gray-200 bg-white">
            <nav className="flex px-6 gap-8">
              {tabs.map((tab) => (
                <button
                  key={tab.key}
                  className={`py-4 text-sm cursor-pointer font-medium border-b-2 transition-colors flex items-center gap-2 ${
                    activeTab === tab.key
                      ? 'border-[var(--color-accent)] text-[var(--color-accent)]'
                      : 'border-transparent text-gray-500 hover:text-gray-700'
                  }`}
                  onClick={() => onTabChange(tab.key)}
                >
                  {tab.icon && <tab.icon className="w-4 h-4" />}
                  {tab.label}
                </button>
              ))}
            </nav>
          </div>
        </>
      )}

      <div className="flex-1 flex overflow-hidden">
        <div className="w-72 flex-shrink-0 p-8 border-r border-[var(--color-border)]" style={{ backgroundColor: 'var(--color-card)' }}>
          <h2 className="text-lg font-semibold text-[var(--color-text-primary)] mb-2" style={{ fontFamily: 'var(--font-family-serif)' }}>
            {sidebarTitle}
          </h2>
          <p className="text-sm text-[var(--color-text-secondary)] leading-relaxed">
            {sidebarDescription}
          </p>
          {sidebarExtra}
        </div>

        <div className="flex-1 overflow-y-auto p-8" style={{ backgroundColor: 'var(--landing-bg)' }}>
          {children}
        </div>
      </div>
    </div>
  );
};

export default SettingsLayout;
