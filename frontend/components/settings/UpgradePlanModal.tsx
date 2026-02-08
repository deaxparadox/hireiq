// frontend/components/settings/UpgradePlanModal.tsx
// Full-screen upgrade plan modal matching ProfileModal structure

"use client";

import React, { useState } from 'react';
import { X, Check, User, Users, Gift, Building2 } from 'lucide-react';
import { debugLog } from '../../lib/debugLog';

interface UpgradePlanModalProps {
  isOpen: boolean;
  onClose: () => void;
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

const UpgradePlanModal: React.FC<UpgradePlanModalProps> = ({ isOpen, onClose }) => {
  const [activeTab, setActiveTab] = useState<PlanCategory>('personal');

  const plans = activeTab === 'personal' ? PERSONAL_PLANS : TEAMS_PLANS;

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 bg-white z-[100] flex flex-col animate-modalFadeIn">
      {/* Header */}
      <div className="px-6 py-4 border-b border-gray-200 bg-white">
        <div className="flex items-center justify-between">
          <h2 className="text-2xl font-bold text-gray-900" style={{ fontFamily: 'var(--font-family-serif)' }}>Select Your Plan</h2>
          <button
            onClick={onClose}
            aria-label="Close"
            className="p-2 hover:bg-gray-100 rounded-lg transition-colors"
          >
            <X className="w-6 h-6 text-gray-400 hover:text-gray-600" />
          </button>
        </div>
      </div>

      {/* Tab Navigation */}
      <div className="border-b border-gray-200 bg-white">
        <nav className="flex px-6 gap-8">
          {TABS.map((tab) => (
            <button
              key={tab.key}
              className={`py-4 text-sm font-medium border-b-2 transition-colors flex items-center gap-2 ${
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
        <div className="w-72 flex-shrink-0 p-8 border-r border-gray-200 bg-white">
          <h3 className="text-lg font-semibold text-gray-900 mb-2" style={{ fontFamily: 'var(--font-family-serif)' }}>
            {activeTab === 'personal' ? 'Personal Plans' : 'Team Plans'}
          </h3>
          <p className="text-sm text-gray-500 leading-relaxed mb-6">
            {activeTab === 'personal'
              ? 'Unlock your career potential with personalized coaching and unlimited searches.'
              : 'Empower your team with collaborative career development tools.'}
          </p>

          {/* Free Tier Info */}
          <div className="p-5 rounded-xl border border-gray-200 bg-gray-50 mb-6">
            <div className="flex items-center gap-2 mb-2">
              <Gift className="w-4 h-4 text-[var(--color-accent)]" />
              <h4 className="text-sm font-semibold text-gray-900">Free Tier</h4>
            </div>
            <p className="text-sm text-gray-500">
              50 searches per month included. Upgrade for unlimited searches and personal career help.
            </p>
          </div>

          {/* Help Link */}
          <p className="text-sm text-gray-400">
            Questions?{' '}
            <a href="#" className="text-[var(--color-accent)] hover:underline">
              Contact support
            </a>
          </p>
        </div>

        {/* Right Content Area */}
        <div className="flex-1 overflow-y-auto p-8 bg-gray-50">
          <div className="max-w-3xl">
            <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
              {plans.map((plan) => (
                <div
                  key={plan.id}
                  className="flex flex-col rounded-xl border border-gray-200 bg-white overflow-hidden"
                >
                  {/* Plan Content */}
                  <div className="flex-1 p-6">
                    {/* Plan Header */}
                    <div className="flex items-center justify-between mb-1">
                      <h3 className="text-lg font-semibold text-gray-900" style={{ fontFamily: 'var(--font-family-serif)' }}>
                        {plan.name}
                      </h3>
                      {plan.popular && (
                        <span className="px-2.5 py-1 text-xs font-medium text-[var(--color-accent)] bg-[var(--color-accent-subtle)] border border-[var(--color-accent-light)] rounded-full">
                          Popular
                        </span>
                      )}
                    </div>

                    {/* Price */}
                    <div className="mb-4">
                      {plan.price > 0 ? (
                        <div className="flex items-baseline">
                          <span className="text-2xl font-bold text-gray-900">
                            ${plan.price}.00
                          </span>
                          <span className="ml-1.5 text-sm text-gray-500">
                            {plan.period}
                          </span>
                        </div>
                      ) : (
                        <span className="text-lg font-medium text-gray-500">
                          {plan.period}
                        </span>
                      )}
                    </div>

                    {/* Description */}
                    <p className="text-sm text-gray-500 mb-6 leading-relaxed">
                      {plan.description}
                    </p>

                    {/* CTA Button */}
                    <button
                      onClick={() => {
                        debugLog('Selected plan:', plan.id);
                        onClose();
                      }}
                      className={`w-full py-3 px-4 rounded-lg text-sm font-medium transition-colors mb-6 ${
                        plan.buttonStyle === 'primary'
                          ? 'bg-[var(--color-accent)] text-white hover:bg-[var(--color-accent-hover)]'
                          : 'bg-white text-gray-700 border border-gray-300 hover:bg-gray-50'
                      }`}
                    >
                      {plan.buttonText}
                    </button>

                    {/* Features List */}
                    <ul className="space-y-3">
                      {plan.features.map((feature, index) => (
                        <li key={index} className="flex items-start gap-3">
                          <Check
                            className="w-4 h-4 mt-0.5 flex-shrink-0 text-[var(--color-accent)]"
                            strokeWidth={2}
                          />
                          <span className="text-sm text-gray-600 leading-snug">
                            {feature}
                          </span>
                        </li>
                      ))}
                    </ul>
                  </div>

                  {/* Plan Footer */}
                  {plan.footerNote && (
                    <div className="px-6 py-4 border-t border-gray-100">
                      <p className="text-xs text-gray-400">
                        {plan.footerNote.includes('billing') ? (
                          <>
                            Existing subscriber?{' '}
                            <a href="#" className="text-gray-500 underline hover:text-gray-700">
                              See billing help
                            </a>
                          </>
                        ) : plan.footerNote.includes('policies') ? (
                          <>
                            For personal use only and subject to our{' '}
                            <a href="#" className="text-gray-500 underline hover:text-gray-700">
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
