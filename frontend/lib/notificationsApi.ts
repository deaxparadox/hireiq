// frontend/lib/notificationsApi.ts
// Typed client for the audit-D4 notifications API
// (backend/routes/notifications_routes.py).

import { apiClient } from '@/lib/apiClient';

export type NotificationType = 'new_match' | 'profile_reminder' | 'system';

export interface NotificationRow {
  id: string;
  user_id: string;
  notification_type: NotificationType;
  payload: Record<string, unknown>;
  read_at: string | null;
  created_at: string;
}

export interface NotificationsListResponse {
  data: NotificationRow[];
  count: number;
  limit: number;
  offset: number;
}

/**
 * Fetch the user's notifications, newest first.
 *  count = total matching the unread_only filter, not the page size.
 */
export async function listNotifications(opts?: {
  limit?: number;
  offset?: number;
  unreadOnly?: boolean;
  signal?: AbortSignal;
}): Promise<NotificationsListResponse> {
  const params = new URLSearchParams();
  if (opts?.limit != null) params.set('limit', String(opts.limit));
  if (opts?.offset != null) params.set('offset', String(opts.offset));
  if (opts?.unreadOnly) params.set('unread_only', 'true');
  const qs = params.toString();
  return apiClient<NotificationsListResponse>(
    `/notifications${qs ? `?${qs}` : ''}`,
    { signal: opts?.signal },
  );
}

/** Mark one notification read. Idempotent on the server. */
export async function markNotificationRead(id: string): Promise<{ updated: boolean }> {
  return apiClient<{ updated: boolean }>(`/notifications/${encodeURIComponent(id)}/read`, {
    method: 'PATCH',
  });
}

/** Mark every unread notification read in one call. */
export async function markAllNotificationsRead(): Promise<{ updated: number }> {
  return apiClient<{ updated: number }>('/notifications/read-all', {
    method: 'POST',
  });
}
