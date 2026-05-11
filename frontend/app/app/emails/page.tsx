'use client';

// Audit G3: /app/emails — surface delivery state + opens + clicks +
// bounce reasons for outreach the user has sent. Backend already
// tracked all this via Resend webhooks; this page is the missing UI.

import { useCallback, useEffect, useMemo, useState } from 'react';
import { Mail, CheckCircle2, AlertTriangle, Loader2, Eye, MousePointerClick } from 'lucide-react';

import { useAuth } from '@/hooks/useAuth';
import { listSentEmails, type SentEmailRow, type SentEmailStatus } from '@/lib/emailsApi';
import { debugError } from '@/lib/debugLog';

type StatusFilter = 'all' | SentEmailStatus;

// Display config per status. Bounced sits in red because action is required;
// failed is amber because it usually transients; delivered/sent are subtle.
const STATUS_PRESENTATION: Record<SentEmailStatus, {
  label: string;
  bgClass: string;
  textClass: string;
}> = {
  sent: {
    label: 'Sent',
    bgClass: 'bg-muted',
    textClass: 'text-muted-foreground',
  },
  delivered: {
    label: 'Delivered',
    bgClass: 'bg-emerald-50',
    textClass: 'text-emerald-700',
  },
  bounced: {
    label: 'Bounced',
    bgClass: 'bg-destructive-light',
    textClass: 'text-destructive',
  },
  failed: {
    label: 'Failed',
    bgClass: 'bg-amber-50',
    textClass: 'text-amber-700',
  },
};

const STATUS_FILTERS: Array<{ value: StatusFilter; label: string }> = [
  { value: 'all', label: 'All' },
  { value: 'delivered', label: 'Delivered' },
  { value: 'sent', label: 'Sent' },
  { value: 'bounced', label: 'Bounced' },
  { value: 'failed', label: 'Failed' },
];


function formatRelative(iso: string | null | undefined): string {
  if (!iso) return '';
  const ts = Date.parse(iso);
  if (Number.isNaN(ts)) return '';
  const diffSeconds = Math.floor((Date.now() - ts) / 1000);
  if (diffSeconds < 60) return 'just now';
  if (diffSeconds < 3600) return `${Math.floor(diffSeconds / 60)}m ago`;
  if (diffSeconds < 86400) return `${Math.floor(diffSeconds / 3600)}h ago`;
  if (diffSeconds < 86400 * 30) return `${Math.floor(diffSeconds / 86400)}d ago`;
  return new Date(ts).toLocaleDateString();
}


