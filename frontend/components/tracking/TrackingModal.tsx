// frontend/components/tracking/TrackingModal.tsx
// Full-screen tracking modal for activities and reminders

"use client";

import React, { useState, useEffect } from 'react';
import { useRouter } from 'next/navigation';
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
  RefreshCw,
  ArrowLeft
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

const TrackingModal: React.FC<TrackingModalProps> = ({ isOpen, onClose, onNavigateToAuth, onNewChat, embedInPage, backRoute }) => {
  const router = useRouter();
  const [activeTab, setActiveTab] = useState<TabKey>('overview');
  const [summary, setSummary] = useState<TrackingSummary | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const { session } = useAuth();

  const handleBack = () => {
    if (backRoute) {
      router.push(backRoute);
    } else {
      onClose();
    }
  };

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
      <div className="px-6 py-4 border-b shrink-0" style={{ borderColor: 'var(--color-border)', backgroundColor: 'var(--color-card)' }}>
        <div className="flex items-center gap-4">
          {embedInPage && (
            <button
              onClick={handleBack}
              aria-label="Back"
              className="p-2 rounded-lg transition-colors hover:bg-[var(--color-border-light)]"
              style={{ color: 'var(--color-text-muted)' }}
            >
              <ArrowLeft className="w-5 h-5" />
            </button>
          )}
          <div className="flex items-center gap-3 flex-1">
            <div className="w-9 h-9 rounded-lg flex items-center justify-center" style={{ backgroundColor: 'var(--color-accent-light)' }}>
              <Activity className="w-5 h-5" style={{ color: 'var(--color-accent)' }} />
            </div>
            <div>
              <h2 className="text-lg font-semibold" style={{ fontFamily: 'var(--font-family-serif)', color: 'var(--color-text-primary)' }}>Tracking</h2>
              <p className="text-sm" style={{ color: 'var(--color-text-muted)' }}>Activities, reminders & progress</p>
            </div>
          </div>
          {!embedInPage && (
            <button
              onClick={onClose}
              aria-label="Close"
              className="p-2 rounded-lg transition-colors hover:bg-[var(--color-border-light)]"
              style={{ color: 'var(--color-text-muted)' }}
            >
              <X className="w-5 h-5" />
            </button>
          )}
        </div>
      </div>

      {/* Tab Navigation */}
      <div className="border-b" style={{ borderColor: 'var(--color-border)', backgroundColor: 'var(--color-card)' }}>
        <nav className="flex px-6 gap-6" role="tablist">
          {TABS.map((tab) => (
            <button
              key={tab.key}
              role="tab"
              aria-selected={activeTab === tab.key}
              className={`py-4 text-sm font-medium border-b-2 transition-colors flex items-center gap-2 ${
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
                <h3 className="text-lg font-semibold mb-2" style={{ color: 'var(--color-text-primary)' }}>Track your job search</h3>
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
          <div className="flex items-center justify-center h-64">
            <div className="flex flex-col items-center gap-3">
              <div className="w-8 h-8 border-2 border-[var(--color-accent)] border-t-transparent rounded-full animate-spin"></div>
              <p className="text-sm text-[var(--color-text-muted)]">Loading tracking data...</p>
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

                {/* Status Breakdown - keep status colors (green/blue/amber/red) */}
                {Object.keys(summary.companies_by_status).length > 0 && (
                  <div className="rounded-xl p-4 border" style={{ backgroundColor: 'var(--color-card)', borderColor: 'var(--color-border)' }}>
                    <h3 className="text-base font-semibold mb-3" style={{ fontFamily: 'var(--font-family-serif)', color: 'var(--color-text-primary)' }}>Pipeline status</h3>
                    <div className="flex flex-wrap gap-3">
                      {Object.entries(summary.companies_by_status).map(([status, count]) => (
                        <div
                          key={status}
                          className={`px-4 py-2 rounded-lg text-sm font-medium ${
                            status === 'interested' ? 'bg-gray-100 text-gray-700' :
                            status === 'applied' ? 'bg-blue-100 text-blue-700' :
                            status === 'interviewing' ? 'bg-amber-100 text-amber-700' :
                            status === 'offer' ? 'bg-green-100 text-green-700' :
                            status === 'rejected' ? 'bg-red-100 text-red-700' :
                            'bg-gray-100 text-gray-700'
                          }`}
                        >
                          {status.charAt(0).toUpperCase() + status.slice(1)}: {count}
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {/* Two Column Layout */}
                <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                  <div className="rounded-xl p-4 border" style={{ backgroundColor: 'var(--color-card)', borderColor: 'var(--color-border)' }}>
                    <div className="flex items-center justify-between mb-3">
                      <h3 className="text-base font-semibold" style={{ fontFamily: 'var(--font-family-serif)', color: 'var(--color-text-primary)' }}>Recent activity</h3>
                      <button
                        onClick={() => setActiveTab('activities')}
                        className="text-sm text-[var(--color-accent)] hover:text-[var(--color-accent-hover)] transition-colors flex items-center gap-1"
                      >
                        View all <ChevronRight className="w-4 h-4" />
                      </button>
                    </div>

                    {summary.recent_activities.length === 0 ? (
                      <div className="text-center py-6" style={{ color: 'var(--color-text-muted)' }}>
                        <Activity className="w-9 h-9 mx-auto mb-2 opacity-50" />
                        <p className="text-sm">No activities yet</p>
                        <p className="text-xs mt-0.5">Save companies to see activity here.</p>
                      </div>
                    ) : (
                      <div className="space-y-2">
                        {summary.recent_activities.slice(0, 5).map((activity) => {
                          const Icon = ACTIVITY_ICONS[activity.activity_type] || Activity;
                          return (
                            <div key={activity.id} className="flex items-start gap-3 p-2.5 rounded-lg transition-colors hover:bg-[var(--color-border-light)]">
                              <div className="w-8 h-8 rounded-full flex items-center justify-center flex-shrink-0" style={{ backgroundColor: 'var(--color-background)' }}>
                                <Icon className="w-4 h-4" style={{ color: 'var(--color-text-secondary)' }} />
                              </div>
                              <div className="flex-1 min-w-0">
                                <p className="text-sm font-medium text-[var(--color-text-primary)]">
                                  {formatActivityType(activity.activity_type)}
                                </p>
                                {activity.company_name && (
                                  <p className="text-sm text-[var(--color-text-muted)] truncate">{activity.company_name}</p>
                                )}
                                <p className="text-xs text-[var(--color-text-muted)]">{formatRelativeTime(activity.created_at)}</p>
                              </div>
                            </div>
                          );
                        })}
                      </div>
                    )}
                  </div>

                  <div className="rounded-xl p-4 border" style={{ backgroundColor: 'var(--color-card)', borderColor: 'var(--color-border)' }}>
                    <div className="flex items-center justify-between mb-3">
                      <h3 className="text-base font-semibold" style={{ fontFamily: 'var(--font-family-serif)', color: 'var(--color-text-primary)' }}>Upcoming reminders</h3>
                      <button
                        onClick={() => setActiveTab('reminders')}
                        className="text-sm text-[var(--color-accent)] hover:text-[var(--color-accent-hover)] transition-colors flex items-center gap-1"
                      >
                        View all <ChevronRight className="w-4 h-4" />
                      </button>
                    </div>

                    {summary.upcoming_reminders.length === 0 ? (
                      <div className="text-center py-6" style={{ color: 'var(--color-text-muted)' }}>
                        <Bell className="w-9 h-9 mx-auto mb-2 opacity-50" />
                        <p className="text-sm">No reminders</p>
                        <p className="text-xs mt-0.5">Create one to stay on track.</p>
                      </div>
                    ) : (
                      <div className="space-y-3">
                        {summary.upcoming_reminders.map((reminder) => (
                          <div
                            key={reminder.id}
                            className={`p-2.5 rounded-lg border transition-colors ${
                              reminder.is_overdue ? 'border-red-200 bg-red-50' : 'hover:bg-[var(--color-border-light)]'
                            }`}
                            style={!reminder.is_overdue ? { borderColor: 'var(--color-border)' } : undefined}
                          >
                            <div className="flex items-start gap-3">
                              <div className={`w-8 h-8 rounded-full flex items-center justify-center flex-shrink-0 ${
                                reminder.is_overdue ? 'bg-red-100' : 'bg-amber-100'
                              }`}>
                                {reminder.is_overdue ? (
                                  <AlertCircle className="w-4 h-4 text-red-600" />
                                ) : (
                                  <Clock className="w-4 h-4 text-amber-600" />
                                )}
                              </div>
                              <div className="flex-1 min-w-0">
                                <p className="text-sm font-medium text-[var(--color-text-primary)]">{reminder.title}</p>
                                {reminder.company_name && (
                                  <p className="text-sm text-[var(--color-text-muted)]">{reminder.company_name}</p>
                                )}
                                <p className={`text-xs ${reminder.is_overdue ? 'text-red-600 font-medium' : 'text-[var(--color-text-muted)]'}`}>
                                  <Calendar className="w-3 h-3 inline mr-1" />
                                  {new Date(reminder.due_at).toLocaleDateString()}
                                  {reminder.is_overdue && ' - Overdue'}
                                </p>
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
