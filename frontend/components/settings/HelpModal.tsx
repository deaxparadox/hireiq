// frontend/components/settings/HelpModal.tsx

"use client";

import React, { useState } from 'react';
import { Search, ChevronDown, ChevronUp, BookOpen, Video, MessageCircle, Mail, HelpCircle, Briefcase, User, Shield } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import SettingsLayout from './SettingsLayout';

interface HelpModalProps {
  isOpen: boolean;
  onClose: () => void;
  embedInPage?: boolean;
  backRoute?: string;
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
  const [searchQuery, setSearchQuery] = useState('');
  const [activeTab, setActiveTab] = useState<HelpCategory>('all');
  const [expandedFAQ, setExpandedFAQ] = useState<number | null>(null);

  const filteredFAQs = FAQ_ITEMS.filter(item => {
    const matchesSearch = searchQuery === '' ||
      item.question.toLowerCase().includes(searchQuery.toLowerCase()) ||
      item.answer.toLowerCase().includes(searchQuery.toLowerCase());
    const matchesCategory = activeTab === 'all' || item.category === activeTab;
    return matchesSearch && matchesCategory;
  });

  const sidebarExtra = (
    <>
      {/* Search */}
      <div className="relative mb-6 mt-6">
        <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-muted-foreground" />
        <Input
          type="text"
          placeholder="Search help..."
          aria-label="Search help articles"
          value={searchQuery}
          onChange={(e) => setSearchQuery(e.target.value)}
          className="w-full pl-10 pr-4 py-2.5 border border-border rounded-lg text-sm focus-visible:ring-2 focus-visible:ring-primary focus-visible:border-primary h-auto"
        />
      </div>

      {/* Quick Links */}
      <p className="text-xs font-semibold text-muted-foreground uppercase tracking-wider mb-3">
        Quick Links
      </p>
      <div className="space-y-2">
        {[
          { icon: BookOpen, label: 'Guides' },
          { icon: Video, label: 'Tutorials' },
          { icon: MessageCircle, label: 'Live Chat' },
          { icon: Mail, label: 'Email Us' },
        ].map((item) => (
          <Button
            key={item.label}
            variant="outline"
            className="flex items-center gap-3 w-full p-3 rounded-lg border border-border hover:border-primary-light hover:bg-accent h-auto text-left cursor-pointer justify-start [&_svg]:size-auto"
          >
            <item.icon className="w-4 h-4 text-primary" />
            <span className="text-sm font-medium text-secondary-foreground">{item.label}</span>
          </Button>
        ))}
      </div>
    </>
  );

  return (
    <SettingsLayout
      isOpen={isOpen}
      onClose={onClose}
      title="Help Center"
      embedInPage={embedInPage}
      backRoute={backRoute}
      hideHeader={hideHeader}
      tabs={TABS}
      activeTab={activeTab}
      onTabChange={(key) => setActiveTab(key as HelpCategory)}
      sidebarTitle="Find Answers"
      sidebarDescription="Search our help center or browse by category to find what you need."
      sidebarExtra={sidebarExtra}
    >
      <div className="max-w-2xl space-y-3">
        {filteredFAQs.length === 0 ? (
          <div className="flex flex-col items-center justify-center py-16 text-muted-foreground">
            <Search className="w-16 h-16 mb-4 opacity-30" />
            <p className="font-medium text-lg font-serif">No results found</p>
            <p className="text-sm">Try a different search term</p>
          </div>
        ) : (
          filteredFAQs.map((faq, index) => (
            <div
              key={index}
              className="rounded-xl border border-border bg-card overflow-hidden"
            >
              <Button
                variant="ghost"
                onClick={() => setExpandedFAQ(expandedFAQ === index ? null : index)}
                className="w-full flex items-center justify-between px-5 py-4 text-left hover:bg-muted h-auto rounded-none cursor-pointer [&_svg]:size-auto"
              >
                <div>
                  <span className="text-xs text-primary font-medium">{faq.category}</span>
                  <h4 className="font-semibold text-foreground text-sm mt-0.5">{faq.question}</h4>
                </div>
                {expandedFAQ === index ? (
                  <ChevronUp className="w-5 h-5 text-muted-foreground flex-shrink-0" />
                ) : (
                  <ChevronDown className="w-5 h-5 text-muted-foreground flex-shrink-0" />
                )}
              </Button>
              {expandedFAQ === index && (
                <div className="px-5 py-4 bg-muted border-t border-border-light">
                  <p className="text-sm text-secondary-foreground leading-relaxed">{faq.answer}</p>
                </div>
              )}
            </div>
          ))
        )}

        {/* Contact Support Footer */}
        <div className="pt-8 text-center">
          <p className="text-sm text-muted-foreground">
            Can't find what you're looking for?{' '}
            <a href="mailto:support@interestink.com" className="text-primary hover:underline">
              Contact Support
            </a>
          </p>
        </div>
      </div>
    </SettingsLayout>
  );
};

export default HelpModal;
