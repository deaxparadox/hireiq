// frontend/components/tracking/TrackingModal.tsx
// Full-screen tracking modal for activities and reminders

"use client";

import React, { useState, useEffect } from 'react';
import {
  X,
  Activity,
  Bell,
  LayoutDashboard,
  Gauge,
  ListChecks,
  BellRing,
  Plus,
  CheckCircle2,
  Clock,
  AlertCircle,
  Building2,
  Mail,
  Briefcase,
  ChevronRight,
  Calendar,
  ArrowRightLeft,
  Sparkles,
  User,
  MessageSquare,
  Compass,
  SendHorizontal,
  Zap,
  CalendarClock,
  Orbit,
  MailOpen,
  PhoneCall,
} from 'lucide-react';
import { Button } from '@/components/ui/button';
import { useAuth } from '../../hooks/useAuth';
import { debugLog, debugError } from '../../lib/debugLog';
import { TrackingOverviewSkeleton } from './TrackingSkeletons';
import { getEmbeddableWrapperClass } from '@/lib/embeddableModal';
import ActivityTimeline from './ActivityTimeline';
import ReminderWidget from './ReminderWidget';
import MatchesEmptyState from '../custom-ui/MatchesEmptyState';
import { apiClient, ApiError, isApiAbortError } from '@/lib/apiClient';
import EmailDraftPanel from '../engage/EmailDraftPanel';
import { trackingCardClass, trackingInnerCardClass } from './trackingCardStyles';

interface TrackingModalProps {
  isOpen: boolean;
  onClose: () => void;
  onNavigateToAuth?: () => void;
  onNewChat?: () => void;
  embedInPage?: boolean;
  backRoute?: string;
}

interface TrackingSummary {
  total_companies_saved: number;
  companies_by_status: Record<string, number>;
  total_activities: number;
  recent_activities: Activity[];
  pending_reminders: number;
  overdue_reminders: number;
  upcoming_reminders: Reminder[];
  activities_this_week: number;
  emails_sent: number;
  applications_submitted: number;
  companies_contacted: number;
  emails_opened: number;
  email_open_rate: number | null;
}

interface Activity {
  id: string;
  activity_type: string;
  company_id?: string;
  contact_id?: string;
  metadata: Record<string, unknown>;
  created_at: string;
  company_name?: string;
  contact_name?: string;
}

interface Reminder {
  id: string;
  reminder_type: string;
  title: string;
  note?: string;
  due_at: string;
  status: string;
  company_id?: string;
  contact_id?: string;
  company_name?: string;
  contact_name?: string;
  is_overdue: boolean;
  metadata?: Record<string, unknown>;
}

type TabKey = 'overview' | 'activities' | 'reminders';

const TRACKING_TAB_ICONS: Record<TabKey, typeof Activity> = {
  overview: Gauge,
  activities: ListChecks,
  reminders: BellRing,
};

const TABS: { key: TabKey; label: string }[] = [
  { key: 'overview', label: 'Overview' },
  { key: 'activities', label: 'Activities' },
  { key: 'reminders', label: 'Reminders' },
];

const ACTIVITY_ICONS: Record<string, typeof Building2> = {
  company_saved: Building2,
  company_status_changed: ArrowRightLeft,
  applied: Briefcase,
  email_sent: Mail,
  reminder_set: Bell,
  reminder_completed: CheckCircle2,
};

interface FollowUpContext {
  reminder: Reminder;
  followUpNumber: number;
}

