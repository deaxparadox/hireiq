// frontend/components/settings/HelpModal.tsx
// Full-screen help center modal matching ProfileModal structure

"use client";

import React, { useState } from 'react';
import { getEmbeddableWrapperClass } from '@/lib/embeddableModal';
import { useRouter } from 'next/navigation';
import { X, Search, ChevronDown, ChevronUp, BookOpen, Video, MessageCircle, Mail, HelpCircle, Briefcase, User, Shield, ArrowLeft } from 'lucide-react';

interface HelpModalProps {
  isOpen: boolean;
  onClose: () => void;
  embedInPage?: boolean;
  backRoute?: string;
  /** When true, used inside UnifiedSettingsModal; only render content (no header). */
  hideHeader?: boolean;
}

interface FAQItem {
  question: string;
  answer: string;
  category: string;
}

const FAQ_ITEMS: FAQItem[] = [
  {
    category: 'Getting Started',
    question: 'How do I create my profile?',
    answer: 'Click on the Profile button in the sidebar to open the Profile modal. Fill in your basic information, skills, career goals, and preferences. A complete profile helps our AI provide better job recommendations tailored to your background.',
  },
  {
    category: 'Getting Started',
    question: 'How does the AI career advisor work?',
    answer: 'Our AI analyzes your profile, skills, and preferences to understand your career goals. When you search for jobs, it matches your qualifications with available opportunities and provides personalized recommendations. Just chat naturally about what you\'re looking for!',
  },
  {
    category: 'Job Search',
    question: 'How do I search for jobs?',
    answer: 'Simply type what you\'re looking for in the chat. For example: "Show me remote software engineering jobs in startups" or "I want to work at a company with good work-life balance in Amsterdam". The AI will understand your request and find matching opportunities.',
  },
  {
    category: 'Job Search',
    question: 'How do I save companies I\'m interested in?',
    answer: 'When viewing company results, click the bookmark icon on any company card to save it. Access your saved companies anytime from the "Saved Companies" button in the sidebar. You can organize them using our kanban board.',
  },
  {
    category: 'Profile',
    question: 'What is the Power Skills Assessment?',
    answer: 'The Power Skills Assessment is a quick 12-question quiz that helps identify your soft skills and work style. It evaluates your communication style, teamwork approach, adaptability, and personality type.',
  },
  {
    category: 'Privacy',
    question: 'How is my data used?',
    answer: 'Your data is used solely to provide personalized job recommendations. We never sell your information to third parties. You can export or delete your data at any time from Settings > Privacy.',
  },
];

type HelpCategory = 'all' | 'Getting Started' | 'Job Search' | 'Profile' | 'Privacy';

const TABS: { key: HelpCategory; label: string; icon: typeof HelpCircle }[] = [
  { key: 'all', label: 'All Topics', icon: HelpCircle },
  { key: 'Getting Started', label: 'Getting Started', icon: BookOpen },
  { key: 'Job Search', label: 'Job Search', icon: Briefcase },
  { key: 'Profile', label: 'Profile', icon: User },
  { key: 'Privacy', label: 'Privacy', icon: Shield },
];

