// frontend/components/settings/UpgradePlanModal.tsx
// Full-screen upgrade plan modal matching ProfileModal structure

"use client";

import React, { useState } from 'react';
import { X, Check, User, Users, Gift } from 'lucide-react';
import { debugLog } from '../../lib/debugLog';

interface UpgradePlanModalProps {
  isOpen: boolean;
  onClose: () => void;
  /** When true, used inside UnifiedSettingsModal; only render content (no header). */
  hideHeader?: boolean;
  /** When true, fill container instead of fixed overlay (e.g. inside UnifiedSettingsModal). */
  embedInPage?: boolean;
}

type PlanCategory = 'personal' | 'teams';

interface Plan {
  id: string;
  name: string;
  price: number;
  period: string;
  description: string;
  features: string[];
  popular?: boolean;
  buttonText: string;
  buttonStyle: 'primary' | 'secondary';
  footerNote?: string;
}

const PERSONAL_PLANS: Plan[] = [
  {
    id: 'pro',
    name: 'Pro',
    price: 15,
    period: 'USD / month',
    description: 'Unlock personal career coaching and unlimited searches.',
    popular: true,
    buttonText: 'Upgrade to Pro',
    buttonStyle: 'primary',
    footerNote: 'Existing subscriber? See billing help',
    features: [
      'Unlimited job searches',
      '1-on-1 career coaching sessions',
      'Personalized resume feedback',
      'Interview preparation guides',
      'Salary negotiation tips',
      'Priority email support',
      'Advanced company insights',
      'Export search results',
    ],
  },
  {
    id: 'max',
    name: 'Max',
    price: 50,
    period: 'USD / month',
    description: 'Full access with dedicated career advisor support.',
    buttonText: 'Upgrade to Max',
    buttonStyle: 'secondary',
    footerNote: 'For personal use only and subject to our policies',
    features: [
      'Everything in Pro',
      'Dedicated career advisor',
      'Weekly check-in calls',
      'Custom job search strategy',
      'Direct recruiter introductions',
      'LinkedIn profile optimization',
      'Unlimited resume reviews',
      'Priority support',
    ],
  },
];

const TEAMS_PLANS: Plan[] = [
  {
    id: 'team',
    name: 'Team',
    price: 25,
    period: 'USD / user / month',
    description: 'Career development tools for your entire team.',
    popular: true,
    buttonText: 'Get Started',
    buttonStyle: 'primary',
    footerNote: 'Minimum 3 users required',
    features: [
      'All Pro features for each user',
      'Team analytics dashboard',
      'Shared company watchlists',
      'Admin controls & permissions',
      'Bulk user management',
      'Priority support',
    ],
  },
  {
    id: 'enterprise',
    name: 'Enterprise',
    price: 0,
    period: 'Custom pricing',
    description: 'Tailored solutions for large organizations.',
    buttonText: 'Contact Sales',
    buttonStyle: 'secondary',
    footerNote: 'For organizations with 50+ employees',
    features: [
      'Everything in Team',
      'Custom integrations',
      'Dedicated account manager',
      'SSO & advanced security',
      'Custom reporting & analytics',
      'SLA guarantees',
      'Onboarding & training',
      'API access',
    ],
  },
];

const TABS: { key: PlanCategory; label: string; icon: typeof User }[] = [
  { key: 'personal', label: 'Personal', icon: User },
  { key: 'teams', label: 'Teams', icon: Users },
];