const TrackingModal: React.FC<TrackingModalProps> = ({ isOpen, onClose, onNavigateToAuth, onNewChat, embedInPage }) => {
  const [activeTab, setActiveTab] = useState<TabKey>('overview');
  const [summary, setSummary] = useState<TrackingSummary | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [followUpContext, setFollowUpContext] = useState<FollowUpContext | null>(null);

  const { session } = useAuth();

  // Fetch tracking summary on mount (only for authenticated users)
  useEffect(() => {
    if (isOpen && session?.access_token) {
      const controller = new AbortController();
      void fetchSummary(controller.signal);
      return () => controller.abort();
    }
  }, [isOpen, session?.access_token]);

  const fetchSummary = async (signal?: AbortSignal) => {
    if (!session?.access_token) return;

    setLoading(true);
    setError(null);

    try {
      const data = await apiClient<TrackingSummary>('/api/tracking/summary', {
        signal,
      });
      setSummary(data);
    } catch (err) {
      if (isApiAbortError(err)) return;
      debugError('Error fetching tracking summary:', err);
      setError(err instanceof ApiError ? err.message : 'Failed to load tracking data. Please try again.');
    } finally {
      setLoading(false);
    }
  };

  const handleSendFollowUp = (reminder: Reminder) => {
    const followUpNumber = typeof reminder.metadata?.follow_up_number === 'number'
      ? reminder.metadata.follow_up_number
      : 1;
    setFollowUpContext({ reminder, followUpNumber });
  };

  const handleFollowUpEmailSent = () => {
    if (!followUpContext) return;
    const { reminder, followUpNumber } = followUpContext;
    setFollowUpContext(null);

    if (followUpNumber < 2) {
      const nextDue = new Date();
      nextDue.setDate(nextDue.getDate() + 3);
      apiClient('/api/tracking/reminders', {
        method: 'POST',
        body: JSON.stringify({
          reminder_type: 'follow_up_email',
          title: reminder.title,
          due_at: nextDue.toISOString(),
          company_id: reminder.company_id ?? null,
          contact_id: reminder.contact_id ?? null,
          metadata: {
            ...reminder.metadata,
            follow_up_number: followUpNumber + 1,
          },
        }),
      }).catch(e => debugError('next follow-up reminder creation failed:', e));
    }

    fetchSummary();
  };

  const formatActivityType = (type: string): string => {
    return type
      .split('_')
      .map(word => word.charAt(0).toUpperCase() + word.slice(1))
      .join(' ');
  };

  const formatRelativeTime = (dateStr: string): string => {
    const date = new Date(dateStr);
    const now = new Date();
    const diffMs = now.getTime() - date.getTime();
    const diffMins = Math.floor(diffMs / 60000);
    const diffHours = Math.floor(diffMs / 3600000);
    const diffDays = Math.floor(diffMs / 86400000);

    if (diffMins < 1) return 'Just now';
    if (diffMins < 60) return `${diffMins}m ago`;
    if (diffHours < 24) return `${diffHours}h ago`;
    if (diffDays < 7) return `${diffDays}d ago`;
    return date.toLocaleDateString();
  };

  if (!isOpen) return null;

  const wrapperClass = getEmbeddableWrapperClass({
    embedInPage,
    embedExtra: 'overflow-hidden bg-card',
  });

  return (
    <div className={wrapperClass}>
      <header className="section-header border-b">
        <div className="section-header-icon" aria-hidden>
          <Activity className="w-5 h-5" strokeWidth={1.5} />
        </div>
        <div className="section-header-text">
          <h1 className="section-header-title">Tracking</h1>
          <p className="section-header-subtitle">Activities, reminders & progress</p>
        </div>
        {!embedInPage && (
          <Button variant="ghost" size="icon" type="button" onClick={onClose} aria-label="Close" className="section-header-close [&_svg]:size-auto">
            <X className="w-5 h-5" />
          </Button>
        )}
      </header>

      {/* Tab Navigation */}
      <div className="border-b border-border bg-card">
        <div className="flex items-center justify-between px-4 sm:px-6 py-1">
          <nav className="min-w-0 flex-1 overflow-x-auto scrollbar-none" role="tablist" aria-label="Tracking sections">
            <div
              className="inline-flex items-stretch gap-0.5 p-1 rounded-[13px] min-w-min bg-border-light shadow-inset-subtle"
            >
              {TABS.map((tab) => {
                const isActive = activeTab === tab.key;
                const TabIcon = TRACKING_TAB_ICONS[tab.key];
                return (
                  <Button
                    key={tab.key}
                    variant="ghost"
                    type="button"
                    role="tab"
                    aria-selected={isActive}
                    onClick={() => setActiveTab(tab.key)}
                    className={`group shrink-0 cursor-pointer rounded-[10px] px-2.5 sm:px-3.5 py-2 text-[12px] sm:text-[13px] font-medium leading-tight h-auto inline-flex items-center gap-1.5 sm:gap-2 hover:bg-transparent transition-[color,background-color,box-shadow,transform] duration-200 [&_svg]:size-auto ${isActive
                        ? 'bg-card text-primary hover:text-primary shadow-sm ring-1 ring-border'
                        : '!text-black hover:!text-primary hover:bg-card/55'
                      } ${isActive ? 'scale-[1.01]' : 'active:scale-[0.99]'}`}
                  >
                    <TabIcon
                      className={`w-4 h-4 shrink-0 ${isActive ? 'text-primary' : '!text-black group-hover:!text-primary'}`}
                      aria-hidden
                    />
                    <span className="whitespace-nowrap">{tab.label}</span>
                  </Button>
                );
              })}
            </div>
          </nav>
        </div>
      </div>

      {/* Content */}
      <div className="flex-1 overflow-y-auto bg-background" role="tabpanel">
        {/* Anonymous user empty state */}
        {!session?.access_token ? (
          <div className="h-full w-full flex items-center justify-center p-6 bg-landing-bg">
            <div className="w-full max-w-2xl animate-fade-in-up">
              <MatchesEmptyState
                title="Track your job search"
                description="Sign up to track activities, set reminders, and see progress from initial outreach to the final offer."

                onSignUp={() => { onClose(); onNavigateToAuth?.(); }}
                onExplore={() => { onClose(); onNewChat?.(); }}
              />
            </div>
          </div>
        ) : loading || !summary ? (
          <TrackingOverviewSkeleton />
        ) : error ? (
          <div className="flex items-center justify-center h-64">
            <div className="flex flex-col items-center gap-3 text-center">
              <AlertCircle className="w-12 h-12 text-destructive" />
              <p className="text-secondary-foreground">{error}</p>
              <Button
                onClick={() => {
                  void fetchSummary();
                }}
                className="px-4 py-2 bg-primary text-primary-foreground rounded-full hover:bg-primary-hover"
              >
                Try Again
              </Button>
            </div>
          </div>
        ) : (
          <div key={activeTab} className="animate-fade-in-up p-6">
            {activeTab === 'overview' && summary && (
              <div className="space-y-6">
                {/* KPI Row */}
                <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-4">
                  <div className={`p-4 sm:p-5 ${trackingCardClass}`}>
                    <div className="relative flex items-start justify-between gap-3">
                      <div className="min-w-0">
                        <p className="text-[12px] font-semibold tracking-[0.14em] uppercase text-muted-foreground font-card">
                          Companies
                        </p>
                        <p className="mt-2 text-[28px] font-semibold leading-none text-foreground font-card">
                          {summary.total_companies_saved}
                        </p>
                        <p className="mt-2 text-[12px] font-medium text-secondary-foreground">Saved</p>
                      </div>
                      <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-sm bg-muted/40 text-foreground">
                        <Compass className="w-4 h-4 text-black" aria-hidden strokeWidth={1.5} />
                      </div>
                    </div>
                  </div>

                  <div className={`p-4 sm:p-5 ${trackingCardClass}`}>
                    <div className="relative flex items-start justify-between gap-3">
                      <div className="min-w-0">
                        <p className="text-[12px] font-semibold tracking-[0.14em] uppercase text-muted-foreground font-card">
                          Applications
                        </p>
                        <p className="mt-2 text-[28px] font-semibold leading-none text-foreground font-card">
                          {summary.applications_submitted}
                        </p>
                        <p className="mt-2 text-[12px] font-medium text-secondary-foreground">Submitted</p>
                      </div>
                      <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-sm bg-muted/40 text-foreground">
                        <SendHorizontal className="w-4 h-4 text-black" aria-hidden strokeWidth={1.5} />
                      </div>
                    </div>
                  </div>

                  <div className={`p-4 sm:p-5 ${trackingCardClass}`}>
                    <div className="relative flex items-start justify-between gap-3">
                      <div className="min-w-0">
                        <p className="text-[12px] font-semibold tracking-[0.14em] uppercase text-muted-foreground font-card">
                          Activity
                        </p>
                        <p className="mt-2 text-[28px] font-semibold leading-none text-foreground font-card">
                          {summary.activities_this_week}
                        </p>
                        <p className="mt-2 text-[12px] font-medium text-secondary-foreground">This week</p>
                      </div>
                      <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-sm bg-muted/40 text-foreground">
                        <Orbit className="w-4 h-4 text-black" aria-hidden strokeWidth={1.5} />
                      </div>
                    </div>
                  </div>

                  <div className={`p-4 sm:p-5 ${trackingCardClass}`}>
                    <div className="relative flex items-start justify-between gap-3">
                      <div className="min-w-0">
                        <p className="text-[12px] font-semibold tracking-[0.14em] uppercase text-muted-foreground font-card">
                          Reminders
                        </p>
                        <p className="mt-2 text-[28px] font-semibold leading-none text-foreground font-card">
                          {summary.pending_reminders}
                        </p>
                        <p className="mt-2 text-[12px] font-medium text-secondary-foreground">
                          {summary.overdue_reminders > 0 ? `${summary.overdue_reminders} overdue` : 'Pending'}
                        </p>
                      </div>
                      <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-sm bg-muted/40 text-foreground">
                        <CalendarClock className={`w-4 h-4 ${summary.overdue_reminders > 0 ? 'text-destructive' : 'text-foreground'}`} aria-hidden strokeWidth={1.5} />
                      </div>
                    </div>
                  </div>

                  <div className={`p-4 sm:p-5 ${trackingCardClass}`}>
                    <div className="relative flex items-start justify-between gap-3">
                      <div className="min-w-0">
                        <p className="text-[12px] font-semibold tracking-[0.14em] uppercase text-muted-foreground font-card">
                          Contacted
                        </p>
                        <p className="mt-2 text-[28px] font-semibold leading-none text-foreground font-card">
                          {summary.companies_contacted}
                        </p>
                        <p className="mt-2 text-[12px] font-medium text-secondary-foreground">Companies</p>
                      </div>
                      <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-sm bg-muted/40 text-foreground">
                        <PhoneCall className="w-4 h-4 text-black" aria-hidden strokeWidth={1.5} />
                      </div>
                    </div>
                  </div>

                  <div className={`p-4 sm:p-5 ${trackingCardClass}`}>
                    <div className="relative flex items-start justify-between gap-3">
                      <div className="min-w-0">
                        <p className="text-[12px] font-semibold tracking-[0.14em] uppercase text-muted-foreground font-card">
                          Email opens
                        </p>
                        <p className="mt-2 text-[28px] font-semibold leading-none text-foreground font-card">
                          {summary.email_open_rate != null
                            ? `${Math.round(summary.email_open_rate * 100)}%`
                            : '—'}
                        </p>
                        <p className="mt-2 text-[12px] font-medium text-secondary-foreground">
                          {summary.emails_sent > 0 ? `${summary.emails_opened} of ${summary.emails_sent} sent` : 'No emails yet'}
                        </p>
                      </div>
                      <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-sm bg-muted/40 text-foreground">
                        <MailOpen className="w-4 h-4 text-black" aria-hidden strokeWidth={1.5} />
                      </div>
                    </div>
                  </div>
                </div>

                {/* Pipeline status */}
                {Object.keys(summary.companies_by_status).length > 0 && (
                  <div className={`overflow-hidden p-5 ${trackingCardClass}`}>
                    {(() => {
                      const order = ['interested', 'contacted', 'applied', 'interviewing', 'offer', 'rejected'] as const;
                      const total = Object.values(summary.companies_by_status).reduce((a, b) => a + b, 0);
                      const steps = order.map((k) => [k, Number(summary.companies_by_status[k] ?? 0)] as const);
                      const colorFor = (status: (typeof order)[number]) => (
                        status === 'contacted' ? 'var(--color-accent-light)' :
                        status === 'applied' ? 'var(--color-accent)' :
                        status === 'interviewing' ? 'var(--color-warning)' :
                        status === 'offer' ? 'var(--color-success)' :
                        status === 'rejected' ? 'var(--color-error)' :
                        'var(--color-text-muted)'
                      );
                      const labelFor = (status: (typeof order)[number]) => (
                        status === 'interested' ? 'Interested' :
                        status === 'contacted' ? 'Contacted' :
                        status === 'applied' ? 'Applied' :
                        status === 'interviewing' ? 'Interviewing' :
                        status === 'offer' ? 'Offer' :
                        'Rejected'
                      );

                      return (
                        <>
                          <div className="flex items-center justify-between gap-3">
                            <div className="flex items-center gap-2">
                              <LayoutDashboard className="h-4 w-4 text-muted-foreground" />
                              <span
                                className="text-[12px] font-semibold tracking-[0.14em] uppercase text-muted-foreground font-card"
                              >
                                Pipeline
                              </span>
                            </div>
                            <span className="text-[12px] font-medium text-muted-foreground">
                              {total} total
                            </span>
                          </div>

                          <div className="mt-4">
                            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 gap-4 xl:grid-cols-5">
                              {steps.map(([status, count]) => {
                                const pct = total > 0 ? Math.round((count / total) * 100) : 0;
                                const color = colorFor(status);
                                return (
                                  <div key={status} className={`p-4 ${trackingInnerCardClass}`}>
                                    <div className="flex items-start justify-between gap-3">
                                      <div className="min-w-0">
                                        <div className="flex items-center gap-2">
                                          <span
                                            className="h-2.5 w-2.5 rounded-full"
                                            style={{ backgroundColor: color }}
                                            aria-hidden
                                          />
                                          <p className="truncate text-[12px] font-semibold text-secondary-foreground font-card">
                                            {labelFor(status)}
                                          </p>
                                        </div>
                                        <p className="mt-3 text-[24px] font-semibold leading-none tabular-nums text-foreground font-card">
                                          {count}
                                        </p>
                                        <p className="mt-2 text-[11px] font-semibold uppercase tracking-[0.12em] text-muted-foreground">
                                          {pct}% of pipeline
                                        </p>
                                      </div>
                                    </div>
                                  </div>
                                );
                              })}
                            </div>
                          </div>
                        </>
                      );
                    })()}
                  </div>
                )}

                {/* Two Column Layout */}
                <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                  {/* Recent Activity */}
                  <div className={`p-5 ${trackingCardClass}`}>
                    <div className="flex items-center justify-between mb-5">
                      <div className="flex items-center gap-2">
                        <Activity className="h-4 w-4 text-muted-foreground" />
                        <span
                          className="text-[12px] font-semibold tracking-[0.14em] uppercase text-muted-foreground font-card"
                        >
                          Recent activity
                        </span>
                      </div>
                      <Button
                        variant="link"
                        onClick={() => setActiveTab('activities')}
                        className="text-[12px] font-semibold tracking-[0.14em] uppercase cursor-pointer text-primary hover:text-primary-hover inline-flex items-center gap-1 font-card h-auto p-0 [&_svg]:size-auto"
                      >
                        View all <ChevronRight className="w-3.5 h-3.5" />
                      </Button>
                    </div>

                    {summary.recent_activities.length === 0 ? (
                      <div className="text-center py-10">
                        <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-sm bg-border-light">
                          <Activity className="w-6 h-6 text-muted-foreground" />
                        </div>
                        <p className="mt-3 text-[13px] font-semibold text-foreground font-card">
                          No activity yet
                        </p>
                        <p className="text-[12px] text-muted-foreground mt-1 leading-relaxed">
                          Save a company or update a status to start building your timeline.
                        </p>
                      </div>
                    ) : (
                      <div className="space-y-2">
                        {summary.recent_activities.slice(0, 5).map((activity) => {
                          const Icon = ACTIVITY_ICONS[activity.activity_type] || Activity;
                          return (
                            <div key={activity.id} className={`group flex items-center gap-4 p-3 ${trackingInnerCardClass}`}>
                              <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-sm bg-muted/35">
                                <Icon className="w-3.5 h-3.5 text-black transition-colors group-hover:text-primary" strokeWidth={1.5} />
                              </div>
                              <div className="flex-1 min-w-0">
                                <p className="text-[13px] font-semibold text-foreground leading-tight font-card">
                                  {formatActivityType(activity.activity_type)}
                                </p>
                                {activity.company_name && (
                                  <p className="text-[11px] font-medium text-muted-foreground mt-0.5 truncate">{activity.company_name}</p>
                                )}
                              </div>
                              <div className="text-right">
                                <p className="text-[11px] font-medium text-muted-foreground whitespace-nowrap font-card">
                                  {formatRelativeTime(activity.created_at)}
                                </p>
                              </div>
                            </div>
                          );
                        })}
                      </div>
                    )}
                  </div>

                  {/* Upcoming Reminders */}
                  <div className={`p-5 ${trackingCardClass}`}>
                    <div className="flex items-center justify-between mb-5">
                      <div className="flex items-center gap-2">
                        <Bell className="h-4 w-4 text-muted-foreground" />
                        <span
                          className="text-[12px] font-semibold tracking-[0.14em] uppercase text-muted-foreground font-card"
                        >
                          Reminders
                        </span>
                      </div>
                      <Button
                        variant="link"
                        onClick={() => setActiveTab('reminders')}
                        className="text-[12px] font-semibold tracking-[0.14em] uppercase cursor-pointer text-primary hover:text-primary-hover inline-flex items-center gap-1 font-card h-auto p-0 [&_svg]:size-auto"
                      >
                        Manage <ChevronRight className="w-3.5 h-3.5" />
                      </Button>
                    </div>

                    {summary.upcoming_reminders.length === 0 ? (
                      <div className="text-center py-10">
                        <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-sm bg-border-light">
                          <Bell className="w-6 h-6 text-muted-foreground" />
                        </div>
                        <p className="mt-3 text-[13px] font-semibold text-foreground font-card">
                          All caught up
                        </p>
                        <p className="text-[12px] text-muted-foreground mt-1 leading-relaxed">
                          Add a reminder to stay on top of follow-ups.
                        </p>
                      </div>
                    ) : (
                      <div className="space-y-3">
                        {summary.upcoming_reminders.map((reminder) => (
                          <div
                            key={reminder.id}
                            className={`p-3.5 transition-all ${
                              reminder.is_overdue
                                ? 'rounded-sm border border-red-200 bg-red-50/40 shadow-sm'
                                : trackingInnerCardClass
                            }`}
                          >
                            <div className="flex items-start gap-3.5">
                              <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-sm bg-muted/35">
                                {reminder.is_overdue ? (
                                  <AlertCircle className="w-4 h-4 text-red-600" strokeWidth={1.5} />
                                ) : (
                                  <Clock className="w-4 h-4 text-black" strokeWidth={1.5} />
                                )}
                              </div>
                              <div className="flex-1 min-w-0">
                                <p className="text-[14px] font-semibold text-foreground leading-snug font-card">
                                  {reminder.title}
                                </p>
                                {reminder.company_name && (
                                  <p className="text-[12px] font-medium text-muted-foreground mt-0.5 font-card">
                                    {reminder.company_name}
                                  </p>
                                )}
                                <div className="flex items-center gap-2 mt-2">
                                  <p
                                    className={`text-[11px] font-semibold tracking-[0.12em] uppercase px-2 py-0.5 rounded-sm font-card ${
                                      reminder.is_overdue ? 'text-red-700 bg-red-100' : 'text-muted-foreground bg-border-light'
                                    }`}
                                  >
                                    <Calendar className="w-4 h-4 inline mr-1 -mt-0.5" />
                                    {new Date(reminder.due_at).toLocaleDateString(undefined, { month: 'short', day: 'numeric' })}
                                    {reminder.is_overdue && ' • Overdue'}
                                  </p>
                                </div>
                              </div>
                            </div>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                </div>
              </div>
            )}

            {activeTab === 'activities' && (
              <ActivityTimeline onRefresh={fetchSummary} />
            )}

            {activeTab === 'reminders' && (
              <ReminderWidget
                onRefresh={fetchSummary}
                onSendFollowUp={handleSendFollowUp}
              />
            )}

            {followUpContext && (
              <div className="fixed inset-0 z-[200] flex items-end justify-center bg-black/40 p-4 sm:items-center">
                <div className="w-full max-w-xl overflow-hidden rounded-sm border border-border bg-card shadow-2xl">
                  <div className="flex items-center justify-between px-4 pt-4 pb-2">
                    <span className="text-[12px] font-bold uppercase tracking-wider text-muted-foreground font-card">
                      Follow-up #{followUpContext.followUpNumber + 1}
                    </span>
                    <Button
                      variant="ghost"
                      size="icon"
                      onClick={() => setFollowUpContext(null)}
                      aria-label="Close follow-up draft"
                      className="text-muted-foreground hover:text-foreground h-auto w-auto p-1.5 [&_svg]:size-auto"
                    >
                      <X className="w-4 h-4" />
                    </Button>
                  </div>
                  <EmailDraftPanel
                    embedded
                    contact={{
                      id: String(followUpContext.reminder.contact_id ?? followUpContext.reminder.metadata?.contact_id ?? ''),
                      full_name: String(followUpContext.reminder.metadata?.contact_name ?? followUpContext.reminder.contact_name ?? 'Contact'),
                      contact_type: 'peer',
                    }}
                    company={{
                      name: String(followUpContext.reminder.metadata?.company_name ?? followUpContext.reminder.company_name ?? ''),
                      company_id: followUpContext.reminder.company_id,
                      match_quality: 'explore',
                    }}
                    onClose={() => setFollowUpContext(null)}
                    onEmailSent={handleFollowUpEmailSent}
                  />
                </div>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
};

export default TrackingModal;
