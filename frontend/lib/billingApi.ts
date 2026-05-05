import { apiClient } from '@/lib/apiClient';

export type BillingPlan = 'monthly' | 'annual';

export type BillingStatus = {
  subscription_status: 'trial' | 'active' | 'expired' | 'cancelled';
  stripe_customer_id?: string | null;
  stripe_subscription_id?: string | null;
  stripe_price_id?: string | null;
  trial_expires_at?: string | null;
  current_period_end?: string | null;
  access_allowed: boolean;
};

export async function getBillingStatus(signal?: AbortSignal): Promise<BillingStatus> {
  return await apiClient<BillingStatus>('/api/billing/status', { signal });
}

export async function createCheckoutSession(plan: BillingPlan): Promise<{ url: string; session_id: string }> {
  return await apiClient<{ url: string; session_id: string }>('/api/billing/checkout', {
    method: 'POST',
    body: JSON.stringify({ plan }),
  });
}

export async function createBillingPortalSession(): Promise<{ url: string }> {
  return await apiClient<{ url: string }>('/api/billing/portal', {
    method: 'POST',
  });
}
