// frontend/components/tracking/ActivityTimeline.tsx
// Timeline view of user activities

"use client";

import React, { useState, useEffect } from 'react';
import {
  Activity,
  Building2,
  Mail,
  Bell,
  Briefcase,
  CheckCircle2,
  RefreshCw,
  UserPlus,
  Trash2,
  FileText,
  Calendar,
  Filter,
  ChevronDown
} from 'lucide-react';
import { useAuth } from '../../hooks/useAuth';
import { debugError } from '../../lib/debugLog';

interface ActivityTimelineProps {
  companyId?: string;
  onRefresh?: () => void;
}

interface Activity {
  id: string;
  activity_type: string;
  company_id?: string;
  contact_id?: string;
  job_id?: string;
  metadata: Record<string, any>;
  created_at: string;
  company_name?: string;
  contact_name?: string;
}

const ACTIVITY_CONFIGS: Record<string, {
  icon: typeof Activity;
  color: string;
  bgColor: string;
  label: string;
}> = {
  company_saved: {
    icon: Building2,
    color: 'text-blue-600',
    bgColor: 'bg-blue-100',
    label: 'Saved company',
  },
  company_status_changed: {
    icon: RefreshCw,
    color: 'text-purple-600',
    bgColor: 'bg-purple-100',
    label: 'Status changed',
  },
  company_removed: {
    icon: Trash2,
    color: 'text-red-600',
    bgColor: 'bg-red-100',
    label: 'Removed company',
  },
  contact_added: {
    icon: UserPlus,
    color: 'text-green-600',
    bgColor: 'bg-green-100',
    label: 'Added contact',
  },
  email_drafted: {
    icon: FileText,
    color: 'text-gray-600',
    bgColor: 'bg-gray-100',
    label: 'Drafted email',
  },
  email_sent: {
    icon: Mail,
    color: 'text-indigo-600',
    bgColor: 'bg-indigo-100',
    label: 'Sent email',
  },
  email_opened: {
    icon: Mail,
    color: 'text-emerald-600',
    bgColor: 'bg-emerald-100',
    label: 'Email opened',
  },
  applied: {
    icon: Briefcase,
    color: 'text-blue-600',
    bgColor: 'bg-blue-100',
    label: 'Applied',
  },
  interview_scheduled: {
    icon: Calendar,
    color: 'text-amber-600',
    bgColor: 'bg-amber-100',
    label: 'Interview scheduled',
  },
  offer_received: {
    icon: CheckCircle2,
    color: 'text-green-600',
    bgColor: 'bg-green-100',
    label: 'Offer received',
  },
  rejected: {
    icon: Trash2,
    color: 'text-red-600',
    bgColor: 'bg-red-100',
    label: 'Rejected',
  },
  reminder_set: {
    icon: Bell,
    color: 'text-amber-600',
    bgColor: 'bg-amber-100',
    label: 'Set reminder',
  },
  reminder_completed: {
    icon: CheckCircle2,
    color: 'text-green-600',
    bgColor: 'bg-green-100',
    label: 'Completed reminder',
  },
  note_added: {
    icon: FileText,
    color: 'text-gray-600',
    bgColor: 'bg-gray-100',
    label: 'Added note',
  },
};

const ACTIVITY_TYPE_OPTIONS = [
  { value: '', label: 'All Activities' },
  { value: 'company_saved', label: 'Companies Saved' },
  { value: 'company_status_changed', label: 'Status Changes' },
  { value: 'applied', label: 'Applications' },
  { value: 'email_sent', label: 'Emails Sent' },
  { value: 'reminder_set', label: 'Reminders' },
];

