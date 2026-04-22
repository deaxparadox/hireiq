"use client";

import React, { useEffect, useMemo, useState } from 'react';
import { X, Check, Gift, Loader2, CreditCard } from 'lucide-react';
import { useSearchParams } from 'next/navigation';
import { ApiError } from '@/lib/apiClient';
import { BillingPlan, createBillingPortalSession, createCheckoutSession, getBillingStatus, type BillingStatus } from '@/lib/billingApi';
import { debugError, debugLog } from '../../lib/debugLog';
import { getEmbeddableWrapperClass } from '@/lib/embeddableModal';

interface UpgradePlanModalProps {
  isOpen: boolean;
  onClose: () => void;
  /** When true, used inside UnifiedSettingsModal; only render content (no header). */
  hideHeader?: boolean;
  /** When true, fill container instead of fixed overlay (e.g. inside UnifiedSettingsModal). */
  embedInPage?: boolean;
}

interface Plan {
  id: BillingPlan;
  name: string;
  priceLabel: string;
  description: string;
  features: string[];
  popular?: boolean;
}

const PLANS: Plan[] = [
  {
    id: 'monthly',
    name: 'Monthly',
    priceLabel: '$29 / month',
    description: 'Flexible monthly billing with full access to paid features.',
    popular: true,
    features: [
      'Voice onboarding access after trial',
      'Browse, chat, save, and apply tools',
      'Persona generation and market insights',
      'Cover letter and resume tooling as it ships',
      'Manage or cancel anytime in Stripe portal',
    ],
  },
  {
    id: 'annual',
    name: 'Annual',
    priceLabel: '$19 / month billed yearly',
    description: 'Lower monthly cost with an annual commitment.',
    features: [
      'Everything in Monthly',
      'Best effective price for long-term users',
      'Full subscription access restored immediately',
      'Manage billing from the customer portal',
    ],
  },
];