const HelpModal: React.FC<HelpModalProps> = ({ isOpen, onClose, embedInPage, backRoute, hideHeader }) => {
  const router = useRouter();
  const [searchQuery, setSearchQuery] = useState('');
  const [activeTab, setActiveTab] = useState<HelpCategory>('all');
  const [expandedFAQ, setExpandedFAQ] = useState<number | null>(null);

  const handleBack = () => {
    if (backRoute) {
      router.push(backRoute);
    } else {
      onClose();
    }
  };

  const filteredFAQs = FAQ_ITEMS.filter(item => {
    const matchesSearch = searchQuery === '' ||
      item.question.toLowerCase().includes(searchQuery.toLowerCase()) ||
      item.answer.toLowerCase().includes(searchQuery.toLowerCase());
    const matchesCategory = activeTab === 'all' || item.category === activeTab;
    return matchesSearch && matchesCategory;
  });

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
              className="p-2 hover:bg-gray-100 rounded-lg transition-colors cursor-pointer"
            >
              <ArrowLeft className="w-5 h-5 text-gray-400 hover:text-gray-600" />
            </button>
          )}
          <h1 className="flex-1 text-2xl font-bold text-gray-900" style={{ fontFamily: 'var(--font-family-serif)' }}>Help Center</h1>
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
      )}

      {/* Tab Navigation */}
      <div className="border-b border-gray-200 bg-white">
        <nav className="flex px-6 gap-8">
          {TABS.map((tab) => (
            <button
              key={tab.key}
              className={`py-4 text-sm cursor-pointer font-medium border-b-2 transition-colors flex items-center gap-2 cursor-pointer ${
                activeTab === tab.key
                  ? 'border-[var(--color-accent)] text-[var(--color-accent)]'
                  : 'border-transparent text-gray-500 hover:text-gray-700'
              }`}
              onClick={() => setActiveTab(tab.key)}
            >
              <tab.icon className="w-4 h-4" />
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
            Find Answers
          </h2>
          <p className="text-sm text-gray-500 leading-relaxed mb-6">
            Search our help center or browse by category to find what you need.
          </p>

          {/* Search */}
          <div className="relative mb-6">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-gray-400" />
            <input
              type="text"
              placeholder="Search help..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              className="w-full pl-10 pr-4 py-2.5 border border-gray-200 rounded-lg text-sm focus:ring-2 focus:ring-[var(--color-accent)] focus:border-[var(--color-accent)]"
            />
          </div>

          {/* Quick Links */}
          <p className="text-xs font-semibold text-gray-400 uppercase tracking-wider mb-3">
            Quick Links
          </p>
          <div className="space-y-2">
            {[
              { icon: BookOpen, label: 'Guides' },
              { icon: Video, label: 'Tutorials' },
              { icon: MessageCircle, label: 'Live Chat' },
              { icon: Mail, label: 'Email Us' },
            ].map((item) => (
              <button
                key={item.label}
                className="flex items-center gap-3 w-full p-3 rounded-lg border border-gray-200 hover:border-[var(--color-accent-light)] hover:bg-[var(--color-accent-subtle)] transition-all text-left cursor-pointer"
              >
                <item.icon className="w-4 h-4 text-[var(--color-accent)]" />
                <span className="text-sm font-medium text-gray-700">{item.label}</span>
              </button>
            ))}
          </div>
        </div>

        {/* Right Content Area */}
        <div className="flex-1 overflow-y-auto p-8" style={{ backgroundColor: 'var(--landing-bg)' }}>
          <div className="max-w-2xl space-y-3">
            {filteredFAQs.length === 0 ? (
              <div className="flex flex-col items-center justify-center py-16 text-gray-500">
                <Search className="w-16 h-16 mb-4 opacity-30" />
                <p className="font-medium text-lg" style={{ fontFamily: 'var(--font-family-serif)' }}>No results found</p>
                <p className="text-sm">Try a different search term</p>
              </div>
            ) : (
              filteredFAQs.map((faq, index) => (
                <div
                  key={index}
                  className="rounded-xl border border-gray-200 bg-white overflow-hidden"
                >
                  <button
                    onClick={() => setExpandedFAQ(expandedFAQ === index ? null : index)}
                    className="w-full flex items-center justify-between px-5 py-4 text-left hover:bg-gray-50 transition-colors cursor-pointer"
                  >
                    <div>
                      <span className="text-xs text-[var(--color-accent)] font-medium">{faq.category}</span>
                      <h4 className="font-semibold text-gray-900 text-sm mt-0.5">{faq.question}</h4>
                    </div>
                    {expandedFAQ === index ? (
                      <ChevronUp className="w-5 h-5 text-gray-400 flex-shrink-0" />
                    ) : (
                      <ChevronDown className="w-5 h-5 text-gray-400 flex-shrink-0" />
                    )}
                  </button>
                  {expandedFAQ === index && (
                    <div className="px-5 py-4 bg-gray-50 border-t border-gray-100">
                      <p className="text-sm text-gray-600 leading-relaxed">{faq.answer}</p>
                    </div>
                  )}
                </div>
              ))
            )}

            {/* Contact Support Footer */}
            <div className="pt-8 text-center">
              <p className="text-sm text-gray-400">
                Can't find what you're looking for?{' '}
                <a href="mailto:support@interestink.com" className="text-[var(--color-accent)] hover:underline">
                  Contact Support
                </a>
              </p>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};

export default HelpModal;