export default function EmailsPage() {
  const { session, loading: authLoading } = useAuth();

  const [emails, setEmails] = useState<SentEmailRow[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [filter, setFilter] = useState<StatusFilter>('all');

  const fetchEmails = useCallback(async (signal?: AbortSignal) => {
    if (!session?.access_token) return;
    setLoading(true);
    setError(null);
    try {
      const resp = await listSentEmails({ limit: 100, signal });
      if (!signal?.aborted) setEmails(resp.data);
    } catch (err) {
      if (signal?.aborted) return;
      debugError('Failed to load sent emails', err);
      setError('Could not load your sent emails. Try refreshing.');
    } finally {
      if (!signal?.aborted) setLoading(false);
    }
  }, [session?.access_token]);

  useEffect(() => {
    const controller = new AbortController();
    fetchEmails(controller.signal);
    return () => controller.abort();
  }, [fetchEmails]);

  // Headline counts above the list — gives the user an at-a-glance
  // sense of their outreach health (delivery rate, open rate).
  const stats = useMemo(() => {
    const total = emails.length;
    const delivered = emails.filter((e) => e.status === 'delivered').length;
    const bounced = emails.filter((e) => e.status === 'bounced').length;
    const opened = emails.filter((e) => (e.open_count ?? 0) > 0).length;
    const clicked = emails.filter((e) => (e.click_count ?? 0) > 0).length;
    return { total, delivered, bounced, opened, clicked };
  }, [emails]);

  const filteredEmails = useMemo(() => {
    if (filter === 'all') return emails;
    return emails.filter((e) => e.status === filter);
  }, [emails, filter]);

  const isInitialLoad = authLoading || (loading && emails.length === 0);

  return (
    <div className="flex flex-1 flex-col min-w-0 min-h-0 overflow-hidden bg-card">
      <div className="flex-1 overflow-y-auto px-4 sm:px-12 md:px-16 py-5 bg-landing-bg">
        <div className="w-full min-w-0">

          <div className="section-header border-b">
            <div className="section-header-icon" aria-hidden>
              <Mail className="w-5 h-5" strokeWidth={1.5} />
            </div>
            <div className="section-header-text">
              <h1 className="section-header-title">Sent emails</h1>
              <p className="section-header-subtitle">
                Delivery status, opens, and clicks for outreach you&apos;ve sent through Trajectry.
              </p>
            </div>
          </div>

          {/* At-a-glance stats. Hide on initial load to avoid the "0 of 0" flash. */}
          {!isInitialLoad && emails.length > 0 && (
            <div className="mt-6 grid grid-cols-2 gap-3 sm:grid-cols-4">
              <StatCard label="Sent" value={stats.total} icon={<Mail className="h-4 w-4" />} />
              <StatCard
                label="Delivered"
                value={stats.delivered}
                icon={<CheckCircle2 className="h-4 w-4" />}
                tone="positive"
              />
              <StatCard
                label="Opened"
                value={stats.opened}
                icon={<Eye className="h-4 w-4" />}
              />
              <StatCard
                label="Clicked"
                value={stats.clicked}
                icon={<MousePointerClick className="h-4 w-4" />}
              />
            </div>
          )}

          {/* Filter pills */}
          {emails.length > 0 && (
            <div className="mt-6 flex flex-wrap gap-2" role="tablist" aria-label="Filter by status">
              {STATUS_FILTERS.map(({ value, label }) => (
                <button
                  key={value}
                  type="button"
                  role="tab"
                  aria-selected={filter === value}
                  onClick={() => setFilter(value)}
                  className={`rounded-full border px-3 py-1.5 text-[12px] font-medium transition-colors ${
                    filter === value
                      ? 'border-primary/25 bg-primary/10 text-primary'
                      : 'border-border bg-background text-secondary-foreground hover:border-primary/20'
                  }`}
                >
                  {label}
                </button>
              ))}
            </div>
          )}

          <div className="mt-6 rounded-xl border border-border bg-card p-6 shadow-sm">
            {error && (
              <div className="mb-4 rounded-md border border-destructive/30 bg-destructive/[0.06] px-3 py-2 text-[13px] text-destructive">
                {error}
              </div>
            )}

            {isInitialLoad ? (
              <div className="space-y-3 py-2 animate-pulse">
                {[0, 1, 2].map((i) => (
                  <div key={i} className="flex items-start gap-3 px-2 py-3">
                    <div className="mt-1 h-2 w-2 shrink-0 rounded-full bg-muted" />
                    <div className="flex-1 space-y-2">
                      <div className="h-3 w-2/5 rounded bg-muted" />
                      <div className="h-3 w-3/5 rounded bg-muted" />
                    </div>
                  </div>
                ))}
              </div>
            ) : filteredEmails.length > 0 ? (
              <ul className="divide-y divide-border-light">
                {filteredEmails.map((row) => (
                  <li key={row.id}>
                    <EmailRow row={row} />
                  </li>
                ))}
              </ul>
            ) : emails.length === 0 ? (
              <EmptyState />
            ) : (
              <div className="py-10 text-center text-[13px] text-muted-foreground">
                No emails match the &quot;{filter}&quot; filter.
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}


function StatCard({
  label,
  value,
  icon,
  tone,
}: {
  label: string;
  value: number;
  icon: React.ReactNode;
  tone?: 'positive';
}) {
  return (
    <div className="rounded-lg border border-border bg-card px-4 py-3 shadow-sm">
      <div className="flex items-center gap-2 text-[12px] text-muted-foreground">
        <span
          className={`inline-flex h-6 w-6 items-center justify-center rounded-full ${
            tone === 'positive' ? 'bg-emerald-50 text-emerald-700' : 'bg-muted text-muted-foreground'
          }`}
          aria-hidden
        >
          {icon}
        </span>
        {label}
      </div>
      <div className="mt-2 text-[20px] font-semibold leading-none text-foreground">{value}</div>
    </div>
  );
}


function EmailRow({ row }: { row: SentEmailRow }) {
  const statusCfg = STATUS_PRESENTATION[row.status] ?? STATUS_PRESENTATION.sent;
  const opens = row.open_count ?? 0;
  const clicks = row.click_count ?? 0;

  return (
    <div className="flex flex-col gap-2 px-3 py-4 sm:flex-row sm:items-start sm:gap-4">
      <div className="min-w-0 flex-1">
        <div className="flex items-center gap-2">
          <span
            className={`inline-flex shrink-0 items-center rounded-full px-2 py-0.5 text-[11px] font-medium ${statusCfg.bgClass} ${statusCfg.textClass}`}
          >
            {row.status === 'sent' && <Loader2 className="mr-1 h-3 w-3 animate-spin" aria-hidden />}
            {row.status === 'bounced' && <AlertTriangle className="mr-1 h-3 w-3" aria-hidden />}
            {row.status === 'delivered' && <CheckCircle2 className="mr-1 h-3 w-3" aria-hidden />}
            {statusCfg.label}
          </span>
          <span className="truncate text-[12px] text-muted-foreground" title={row.to_email}>
            {row.to_email}
          </span>
        </div>
        <div className="mt-1 text-[14px] font-medium leading-snug text-foreground line-clamp-2">
          {row.subject || '(no subject)'}
        </div>
        <div className="mt-1.5 flex flex-wrap items-center gap-x-3 gap-y-1 text-[12px] text-muted-foreground">
          <span title={row.sent_at || ''}>Sent {formatRelative(row.sent_at)}</span>
          {row.delivered_at && row.status === 'delivered' && (
            <span title={row.delivered_at}>Delivered {formatRelative(row.delivered_at)}</span>
          )}
          {opens > 0 && (
            <span className="inline-flex items-center gap-1">
              <Eye className="h-3 w-3" aria-hidden />
              {opens === 1 ? 'Opened' : `${opens} opens`}
              {row.first_opened_at && ` · ${formatRelative(row.first_opened_at)}`}
            </span>
          )}
          {clicks > 0 && (
            <span className="inline-flex items-center gap-1">
              <MousePointerClick className="h-3 w-3" aria-hidden />
              {clicks === 1 ? 'Clicked' : `${clicks} clicks`}
              {row.first_clicked_at && ` · ${formatRelative(row.first_clicked_at)}`}
            </span>
          )}
          {row.bounced_at && (
            <span className="inline-flex items-center gap-1 text-destructive">
              <AlertTriangle className="h-3 w-3" aria-hidden />
              Bounced {formatRelative(row.bounced_at)}
            </span>
          )}
        </div>
      </div>
    </div>
  );
}


function EmptyState() {
  return (
    <div className="mx-auto flex max-w-xl flex-col items-center justify-center py-12 text-center">
      <div className="mb-4 flex h-12 w-12 items-center justify-center rounded-full bg-primary/[0.08] text-primary">
        <Mail className="w-5 h-5" strokeWidth={1.5} />
      </div>
      <h2 className="text-lg font-semibold text-foreground">You haven&apos;t sent any emails yet</h2>
      <p className="mt-2 text-sm text-muted-foreground">
        Once you draft and send outreach from a saved company, delivery
        status, opens, and clicks will show up here.
      </p>
    </div>
  );
}
