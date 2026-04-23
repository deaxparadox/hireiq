'use client';

import { Bell } from 'lucide-react';

export default function NotificationsPage() {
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
              <p className="section-header-subtitle">Updates, reminders, and activity alerts in one place.</p>
            </div>
          </div>

          <div className="mt-6 rounded-xl border border-border bg-card p-6 shadow-sm">
            <div className="mx-auto flex max-w-xl flex-col items-center justify-center py-12 text-center">
              <div className="mb-4 flex h-12 w-12 items-center justify-center rounded-full bg-primary/[0.08] text-primary">
                <Bell className="w-5 h-5" strokeWidth={1.5} />
              </div>
              <h2 className="text-lg font-semibold text-foreground">No notifications yet</h2>
              <p className="mt-2 text-sm text-muted-foreground">
                When you get new reminders, shortlist activity, or matching updates, they will appear here.
              </p>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
