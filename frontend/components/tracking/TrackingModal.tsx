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
  RefreshCw,
  Sparkles,
  User,
  MessageSquare
} from 'lucide-react';
import { useAuth } from '../../hooks/useAuth';
import { debugLog, debugError } from '../../lib/debugLog';
import { Spinner } from '../ui/ios-spinner';
import ActivityTimeline from './ActivityTimeline';
import ReminderWidget from './ReminderWidget';
import { apiClient, ApiError } from '@/lib/apiClient';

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
}

interface Activity {
  id: string;
  activity_type: string;
  company_id?: string;
  contact_id?: string;
  metadata: Record<string, any>;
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
  is_overdue: boolean;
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
  company_status_changed: RefreshCw,
  applied: Briefcase,
  email_sent: Mail,
  reminder_set: Bell,
  reminder_completed: CheckCircle2,
};

const TrackingModal: React.FC<TrackingModalProps> = ({ isOpen, onClose, onNavigateToAuth, onNewChat, embedInPage }) => {
  const [activeTab, setActiveTab] = useState<TabKey>('overview');
  const [summary, setSummary] = useState<TrackingSummary | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const { session } = useAuth();

  // Fetch tracking summary on mount (only for authenticated users)
  useEffect(() => {
    if (isOpen && session?.access_token) {
      fetchSummary();
    }
  }, [isOpen, session?.access_token]);

  const fetchSummary = async () => {
    if (!session?.access_token) return;

    setLoading(true);
    setError(null);

    try {
      const data = await apiClient<TrackingSummary>('/api/tracking/summary', {
        headers: { Authorization: `Bearer ${session.access_token}` },
      });
      setSummary(data);
    } catch (err) {
      debugError('Error fetching tracking summary:', err);
      setError(err instanceof ApiError ? err.message : 'Failed to load tracking data. Please try again.');
    } finally {
      setLoading(false);
    }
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

  const wrapperClass = embedInPage
    ? 'flex-1 flex flex-col min-h-0 overflow-hidden bg-[var(--color-card)]'
    : 'fixed inset-0 bg-white z-[100] flex flex-col animate-modalFadeIn';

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
          <button type="button" onClick={onClose} aria-label="Close" className="section-header-close">
            <X className="w-5 h-5" />
          </button>
        )}
      </header>

      {/* Tab Navigation */}
      <div className="border-b" style={{ borderColor: 'var(--color-border)', backgroundColor: 'var(--color-card)' }}>
        <div className="flex items-center justify-between px-4 sm:px-6 py-1">
          <nav className="min-w-0 flex-1 overflow-x-auto scrollbar-none" role="tablist" aria-label="Tracking sections">
            <div
              className="inline-flex items-stretch gap-0.5 p-1 rounded-[13px] min-w-min"
              style={{
                backgroundColor: 'var(--color-border-light)',
                boxShadow: 'inset 0 1px 0 rgba(0,0,0,0.04)',
              }}
            >
              {TABS.map((tab) => {
                const isActive = activeTab === tab.key;
                const TabIcon = TRACKING_TAB_ICONS[tab.key];
                return (
                  <button
                    key={tab.key}
                    type="button"
                    role="tab"
                    aria-selected={isActive}
                    onClick={() => setActiveTab(tab.key)}
                    className={`shrink-0 cursor-pointer rounded-[10px] px-2.5 sm:px-3.5 py-2 text-[12px] sm:text-[13px] font-medium leading-tight inline-flex items-center gap-1.5 sm:gap-2 transition-[color,background-color,box-shadow,transform] duration-200 ${isActive
                        ? 'bg-[var(--color-card)] text-[var(--color-text-primary)] shadow-[var(--shadow-sm)] ring-1 ring-[var(--color-border)]'
                        : 'text-[var(--color-text-muted)] hover:text-[var(--color-text-secondary)] hover:bg-[var(--color-card)]/55'
                      } ${isActive ? 'scale-[1.01]' : 'active:scale-[0.99]'}`}
                  >
                    <TabIcon
                      className={`w-3.5 h-3.5 shrink-0 ${isActive ? 'text-[var(--color-accent)]' : 'opacity-65'}`}
                      aria-hidden
                      strokeWidth={isActive ? 2.25 : 2}
                    />
                    <span className="whitespace-nowrap">{tab.label}</span>
                  </button>
                );
              })}
            </div>
          </nav>
        </div>
      </div>

      {/* Content */}
      <div className="flex-1 overflow-y-auto bg-[var(--color-background)]" role="tabpanel">
        {/* Anonymous user empty state */}
        {!session?.access_token ? (
          <div className="h-full w-full flex items-center justify-center p-6 bg-white/50" style={{ backgroundColor: 'var(--landing-bg)' }}>
            <div className="w-full max-w-2xl animate-fade-in-up">
              <div 
                className="rounded-2xl p-8 text-center" 
              >
                <h3 className="landing-heading-explore empty-state-heading mb-3">
                  Track your job search
                </h3>
                
                <p className="text-sm mb-8 max-w-md mx-auto leading-relaxed" style={{ color: 'var(--landing-text-muted)', fontFamily: 'var(--font-family-card)' }}>
                  Sign up to track activities, set reminders, and see progress from initial outreach to the final offer.
                </p>
                
                <div className="flex flex-col sm:flex-row gap-4 justify-center">
                  <button
                    onClick={() => { onClose(); onNavigateToAuth?.(); }}
                    className="inline-flex items-center cursor-pointer justify-center gap-2 px-[10px] py-[10px] min-w-[160px] font-bold rounded-xl transition-all active:scale-95 shadow-sm hover:shadow-md"
                    style={{ backgroundColor: 'var(--color-accent)', color: 'var(--color-text-inverse)', fontFamily: 'var(--font-family-card)' }}
                  >
                    <User className="w-4 h-4" />
                    Sign up
                  </button>
                  <button
                    onClick={() => { onClose(); onNewChat?.(); }}
                    className="inline-flex items-center cursor-pointer justify-center gap-2 px-[10px] py-[10px] min-w-[160px] font-bold rounded-xl transition-all active:scale-95 border bg-white/80 hover:bg-white hover:shadow-md"
                    style={{ borderColor: 'var(--color-border)', color: 'var(--color-text-secondary)', fontFamily: 'var(--font-family-card)' }}
                  >
                    <MessageSquare className="w-4 h-4" />
                    Explore
                  </button>
                </div>
                
                <p className="text-xs mt-6 opacity-60" style={{ color: 'var(--landing-text-muted)' }}>
                  No credit card · 2 min setup
                </p>
              </div>
            </div>
          </div>
        ) : loading ? (
          <div className="flex-1 flex items-center justify-center min-h-[400px] animate-fade-in">
            <div className="flex flex-col items-center gap-6 text-center">
              {/* iOS Spinner Array */}
              <div className="relative mt-2 mb-4 flex justify-center">
                <Spinner size="xl" className="text-[var(--color-accent)]" />
              </div>

              <div className="space-y-2">
                <h3 className="text-lg font-bold text-[var(--color-text-primary)]" style={{ fontFamily: 'var(--font-family-card)' }}>
                  Loading tracking data
                </h3>
                <p className="text-sm text-[var(--color-text-muted)] max-w-[240px] leading-relaxed">
                  Fetching your activities, reminders and career progress...
                </p>
              </div>
              
              {/* Minimal Progress indicator */}
              <div className="flex gap-1.5">
                {[0, 1, 2].map(i => (
                  <div 
                    key={i} 
                    className="w-1.5 h-1.5 rounded-full bg-[var(--color-accent)] animate-bounce" 
                    style={{ animationDelay: `${i * 150}ms` }}
                  />
                ))}
              </div>
            </div>
          </div>
        ) : error ? (
          <div className="flex items-center justify-center h-64">
            <div className="flex flex-col items-center gap-3 text-center">
              <AlertCircle className="w-12 h-12 text-red-400" />
              <p className="text-gray-600">{error}</p>
              <button
                onClick={fetchSummary}
                className="px-4 py-2 bg-[var(--color-accent)] text-white rounded-lg hover:bg-[var(--color-accent-hover)] transition-colors"
              >
                Try Again
              </button>
            </div>
          </div>
        ) : (
          <div key={activeTab} className="animate-fade-in-up p-6">
            {activeTab === 'overview' && summary && (
              <div className="space-y-6">
                {/* KPI Row — metric tiles */}
                <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
                  <div
                    className="relative overflow-hidden rounded-2xl border p-4 bg-[var(--color-card)]"
                    style={{ borderColor: 'var(--color-border)', boxShadow: 'var(--shadow-sm)' }}
                  >
                    <div
                      className="pointer-events-none absolute inset-0 opacity-60"
                      style={{
                        background:
                          'radial-gradient(900px 220px at 20% 0%, rgba(37,137,201,0.10) 0%, transparent 60%), radial-gradient(700px 180px at 90% 20%, rgba(37,137,201,0.07) 0%, transparent 55%)',
                      }}
                      aria-hidden
                    />
                    <div className="relative flex items-start justify-between gap-3">
                      <div className="min-w-0">
                        <p className="text-[12px] font-semibold tracking-[0.14em] uppercase text-[var(--color-text-muted)]" style={{ fontFamily: 'var(--font-family-card)' }}>
                          Companies
                        </p>
                        <p className="mt-2 text-[28px] font-semibold leading-none text-[var(--color-text-primary)]" style={{ fontFamily: 'var(--font-family-card)' }}>
                          {summary.total_companies_saved}
                        </p>
                        <p className="mt-2 text-[12px] font-medium text-[var(--color-text-secondary)]">Saved</p>
                      </div>
                      <div className="shrink-0 w-10 h-10 rounded-2xl flex items-center justify-center" style={{ backgroundColor: 'rgba(37,137,201,0.12)' }}>
                        <Building2 className="w-5 h-5 text-[var(--color-accent)]" aria-hidden />
                      </div>
                    </div>
                  </div>

                  <div
                    className="relative overflow-hidden rounded-2xl border p-4 bg-[var(--color-card)]"
                    style={{ borderColor: 'var(--color-border)', boxShadow: 'var(--shadow-sm)' }}
                  >
                    <div
                      className="pointer-events-none absolute inset-0 opacity-60"
                      style={{
                        background:
                          'radial-gradient(900px 220px at 20% 0%, rgba(16,185,129,0.10) 0%, transparent 60%), radial-gradient(700px 180px at 90% 20%, rgba(16,185,129,0.07) 0%, transparent 55%)',
                      }}
                      aria-hidden
                    />
                    <div className="relative flex items-start justify-between gap-3">
                      <div className="min-w-0">
                        <p className="text-[12px] font-semibold tracking-[0.14em] uppercase text-[var(--color-text-muted)]" style={{ fontFamily: 'var(--font-family-card)' }}>
                          Applications
                        </p>
                        <p className="mt-2 text-[28px] font-semibold leading-none text-[var(--color-text-primary)]" style={{ fontFamily: 'var(--font-family-card)' }}>
                          {summary.applications_submitted}
                        </p>
                        <p className="mt-2 text-[12px] font-medium text-[var(--color-text-secondary)]">Submitted</p>
                      </div>
                      <div className="shrink-0 w-10 h-10 rounded-2xl flex items-center justify-center" style={{ backgroundColor: 'rgba(16,185,129,0.14)' }}>
                        <Briefcase className="w-5 h-5 text-emerald-600" aria-hidden />
                      </div>
                    </div>
                  </div>

                  <div
                    className="relative overflow-hidden rounded-2xl border p-4 bg-[var(--color-card)]"
                    style={{ borderColor: 'var(--color-border)', boxShadow: 'var(--shadow-sm)' }}
                  >
                    <div
                      className="pointer-events-none absolute inset-0 opacity-60"
                      style={{
                        background:
                          'radial-gradient(900px 220px at 20% 0%, rgba(37,137,201,0.10) 0%, transparent 60%), radial-gradient(700px 180px at 90% 20%, rgba(37,137,201,0.07) 0%, transparent 55%)',
                      }}
                      aria-hidden
                    />
                    <div className="relative flex items-start justify-between gap-3">
                      <div className="min-w-0">
                        <p className="text-[12px] font-semibold tracking-[0.14em] uppercase text-[var(--color-text-muted)]" style={{ fontFamily: 'var(--font-family-card)' }}>
                          Activity
                        </p>
                        <p className="mt-2 text-[28px] font-semibold leading-none text-[var(--color-text-primary)]" style={{ fontFamily: 'var(--font-family-card)' }}>
                          {summary.activities_this_week}
                        </p>
                        <p className="mt-2 text-[12px] font-medium text-[var(--color-text-secondary)]">This week</p>
                      </div>
                      <div className="shrink-0 w-10 h-10 rounded-2xl flex items-center justify-center" style={{ backgroundColor: 'var(--color-accent-subtle)' }}>
                        <Activity className="w-5 h-5 text-[var(--color-accent)]" aria-hidden />
                      </div>
                    </div>
                  </div>

                  <div
                    className="relative overflow-hidden rounded-2xl border p-4 bg-[var(--color-card)]"
                    style={{ borderColor: 'var(--color-border)', boxShadow: 'var(--shadow-sm)' }}
                  >
                    <div
                      className="pointer-events-none absolute inset-0 opacity-60"
                      style={{
                        background:
                          summary.overdue_reminders > 0
                            ? 'radial-gradient(900px 220px at 20% 0%, rgba(239,68,68,0.10) 0%, transparent 60%), radial-gradient(700px 180px at 90% 20%, rgba(239,68,68,0.07) 0%, transparent 55%)'
                            : 'radial-gradient(900px 220px at 20% 0%, rgba(245,158,11,0.10) 0%, transparent 60%), radial-gradient(700px 180px at 90% 20%, rgba(245,158,11,0.07) 0%, transparent 55%)',
                      }}
                      aria-hidden
                    />
                    <div className="relative flex items-start justify-between gap-3">
                      <div className="min-w-0">
                        <p className="text-[12px] font-semibold tracking-[0.14em] uppercase text-[var(--color-text-muted)]" style={{ fontFamily: 'var(--font-family-card)' }}>
                          Reminders
                        </p>
                        <p className="mt-2 text-[28px] font-semibold leading-none text-[var(--color-text-primary)]" style={{ fontFamily: 'var(--font-family-card)' }}>
                          {summary.pending_reminders}
                        </p>
                        <p className="mt-2 text-[12px] font-medium text-[var(--color-text-secondary)]">
                          {summary.overdue_reminders > 0 ? `${summary.overdue_reminders} overdue` : 'Pending'}
                        </p>
                      </div>
                      <div
                        className="shrink-0 w-10 h-10 rounded-2xl flex items-center justify-center"
                        style={{
                          backgroundColor: summary.overdue_reminders > 0 ? 'rgba(239,68,68,0.14)' : 'rgba(245,158,11,0.14)',
                        }}
                      >
                        <Bell className={`w-5 h-5 ${summary.overdue_reminders > 0 ? 'text-red-600' : 'text-amber-600'}`} aria-hidden />
                      </div>
                    </div>
                  </div>
                </div>

                {/* Pipeline status */}
                {Object.keys(summary.companies_by_status).length > 0 && (
                  <div
                    className="rounded-2xl p-5 border bg-[var(--color-card)] overflow-hidden"
                    style={{ borderColor: 'var(--color-border)', boxShadow: 'var(--shadow-sm)' }}
                  >
                    {(() => {
                      const order = ['interested', 'applied', 'interviewing', 'offer', 'rejected'] as const;
                      const total = Object.values(summary.companies_by_status).reduce((a, b) => a + b, 0);
                      const steps = order.map((k) => [k, Number(summary.companies_by_status[k] ?? 0)] as const);
                      const colorFor = (status: (typeof order)[number]) => (
                        status === 'applied' ? '#2589C9' :
                        status === 'interviewing' ? '#F59E0B' :
                        status === 'offer' ? '#10B981' :
                        status === 'rejected' ? '#EF4444' :
                        '#9CA3AF'
                      );
                      const labelFor = (status: (typeof order)[number]) => (
                        status === 'interested' ? 'Interested' :
                        status === 'applied' ? 'Applied' :
                        status === 'interviewing' ? 'Interviewing' :
                        status === 'offer' ? 'Offer' :
                        'Rejected'
                      );

                      return (
                        <>
                          <div className="flex items-center justify-between gap-3">
                            <div className="flex items-center gap-2">
                              <LayoutDashboard className="h-4 w-4 text-[var(--color-text-muted)]" />
                              <span
                                className="text-[12px] font-semibold tracking-[0.14em] uppercase text-[var(--color-text-muted)]"
                                style={{ fontFamily: 'var(--font-family-card)' }}
                              >
                                Pipeline
                              </span>
                            </div>
                            <span className="text-[12px] font-medium text-[var(--color-text-muted)]">
                              {total} total
                            </span>
                          </div>

                          {/* Wow stepper */}
                          <div className="mt-4">
                            <div className="grid grid-cols-1 sm:grid-cols-5 gap-3 sm:gap-2">
                              {steps.map(([status, count], idx) => {
                                const pct = total > 0 ? Math.round((count / total) * 100) : 0;
                                const color = colorFor(status);
                                const isLast = idx === steps.length - 1;
                                return (
                                  <div key={status} className="relative">
                                    {/* connector */}
                                    {!isLast ? (
                                      <div
                                        className="hidden sm:block absolute top-12 left-[calc(100%-6px)] right-[-10px] h-[2px]"
                                        style={{
                                          background: `linear-gradient(90deg, ${color} 0%, rgba(229,229,229,0.9) 70%, rgba(229,229,229,0) 100%)`,
                                        }}
                                        aria-hidden
                                      />
                                    ) : null}

                                    <div
                                      className="rounded-2xl border bg-white/70 hover:bg-white transition-colors p-3.5"
                                      style={{ borderColor: 'var(--color-border)', boxShadow: '0 1px 2px rgba(0,0,0,0.04)' }}
                                    >
                                      <div className="flex items-start justify-between gap-3">
                                        <div className="min-w-0">
                                          <p className="text-[12px] font-semibold text-[var(--color-text-secondary)] truncate" style={{ fontFamily: 'var(--font-family-card)' }}>
                                            {labelFor(status)}
                                          </p>
                                          <p className="mt-2 text-[22px] font-semibold leading-none text-[var(--color-text-primary)] tabular-nums" style={{ fontFamily: 'var(--font-family-card)' }}>
                                            {count}
                                          </p>
                                          <p className="mt-2 text-[11px] font-semibold tracking-[0.12em] uppercase text-[var(--color-text-muted)]">
                                            {pct}% of total
                                          </p>
                                        </div>
                                        <div className="shrink-0 w-10 h-10 rounded-2xl flex items-center justify-center" style={{ backgroundColor: `${color}22` }}>
                                          <span className="w-2.5 h-2.5 rounded-full" style={{ backgroundColor: color }} aria-hidden />
                                        </div>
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
                  <div className="rounded-2xl p-5 border bg-[var(--color-card)]" style={{ borderColor: 'var(--color-border)', boxShadow: 'var(--shadow-sm)' }}>
                    <div className="flex items-center justify-between mb-5">
                      <div className="flex items-center gap-2">
                        <Activity className="h-4 w-4 text-[var(--color-text-muted)]" />
                        <span
                          className="text-[12px] font-semibold tracking-[0.14em] uppercase text-[var(--color-text-muted)]"
                          style={{ fontFamily: 'var(--font-family-card)' }}
                        >
                          Recent activity
                        </span>
                      </div>
                      <button
                        onClick={() => setActiveTab('activities')}
                        className="text-[12px] font-semibold tracking-[0.14em] uppercase cursor-pointer text-[var(--color-accent)] hover:text-[var(--color-accent-hover)] transition-colors flex items-center gap-1"
                        style={{ fontFamily: 'var(--font-family-card)' }}
                      >
                        View all <ChevronRight className="w-3.5 h-3.5" />
                      </button>
                    </div>

                    {summary.recent_activities.length === 0 ? (
                      <div className="text-center py-10">
                        <div className="mx-auto w-12 h-12 rounded-2xl flex items-center justify-center" style={{ backgroundColor: 'var(--color-border-light)' }}>
                          <Activity className="w-6 h-6 text-[var(--color-text-muted)]" />
                        </div>
                        <p className="mt-3 text-[13px] font-semibold text-[var(--color-text-primary)]" style={{ fontFamily: 'var(--font-family-card)' }}>
                          No activity yet
                        </p>
                        <p className="text-[12px] text-[var(--color-text-muted)] mt-1 leading-relaxed">
                          Save a company or update a status to start building your timeline.
                        </p>
                      </div>
                    ) : (
                      <div className="space-y-1.5">
                        {summary.recent_activities.slice(0, 5).map((activity) => {
                          const Icon = ACTIVITY_ICONS[activity.activity_type] || Activity;
                          return (
                            <div key={activity.id} className="flex items-center gap-4 p-3 rounded-xl transition-all hover:bg-[var(--color-border-light)] group cursor-default">
                              <div className="w-9 h-9 rounded-xl flex items-center justify-center flex-shrink-0 border bg-white/70 group-hover:bg-white transition-colors" style={{ borderColor: 'var(--color-border-light)' }}>
                                <Icon className="w-4 h-4 text-[var(--color-text-muted)] group-hover:text-[var(--color-accent)] transition-colors" />
                              </div>
                              <div className="flex-1 min-w-0">
                                <p className="text-[13px] font-semibold text-[var(--color-text-primary)] leading-tight" style={{ fontFamily: 'var(--font-family-card)' }}>
                                  {formatActivityType(activity.activity_type)}
                                </p>
                                {activity.company_name && (
                                  <p className="text-[11px] font-medium text-[var(--color-text-muted)] mt-0.5 truncate">{activity.company_name}</p>
                                )}
                              </div>
                              <div className="text-right">
                                <p className="text-[11px] font-medium text-[var(--color-text-muted)] whitespace-nowrap" style={{ fontFamily: 'var(--font-family-card)' }}>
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
                  <div className="rounded-2xl p-5 border bg-[var(--color-card)]" style={{ borderColor: 'var(--color-border)', boxShadow: 'var(--shadow-sm)' }}>
                    <div className="flex items-center justify-between mb-5">
                      <div className="flex items-center gap-2">
                        <Bell className="h-4 w-4 text-[var(--color-text-muted)]" />
                        <span
                          className="text-[12px] font-semibold tracking-[0.14em] uppercase text-[var(--color-text-muted)]"
                          style={{ fontFamily: 'var(--font-family-card)' }}
                        >
                          Reminders
                        </span>
                      </div>
                      <button
                        onClick={() => setActiveTab('reminders')}
                        className="text-[12px] font-semibold tracking-[0.14em] uppercase cursor-pointer text-[var(--color-accent)] hover:text-[var(--color-accent-hover)] transition-colors flex items-center gap-1"
                        style={{ fontFamily: 'var(--font-family-card)' }}
                      >
                        Manage <ChevronRight className="w-3.5 h-3.5" />
                      </button>
                    </div>

                    {summary.upcoming_reminders.length === 0 ? (
                      <div className="text-center py-10">
                        <div className="mx-auto w-12 h-12 rounded-2xl flex items-center justify-center" style={{ backgroundColor: 'var(--color-border-light)' }}>
                          <Bell className="w-6 h-6 text-[var(--color-text-muted)]" />
                        </div>
                        <p className="mt-3 text-[13px] font-semibold text-[var(--color-text-primary)]" style={{ fontFamily: 'var(--font-family-card)' }}>
                          All caught up
                        </p>
                        <p className="text-[12px] text-[var(--color-text-muted)] mt-1 leading-relaxed">
                          Add a reminder to stay on top of follow-ups.
                        </p>
                      </div>
                    ) : (
                      <div className="space-y-3">
                        {summary.upcoming_reminders.map((reminder) => (
                          <div
                            key={reminder.id}
                            className={`p-3.5 rounded-2xl border transition-all hover:shadow-sm ${
                              reminder.is_overdue ? 'bg-red-50/40' : 'bg-white/80 hover:bg-white'
                            }`}
                            style={{ borderColor: reminder.is_overdue ? 'rgba(239,68,68,0.22)' : 'var(--color-border)' }}
                          >
                            <div className="flex items-start gap-3.5">
                              <div
                                className="w-10 h-10 rounded-2xl flex items-center justify-center flex-shrink-0"
                                style={{
                                  backgroundColor: reminder.is_overdue ? 'rgba(239,68,68,0.14)' : 'rgba(245,158,11,0.14)',
                                }}
                              >
                                {reminder.is_overdue ? (
                                  <AlertCircle className="w-5 h-5 text-red-600" />
                                ) : (
                                  <Clock className="w-5 h-5 text-amber-600" />
                                )}
                              </div>
                              <div className="flex-1 min-w-0">
                                <p className="text-[14px] font-semibold text-[var(--color-text-primary)] leading-snug" style={{ fontFamily: 'var(--font-family-card)' }}>
                                  {reminder.title}
                                </p>
                                {reminder.company_name && (
                                  <p className="text-[12px] font-medium text-[var(--color-text-muted)] mt-0.5" style={{ fontFamily: 'var(--font-family-card)' }}>
                                    {reminder.company_name}
                                  </p>
                                )}
                                <div className="flex items-center gap-2 mt-2">
                                  <p
                                    className="text-[11px] font-semibold tracking-[0.12em] uppercase px-2 py-0.5 rounded-lg"
                                    style={{
                                      backgroundColor: reminder.is_overdue ? 'rgba(239,68,68,0.14)' : 'var(--color-border-light)',
                                      color: reminder.is_overdue ? '#B91C1C' : 'var(--color-text-muted)',
                                      fontFamily: 'var(--font-family-card)',
                                    }}
                                  >
                                    <Calendar className="w-3 h-3 inline mr-1 -mt-0.5" />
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
              <ReminderWidget onRefresh={fetchSummary} />
            )}
          </div>
        )}
      </div>
    </div>
  );
};

export default TrackingModal;