const UpgradePlanModal: React.FC<UpgradePlanModalProps> = ({ isOpen, onClose, hideHeader, embedInPage }) => {
  const [activeTab, setActiveTab] = useState<PlanCategory>('personal');

  const plans = activeTab === 'personal' ? PERSONAL_PLANS : TEAMS_PLANS;

  if (!isOpen) return null;

  const wrapperClass = embedInPage
    ? 'flex-1 flex flex-col min-h-0 overflow-hidden'
    : 'fixed inset-0 z-[100] flex flex-col animate-modalFadeIn bg-white';
    
  const pageBg = embedInPage ? { backgroundColor: 'var(--landing-bg)' } : undefined;

  return (
    <div className={wrapperClass} style={pageBg}>
      {!hideHeader && (
      <div className="shrink-0 px-4 sm:px-6 py-5 border-b border-[var(--color-border)] bg-[var(--color-card)] shadow-sm">
        <div className="flex items-start justify-between gap-4">
          <div className="min-w-0">
            <h1 className="text-xl sm:text-2xl font-bold tracking-tight text-[var(--color-text-primary)]" style={{ fontFamily: 'var(--font-family-serif)' }}>
              Select Your Plan
            </h1>
            <p className="text-sm text-[var(--color-text-secondary)] mt-1.5 max-w-xl">
              Choose the plan that fits your goals. Upgrade anytime.
            </p>
          </div>
          <button
            onClick={onClose}
            aria-label="Close"
            className="shrink-0 p-2.5 rounded-xl text-[var(--color-text-muted)] cursor-pointer hover:text-[var(--color-text-primary)] hover:bg-[var(--color-border-light)] transition-colors focus:outline-none focus:ring-2 focus:ring-[var(--color-accent)] focus:ring-offset-2"
          >
            <X className="w-5 h-5 sm:w-6 sm:h-6" />
          </button>
        </div>
      </div>
      )}

      {/* Tab Navigation */}
      <div className="shrink-0 border-b border-[var(--color-border)] bg-[var(--color-card)]">
        <nav className="flex px-4 sm:px-6 gap-1 overflow-x-auto" aria-label="Plan categories">
          {TABS.map((tab) => (
            <button
              key={tab.key}
              type="button"
              onClick={() => setActiveTab(tab.key)}
              className={`shrink-0 py-3.5 px-3 text-sm cursor-pointer font-medium rounded-t-lg transition-colors border-b-2 -mb-px flex items-center gap-2 ${
                activeTab === tab.key
                  ? 'border-[var(--color-accent)] text-[var(--color-accent)] bg-[var(--color-background)]'
                  : 'border-transparent text-[var(--color-text-muted)] hover:text-[var(--color-text-secondary)] hover:bg-[var(--color-border-light)]/50'
              }`}
            >
              <tab.icon className="w-4 h-4" />
              {tab.label}
            </button>
          ))}
        </nav>
      </div>

      {/* Main Content */}
      <div className="flex-1 flex flex-col lg:flex-row overflow-hidden">
        <div className="shrink-0 w-full lg:w-72 p-4 sm:p-6 lg:p-8 border-b lg:border-b-0 lg:border-r border-[var(--color-border)] bg-[var(--color-card)]">
          <h2 className="text-base font-semibold text-[var(--color-text-primary)] mb-1.5" style={{ fontFamily: 'var(--font-family-serif)' }}>
            {activeTab === 'personal' ? 'Personal Plans' : 'Team Plans'}
          </h2>
          <p className="text-sm text-[var(--color-text-secondary)] leading-relaxed mb-5">
            {activeTab === 'personal'
              ? 'Unlock your career potential with personalized coaching and unlimited searches.'
              : 'Empower your team with collaborative career development tools.'}
          </p>

          <div className="p-4 rounded-2xl border border-[var(--color-border)] bg-[var(--color-background)] shadow-sm mb-5">
            <div className="flex items-center gap-2 mb-2">
              <Gift className="w-4 h-4 text-[var(--color-accent)]" />
              <h3 className="text-sm font-semibold text-[var(--color-text-primary)]">Free Tier</h3>
            </div>
            <p className="text-sm text-[var(--color-text-secondary)]">
              50 searches per month included. Upgrade for unlimited searches and personal career help.
            </p>
          </div>

          <p className="text-sm text-[var(--color-text-muted)]">
            Questions?{' '}
            <a href="#" className="text-[var(--color-accent)] hover:underline focus:outline-none focus:ring-2 focus:ring-[var(--color-accent)] focus:ring-offset-1 rounded">
              Contact support
            </a>
          </p>
        </div>

        <div className="flex-1 overflow-y-auto p-4 sm:p-6 lg:p-8" style={{ backgroundColor: 'var(--landing-bg)' }}>
          <div className="max-w-3xl mx-auto">
            <div className="grid grid-cols-1 md:grid-cols-2 gap-5 sm:gap-6">
              {plans.map((plan) => (
                <div
                  key={plan.id}
                  className={`flex flex-col rounded-2xl border overflow-hidden transition-shadow hover:shadow-md ${
                    plan.popular
                      ? 'border-[var(--color-accent)]/40 bg-[var(--color-card)] shadow-sm ring-1 ring-[var(--color-accent)]/20'
                      : 'border-[var(--color-border)] bg-[var(--color-card)] shadow-sm'
                  }`}
                >
                  <div className="flex-1 p-5 sm:p-6 flex flex-col">
                    <div className="flex items-center justify-between gap-2 mb-2">
                      <p className="text-lg font-semibold text-[var(--color-text-primary)]" style={{ fontFamily: 'var(--font-family-serif)' }}>
                        {plan.name}
                      </p>
                      {plan.popular && (
                        <span className="shrink-0 px-2.5 py-1 text-xs font-semibold text-[var(--color-accent)] bg-[var(--color-accent-subtle)] border border-[var(--color-accent-light)] rounded-full">
                          Popular
                        </span>
                      )}
                    </div>

                    <div className="mb-4">
                      {plan.price > 0 ? (
                        <div className="flex items-baseline flex-wrap gap-1">
                          <span className="text-2xl font-bold text-[var(--color-text-primary)]">
                            ${plan.price}
                          </span>
                          <span className="text-sm text-[var(--color-text-secondary)]">
                            {plan.period}
                          </span>
                        </div>
                      ) : (
                        <span className="text-lg font-semibold text-[var(--color-text-secondary)]">
                          {plan.period}
                        </span>
                      )}
                    </div>

                    <p className="text-sm text-[var(--color-text-secondary)] mb-6 leading-relaxed">
                      {plan.description}
                    </p>

                    <div className="flex-1 mb-8">
                      <ul className="space-y-3" role="list">
                        {plan.features.map((feature, index) => (
                          <li key={index} className="flex items-start gap-3">
                            <Check
                              className="w-4 h-4 mt-0.5 flex-shrink-0 text-[var(--color-accent)]"
                              strokeWidth={2.5}
                              aria-hidden
                            />
                            <span className="text-sm text-[var(--color-text-secondary)] leading-snug">
                              {feature}
                            </span>
                          </li>
                        ))}
                      </ul>
                    </div>

                    <button
                      type="button"
                      onClick={() => {
                        debugLog('Selected plan:', plan.id);
                        onClose();
                      }}
                      className={`w-full py-[9px] px-[18px] rounded-xl text-sm font-semibold transition-all focus:outline-none focus:ring-2 focus:ring-[var(--color-accent)] focus:ring-offset-2 ${
                        plan.buttonStyle === 'primary'
                          ? 'bg-[var(--color-accent)] text-white hover:opacity-90 shadow-sm cursor-pointer'
                          : 'bg-[var(--color-background)] text-[var(--color-text-primary)] border cursor-pointer border-[var(--color-border)] hover:border-[var(--color-accent)]/50 hover:bg-[var(--color-border-light)]/30'
                      }`}
                    >
                      {plan.buttonText}
                    </button>
                  </div>

                  {plan.footerNote && (
                    <div className="px-5 sm:px-6 py-3.5 border-t border-[var(--color-border)] bg-[var(--color-background)]">
                      <p className="text-xs text-[var(--color-text-muted)]">
                        {plan.footerNote.includes('billing') ? (
                          <>
                            Existing subscriber?{' '}
                            <a href="#" className="text-[var(--color-accent)] underline hover:no-underline focus:outline-none focus:ring-2 focus:ring-[var(--color-accent)] focus:ring-offset-1 rounded">
                              See billing help
                            </a>
                          </>
                        ) : plan.footerNote.includes('policies') ? (
                          <>
                            For personal use only and subject to our{' '}
                            <a href="#" className="text-[var(--color-accent)] underline hover:no-underline focus:outline-none focus:ring-2 focus:ring-[var(--color-accent)] focus:ring-offset-1 rounded">
                              policies
                            </a>
                          </>
                        ) : (
                          plan.footerNote
                        )}
                      </p>
                    </div>
                  )}
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};

export default UpgradePlanModal;
