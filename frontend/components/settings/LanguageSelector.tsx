// frontend/components/settings/LanguageSelector.tsx
// Full-screen language selector modal matching ProfileModal structure

"use client";

import React, { useState } from 'react';
import { useRouter } from 'next/navigation';
import { X, Check, Globe, Search, ArrowLeft } from 'lucide-react';
import { useSettings } from '@/contexts/SettingsContext';
import { getEmbeddableWrapperClass } from '@/lib/embeddableModal';

interface LanguageSelectorProps {
  isOpen: boolean;
  onClose: () => void;
  anchorPosition?: { x: number; y: number };
  embedInPage?: boolean;
  backRoute?: string;
  /** When true, used inside UnifiedSettingsModal; only render content (no header). */
  hideHeader?: boolean;
}

interface Language {
  code: string;
  name: string;
  nativeName: string;
  flag: string;
  region: 'americas' | 'europe' | 'asia' | 'other';
}

const LANGUAGES: Language[] = [
  { code: 'en', name: 'English', nativeName: 'English', flag: '🇺🇸', region: 'americas' },
  { code: 'es', name: 'Spanish', nativeName: 'Español', flag: '🇪🇸', region: 'europe' },
  { code: 'fr', name: 'French', nativeName: 'Français', flag: '🇫🇷', region: 'europe' },
  { code: 'de', name: 'German', nativeName: 'Deutsch', flag: '🇩🇪', region: 'europe' },
  { code: 'pt', name: 'Portuguese', nativeName: 'Português', flag: '🇵🇹', region: 'europe' },
  { code: 'it', name: 'Italian', nativeName: 'Italiano', flag: '🇮🇹', region: 'europe' },
  { code: 'nl', name: 'Dutch', nativeName: 'Nederlands', flag: '🇳🇱', region: 'europe' },
  { code: 'ja', name: 'Japanese', nativeName: '日本語', flag: '🇯🇵', region: 'asia' },
  { code: 'ko', name: 'Korean', nativeName: '한국어', flag: '🇰🇷', region: 'asia' },
  { code: 'zh', name: 'Chinese', nativeName: '中文', flag: '🇨🇳', region: 'asia' },
  { code: 'hi', name: 'Hindi', nativeName: 'हिन्दी', flag: '🇮🇳', region: 'asia' },
  { code: 'ar', name: 'Arabic', nativeName: 'العربية', flag: '🇸🇦', region: 'other' },
];

type RegionFilter = 'all' | 'americas' | 'europe' | 'asia';

const TABS: { key: RegionFilter; label: string }[] = [
  { key: 'all', label: 'All' },
  { key: 'americas', label: 'Americas' },
  { key: 'europe', label: 'Europe' },
  { key: 'asia', label: 'Asia' },
];

const LanguageSelector: React.FC<LanguageSelectorProps> = ({ isOpen, onClose, embedInPage, backRoute, hideHeader }) => {
  const router = useRouter();
  const { settings, updateSettings } = useSettings();
  const [activeTab, setActiveTab] = useState<RegionFilter>('all');
  const [searchQuery, setSearchQuery] = useState('');

  const handleBack = () => {
    if (backRoute) {
      router.push(backRoute);
    } else {
      onClose();
    }
  };

  const handleSelectLanguage = (code: string) => {
    updateSettings({ language: code });
    onClose();
  };

  const filteredLanguages = LANGUAGES.filter((lang) => {
    const matchesRegion = activeTab === 'all' || lang.region === activeTab;
    const matchesSearch = searchQuery === '' ||
      lang.name.toLowerCase().includes(searchQuery.toLowerCase()) ||
      lang.nativeName.toLowerCase().includes(searchQuery.toLowerCase());
    return matchesRegion && matchesSearch;
  });

  const currentLanguage = LANGUAGES.find(l => l.code === settings.language);

  if (!isOpen) return null;

  const wrapperClass = getEmbeddableWrapperClass({
    embedInPage,
    embedExtra: 'bg-[var(--color-card)]',
  });

  return (
    <div className={wrapperClass}>
      {!hideHeader && (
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
            <h1 className="flex-1 text-2xl font-bold text-gray-900" style={{ fontFamily: 'var(--font-family-serif)' }}>Language</h1>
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
      )}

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
              {tab.label}
            </button>
          ))}
        </nav>
      </div>

      {/* Main Content */}
      <div className="flex-1 flex overflow-hidden">
        {/* Left Sidebar */}
        <div className="w-72 flex-shrink-0 p-8 border-r border-[var(--color-border)]" style={{ backgroundColor: 'var(--color-card)' }}>
          <h2 className="text-lg font-semibold text-[var(--color-text-primary)] mb-2" style={{ fontFamily: 'var(--font-family-serif)' }}>
            Select Language
          </h2>
          <p className="text-sm text-gray-500 leading-relaxed mb-6">
            Choose your preferred language for the interface.
          </p>

          {/* Search */}
          <div className="relative mb-6">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-gray-400" />
            <input
              type="text"
              placeholder="Search languages..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              className="w-full pl-10 pr-4 py-2.5 border border-gray-200 rounded-lg text-sm focus:ring-2 focus:ring-[var(--color-accent)] focus:border-[var(--color-accent)]"
            />
          </div>

          {/* Current Language */}
          {currentLanguage && (
            <div className="p-4 rounded-xl border border-[var(--color-accent-light)] bg-[var(--color-accent-subtle)]">
              <p className="text-xs text-[var(--color-accent)] font-medium mb-1">Current Language</p>
              <div className="flex items-center gap-3">
                <span className="text-2xl">{currentLanguage.flag}</span>
                <div>
                  <p className="font-semibold text-gray-900">{currentLanguage.name}</p>
                  <p className="text-sm text-gray-500">{currentLanguage.nativeName}</p>
                </div>
              </div>
            </div>
          )}
        </div>

        {/* Right Content Area */}
        <div className="flex-1 overflow-y-auto p-8" style={{ backgroundColor: 'var(--landing-bg)' }}>
          <div className="max-w-2xl">
            {filteredLanguages.length === 0 ? (
              <div className="flex flex-col items-center justify-center py-16 text-gray-500">
                <Globe className="w-16 h-16 mb-4 opacity-30" />
                <p className="font-medium text-lg">No languages found</p>
                <p className="text-sm">Try a different search term</p>
              </div>
            ) : (
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                {filteredLanguages.map((lang) => (
                  <button
                    key={lang.code}
                    onClick={() => handleSelectLanguage(lang.code)}
                    className={`flex items-center gap-4 p-4 rounded-xl border transition-all text-left cursor-pointer ${
                      settings.language === lang.code
                        ? 'border-[var(--color-accent)] bg-[var(--color-accent-subtle)]'
                        : 'border-gray-200 bg-white hover:border-gray-300'
                    }`}
                  >
                    <span className="text-2xl">{lang.flag}</span>
                    <div className="flex-1">
                      <p className={`font-semibold ${settings.language === lang.code ? 'text-[var(--color-accent)]' : 'text-gray-900'}`}>
                        {lang.name}
                      </p>
                      <p className="text-sm text-gray-500">{lang.nativeName}</p>
                    </div>
                    {settings.language === lang.code && (
                      <Check className="w-5 h-5 text-[var(--color-accent)]" />
                    )}
                  </button>
                ))}
              </div>
            )}

            {/* Footer note */}
            <div className="mt-8 text-center">
              <p className="text-sm text-gray-400">
                More languages coming soon
              </p>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};

export default LanguageSelector;