const ActivityTimeline: React.FC<ActivityTimelineProps> = ({ companyId, onRefresh }) => {
  const [activities, setActivities] = useState<Activity[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [filterType, setFilterType] = useState<string>('');
  const [showFilter, setShowFilter] = useState(false);
  const [hasMore, setHasMore] = useState(false);
  const [offset, setOffset] = useState(0);

  const { session } = useAuth();
  const LIMIT = 20;

  useEffect(() => {
    fetchActivities(true);
  }, [session?.access_token, filterType, companyId]);

  const fetchActivities = async (reset = false) => {
    if (!session?.access_token) return;

    if (reset) {
      setLoading(true);
      setOffset(0);
    }

    setError(null);

    try {
      const currentOffset = reset ? 0 : offset;
      let url = `${process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000'}/api/tracking/activities?limit=${LIMIT}&offset=${currentOffset}`;

      if (filterType) {
        url += `&activity_type=${filterType}`;
      }

      if (companyId) {
        url += `&company_id=${companyId}`;
      }

      const response = await fetch(url, {
        headers: {
          'Authorization': `Bearer ${session.access_token}`,
        },
      });

      if (!response.ok) {
        throw new Error('Failed to fetch activities');
      }

      const data = await response.json();

      if (reset) {
        setActivities(data.activities);
      } else {
        setActivities(prev => [...prev, ...data.activities]);
      }

      setHasMore(data.has_more);
      setOffset(currentOffset + data.activities.length);
    } catch (err) {
      debugError('Error fetching activities:', err);
      setError('Failed to load activities');
    } finally {
      setLoading(false);
    }
  };

  const loadMore = () => {
    fetchActivities(false);
  };

  const formatDate = (dateStr: string): string => {
    const date = new Date(dateStr);
    return date.toLocaleDateString('en-US', {
      month: 'short',
      day: 'numeric',
      hour: 'numeric',
      minute: '2-digit',
    });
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
    return formatDate(dateStr);
  };

  const getActivityDescription = (activity: Activity): string => {
    const { activity_type, metadata, company_name, contact_name } = activity;

    switch (activity_type) {
      case 'company_status_changed':
        return `Changed status to "${metadata.new_status}"${company_name ? ` for ${company_name}` : ''}`;
      case 'company_saved':
        return company_name ? `Saved ${company_name}` : 'Saved a company';
      case 'applied':
        return company_name ? `Applied to ${company_name}` : 'Submitted an application';
      case 'email_sent':
        return contact_name ? `Sent email to ${contact_name}` : `Sent email: ${metadata.subject || ''}`;
      case 'reminder_set':
        return `Set reminder: ${metadata.title || 'Follow up'}`;
      case 'reminder_completed':
        return `Completed: ${metadata.title || 'Reminder'}`;
      default:
        const config = ACTIVITY_CONFIGS[activity_type];
        return config?.label || activity_type.replace(/_/g, ' ');
    }
  };

  const getActivityConfig = (type: string) => {
    return ACTIVITY_CONFIGS[type] || {
      icon: Activity,
      color: 'text-gray-600',
      bgColor: 'bg-gray-100',
      label: type,
    };
  };

  // Group activities by date
  const groupedActivities = activities.reduce((groups, activity) => {
    const date = new Date(activity.created_at).toDateString();
    if (!groups[date]) {
      groups[date] = [];
    }
    groups[date].push(activity);
    return groups;
  }, {} as Record<string, Activity[]>);

  return (
    <div className="space-y-4">
      {/* Header with Filter */}
      <div className="flex items-center justify-between">
        <h3 className="text-lg font-semibold text-gray-900">Activity Timeline</h3>

        <div className="relative">
          <button
            onClick={() => setShowFilter(!showFilter)}
            className="flex items-center gap-2 px-3 py-2 text-sm border border-gray-200 rounded-lg hover:bg-gray-50 transition-colors"
          >
            <Filter className="w-4 h-4" />
            {ACTIVITY_TYPE_OPTIONS.find(o => o.value === filterType)?.label || 'All Activities'}
            <ChevronDown className="w-4 h-4" />
          </button>

          {showFilter && (
            <>
              <div
                className="fixed inset-0 z-10"
                onClick={() => setShowFilter(false)}
              />
              <div className="absolute right-0 mt-2 w-48 bg-white rounded-lg shadow-lg border border-gray-200 z-20">
                {ACTIVITY_TYPE_OPTIONS.map((option) => (
                  <button
                    key={option.value}
                    onClick={() => {
                      setFilterType(option.value);
                      setShowFilter(false);
                    }}
                    className={`w-full px-4 py-2 text-left text-sm hover:bg-gray-50 first:rounded-t-lg last:rounded-b-lg ${
                      filterType === option.value ? 'bg-[var(--color-accent-subtle)] text-[var(--color-accent)]' : 'text-gray-700'
                    }`}
                  >
                    {option.label}
                  </button>
                ))}
              </div>
            </>
          )}
        </div>
      </div>

      {/* Timeline */}
      {loading ? (
        <div className="flex items-center justify-center py-12">
          <div className="w-6 h-6 border-2 border-[var(--color-accent)] border-t-transparent rounded-full animate-spin" />
        </div>
      ) : error ? (
        <div className="text-center py-12 text-gray-500">
          <p>{error}</p>
          <button
            onClick={() => fetchActivities(true)}
            className="mt-2 text-[var(--color-accent)] hover:text-[var(--color-accent-hover)] transition-colors"
          >
            Try again
          </button>
        </div>
      ) : activities.length === 0 ? (
        <div className="text-center py-12 bg-white rounded-xl border border-gray-200">
          <Activity className="w-12 h-12 mx-auto mb-3 text-gray-300" />
          <p className="text-gray-600 font-medium">No activities yet</p>
          <p className="text-sm text-gray-500 mt-1">
            Your activity will appear here as you use the platform
          </p>
        </div>
      ) : (
        <div className="bg-white rounded-xl border border-gray-200 divide-y divide-gray-100">
          {Object.entries(groupedActivities).map(([date, dayActivities]) => (
            <div key={date}>
              {/* Date Header */}
              <div className="px-4 py-2 bg-gray-50 text-xs font-medium text-gray-500 uppercase">
                {new Date(date).toLocaleDateString('en-US', {
                  weekday: 'long',
                  month: 'long',
                  day: 'numeric',
                })}
              </div>

              {/* Activities for this date */}
              {dayActivities.map((activity, index) => {
                const config = getActivityConfig(activity.activity_type);
                const Icon = config.icon;

                return (
                  <div
                    key={activity.id}
                    className="flex items-start gap-4 p-4 hover:bg-gray-50 transition-colors"
                  >
                    {/* Icon */}
                    <div className={`w-10 h-10 rounded-full ${config.bgColor} flex items-center justify-center flex-shrink-0`}>
                      <Icon className={`w-5 h-5 ${config.color}`} />
                    </div>

                    {/* Content */}
                    <div className="flex-1 min-w-0">
                      <p className="text-sm font-medium text-gray-900">
                        {getActivityDescription(activity)}
                      </p>

                      {/* Metadata */}
                      {activity.metadata && Object.keys(activity.metadata).length > 0 && (
                        <div className="mt-1 text-xs text-gray-500">
                          {activity.metadata.old_status && activity.metadata.new_status && (
                            <span>{activity.metadata.old_status} → {activity.metadata.new_status}</span>
                          )}
                          {activity.metadata.job_title && (
                            <span className="ml-2">• {activity.metadata.job_title}</span>
                          )}
                        </div>
                      )}

                      <p className="text-xs text-gray-400 mt-1">
                        {formatRelativeTime(activity.created_at)}
                      </p>
                    </div>
                  </div>
                );
              })}
            </div>
          ))}

          {/* Load More */}
          {hasMore && (
            <div className="p-4 text-center">
              <button
                onClick={loadMore}
                className="text-sm text-[var(--color-accent)] hover:text-[var(--color-accent-hover)] font-medium"
              >
                Load more activities
              </button>
            </div>
          )}
        </div>
      )}
    </div>
  );
};

export default ActivityTimeline;