const UpgradePlanModal: React.FC<UpgradePlanModalProps> = ({ isOpen, onClose, hideHeader, embedInPage }) => {
  const searchParams = useSearchParams();
  const [billingStatus, setBillingStatus] = useState<BillingStatus | null>(null);
  const [isLoadingStatus, setIsLoadingStatus] = useState(true);
  const [activeAction, setActiveAction] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const checkoutState = searchParams?.get('checkout');

  useEffect(() => {
    if (!isOpen) return;
    let cancelled = false;

    async function loadBillingStatus() {
      try {
        setIsLoadingStatus(true);
        setError(null);
        const status = await getBillingStatus();
        if (!cancelled) {
          setBillingStatus(status);
        }
      } catch (err) {
        debugError('Failed to load billing status', err);
        if (!cancelled) {
          setError(err instanceof ApiError ? err.message : 'Failed to load billing status.');
        }
      } finally {
        if (!cancelled) {
          setIsLoadingStatus(false);
        }
      }
    }

    loadBillingStatus();
    return () => {
      cancelled = true;
    };
  }, [isOpen]);

  const bannerMessage = useMemo(() => {
    if (checkoutState === 'success') return 'Subscription started successfully. Billing status will refresh shortly.';
    if (checkoutState === 'cancelled') return 'Checkout was cancelled. You can choose a plan anytime.';
    return null;
  }, [checkoutState]);

  if (!isOpen) return null;

  const wrapperClass = getEmbeddableWrapperClass({
    embedInPage,
    embedExtra: 'overflow-hidden',
  });
    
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

      {/* Main Content */}
      <div className="flex-1 flex flex-col lg:flex-row overflow-hidden">
        <div className="shrink-0 w-full lg:w-72 p-4 sm:p-6 lg:p-8 border-b lg:border-b-0 lg:border-r border-[var(--color-border)] bg-[var(--color-card)]">
          <h2 className="text-base font-semibold text-[var(--color-text-primary)] mb-1.5" style={{ fontFamily: 'var(--font-family-serif)' }}>
            Billing & Access
          </h2>
          <p className="text-sm text-[var(--color-text-secondary)] leading-relaxed mb-5">
            After the 7-day trial, billing restores full access to the authenticated app experience.
          </p>

          <div className="p-4 rounded-2xl border border-[var(--color-border)] bg-[var(--color-background)] shadow-sm mb-5">
            <div className="flex items-center gap-2 mb-2">
              <Gift className="w-4 h-4 text-[var(--color-accent)]" />
              <h3 className="text-sm font-semibold text-[var(--color-text-primary)]">Current Access</h3>
            </div>
            {isLoadingStatus ? (
              <div className="flex items-center gap-2 text-sm text-[var(--color-text-secondary)]">
                <Loader2 className="w-4 h-4 animate-spin" />
                Loading billing status...
              </div>
            ) : (
              <>
                <p className="text-sm text-[var(--color-text-secondary)] capitalize">
                  Status: {billingStatus?.subscription_status ?? 'unknown'}
                </p>
                {billingStatus?.trial_expires_at && (
                  <p className="text-xs text-[var(--color-text-muted)] mt-2">
                    Trial expires: {new Date(billingStatus.trial_expires_at).toLocaleDateString()}
                  </p>
                )}
                {billingStatus?.current_period_end && (
                  <p className="text-xs text-[var(--color-text-muted)] mt-2">
                    Current period ends: {new Date(billingStatus.current_period_end).toLocaleDateString()}
                  </p>
                )}
              </>
            )}
          </div>

          <button
            type="button"
            onClick={async () => {
              try {
                setActiveAction('portal');
                setError(null);
                const { url } = await createBillingPortalSession();
                window.location.href = url;
              } catch (err) {
                debugError('Failed to open billing portal', err);
                setError(err instanceof ApiError ? err.message : 'Failed to open billing portal.');
              } finally {
                setActiveAction(null);
              }
            }}
            className="w-full inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl border border-[var(--color-border)] text-sm font-medium text-[var(--color-text-primary)] bg-[var(--color-background)] hover:border-[var(--color-accent)]/40 transition-colors"
          >
            {activeAction === 'portal' ? <Loader2 className="w-4 h-4 animate-spin" /> : <CreditCard className="w-4 h-4" />}
            Manage Billing
          </button>
        </div>

        <div className="flex-1 overflow-y-auto p-4 sm:p-6 lg:p-8" style={{ backgroundColor: 'var(--landing-bg)' }}>
          <div className="max-w-3xl mx-auto">
            {bannerMessage && (
              <div className="mb-5 rounded-xl border border-[var(--color-accent-light)] bg-[var(--color-accent-subtle)] px-4 py-3 text-sm text-[var(--color-text-primary)]">
                {bannerMessage}
              </div>
            )}

            {error && (
              <div className="mb-5 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
                {error}
              </div>
            )}

            <div className="grid grid-cols-1 md:grid-cols-2 gap-5 sm:gap-6">
              {PLANS.map((plan) => (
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
                      <span className="text-lg font-semibold text-[var(--color-text-secondary)]">
                        {plan.priceLabel}
                      </span>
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
                      onClick={async () => {
                        try {
                          setActiveAction(plan.id);
                          setError(null);
                          debugLog('Selected billing plan:', plan.id);
                          const { url } = await createCheckoutSession(plan.id);
                          window.location.href = url;
                        } catch (err) {
                          debugError('Failed to create checkout session', err);
                          setError(err instanceof ApiError ? err.message : 'Failed to start checkout.');
                        } finally {
                          setActiveAction(null);
                        }
                      }}
                      disabled={activeAction !== null}
                      className="w-full py-[9px] px-[18px] rounded-xl text-sm font-semibold transition-all focus:outline-none focus:ring-2 focus:ring-[var(--color-accent)] focus:ring-offset-2 bg-[var(--color-accent)] text-white hover:opacity-90 shadow-sm cursor-pointer disabled:opacity-60 disabled:cursor-not-allowed"
                    >
                      {activeAction === plan.id ? 'Opening checkout...' : `Choose ${plan.name}`}
                    </button>
                  </div>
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
