// frontend/components/settings/LanguageSelector.tsx

"use client";

import React, { useState } from 'react';
import { Check, Globe, Search } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { useSettings } from '@/contexts/SettingsContext';
import SettingsLayout from './SettingsLayout';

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
  { code: 'en', name: 'English', nativeName: 'English', flag: '\u{1F1FA}\u{1F1F8}', region: 'americas' },
  { code: 'es', name: 'Spanish', nativeName: 'Espa\u00f1ol', flag: '\u{1F1EA}\u{1F1F8}', region: 'europe' },
  { code: 'fr', name: 'French', nativeName: 'Fran\u00e7ais', flag: '\u{1F1EB}\u{1F1F7}', region: 'europe' },
  { code: 'de', name: 'German', nativeName: 'Deutsch', flag: '\u{1F1E9}\u{1F1EA}', region: 'europe' },
  { code: 'pt', name: 'Portuguese', nativeName: 'Portugu\u00eas', flag: '\u{1F1F5}\u{1F1F9}', region: 'europe' },
  { code: 'it', name: 'Italian', nativeName: 'Italiano', flag: '\u{1F1EE}\u{1F1F9}', region: 'europe' },
  { code: 'nl', name: 'Dutch', nativeName: 'Nederlands', flag: '\u{1F1F3}\u{1F1F1}', region: 'europe' },
  { code: 'ja', name: 'Japanese', nativeName: '\u65E5\u672C\u8A9E', flag: '\u{1F1EF}\u{1F1F5}', region: 'asia' },
  { code: 'ko', name: 'Korean', nativeName: '\uD55C\uAD6D\uC5B4', flag: '\u{1F1F0}\u{1F1F7}', region: 'asia' },
  { code: 'zh', name: 'Chinese', nativeName: '\u4E2D\u6587', flag: '\u{1F1E8}\u{1F1F3}', region: 'asia' },
  { code: 'hi', name: 'Hindi', nativeName: '\u0939\u093F\u0928\u094D\u0926\u0940', flag: '\u{1F1EE}\u{1F1F3}', region: 'asia' },
  { code: 'ar', name: 'Arabic', nativeName: '\u0627\u0644\u0639\u0631\u0628\u064A\u0629', flag: '\u{1F1F8}\u{1F1E6}', region: 'other' },
];

type RegionFilter = 'all' | 'americas' | 'europe' | 'asia';

const TABS: { key: RegionFilter; label: string }[] = [
  { key: 'all', label: 'All' },
  { key: 'americas', label: 'Americas' },
  { key: 'europe', label: 'Europe' },
  { key: 'asia', label: 'Asia' },
];

const LanguageSelector: React.FC<LanguageSelectorProps> = ({ isOpen, onClose, embedInPage, backRoute, hideHeader }) => {
  const { settings, updateSettings } = useSettings();
  const [activeTab, setActiveTab] = useState<RegionFilter>('all');
  const [searchQuery, setSearchQuery] = useState('');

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

  const sidebarExtra = (
    <>
      {/* Search */}
      <div className="relative mb-6 mt-6">
        <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-muted-foreground" />
        <Input
          type="text"
          placeholder="Search languages..."
          aria-label="Search languages"
          value={searchQuery}
          onChange={(e) => setSearchQuery(e.target.value)}
          className="w-full pl-10 pr-4 py-2.5 border border-border rounded-lg text-sm focus-visible:ring-2 focus-visible:ring-primary focus-visible:border-primary h-auto"
        />
      </div>

      {/* Current Language */}
      {currentLanguage && (
        <div className="p-4 rounded-xl border border-primary-light bg-accent">
          <p className="text-xs text-primary font-medium mb-1">Current Language</p>
          <div className="flex items-center gap-3">
            <span className="text-2xl">{currentLanguage.flag}</span>
            <div>
              <p className="font-semibold text-foreground">{currentLanguage.name}</p>
              <p className="text-sm text-muted-foreground">{currentLanguage.nativeName}</p>
            </div>
          </div>
        </div>
      )}
    </>
  );

  return (
    <SettingsLayout
      isOpen={isOpen}
      onClose={onClose}
      title="Language"
      embedInPage={embedInPage}
      backRoute={backRoute}
      hideHeader={hideHeader}
      tabs={TABS}
      activeTab={activeTab}
      onTabChange={(key) => setActiveTab(key as RegionFilter)}
      sidebarTitle="Select Language"
      sidebarDescription="Choose your preferred language for the interface."
      sidebarExtra={sidebarExtra}
    >
      <div className="max-w-2xl">
        {filteredLanguages.length === 0 ? (
          <div className="flex flex-col items-center justify-center py-16 text-muted-foreground">
            <Globe className="w-16 h-16 mb-4 opacity-30" />
            <p className="font-medium text-lg">No languages found</p>
            <p className="text-sm">Try a different search term</p>
          </div>
        ) : (
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            {filteredLanguages.map((lang) => (
              <Button
                key={lang.code}
                variant="outline"
                onClick={() => handleSelectLanguage(lang.code)}
                className={`flex items-center gap-4 p-4 rounded-xl border h-auto text-left cursor-pointer justify-start [&_svg]:size-auto ${
                  settings.language === lang.code
                    ? 'border-primary bg-accent'
                    : 'border-border bg-card hover:border-border'
                }`}
              >
                <span className="text-2xl">{lang.flag}</span>
                <div className="flex-1">
                  <p className={`font-semibold ${settings.language === lang.code ? 'text-primary' : 'text-foreground'}`}>
                    {lang.name}
                  </p>
                  <p className="text-sm text-muted-foreground">{lang.nativeName}</p>
                </div>
                {settings.language === lang.code && (
                  <Check className="w-5 h-5 text-primary" />
                )}
              </Button>
            ))}
          </div>
        )}

        {/* Footer note */}
        <div className="mt-8 text-center">
          <p className="text-sm text-muted-foreground">
            More languages coming soon
          </p>
        </div>
      </div>
    </SettingsLayout>
  );
};

export default LanguageSelector;
