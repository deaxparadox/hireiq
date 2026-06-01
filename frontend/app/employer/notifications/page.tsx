'use client';

import React, { useEffect, useState } from 'react';
import { Bell, Check } from 'lucide-react';
import { apiClient } from '@/lib/apiClient';
import { debugError } from '@/lib/debugLog';
import { cn } from '@/lib/utils';

interface Notification {
  id: string;
  notification_type: string;
  message: string;
  read_at: string | null;
  created_at: string;
  metadata?: Record<string, string>;
}

export default function NotificationsPage() {
  const [notifications, setNotifications] = useState<Notification[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    apiClient<Notification[]>('/api/notifications')
      .then(setNotifications)
      .catch((e) => debugError('Notifications load failed:', e))
      .finally(() => setLoading(false));
  }, []);

  async function markRead(id: string) {
    try {
      await apiClient(`/api/notifications/${id}/read`, { method: 'PATCH' });
      setNotifications((prev) =>
        prev.map((n) => (n.id === id ? { ...n, read_at: new Date().toISOString() } : n))
      );
    } catch (e) {
      debugError('Mark read failed:', e);
    }
  }

  async function markAllRead() {
    try {
      await apiClient('/api/notifications/read-all', { method: 'POST' });
      const now = new Date().toISOString();
      setNotifications((prev) => prev.map((n) => ({ ...n, read_at: n.read_at ?? now })));
    } catch (e) {
      debugError('Mark all read failed:', e);
    }
  }

  const unread = notifications.filter((n) => !n.read_at).length;

  if (loading) {
    return (
      <div className="flex flex-1 items-center justify-center p-8">
        <div className="auth-spinner w-6 h-6" />
      </div>
    );
  }

  return (
    <div className="flex flex-col gap-4 p-6 max-w-2xl">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <h1 className="text-base font-semibold text-foreground">Notifications</h1>
          {unread > 0 && (
            <span className="text-xs bg-destructive text-destructive-foreground px-1.5 py-0.5 rounded-full font-medium">
              {unread}
            </span>
          )}
        </div>
        {unread > 0 && (
          <button
            onClick={markAllRead}
            className="text-xs text-primary hover:underline flex items-center gap-1"
          >
            <Check size={12} /> Mark all read
          </button>
        )}
      </div>

      {notifications.length === 0 ? (
        <div className="flex flex-col items-center justify-center py-16 gap-3">
          <div className="w-12 h-12 rounded-full bg-muted flex items-center justify-center">
            <Bell size={20} className="text-muted-foreground" />
          </div>
          <p className="text-sm text-muted-foreground">No notifications yet</p>
        </div>
      ) : (
        <div className="flex flex-col gap-1">
          {notifications.map((n) => (
            <div
              key={n.id}
              className={cn(
                'flex items-start gap-3 px-4 py-3 rounded-lg border transition-colors',
                !!n.read_at
                  ? 'bg-card border-border-light text-muted-foreground'
                  : 'bg-primary/5 border-primary/20 text-foreground'
              )}
            >
              <div className={cn('w-2 h-2 rounded-full mt-1.5 shrink-0', !!n.read_at ? 'bg-muted' : 'bg-primary')} />
              <div className="flex-1 min-w-0">
                <p className="text-sm leading-snug">{n.message}</p>
                <p className="text-xs text-muted-foreground mt-0.5">
                  {new Date(n.created_at).toLocaleDateString()}
                </p>
              </div>
              {!!!n.read_at && (
                <button
                  onClick={() => markRead(n.id)}
                  className="text-xs text-muted-foreground hover:text-foreground shrink-0"
                  aria-label="Mark as read"
                >
                  <Check size={14} />
                </button>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
