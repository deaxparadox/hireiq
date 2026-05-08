'use client';

import { Bell, ChevronRight } from 'lucide-react';
import { useRouter } from 'next/navigation';
import { useAuth } from '@/hooks/useAuth';
import { useProfile } from '@/contexts/ProfileContext';
import { calculateProfileCompletion, canProceedToMatches } from '@/lib/profileJourney';

interface NotificationItem {
  id: string;
  title: string;
  subtitle: string;
  href: string;
}

export default function NotificationsPage() {
  const router = useRouter();
  const { user, loading: authLoading } = useAuth();
  const { profile } = useProfile();

  const profileCompletion = calculateProfileCompletion(profile);
  const profileHref = canProceedToMatches(profile)
    ? '/app/profile'
    : '/app/profile?incomplete=true';

  const items: NotificationItem[] =
    user && profileCompletion > 0 && profileCompletion < 100
      ? [
          {
            id: 'profile-progress',
            title: 'Complete your profile',
            subtitle: `${profileCompletion}% done. Finish it to unlock better matches.`,
            href: profileHref,
          },
        ]
      : [];

  const isLoading = authLoading;

  return (
    <div className="flex flex-1 flex-col min-w-0 min-h-0 overflow-hidden bg-card">
      <div className="flex-1 overflow-y-auto px-16 md:px-12 py-5 bg-landing-bg">
        <div className="w-full min-w-0">
          <div className="section-header border-b">
            <div className="section-header-icon" aria-hidden>
              <Bell className="w-5 h-5" strokeWidth={1.5} />
            </div>
            <div className="section-header-text">
              <h1 className="section-header-title">Notifications</h1>
              <p className="section-header-subtitle">
                Updates, reminders, and activity alerts in one place.
              </p>
            </div>
          </div>

          <div className="mt-6 rounded-xl border border-border bg-card p-6 shadow-sm">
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
            ) : items.length > 0 ? (
              <ul className="divide-y divide-border-light">
                {items.map((item) => (
                  <li key={item.id}>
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
                  When you get new reminders, shortlist activity, or matching
                  updates, they will appear here.
                </p>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
