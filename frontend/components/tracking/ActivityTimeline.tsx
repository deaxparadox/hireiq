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
  ArrowRightLeft,
  UserPlus,
  Trash2,
  FileText,
  Calendar,
  Filter,
  ChevronDown,
  AlertCircle,
  Download
} from 'lucide-react';
import { Button } from '@/components/ui/button';
import { useAuth } from '../../hooks/useAuth';
import { debugError } from '../../lib/debugLog';
import { apiClient, ApiError } from '@/lib/apiClient';
import { ActivityListSkeleton } from './TrackingSkeletons';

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
  metadata: Record<string, unknown>;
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
    icon: ArrowRightLeft,
    color: 'text-primary',
    bgColor: 'bg-primary-light',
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
    color: 'text-secondary-foreground',
    bgColor: 'bg-muted',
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
    color: 'text-secondary-foreground',
    bgColor: 'bg-muted',
    label: 'Added note',
  },
  document_downloaded: {
    icon: Download,
    color: 'text-blue-600',
    bgColor: 'bg-blue-100',
    label: 'Downloaded document',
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
      let url = `/api/tracking/activities?limit=${LIMIT}&offset=${currentOffset}`;

      if (filterType) {
        url += `&activity_type=${filterType}`;
      }

      if (companyId) {
        url += `&company_id=${companyId}`;
      }

      const data = await apiClient<{ data?: Activity[]; count?: number }>(url, {
      });

      // TD1-7: List endpoints return {data, count}.
      const items: Activity[] = data.data || [];
      const totalCount: number = typeof data.count === 'number' ? data.count : items.length;
      const derivedHasMore = (currentOffset + items.length) < totalCount;

      if (reset) {
        setActivities(items);
      } else {
        setActivities(prev => [...prev, ...items]);
      }

      setHasMore(derivedHasMore);
      setOffset(currentOffset + items.length);
    } catch (err) {
      debugError('Error fetching activities:', err);
      setError(err instanceof ApiError ? err.message : 'Failed to load activities');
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
      color: 'text-secondary-foreground',
      bgColor: 'bg-muted',
      label: type,
    };
  };

  // Group activities by date
  const groupedActivities = (activities || []).reduce((groups, activity) => {
    const date = new Date(activity.created_at).toDateString();
    if (!groups[date]) {
      groups[date] = [];
    }
    groups[date].push(activity);
    return groups;
  }, {} as Record<string, Activity[]>);

  const trackingCardClass =
    'rounded-[16px] border border-[#E6EAF0] bg-white shadow-[0_1px_3px_rgba(0,0,0,0.04),0_4px_20px_rgba(0,0,0,0.03)] transition-all duration-200';
  const trackingInnerCardClass =
    'rounded-[14px] border border-[#E6EAF0] bg-white shadow-[0_1px_2px_rgba(0,0,0,0.03),0_3px_14px_rgba(0,0,0,0.02)] transition-all duration-200 hover:border-[#2589C9]/30 hover:shadow-[0_10px_24px_rgba(37,137,201,0.08)]';

  return (
    <div className="space-y-6">
      {/* Header with Filter */}
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-1.5 opacity-70">
          <Activity className="h-3.5 w-3.5 text-muted-foreground" />
          <span 
            className="font-bold uppercase tracking-wider text-muted-foreground text-[12px] font-card"
          >
            Activity Timeline
          </span>
        </div>

        <div className="relative">
          <Button
            variant="outline"
            onClick={() => setShowFilter(!showFilter)}
            className="flex items-center gap-2 px-3 py-1.5 text-[12px] font-bold uppercase tracking-wider border border-border rounded-lg hover:bg-background hover:shadow-sm font-card h-auto [&_svg]:size-auto text-secondary-foreground"
          >
            <Filter className="w-3.5 h-3.5" />
            {ACTIVITY_TYPE_OPTIONS.find(o => o.value === filterType)?.label || 'All Activities'}
            <ChevronDown className="w-3.5 h-3.5" />
          </Button>

          {showFilter && (
            <>
              <div
                className="fixed inset-0 z-10"
                onClick={() => setShowFilter(false)}
              />
              <div className="absolute right-0 mt-2 w-52 bg-card rounded-xl shadow-xl border border-border z-20 py-1 animate-dropdownSlideIn">
                {ACTIVITY_TYPE_OPTIONS.map((option) => (
                  <Button
                    key={option.value}
                    variant="ghost"
                    onClick={() => {
                      setFilterType(option.value);
                      setShowFilter(false);
                    }}
                    className={`w-full px-4 py-2 text-left text-[13px] font-medium hover:bg-background font-card h-auto rounded-none justify-start ${
                      filterType === option.value ? 'bg-accent text-primary' : 'text-secondary-foreground'
                    }`}
                  >
                    {option.label}
                  </Button>
                ))}
              </div>
            </>
          )}
        </div>
      </div>

      {/* Timeline */}
      {loading ? (
        <ActivityListSkeleton />
      ) : error ? (
        <div className="text-center py-20 rounded-md border border-red-100 bg-red-50/30 shadow-[0_4px_18px_rgba(239,68,68,0.08)]">
          <AlertCircle className="w-8 h-8 text-red-400 mx-auto mb-3" />
          <p className="text-sm font-bold text-red-600 uppercase tracking-tight">{error}</p>
          <Button
            variant="outline"
            onClick={() => fetchActivities(true)}
            className="mt-4 px-4 py-2 bg-card border border-red-200 text-red-600 rounded-full font-bold text-xs uppercase tracking-wider hover:bg-red-50 h-auto"
          >
            Try again
          </Button>
        </div>
      ) : activities.length === 0 ? (
        <div className={`flex flex-col items-center text-center py-24 ${trackingCardClass}`}>
          <div className="w-16 h-16 rounded-2xl bg-primary-light flex items-center justify-center mb-6 shadow-inner">
            <Activity className="w-8 h-8 text-primary" />
          </div>
          <h3 className="text-[16px] font-bold text-foreground mb-2 font-card">
            No activities yet
          </h3>
          <p className="text-sm text-muted-foreground max-w-xs leading-relaxed font-card">
            Your timeline will fill up as you save companies, send emails, and track applications.
          </p>
        </div>
      ) : (
        <div className={`${trackingCardClass} overflow-hidden`}>
          {Object.entries(groupedActivities).map(([date, dayActivities]) => (
            <div key={date} className="border-b border-[#EEF2F6] last:border-b-0">
              {/* Date Header: Standardised Kicker Pattern */}
              <div className="px-5 py-4 bg-white border-b border-[#EEF2F6]">
                <span
                  className="font-bold uppercase tracking-widest text-muted-foreground text-[11px] font-card"
                >
                  {new Date(date).toLocaleDateString('en-US', {
                    weekday: 'long',
                    month: 'short',
                    day: 'numeric',
                  })}
                </span>
              </div>

              {/* Activities for this date */}
              <div className="space-y-3 p-3">
                {dayActivities.map((activity, index) => {
                  const config = getActivityConfig(activity.activity_type);
                  const Icon = config.icon;

                  return (
                    <div
                      key={activity.id}
                      className={`flex items-center gap-4 px-4 py-4 group cursor-default ${trackingInnerCardClass}`}
                    >
                      {/* Icon Container: Standardized scale */}
                      <div className={`w-10 h-10 rounded-xl ${config.bgColor} flex items-center justify-center flex-shrink-0 border border-transparent group-hover:border-accent/60 transition-colors`}>
                        <Icon className={`w-4 h-4 ${config.color} group-hover:scale-110 transition-transform`} />
                      </div>

                      {/* Content */}
                      <div className="flex-1 min-w-0">
                        <p className="text-[13px] font-bold text-foreground leading-snug font-card">
                          {getActivityDescription(activity)}
                        </p>

                        {/* Metadata: Premium Kicker Style */}
                        {activity.metadata && Object.keys(activity.metadata).length > 0 && (
                          <div className="mt-1 flex flex-wrap gap-2">
                            {!!(activity.metadata.old_status || activity.metadata.new_status) && (
                              <span className="text-[10px] font-bold uppercase tracking-tight px-2 py-1 rounded-md bg-muted/80 text-muted-foreground border border-[#E6EAF0] italic">
                                {String(activity.metadata.old_status || '?')} → {String(activity.metadata.new_status)}
                              </span>
                            )}
                            {!!activity.metadata.job_title && (
                              <span className="text-[10px] font-bold uppercase tracking-tight px-2 py-1 rounded-md bg-primary/[0.06] text-primary border border-primary/[0.10]">
                                {String(activity.metadata.job_title)}
                              </span>
                            )}
                          </div>
                        )}
                      </div>

                      <div className="text-right flex flex-col items-end gap-1">
                        <p className="text-[11px] font-medium text-muted-foreground whitespace-nowrap font-card">
                          {formatRelativeTime(activity.created_at)}
                        </p>
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>
          ))}

          {/* Load More: Premium Pill Button */}
          {hasMore && (
            <div className="p-6 text-center bg-background/50">
              <Button
                variant="outline"
                onClick={loadMore}
                className="px-6 py-2.5 bg-card border border-border rounded-full text-[12px] font-bold uppercase tracking-wider text-secondary-foreground hover:text-primary hover:border-primary-light hover:shadow-md active:scale-95 font-card h-auto"
              >
                Load more activities
              </Button>
            </div>
          )}
        </div>
      )}
    </div>
  );
};

export default ActivityTimeline;
