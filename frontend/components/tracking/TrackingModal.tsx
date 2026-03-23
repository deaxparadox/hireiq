// frontend/components/tracking/TrackingModal.tsx
// Full-screen tracking modal for activities and reminders

"use client";

import React, { useState, useEffect } from 'react';
import {
  X,
  Activity,
  Bell,
  LayoutDashboard,
  Plus,
  CheckCircle2,
  Clock,
  AlertCircle,
  Building2,
  Mail,
  Briefcase,
  ChevronRight,
  Calendar,
  RefreshCw
} from 'lucide-react';
import { useAuth } from '../../hooks/useAuth';
import { debugError } from '../../lib/debugLog';
import { API_URL } from '@/lib/config';
import ActivityTimeline from './ActivityTimeline';
import ReminderWidget from './ReminderWidget';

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

const TABS: { key: TabKey; label: string; icon: typeof Activity }[] = [
  { key: 'overview', label: 'Overview', icon: LayoutDashboard },
  { key: 'activities', label: 'Activities', icon: Activity },
  { key: 'reminders', label: 'Reminders', icon: Bell },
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
      const response = await fetch(`${API_URL}/api/tracking/summary`, {
        headers: {
          'Authorization': `Bearer ${session.access_token}`,
        },
      });

      if (!response.ok) {
        throw new Error('Failed to fetch tracking summary');
      }

      const data = await response.json();
      setSummary(data);
    } catch (err) {
      debugError('Error fetching tracking summary:', err);
      setError('Failed to load tracking data. Please try again.');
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
        <nav className="flex px-6 gap-6" role="tablist">
          {TABS.map((tab) => (
            <button
              key={tab.key}
              role="tab"
              aria-selected={activeTab === tab.key}
              className={`py-4 text-sm font-medium cursor-pointer border-b-2 transition-colors flex items-center gap-2 ${
                activeTab === tab.key
                  ? 'border-[var(--color-accent)] text-[var(--color-accent)]'
                  : 'border-transparent text-[var(--color-text-muted)] hover:text-[var(--color-text-secondary)] hover:border-[var(--color-border)]'
              }`}
              onClick={() => setActiveTab(tab.key)}
            >
              <tab.icon className="w-4 h-4" />
              {tab.label}
            </button>
          ))}
        </nav>
      </div>

      {/* Content */}
      <div className="flex-1 overflow-y-auto bg-[var(--color-background)]" role="tabpanel">
        {/* Anonymous user empty state */}
        {!session?.access_token ? (
          <div className="flex items-center justify-center h-full p-8">
            <div className="flex flex-col items-center gap-5 text-center max-w-md">
              <div className="w-14 h-14 rounded-full flex items-center justify-center" style={{ backgroundColor: 'var(--color-accent-light)' }}>
                <Activity className="w-7 h-7" style={{ color: 'var(--color-accent)' }} />
              </div>
              <div>
                <h2 className="text-lg font-semibold mb-2" style={{ color: 'var(--color-text-primary)' }}>Track your job search</h2>
                <p className="text-sm" style={{ color: 'var(--color-text-muted)' }}>
                  Sign up to track activities, set reminders, and see progress across saved companies.
                </p>
              </div>
              <div className="flex gap-3">
                <button
                  onClick={() => { onClose(); onNavigateToAuth?.(); }}
                  className="px-5 py-2.5 rounded-lg font-medium transition-colors"
                  style={{ backgroundColor: 'var(--color-accent)', color: 'var(--color-text-inverse)' }}
                >
                  Sign up — free
                </button>
                <button
                  onClick={() => { onClose(); onNewChat?.(); }}
                  className="px-5 py-2.5 rounded-lg font-medium border transition-colors"
                  style={{ borderColor: 'var(--color-border)', color: 'var(--color-text-primary)' }}
                >
                  Explore first
                </button>
              </div>
            </div>
          </div>
        ) : loading ? (
          <div className="flex-1 flex items-center justify-center min-h-[400px] animate-fade-in">
            <div className="flex flex-col items-center gap-6 text-center">
              {/* Animated Rotating Graphic */}
              <div className="relative">
                {/* Outer rotating ring */}
                <div className="absolute inset-x-[-12px] inset-y-[-12px] rounded-full border-2 border-transparent border-t-[var(--color-accent)] border-r-[var(--color-accent)]/20 animate-spin duration-[2000ms]" />
                {/* Core Icon Box */}
                <div className="relative w-22 h-22 rounded-full bg-white border border-[var(--color-border)] shadow-xl flex items-center justify-center overflow-hidden">
                  <div className="absolute inset-0 bg-gradient-to-tr from-[var(--color-accent)]/10 to-transparent" />
                  <Activity className="w-11 h-11 text-[var(--color-accent)]" strokeWidth={1.5} />
                  {/* Inner spinning accent */}
                  <div className="absolute inset-0 border-2 border-transparent border-b-[var(--color-accent)]/40 rounded-full animate-spin duration-[3000ms]" />
                </div>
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
                {/* Stats Cards - minimal, keep status colors for icons */}
                <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
                  <div className="rounded-xl p-4 border" style={{ backgroundColor: 'var(--color-card)', borderColor: 'var(--color-border)' }}>
                    <div className="flex items-center gap-3">
                      <div className="w-9 h-9 rounded-lg bg-blue-100 flex items-center justify-center">
                        <Building2 className="w-5 h-5 text-blue-600" />
                      </div>
                      <div>
                        <p className="text-xl font-semibold" style={{ color: 'var(--color-text-primary)' }}>{summary.total_companies_saved}</p>
                        <p className="text-xs" style={{ color: 'var(--color-text-muted)' }}>Companies saved</p>
                      </div>
                    </div>
                  </div>

                  <div className="rounded-xl p-4 border" style={{ backgroundColor: 'var(--color-card)', borderColor: 'var(--color-border)' }}>
                    <div className="flex items-center gap-3">
                      <div className="w-9 h-9 rounded-lg bg-green-100 flex items-center justify-center">
                        <Briefcase className="w-5 h-5 text-green-600" />
                      </div>
                      <div>
                        <p className="text-xl font-semibold" style={{ color: 'var(--color-text-primary)' }}>{summary.applications_submitted}</p>
                        <p className="text-xs" style={{ color: 'var(--color-text-muted)' }}>Applications</p>
                      </div>
                    </div>
                  </div>

                  <div className="rounded-xl p-4 border" style={{ backgroundColor: 'var(--color-card)', borderColor: 'var(--color-border)' }}>
                    <div className="flex items-center gap-3">
                      <div className="w-9 h-9 rounded-lg flex items-center justify-center" style={{ backgroundColor: 'var(--color-accent-light)', color: 'var(--color-accent)' }}>
                        <Activity className="w-5 h-5" />
                      </div>
                      <div>
                        <p className="text-xl font-semibold" style={{ color: 'var(--color-text-primary)' }}>{summary.activities_this_week}</p>
                        <p className="text-xs" style={{ color: 'var(--color-text-muted)' }}>This week</p>
                      </div>
                    </div>
                  </div>

                  <div className="rounded-xl p-4 border" style={{ backgroundColor: 'var(--color-card)', borderColor: 'var(--color-border)' }}>
                    <div className="flex items-center gap-3">
                      <div className={`w-9 h-9 rounded-lg flex items-center justify-center ${summary.overdue_reminders > 0 ? 'bg-red-100' : 'bg-amber-100'}`}>
                        <Bell className={`w-5 h-5 ${summary.overdue_reminders > 0 ? 'text-red-600' : 'text-amber-600'}`} />
                      </div>
                      <div>
                        <p className="text-xl font-semibold" style={{ color: 'var(--color-text-primary)' }}>{summary.pending_reminders}</p>
                        <p className="text-xs" style={{ color: 'var(--color-text-muted)' }}>
                          {summary.overdue_reminders > 0 ? `${summary.overdue_reminders} overdue` : 'Pending'}
                        </p>
                      </div>
                    </div>
                  </div>
                </div>

                {/* Status Breakdown - Premium Pill Design */}
                {Object.keys(summary.companies_by_status).length > 0 && (
                  <div className="rounded-xl p-5 border shadow-sm" style={{ backgroundColor: 'var(--color-card)', borderColor: 'var(--color-border)' }}>
                    <div className="flex items-center gap-1.5 mb-4 opacity-70">
                      <LayoutDashboard className="h-3.5 w-3.5 text-gray-400" />
                      <span 
                        className="font-bold uppercase tracking-wider text-gray-500 text-[12px]"
                        style={{ fontFamily: 'var(--font-family-card)' }}
                      >
                        Pipeline status
                      </span>
                    </div>
                    <div className="flex flex-wrap gap-2.5">
                      {Object.entries(summary.companies_by_status).map(([status, count]) => (
                        <div
                          key={status}
                          className={`px-3 py-1.5 rounded-full text-[12px] font-bold border transition-all hover:shadow-sm flex items-center gap-2 ${
                            status === 'interested' ? 'bg-gray-50 text-gray-600 border-gray-200' :
                            status === 'applied' ? 'bg-blue-50 text-blue-700 border-blue-200' :
                            status === 'interviewing' ? 'bg-amber-50 text-amber-700 border-amber-200' :
                            status === 'offer' ? 'bg-emerald-50 text-emerald-700 border-emerald-200' :
                            status === 'rejected' ? 'bg-red-50 text-red-700 border-red-200' :
                            'bg-gray-50 text-gray-600 border-gray-200'
                          }`}
                          style={{ fontFamily: 'var(--font-family-card)' }}
                        >
                          <span className={`w-1.5 h-1.5 rounded-full ${
                            status === 'interested' ? 'bg-gray-400' :
                            status === 'applied' ? 'bg-blue-500' :
                            status === 'interviewing' ? 'bg-amber-500' :
                            status === 'offer' ? 'bg-emerald-500' :
                            status === 'rejected' ? 'bg-red-500' :
                            'bg-gray-400'
                          }`} />
                          <span className="uppercase tracking-tight">{status}</span>
                          <span className="opacity-50 font-medium ml-1">{count}</span>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {/* Two Column Layout */}
                <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                  {/* Recent Activity */}
                  <div className="rounded-xl p-5 border shadow-sm" style={{ backgroundColor: 'var(--color-card)', borderColor: 'var(--color-border)' }}>
                    <div className="flex items-center justify-between mb-5">
                      <div className="flex items-center gap-1.5 opacity-70">
                        <Activity className="h-3.5 w-3.5 text-gray-400" />
                        <span 
                          className="font-bold uppercase tracking-wider text-gray-500 text-[12px]"
                          style={{ fontFamily: 'var(--font-family-card)' }}
                        >
                          Recent activity
                        </span>
                      </div>
                      <button
                        onClick={() => setActiveTab('activities')}
                        className="text-[12px] font-bold uppercase tracking-wider cursor-pointer text-[var(--color-accent)] hover:text-[var(--color-accent-hover)] transition-colors flex items-center gap-1"
                        style={{ fontFamily: 'var(--font-family-card)' }}
                      >
                        View all <ChevronRight className="w-3.5 h-3.5" />
                      </button>
                    </div>

                    {summary.recent_activities.length === 0 ? (
                      <div className="text-center py-10" style={{ color: 'var(--color-text-muted)' }}>
                        <Activity className="w-8 h-8 mx-auto mb-3 opacity-30" />
                        <p className="text-sm font-medium">No activities recorded yet</p>
                        <p className="text-xs opacity-60 mt-1">Save or update companies to see them here.</p>
                      </div>
                    ) : (
                      <div className="space-y-1.5">
                        {summary.recent_activities.slice(0, 5).map((activity) => {
                          const Icon = ACTIVITY_ICONS[activity.activity_type] || Activity;
                          return (
                            <div key={activity.id} className="flex items-center gap-4 p-3 rounded-lg transition-all hover:bg-[var(--color-border-light)] group cursor-default">
                              <div className="w-9 h-9 rounded-full flex items-center justify-center flex-shrink-0 bg-gray-50 border border-gray-100 group-hover:border-[var(--color-accent-subtle)] transition-colors">
                                <Icon className="w-4 h-4 text-gray-400 group-hover:text-[var(--color-accent)] transition-colors" />
                              </div>
                              <div className="flex-1 min-w-0">
                                <p className="text-[13px] font-bold text-[var(--color-text-primary)] leading-tight" style={{ fontFamily: 'var(--font-family-card)' }}>
                                  {formatActivityType(activity.activity_type)}
                                </p>
                                {activity.company_name && (
                                  <p className="text-[11px] font-medium text-[var(--color-text-muted)] uppercase tracking-tight mt-0.5">{activity.company_name}</p>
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
                  <div className="rounded-xl p-5 border shadow-sm" style={{ backgroundColor: 'var(--color-card)', borderColor: 'var(--color-border)' }}>
                    <div className="flex items-center justify-between mb-5">
                      <div className="flex items-center gap-1.5 opacity-70">
                        <Bell className="h-3.5 w-3.5 text-gray-400" />
                        <span 
                          className="font-bold uppercase tracking-wider text-gray-500 text-[12px]"
                          style={{ fontFamily: 'var(--font-family-card)' }}
                        >
                          Reminders
                        </span>
                      </div>
                      <button
                        onClick={() => setActiveTab('reminders')}
                        className="text-[12px] font-bold uppercase tracking-wider cursor-pointer text-[var(--color-accent)] hover:text-[var(--color-accent-hover)] transition-colors flex items-center gap-1"
                        style={{ fontFamily: 'var(--font-family-card)' }}
                      >
                        Manager <ChevronRight className="w-3.5 h-3.5" />
                      </button>
                    </div>

                    {summary.upcoming_reminders.length === 0 ? (
                      <div className="text-center py-10" style={{ color: 'var(--color-text-muted)' }}>
                        <Bell className="w-8 h-8 mx-auto mb-3 opacity-30" />
                        <p className="text-sm font-medium">Clear for now</p>
                        <p className="text-xs opacity-60 mt-1">Check back later or add a reminder manualy.</p>
                      </div>
                    ) : (
                      <div className="space-y-3">
                        {summary.upcoming_reminders.map((reminder) => (
                          <div
                            key={reminder.id}
                            className={`p-3.5 rounded-xl border transition-all ${
                              reminder.is_overdue ? 'border-red-100 bg-red-50/50' : 'bg-white hover:bg-gray-50 border-gray-100'
                            }`}
                          >
                            <div className="flex items-start gap-3.5">
                              <div className={`w-10 h-10 rounded-xl flex items-center justify-center flex-shrink-0 ${
                                reminder.is_overdue ? 'bg-red-100' : 'bg-amber-100 shadow-inner'
                              }`}>
                                {reminder.is_overdue ? (
                                  <AlertCircle className="w-5 h-5 text-red-600" />
                                ) : (
                                  <Clock className="w-5 h-5 text-amber-600" />
                                )}
                              </div>
                              <div className="flex-1 min-w-0">
                                <p className="text-[14px] font-bold text-[var(--color-text-primary)] leading-snug" style={{ fontFamily: 'var(--font-family-card)' }}>
                                  {reminder.title}
                                </p>
                                {reminder.company_name && (
                                  <p className="text-[12px] font-semibold text-[var(--color-text-muted)] mt-0.5" style={{ fontFamily: 'var(--font-family-card)' }}>
                                    {reminder.company_name}
                                  </p>
                                )}
                                <div className="flex items-center gap-2 mt-2">
                                  <p className={`text-[11px] font-bold uppercase tracking-wider px-2 py-0.5 rounded-md ${
                                    reminder.is_overdue ? 'bg-red-200 text-red-700' : 'bg-gray-100 text-gray-500'
                                  }`}>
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
