// frontend/lib/emailsApi.ts
// Typed client for the audit-G3 sent-emails monitoring API
// (backend/routes/email_routes.py).

import { apiClient } from '@/lib/apiClient';

/** Delivery status reported by Resend webhooks via the backend. */
export type SentEmailStatus = 'sent' | 'failed' | 'delivered' | 'bounced';

export interface SentEmailRow {
  id: string;
  to_email: string;
  subject: string;
  status: SentEmailStatus;
  sent_at: string;
  contact_id: string | null;
  company_id: string | null;
  // Phase 2B engagement fields (audit G3).
  delivered_at: string | null;
  first_opened_at: string | null;
  open_count: number;
  first_clicked_at: string | null;
  click_count: number;
  bounced_at: string | null;
}

export interface SentEmailsListResponse {
  data: SentEmailRow[];
  count: number;
}

/**
 * Fetch the user's sent emails, newest first.
 * Optional filters narrow to a specific company or contact (used by
 * EmailDraftPanel to show "previously emailed" indicators).
 */
export async function listSentEmails(opts?: {
  limit?: number;
  companyId?: string;
  contactId?: string;
  signal?: AbortSignal;
}): Promise<SentEmailsListResponse> {
  const params = new URLSearchParams();
  if (opts?.limit != null) params.set('limit', String(opts.limit));
  if (opts?.companyId) params.set('company_id', opts.companyId);
  if (opts?.contactId) params.set('contact_id', opts.contactId);
  const qs = params.toString();
  return apiClient<SentEmailsListResponse>(
    `/emails/sent${qs ? `?${qs}` : ''}`,
    { signal: opts?.signal },
  );
}
