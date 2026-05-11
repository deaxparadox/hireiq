'use client';

import { useCallback, useEffect, useMemo, useState } from 'react';
import { Bell, ChevronRight, Briefcase, CheckCircle2 } from 'lucide-react';
import { useRouter } from 'next/navigation';

import { useAuth } from '@/hooks/useAuth';
import { useProfile } from '@/contexts/ProfileContext';
import { calculateProfileCompletion, canProceedToMatches } from '@/lib/profileJourney';
import {
  listNotifications,
  markNotificationRead,
  markAllNotificationsRead,
  type NotificationRow,
} from '@/lib/notificationsApi';
import { debugError } from '@/lib/debugLog';

// Profile-completion is a CLIENT-derived banner — it sits above the
// server-side notification feed so the user always sees the most
// recoverable next-step first.
interface ProfileBannerItem {
  kind: 'profile-banner';
  id: 'profile-progress';
  title: string;
  subtitle: string;
  href: string;
}

interface ServerNotificationItem {
  kind: 'server';
  row: NotificationRow;
}

type FeedItem = ProfileBannerItem | ServerNotificationItem;

export default function NotificationsPage() {
  const router = useRouter();
  const { user, session, loading: authLoading } = useAuth();
  const { profile } = useProfile();

  const profileCompletion = calculateProfileCompletion(profile);
  const profileHref = canProceedToMatches(profile)
    ? '/app/profile'
    : '/app/profile?incomplete=true';

  const [notifications, setNotifications] = useState<NotificationRow[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Audit D4: fetch real notifications once the user is signed in. Pure
  // client-side fetch; the feed is small (capped at 50 server-side) so
  // pagination is deferred to a future commit.
  const fetchNotifications = useCallback(async (signal?: AbortSignal) => {
    if (!session?.access_token) return;
    setLoading(true);
    setError(null);
    try {
      const resp = await listNotifications({ limit: 50, signal });
      if (!signal?.aborted) setNotifications(resp.data);
    } catch (err) {
      if (signal?.aborted) return;
      debugError('Failed to load notifications', err);
      setError('Could not load notifications. Try refreshing.');
    } finally {
      if (!signal?.aborted) setLoading(false);
    }
  }, [session?.access_token]);

  useEffect(() => {
    const controller = new AbortController();
    fetchNotifications(controller.signal);
    return () => controller.abort();
  }, [fetchNotifications]);

  const handleNotificationClick = useCallback(async (row: NotificationRow) => {
    // Optimistic mark-read so the dot disappears immediately.
    setNotifications((prev) =>
      prev.map((n) =>
        n.id === row.id && !n.read_at
          ? { ...n, read_at: new Date().toISOString() }
          : n,
      ),
    );
    if (!row.read_at) {
      try {
        await markNotificationRead(row.id);
      } catch (err) {
        debugError('mark-read failed', err);
      }
    }
    // Route new-match notifications to the relevant view. Future types can
    // attach their own deep-link in payload.href.
    if (row.notification_type === 'new_match') {
      router.push('/app/matches');
      return;
    }
    const href = (row.payload?.href as string | undefined) || null;
    if (href) router.push(href);
  }, [router]);

  const handleMarkAll = useCallback(async () => {
    const unread = notifications.filter((n) => !n.read_at);
    if (unread.length === 0) return;
    const now = new Date().toISOString();
    setNotifications((prev) =>
      prev.map((n) => (n.read_at ? n : { ...n, read_at: now })),
    );
    try {
      await markAllNotificationsRead();
    } catch (err) {
      debugError('mark-all-read failed', err);
      // Refresh to reconcile with server state on failure.
      void fetchNotifications();
    }
  }, [notifications, fetchNotifications]);

  const feed: FeedItem[] = useMemo(() => {
    const out: FeedItem[] = [];
    if (user && profileCompletion > 0 && profileCompletion < 100) {
      out.push({
        kind: 'profile-banner',
        id: 'profile-progress',
        title: 'Complete your profile',
        subtitle: `${profileCompletion}% done. Finish it to unlock better matches.`,
        href: profileHref,
      });
    }
    for (const n of notifications) {
      out.push({ kind: 'server', row: n });
    }
    return out;
  }, [user, profileCompletion, profileHref, notifications]);

  const unreadCount = notifications.filter((n) => !n.read_at).length;
  const isLoading = authLoading || loading;

  return (
    <div className="flex flex-1 flex-col min-w-0 min-h-0 overflow-hidden bg-card">
      <div className="flex-1 overflow-y-auto px-4 sm:px-12 md:px-16 py-5 bg-landing-bg">
        <div className="w-full min-w-0">
          <div className="section-header border-b">
            <div className="section-header-icon" aria-hidden>
              <Bell className="w-5 h-5" strokeWidth={1.5} />
            </div>
            <div className="section-header-text flex-1">
              <h1 className="section-header-title">
                Notifications
                {unreadCount > 0 && (
                  <span className="ml-2 inline-flex h-5 min-w-[1.25rem] items-center justify-center rounded-full bg-primary px-1.5 text-[11px] font-semibold text-primary-foreground">
                    {unreadCount}
                  </span>
                )}
              </h1>
              <p className="section-header-subtitle">
                Updates, reminders, and activity alerts in one place.
              </p>
            </div>
            {unreadCount > 0 && (
              <button
                type="button"
                onClick={handleMarkAll}
                className="text-[12px] font-medium text-muted-foreground hover:text-foreground transition-colors"
              >
                Mark all read
              </button>
            )}
          </div>

          <div className="mt-6 rounded-xl border border-border bg-card p-6 shadow-sm">
            {error && (
              <div className="mb-4 rounded-md border border-destructive/30 bg-destructive/[0.06] px-3 py-2 text-[13px] text-destructive">
                {error}
              </div>
            )}

            {isLoading ? (
              <div className="space-y-3 py-2 animate-pulse">
                {[0, 1].map((i) => (
                  <div key={i} className="flex items-start gap-3 px-2 py-3">
                    <div className="mt-1 h-2 w-2 shrink-0 rounded-full bg-muted" />
                    <div className="flex-1 space-y-2">
                      <div className="h-3 w-2/5 rounded bg-muted" />
                      <div className="h-3 w-3/5 rounded bg-muted" />
                    </div>
                  </div>
                ))}
              </div>
            ) : feed.length > 0 ? (
              <ul className="divide-y divide-border-light">
                {feed.map((item) => (
                  <li key={item.kind === 'server' ? item.row.id : item.id}>
                    {item.kind === 'profile-banner' ? (
                      <button
                        type="button"
                        onClick={() => router.push(item.href)}
                        className="flex w-full items-start gap-3 rounded-lg px-3 py-4 text-left transition-colors hover:bg-primary/[0.04]"
                      >
                        <span
                          className="mt-1 h-2 w-2 shrink-0 rounded-full bg-primary"
                          aria-hidden
                        />
                        <span className="min-w-0 flex-1">
                          <span className="block text-[14px] font-medium leading-snug text-foreground">
                            {item.title}
                          </span>
                          <span className="mt-1 block text-[13px] leading-relaxed text-muted-foreground">
                            {item.subtitle}
                          </span>
                        </span>
                        <ChevronRight
                          className="mt-1 h-4 w-4 shrink-0 text-muted-foreground"
                          strokeWidth={1.7}
                        />
                      </button>
                    ) : (
                      <ServerNotificationButton
                        row={item.row}
                        onClick={() => handleNotificationClick(item.row)}
                      />
                    )}
                  </li>
                ))}
              </ul>
            ) : (
              <div className="mx-auto flex max-w-xl flex-col items-center justify-center py-12 text-center">
                <div className="mb-4 flex h-12 w-12 items-center justify-center rounded-full bg-primary/[0.08] text-primary">
                  <Bell className="w-5 h-5" strokeWidth={1.5} />
                </div>
                <h2 className="text-lg font-semibold text-foreground">
                  No notifications yet
                </h2>
                <p className="mt-2 text-sm text-muted-foreground">
                  When new companies match your saved searches we&apos;ll let
                  you know here.
                </p>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}

// Per-type rendering for server-fed notification rows.
function ServerNotificationButton({
  row,
  onClick,
}: {
  row: NotificationRow;
  onClick: () => void;
}) {
  const { title, subtitle, Icon } = describeNotification(row);
  const isUnread = row.read_at === null;
  return (
    <button
      type="button"
      onClick={onClick}
      className="flex w-full items-start gap-3 rounded-lg px-3 py-4 text-left transition-colors hover:bg-primary/[0.04]"
      aria-label={isUnread ? `Unread: ${title}` : title}
    >
      <span className="mt-1 flex h-2 w-2 shrink-0 items-center justify-center" aria-hidden>
        <span
          className={`h-2 w-2 rounded-full ${
            isUnread ? 'bg-primary' : 'bg-border'
          }`}
        />
      </span>
      <span className="mt-0.5 shrink-0 text-muted-foreground" aria-hidden>
        <Icon className="h-4 w-4" strokeWidth={1.7} />
      </span>
      <span className="min-w-0 flex-1">
        <span
          className={`block text-[14px] leading-snug ${
            isUnread ? 'font-semibold text-foreground' : 'font-medium text-muted-foreground'
          }`}
        >
          {title}
        </span>
        <span className="mt-1 block text-[13px] leading-relaxed text-muted-foreground">
          {subtitle}
        </span>
      </span>
      <ChevronRight
        className="mt-1 h-4 w-4 shrink-0 text-muted-foreground"
        strokeWidth={1.7}
      />
    </button>
  );
}

function describeNotification(row: NotificationRow): {
  title: string;
  subtitle: string;
  Icon: typeof Bell;
} {
  if (row.notification_type === 'new_match') {
    const count = typeof row.payload.match_count === 'number' ? row.payload.match_count : 0;
    const name =
      typeof row.payload.saved_search_name === 'string'
        ? row.payload.saved_search_name
        : 'your saved search';
    return {
      title:
        count === 1
          ? `1 new match for ${name}`
          : `${count} new matches for ${name}`,
      subtitle: 'Tap to open the Matches view.',
      Icon: Briefcase,
    };
  }
  if (row.notification_type === 'profile_reminder') {
    return {
      title: (row.payload.title as string) || 'Profile reminder',
      subtitle: (row.payload.subtitle as string) || 'Tap to view.',
      Icon: CheckCircle2,
    };
  }
  return {
    title: (row.payload.title as string) || 'Notification',
    subtitle: (row.payload.subtitle as string) || '',
    Icon: Bell,
  };
}
