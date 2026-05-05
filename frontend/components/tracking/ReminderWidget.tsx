// frontend/components/tracking/ReminderWidget.tsx
// Reminder management widget with create, edit, complete, snooze

"use client";

import React, { useState, useEffect } from 'react';
import {
  Bell,
  Plus,
  CheckCircle2,
  Clock,
  AlertCircle,
  Calendar,
  X,
  ChevronDown,
  MoreHorizontal,
  Trash2,
  Edit2,
  AlarmClock
} from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Textarea } from '@/components/ui/textarea';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';
import { useAuth } from '../../hooks/useAuth';
import { useToast } from '../ui/Toast';
import { ConfirmModal } from '../custom-ui/ConfirmModal';
import { debugError } from '../../lib/debugLog';
import { apiClient, ApiError, isApiAbortError } from '@/lib/apiClient';
import { ReminderListSkeleton } from './TrackingSkeletons';
import { trackingCardClass, trackingInnerCardClass } from './trackingCardStyles';

interface ReminderWidgetProps {
  companyId?: string;
  onRefresh?: () => void;
  onFindNextContact?: (companyId: string) => void;
  onSendFollowUp?: (reminder: Reminder) => void;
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

const REMINDER_TYPES = [
  { value: 'follow_up', label: 'Follow Up' },
  { value: 'follow_up_email', label: 'Email Follow-up' },
  { value: 'interview', label: 'Interview' },
  { value: 'application_deadline', label: 'Application Deadline' },
  { value: 'thank_you', label: 'Thank You Note' },
  { value: 'check_status', label: 'Check Status' },
  { value: 'custom', label: 'Custom' },
];

const SNOOZE_OPTIONS = [
  { label: '1 hour', hours: 1 },
  { label: '3 hours', hours: 3 },
  { label: 'Tomorrow', hours: 24 },
  { label: 'Next week', hours: 168 },
];

const ReminderWidget: React.FC<ReminderWidgetProps> = ({ companyId, onRefresh, onFindNextContact, onSendFollowUp }) => {
  const [reminders, setReminders] = useState<Reminder[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [showCreateModal, setShowCreateModal] = useState(false);
  const [showSnoozeMenu, setShowSnoozeMenu] = useState<string | null>(null);
  const [showMoreMenu, setShowMoreMenu] = useState<string | null>(null);
  const [editingReminder, setEditingReminder] = useState<Reminder | null>(null);

  // Form state
  const [formTitle, setFormTitle] = useState('');
  const [formNote, setFormNote] = useState('');
  const [formType, setFormType] = useState('follow_up');
  const [formDueDate, setFormDueDate] = useState('');
  const [formDueTime, setFormDueTime] = useState('09:00');
  const [formSubmitting, setFormSubmitting] = useState(false);
  const [deleteReminderId, setDeleteReminderId] = useState<string | null>(null);

  const { session } = useAuth();
  const toast = useToast();

  useEffect(() => {
    const controller = new AbortController();
    void fetchReminders(controller.signal);
    return () => controller.abort();
  }, [session?.access_token, companyId]);

  const fetchReminders = async (signal?: AbortSignal) => {
    if (!session?.access_token) return;

    setLoading(true);
    setError(null);

    try {
      let url = `/api/tracking/reminders`;
      if (companyId) {
        url += `?company_id=${companyId}`;
      }

      const data = await apiClient<{ reminders?: Reminder[] }>(url, {
        signal,
      });

      setReminders(data.reminders || []);
    } catch (err) {
      if (isApiAbortError(err)) return;
      debugError('Error fetching reminders:', err);
      setError(err instanceof ApiError ? err.message : 'Failed to load reminders');
    } finally {
      setLoading(false);
    }
  };

  const handleCreate = async () => {
    if (!session?.access_token || !formTitle || !formDueDate) return;

    setFormSubmitting(true);

    try {
      const dueAt = new Date(`${formDueDate}T${formDueTime}`).toISOString();

      await apiClient('/api/tracking/reminders', {
        method: 'POST',
        body: JSON.stringify({
          reminder_type: formType,
          title: formTitle,
          note: formNote || null,
          due_at: dueAt,
          company_id: companyId || null,
        }),
      });

      // Reset form and refresh
      resetForm();
      setShowCreateModal(false);
      fetchReminders();
      onRefresh?.();
    } catch (err) {
      debugError('Error creating reminder:', err);
      toast.error('Reminder failed', 'Failed to create reminder. Please try again.');
    } finally {
      setFormSubmitting(false);
    }
  };

  const handleComplete = async (id: string) => {
    if (!session?.access_token) return;

    try {
      await apiClient(`/api/tracking/reminders/${id}/complete`, {
        method: 'POST',
      });

      fetchReminders();
      onRefresh?.();
    } catch (err) {
      debugError('Error completing reminder:', err);
    }
  };

  const handleSnooze = async (id: string, hours: number) => {
    if (!session?.access_token) return;

    try {
      const snoozeUntil = new Date(Date.now() + hours * 3600000).toISOString();

      await apiClient(`/api/tracking/reminders/${id}/snooze`, {
        method: 'POST',
        body: JSON.stringify({ snooze_until: snoozeUntil }),
      });

      setShowSnoozeMenu(null);
      fetchReminders();
    } catch (err) {
      debugError('Error snoozing reminder:', err);
    }
  };

  const handleDeleteClick = (id: string) => {
    setShowMoreMenu(null);
    setDeleteReminderId(id);
  };

  const handleConfirmDeleteReminder = async () => {
    if (!deleteReminderId || !session?.access_token) return;
    const id = deleteReminderId;
    try {
      await apiClient(`/api/tracking/reminders/${id}`, {
        method: 'DELETE',
      });
      toast.success('Reminder deleted', 'Reminder has been removed.');
      fetchReminders();
      onRefresh?.();
    } catch (err) {
      debugError('Error deleting reminder:', err);
      toast.error('Delete failed', 'Could not delete reminder. Please try again.');
    }
  };

  const resetForm = () => {
    setFormTitle('');
    setFormNote('');
    setFormType('follow_up');
    setFormDueDate('');
    setFormDueTime('09:00');
    setEditingReminder(null);
  };

  const openCreateModal = () => {
    resetForm();
    // Set default date to tomorrow
    const tomorrow = new Date();
    tomorrow.setDate(tomorrow.getDate() + 1);
    setFormDueDate(tomorrow.toISOString().split('T')[0]);
    setShowCreateModal(true);
  };

  const formatDueDate = (dateStr: string): string => {
    const date = new Date(dateStr);
    const now = new Date();
    const tomorrow = new Date(now);
    tomorrow.setDate(tomorrow.getDate() + 1);

    if (date.toDateString() === now.toDateString()) {
      return `Today at ${date.toLocaleTimeString('en-US', { hour: 'numeric', minute: '2-digit' })}`;
    }
    if (date.toDateString() === tomorrow.toDateString()) {
      return `Tomorrow at ${date.toLocaleTimeString('en-US', { hour: 'numeric', minute: '2-digit' })}`;
    }
    return date.toLocaleDateString('en-US', {
      month: 'short',
      day: 'numeric',
      hour: 'numeric',
      minute: '2-digit',
    });
  };

  const getReminderTypeLabel = (type: string): string => {
    return REMINDER_TYPES.find(t => t.value === type)?.label || type;
  };

  // Separate overdue and upcoming reminders
  const overdueReminders = (reminders || []).filter(r => r.is_overdue && r.status === 'pending');
  const upcomingReminders = (reminders || []).filter(r => !r.is_overdue && r.status !== 'completed');

  return (
    <>
    <div className="space-y-6">
      {/* Header */}
      <div className={`flex flex-col gap-4 p-4 sm:flex-row sm:items-center sm:justify-between ${trackingCardClass}`}>
        <div className="min-w-0">
          <div className="flex items-center gap-1.5 opacity-70">
            <Bell className="h-3.5 w-3.5 text-muted-foreground" />
            <span className="font-bold uppercase tracking-wider text-muted-foreground text-[12px] font-card">
              Reminders
            </span>
          </div>
          <p className="mt-2 text-[13px] text-secondary-foreground">
            Keep follow-ups, deadlines, and prep tasks organized in one place.
          </p>
        </div>
        <Button
          onClick={openCreateModal}
          className="flex h-auto items-center gap-2 rounded-sm bg-primary px-[18px] py-[9px] text-[12px] font-bold uppercase tracking-wider text-primary-foreground hover:bg-primary-hover font-card [&_svg]:size-auto"
        >
          <Plus className="w-4 h-4" />
          New Reminder
        </Button>
      </div>

      {loading ? (
        <ReminderListSkeleton />
      ) : error ? (
        <div className="rounded-sm border border-red-100 bg-red-50/30 py-20 text-center shadow-sm">
          <AlertCircle className="w-8 h-8 text-red-400 mx-auto mb-3" />
          <p className="text-sm font-bold text-red-600 uppercase tracking-tight">{error}</p>
          <Button
            variant="outline"
            onClick={() => {
              void fetchReminders();
            }}
            className="mt-4 px-4 py-2 bg-card border border-red-200 text-red-600 rounded-full font-bold text-xs uppercase tracking-wider hover:bg-red-50 h-auto"
          >
            Try again
          </Button>
        </div>
      ) : reminders.length === 0 ? (
        <div className={`flex flex-col items-center text-center py-24 ${trackingCardClass}`}>
          <div className="mb-6 flex h-16 w-16 items-center justify-center rounded-sm bg-primary-light">
            <Bell className="w-8 h-8 text-primary" />
          </div>
          <h3 className="text-[16px] font-bold text-foreground mb-2 font-card">
            No reminders yet
          </h3>
          <p className="text-sm text-muted-foreground max-w-xs leading-relaxed mb-6 font-card">
            Set reminders to follow up with recruiters, prepare for interviews, and never miss a deadline.
          </p>
          <Button
            onClick={openCreateModal}
            className="h-auto cursor-pointer rounded-sm bg-primary px-[18px] py-[9px] text-[13px] font-bold uppercase tracking-wider text-primary-foreground hover:bg-primary-hover font-card"
          >
            Create Your First Reminder
          </Button>
        </div>
      ) : (
        <div className="space-y-8">
          {/* Overdue Section */}
          {overdueReminders.length > 0 && (
            <div className={`p-5 ${trackingCardClass}`}>
              <div className="mb-4 flex items-center gap-1.5 opacity-100">
                <AlertCircle className="h-3.5 w-3.5 text-red-500" />
                <span
                  className="font-bold uppercase tracking-wider text-red-600 text-[12px] font-card"
                >
                  Overdue ({overdueReminders.length})
                </span>
              </div>
              <div className="space-y-3">
                {overdueReminders.map((reminder) => (
                  <ReminderCard
                    key={reminder.id}
                    reminder={reminder}
                    onComplete={handleComplete}
                    onSnooze={handleSnooze}
                    onDelete={handleDeleteClick}
                    showSnoozeMenu={showSnoozeMenu}
                    setShowSnoozeMenu={setShowSnoozeMenu}
                    showMoreMenu={showMoreMenu}
                    setShowMoreMenu={setShowMoreMenu}
                    formatDueDate={formatDueDate}
                    getReminderTypeLabel={getReminderTypeLabel}
                    onFindNextContact={onFindNextContact}
                    onSendFollowUp={onSendFollowUp}
                  />
                ))}
              </div>
            </div>
          )}

          {/* Upcoming Section */}
          {upcomingReminders.length > 0 && (
            <div className={`p-5 ${trackingCardClass}`}>
              <div className="mb-4 flex items-center gap-1.5 opacity-70">
                <Clock className="h-3.5 w-3.5 text-muted-foreground" />
                <span
                  className="font-bold uppercase tracking-wider text-muted-foreground text-[12px] font-card"
                >
                  Upcoming ({upcomingReminders.length})
                </span>
              </div>
              <div className="space-y-3">
                {upcomingReminders.map((reminder) => (
                  <ReminderCard
                    key={reminder.id}
                    reminder={reminder}
                    onComplete={handleComplete}
                    onSnooze={handleSnooze}
                    onDelete={handleDeleteClick}
                    showSnoozeMenu={showSnoozeMenu}
                    setShowSnoozeMenu={setShowSnoozeMenu}
                    showMoreMenu={showMoreMenu}
                    setShowMoreMenu={setShowMoreMenu}
                    formatDueDate={formatDueDate}
                    getReminderTypeLabel={getReminderTypeLabel}
                    onFindNextContact={onFindNextContact}
                    onSendFollowUp={onSendFollowUp}
                  />
                ))}
              </div>
            </div>
          )}
        </div>
      )}

      {/* Create/Edit Modal */}
      {showCreateModal && (
        <div className="fixed inset-0 bg-black/60 backdrop-blur-sm flex items-center justify-center z-[200] animate-fadeIn">
          <div className="mx-4 w-full max-w-md overflow-hidden rounded-sm bg-card shadow-2xl animate-modalScaleIn">
            <div className="flex items-center justify-between px-6 py-5 border-b border-border-light">
              <h2 className="text-[18px] font-bold text-foreground font-card">
                {editingReminder ? 'Edit Reminder' : 'New Reminder'}
              </h2>
              <Button
                variant="ghost"
                size="icon"
                onClick={() => {
                  setShowCreateModal(false);
                  resetForm();
                }}
                className="h-auto w-auto rounded-sm p-1.5 hover:bg-muted [&_svg]:size-auto"
                aria-label="Close"
              >
                <X className="w-5 h-5 text-muted-foreground" />
              </Button>
            </div>

            <div className="p-6 space-y-5">
              {/* Title */}
              <div>
                <label htmlFor="reminder-title" className="block font-bold uppercase tracking-wider text-muted-foreground text-[11px] mb-2 font-card">
                  Title *
                </label>
                <Input
                  id="reminder-title"
                  type="text"
                  value={formTitle}
                  onChange={(e) => setFormTitle(e.target.value)}
                  placeholder="e.g., Follow up with recruiter"
                  className="h-auto w-full rounded-sm border border-border px-4 py-2.5 text-sm font-card shadow-sm transition-all focus:border-transparent focus:outline-none focus:ring-2 focus:ring-primary"
                />
              </div>

              {/* Type */}
              <div>
                <label htmlFor="reminder-type" className="block font-bold uppercase tracking-wider text-muted-foreground text-[11px] mb-2 font-card">
                  Type
                </label>
                <Select value={formType} onValueChange={(val) => setFormType(val)}>
                  <SelectTrigger id="reminder-type" className="h-auto w-full rounded-sm border border-border bg-card px-4 py-2.5 text-sm font-card shadow-sm transition-all focus:border-transparent focus:outline-none focus:ring-2 focus:ring-primary">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    {REMINDER_TYPES.map((type) => (
                      <SelectItem key={type.value} value={type.value}>
                        {type.label}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>

              {/* Due Date & Time */}
              <div className="grid grid-cols-2 gap-4">
                <div>
                  <label htmlFor="reminder-date" className="block font-bold uppercase tracking-wider text-muted-foreground text-[11px] mb-2 font-card">
                    Date *
                  </label>
                  <Input
                    id="reminder-date"
                    type="date"
                    value={formDueDate}
                    onChange={(e) => setFormDueDate(e.target.value)}
                    className="h-auto w-full rounded-sm border border-border px-4 py-2.5 text-sm font-card shadow-sm transition-all focus:border-transparent focus:outline-none focus:ring-2 focus:ring-primary"
                  />
                </div>
                <div>
                  <label htmlFor="reminder-time" className="block font-bold uppercase tracking-wider text-muted-foreground text-[11px] mb-2 font-card">
                    Time
                  </label>
                  <Input
                    id="reminder-time"
                    type="time"
                    value={formDueTime}
                    onChange={(e) => setFormDueTime(e.target.value)}
                    className="h-auto w-full rounded-sm border border-border px-4 py-2.5 text-sm font-card shadow-sm transition-all focus:border-transparent focus:outline-none focus:ring-2 focus:ring-primary"
                  />
                </div>
              </div>

              {/* Note */}
              <div>
                <label htmlFor="reminder-note" className="block font-bold uppercase tracking-wider text-muted-foreground text-[11px] mb-2 font-card">
                  Note (optional)
                </label>
                <Textarea
                  id="reminder-note"
                  value={formNote}
                  onChange={(e) => setFormNote(e.target.value)}
                  placeholder="Additional details..."
                  rows={3}
                  className="w-full resize-none rounded-sm border border-border px-4 py-3 text-sm font-card shadow-sm transition-all focus:border-transparent focus:outline-none focus:ring-2 focus:ring-primary"
                />
              </div>
            </div>

            <div className="flex items-center justify-end gap-3 px-6 py-5 bg-muted border-t border-border-light">
              <Button
                variant="ghost"
                onClick={() => {
                  setShowCreateModal(false);
                  resetForm();
                }}
                className="h-auto px-5 py-2.5 text-[13px] font-bold uppercase tracking-wider text-muted-foreground hover:text-secondary-foreground font-card"
              >
                Cancel
              </Button>
              <Button
                onClick={handleCreate}
                disabled={!formTitle || !formDueDate || formSubmitting}
                className="h-auto rounded-sm bg-primary px-6 py-2.5 text-[13px] font-bold uppercase tracking-wider text-primary-foreground hover:bg-primary-hover font-card"
              >
                {formSubmitting ? 'Creating...' : 'Create Reminder'}
              </Button>
            </div>
          </div>
        </div>
      )}
    </div>

    <ConfirmModal
      isOpen={!!deleteReminderId}
      onClose={() => setDeleteReminderId(null)}
      title="Delete reminder?"
      message="Delete this reminder? This cannot be undone."
      confirmLabel="Delete"
      cancelLabel="Cancel"
      variant="danger"
      onConfirm={handleConfirmDeleteReminder}
    />
    </>
  );
};

// Separate component for reminder card to reduce complexity
interface ReminderCardProps {
  reminder: Reminder;
  onComplete: (id: string) => void;
  onSnooze: (id: string, hours: number) => void;
  onDelete: (id: string) => void;
  showSnoozeMenu: string | null;
  setShowSnoozeMenu: (id: string | null) => void;
  showMoreMenu: string | null;
  setShowMoreMenu: (id: string | null) => void;
  formatDueDate: (date: string) => string;
  getReminderTypeLabel: (type: string) => string;
  onFindNextContact?: (companyId: string) => void;
  onSendFollowUp?: (reminder: Reminder) => void;
}

const ReminderCard: React.FC<ReminderCardProps> = ({
  reminder,
  onComplete,
  onSnooze,
  onDelete,
  showSnoozeMenu,
  setShowSnoozeMenu,
  showMoreMenu,
  setShowMoreMenu,
  formatDueDate,
  getReminderTypeLabel,
  onFindNextContact,
  onSendFollowUp,
}) => {
  const isFollowUpEmail = reminder.reminder_type === 'follow_up_email';
  const followUpNumber = typeof reminder.metadata?.follow_up_number === 'number'
    ? reminder.metadata.follow_up_number
    : null;

  return (
    <div
      className={`p-4 transition-all ${
        reminder.is_overdue
          ? 'rounded-sm border border-red-200 bg-red-50/50 shadow-sm'
          : trackingInnerCardClass
      }`}
    >
      <div className="flex items-start gap-4">
        {/* Complete Button */}
        <Button
          variant="ghost"
          onClick={() => onComplete(reminder.id)}
          role="checkbox"
          aria-checked={false}
          className={`mt-1 h-auto w-auto flex-shrink-0 rounded-full border-2 p-0 transition-all hover:scale-110 ${
            reminder.is_overdue
              ? 'border-red-300 hover:bg-green-100 hover:border-green-500'
              : 'border-border hover:bg-green-100 hover:border-green-500'
          }`}
          title="Mark complete"
        />

        {/* Content */}
        <div className="flex-1 min-w-0">
          <p className="text-[14px] font-bold text-foreground leading-snug font-card">
            {reminder.title}
          </p>

          <div className="flex items-center gap-2 mt-1.5 flex-wrap">
            <span className="rounded-sm border border-border-light bg-muted px-2 py-0.5 text-[10px] font-bold uppercase tracking-wider text-muted-foreground">
              {getReminderTypeLabel(reminder.reminder_type)}
            </span>

            {isFollowUpEmail && followUpNumber !== null && (
              <span className="rounded-sm border border-primary-light bg-accent px-2 py-0.5 text-[10px] font-bold uppercase tracking-wider text-primary">
                Follow-up #{followUpNumber}
              </span>
            )}

            {reminder.company_name && (
              <span
                className="text-[11px] font-bold uppercase tracking-tight text-muted-foreground opacity-70 font-card"
              >
                {reminder.company_name}
              </span>
            )}
          </div>

          {reminder.note && (
            <p className="text-[12px] text-muted-foreground mt-1.5 line-clamp-2 leading-relaxed font-card">
              {reminder.note}
            </p>
          )}

          <div className="flex items-center gap-3 mt-3 flex-wrap">
            <p className={`flex items-center gap-1.5 rounded-sm px-2 py-0.5 text-[11px] font-bold uppercase tracking-wider ${
              reminder.is_overdue ? 'bg-red-100 text-red-700 shadow-sm' : 'bg-muted text-muted-foreground border border-border-light'
            }`}>
              <Calendar className="w-3.5 h-3.5" />
              {formatDueDate(reminder.due_at)}
              {reminder.is_overdue && ' • Overdue'}
            </p>

            {isFollowUpEmail && onSendFollowUp && (
              <button
                className="text-[11px] font-bold text-primary hover:text-primary-hover underline underline-offset-2"
                onClick={() => onSendFollowUp(reminder)}
              >
                Send follow-up
              </button>
            )}

            {isFollowUpEmail && reminder.is_overdue && onFindNextContact && reminder.company_id && (
              <button
                className="text-[11px] font-medium text-muted-foreground hover:text-foreground underline underline-offset-2"
                onClick={() => onFindNextContact(reminder.company_id!)}
              >
                Try a different contact
              </button>
            )}
          </div>
        </div>

        {/* Actions */}
        <div className="flex items-center gap-1 self-start">
          {/* Snooze */}
          <div className="relative">
            <Button
              variant="ghost"
              size="icon"
              onClick={() => setShowSnoozeMenu(showSnoozeMenu === reminder.id ? null : reminder.id)}
              className="h-auto w-auto rounded-sm p-2 text-muted-foreground hover:bg-muted hover:text-primary [&_svg]:size-auto"
              title="Snooze"
            >
              <AlarmClock className="w-4 h-4" />
            </Button>

            {showSnoozeMenu === reminder.id && (
              <>
                <div
                  className="fixed inset-0 z-10"
                  onClick={() => setShowSnoozeMenu(null)}
                />
                <div className="absolute right-0 z-20 mt-2 w-40 rounded-sm border border-border-light bg-card py-1 shadow-xl animate-dropdownSlideIn">
                  {SNOOZE_OPTIONS.map((option) => (
                    <Button
                      key={option.hours}
                      variant="ghost"
                      onClick={() => onSnooze(reminder.id, option.hours)}
                      className="w-full px-4 py-2 text-left text-[13px] font-medium text-secondary-foreground hover:bg-background hover:text-primary font-card h-auto rounded-none justify-start"
                    >
                      {option.label}
                    </Button>
                  ))}
                </div>
              </>
            )}
          </div>

          {/* More Menu */}
          <div className="relative">
            <Button
              variant="ghost"
              size="icon"
              onClick={() => setShowMoreMenu(showMoreMenu === reminder.id ? null : reminder.id)}
              className="h-auto w-auto rounded-sm p-2 text-muted-foreground hover:bg-muted hover:text-secondary-foreground [&_svg]:size-auto"
            >
              <MoreHorizontal className="w-4 h-4" />
            </Button>

            {showMoreMenu === reminder.id && (
              <>
                <div
                  className="fixed inset-0 z-10"
                  onClick={() => setShowMoreMenu(null)}
                />
                <div className="absolute right-0 z-20 mt-2 w-36 rounded-sm border border-border-light bg-card py-1 shadow-xl animate-dropdownSlideIn">
                  <Button
                    variant="ghost"
                    onClick={() => onDelete(reminder.id)}
                    className="w-full px-4 py-2 text-left text-[13px] font-bold text-red-600 hover:bg-red-50 flex items-center gap-2 font-card h-auto rounded-none justify-start [&_svg]:size-auto"
                  >
                    <Trash2 className="w-4 h-4" />
                    Delete
                  </Button>
                </div>
              </>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};

export default ReminderWidget;
